"""Run with: python -m pytest"""
from math import exp

import pytest

import options as o
from engine import cash_margin
from scenarios import L2_EVENTS, L2_MIN_CASH, L2_START_CASH, l2_before

ROUNDS = range(len(L2_EVENTS))


def play(i, kind, ratio=1.0, floor=0.90):
    start, vol = l2_before(i)
    hedge = o.open_hedge(kind, start, vol, ratio, floor)
    return hedge, o.play_option_month(start, vol, L2_EVENTS[i].after,
                                      L2_EVENTS[i].vol_after, hedge)


def run(kind, ratio, floor=0.90):
    cash = [L2_START_CASH]
    for i in ROUNDS:
        cash.append(cash[-1] + play(i, kind, ratio, floor)[1].cash_flow)
    return cash


def test_black76_known_value():
    # At the money, no interest: F x (2N(vol x sqrt(T) / 2) - 1) = 100 x 0.0796557
    price = o.black76("call", 100, 100, 0.20, 1) * exp(o.RATE)
    assert price == pytest.approx(7.96557, abs=1e-4)


def test_put_call_parity():
    call, put = (o.black76(k, 76, 70, 0.4, 0.25) for k in ("call", "put"))
    assert call - put == pytest.approx(exp(-o.RATE * 0.25) * 6)


@pytest.mark.parametrize("i", ROUNDS)
@pytest.mark.parametrize("kind", ["Futures", "Puts", "Collar"])
@pytest.mark.parametrize("floor", [0.85, 0.90, 0.95])
def test_breakdown_adds_up_to_the_cash(i, kind, floor):
    _, r = play(i, kind, 1.0, floor)
    assert r.total == pytest.approx(r.cash_flow - cash_margin(l2_before(i)[0]))


@pytest.mark.parametrize("i", ROUNDS)
def test_futures_have_no_volatility_or_time_rows(i):
    _, r = play(i, "Futures")
    assert r.volatility == r.time == 0


@pytest.mark.parametrize("i", ROUNDS)
def test_collar_costs_nothing_up_front(i):
    hedge, _ = play(i, "Collar")
    assert o.premium(hedge, l2_before(i)[1]) == pytest.approx(0, abs=1)


@pytest.mark.parametrize("floor", [0.85, 0.90, 0.95])
def test_each_lesson_is_true(floor):
    crash, calm, rally = ({k: play(i, k, 1.0, floor) for k in ("Futures", "Puts", "Collar")}
                          for i in ROUNDS)
    put = crash["Puts"][1]
    assert put.oil_hedge > 0 and put.volatility > 0
    assert crash["Futures"][1].cash_flow > put.cash_flow
    assert calm["Puts"][1].oil_hedge > 0 and calm["Puts"][1].hedge_total < 0
    hedge, put = rally["Puts"]
    assert -o.premium(hedge, l2_before(2)[1]) <= put.hedge_total < 0
    assert put.cash_flow > rally["Collar"][1].cash_flow > rally["Futures"][1].cash_flow


def test_game_balance():
    assert min(run("Futures", 0)) < L2_MIN_CASH                    # no hedge fails
    for kind in ("Futures", "Puts", "Collar"):
        assert min(run(kind, 1.0)) >= L2_MIN_CASH                  # full hedge survives
    assert run("Futures", 1.5)[-1] < run("Futures", 1.0)[-1]       # overhedging loses
