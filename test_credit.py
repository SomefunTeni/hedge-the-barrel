"""Run with: python -m pytest"""
import pytest

import credit as c
from scenarios import (L3_COUPON, L3_EVENTS, L3_MIN_CASH, L3_OPENING, L3_START_CASH,
                       l3_before)

ROUNDS = range(len(L3_EVENTS))
NONE = c.Trade(0, "None", 0)


def play(i, trade, default=False):
    return c.play_credit_month(l3_before(i), L3_EVENTS[i].after, L3_COUPON, trade, default)


def run(pick):
    cash = [L3_START_CASH]
    for i in ROUNDS:
        cash.append(cash[-1] + c.total(play(i, pick(l3_before(i)))))
    return cash


def test_bonds_start_at_par():
    assert c.bond_now(L3_OPENING, L3_COUPON) == pytest.approx(1)


def test_fair_cds_is_worth_zero_and_spread_formula_holds():
    lam = c.intensity(L3_OPENING)
    assert c.spread(L3_OPENING) == pytest.approx(lam * 0.6)
    assert c.cds_value(lam * 0.6, 0.04, lam, 5) == pytest.approx(0)


@pytest.mark.parametrize("i", ROUNDS)
def test_bond_rows_add_up_to_a_full_reprice(i):
    a, b = l3_before(i), L3_EVENTS[i].after
    p0 = c.bond_now(a, L3_COUPON)
    p1 = c.bond_price(L3_COUPON, b.rate, c.intensity(b), c.YEARS - c.MONTH)
    truth = c.FACE * (p1 - p0 + L3_COUPON / 12)
    assert sum(r["Bonds"] for r in play(i, NONE).values()) == pytest.approx(truth)


def test_default_pays_out_correctly():
    rows = play(0, c.Trade(1, "None", 0), default=True)
    assert rows["Default"]["CDS"] == pytest.approx(0.6 * c.FACE)
    # Bonds start at par, so full CDS cancels the default loss exactly.
    assert sum(rows["Default"].values()) == pytest.approx(0, abs=1)


def test_each_lesson_is_true():
    full = c.Trade(1, "None", 0)
    assert play(0, full)["Interest rates"]["Bonds"] < 0
    assert play(0, full)["Interest rates"]["CDS"] == 0
    oil = play(1, c.Trade(1, "Futures", 200))
    assert oil["Oil price"]["Oil hedge"] < 0 < oil["Credit spread"]["CDS"]
    for kind in ("Futures", "Puts"):
        crash = play(2, c.Trade(1, kind, 200))
        assert sum(r["Oil hedge"] for r in crash.values()) > 0
        assert sum(r["CDS"] for r in crash.values()) > 0
    rescue = play(3, full)["Credit spread"]
    assert -rescue["CDS"] > rescue["Bonds"] > 0
    assert c.matching_cds(l3_before(3), L3_COUPON) < 1


def test_game_balance():
    def cds(share):
        return min(run(lambda s: c.Trade(share, "None", 0)))
    assert cds(0) < L3_MIN_CASH and cds(1.5) < L3_MIN_CASH
    assert cds(0.5) > L3_MIN_CASH and cds(1) > L3_MIN_CASH
    sized = run(lambda s: c.Trade(c.matching_cds(s, L3_COUPON), "None", 0))
    assert max(sized) - min(sized) < 1_000_000
