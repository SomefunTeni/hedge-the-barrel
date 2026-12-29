"""Run with: python -m pytest"""
from itertools import product

import pytest

import basis
import combined as m
import credit as c
import desk
from engine import BARRELS, LOT, cash_margin
from options import T_CLOSE, T_OPEN, two_month
from story5 import COUPON, MIN_CASH, MONTHS, START_CASH, before

ROUNDS = range(len(MONTHS))
TICKETS = [m.Ticket(f, k, 1.0, fl, d, w) for f, k, fl, d, w in
           product((0, 0.5, 2), ("None", "Puts", "Collar"), (0.85, 0.95), (0, 0.5, 1.5), (0, 1))]


def play(i, ticket):
    return m.play(before(i), MONTHS[i].after, COUPON, ticket, MONTHS[i].default)


def book(rows, name):
    return sum(row[name] for row in rows.values())


def run(ticket):
    cash = [START_CASH]
    for i in ROUNDS:
        cash.append(cash[-1] + m.total(play(i, ticket)))
    return cash


@pytest.mark.parametrize("i", ROUNDS)
def test_breakdown_matches_a_separate_full_reprice(i):
    a, b = before(i), MONTHS[i].after
    for t in TICKETS:
        truth = cash_margin(b.market)
        for h in m.open_positions(a, t):
            if h:
                truth += h.lots * LOT * (
                    h.value(b.market.wti + b.market.curve, b.vol, T_CLOSE)
                    - h.value(two_month(a.market), a.vol, T_OPEN))
        locked = basis.locked_gap(a.market, a.swap_extra)
        truth += BARRELS * t.swap * (b.market.differential - locked)
        p0, k = c.bond_now(a, COUPON), c.spread(a)
        lam, left = c.intensity(b), c.YEARS - 1 / 12
        if MONTHS[i].default:
            truth += c.FACE * (0.4 - p0) + c.FACE * t.cds * (0.6 - k / 12)
        else:
            truth += c.FACE * (c.bond_price(COUPON, b.rate, lam, left) - p0 + COUPON / 12)
            truth += c.FACE * t.cds * (c.cds_value(k, b.rate, lam, left) - k / 12)
        assert m.total(play(i, t)) == pytest.approx(truth, abs=1)


def test_each_lesson_is_true():
    fut, puts = m.Ticket(futures=1), m.Ticket(option_kind="Puts", options=1)
    collar, cds = m.Ticket(option_kind="Collar", options=1), m.Ticket(cds=1)
    r = play(0, m.Ticket(1, "Puts", 1, 0.9, 1))                     # 1 carry
    assert r["Roll and curve"]["Futures"] > 0 and r["Time and carry"]["Bonds"] > 0
    assert r["Time and carry"]["Options"] < 0 and r["Time and carry"]["CDS"] < 0
    assert book(play(1, fut), "Futures") < 0 < play(1, fut)["Oil price"]["Barrels"]   # 2
    r = play(2, cds)["Interest rates"]                              # 3 rates
    assert r["Bonds"] < 0 and r["CDS"] == 0
    assert book(play(3, m.Ticket(swap=1)), "Swap") > 0              # 4 basis
    assert book(play(4, m.Ticket(swap=1)), "Swap") < 0
    r = play(3, m.Ticket(1, "Puts", 1, 0.9, 1))
    assert r["Alberta basis"]["Barrels"] < 0 and r["Credit spread"]["Bonds"] < 0
    assert r["Credit spread"]["CDS"] > 0 > book(r, "Futures") and book(r, "Options") < 0
    r = play(4, m.Ticket(1, "Puts", 1, 0.9, 1))                     # 5 one bet
    assert r["Oil price"]["Barrels"] < 0 and r["Credit spread"]["Bonds"] < 0
    assert min(book(r, b) for b in ("Futures", "Options", "CDS")) > 0
    r = play(5, puts)                                               # 6 volatility
    assert r["Oil price"]["Options"] > 0 > book(r, "Options")
    r = play(6, cds)["Credit spread"]                               # 7 sizing
    assert -r["CDS"] > r["Bonds"] > 0
    pays = [m.total(play(7, t)) for t in (puts, collar, fut)]       # 8 upside
    assert pays == sorted(pays, reverse=True)
    r = play(8, m.Ticket(1, "Puts", 1, 0.9, 1))["Default"]          # 9 default
    assert r["CDS"] > 0 and r["Futures"] == r["Options"] == 0
    assert c.spread(before(8)) == min(c.spread(before(i)) for i in ROUNDS)


def test_game_balance():
    assert run(m.Ticket())[-1] < MIN_CASH                           # no hedge fails
    assert run(m.Ticket(futures=2))[-1] < MIN_CASH                  # big oil bet fails
    assert min(run(m.Ticket(cds=1.5))) < MIN_CASH                   # too much CDS fails
    assert min(run(m.Ticket(0.5, cds=0.5))) > MIN_CASH              # a mix survives
    assert min(run(m.Ticket(0, "Puts", 1, 0.9, 1))) > MIN_CASH


def test_the_desk_can_explain_every_bar_for_every_ticket():
    for i, t in product(ROUNDS, TICKETS):
        rows = play(i, t)
        lines, _ = desk.conversation(rows, before(i), MONTHS[i], t, m.CAUSES)
        assert len(lines) == 1 + len(m.CAUSES)
        assert all(who in desk.AVATARS and len(text) > 20 for who, text in lines)


def test_shocks():
    flat = m.shock(before(0), COUPON, m.Ticket(), oil=-1)
    assert flat["Barrels"] == pytest.approx(-BARRELS) and flat["Bonds"] < 0
    s = m.shock(before(0), COUPON, m.Ticket(cds=1), spread=100)
    assert s["Bonds"] < 0 < s["CDS"]
