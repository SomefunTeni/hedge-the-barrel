"""Run with: python -m pytest"""
import pytest

import engine as e
from scenarios import EVENTS, market_before

ROUNDS = range(len(EVENTS))


@pytest.mark.parametrize("i", ROUNDS)
@pytest.mark.parametrize("hedge", [0, 0.5, 1, 1.5])
def test_breakdown_adds_up_to_the_cash(i, hedge):
    start, end = market_before(i), EVENTS[i].after
    r = e.play_month(start, end, hedge)
    assert r.total == pytest.approx(r.cash_flow - e.cash_margin(start))


@pytest.mark.parametrize("i", ROUNDS)
def test_full_hedge_removes_oil_price_but_not_basis(i):
    start, end = market_before(i), EVENTS[i].after
    r = e.play_month(start, end, 1.0)
    assert r.oil_physical + r.oil_futures == pytest.approx(0)
    assert r.basis == e.play_month(start, end, 0).basis


def test_contango_pays_the_short_and_backwardation_costs_it():
    flat = dict(wti=70, differential=13)
    end = e.Market(curve=0, **flat)
    assert e.play_month(e.Market(curve=1, **flat), end, 1).roll == 300_000
    assert e.play_month(e.Market(curve=-1, **flat), end, 1).roll == -300_000


def test_recession_month_by_hand():
    # Oil 83 -> 64, short 300 lots at 82: 18 x 300,000 = 5.4M gain on the futures.
    r = e.play_month(market_before(1), EVENTS[1].after, 1.0)
    assert r.futures == pytest.approx(5_400_000)
    assert r.roll == pytest.approx(-300_000)


@pytest.mark.parametrize("hedge, survives", [(0, False), (0.5, True), (1, True), (1.5, False)])
def test_game_punishes_no_hedge_and_overhedging(hedge, survives):
    cash, lowest = e.START_CASH, e.START_CASH
    for i in ROUNDS:
        cash += e.play_month(market_before(i), EVENTS[i].after, hedge).cash_flow
        lowest = min(lowest, cash)
    assert (lowest >= e.MIN_CASH) is survives
