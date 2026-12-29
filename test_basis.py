"""Run with: python -m pytest"""
import pytest

import basis
import combined as m
import desk
import endless as g
import level4
from engine import BARRELS, Market
from events import TOPICS
from scenarios import L4_EVENTS, L4_MIN_CASH, L4_START_CASH, l4_before


def test_swap_pays_the_gap_minus_the_locked_level():
    a, b = Market(75, 0.4, 13), Market(78, 0, 28)
    assert sum(basis.swap_month(a, b, 1)) == pytest.approx(BARRELS * (28 - 13.5))


def test_markup_is_bigger_after_a_scare():
    assert basis.markup(Market(75, 0, 27)) > 2 * basis.markup(Market(75, 0, 13))


@pytest.mark.parametrize("i", range(len(L4_EVENTS)))
def test_both_hedges_lock_the_alberta_price(i):
    start, end = l4_before(i), L4_EVENTS[i].after
    _, flow = level4.play(i, (1, 1))
    price = start.future - basis.locked_gap(start)
    assert flow == pytest.approx(BARRELS * (price - 30) - 7_500_000)
    rows, _ = level4.play(i, (0.5, 0.7))
    truth = BARRELS * (end.realised - start.realised
                       + 0.5 * (start.future - end.wti)
                       + 0.7 * (end.differential - basis.locked_gap(start)))
    assert sum(map(sum, rows.values())) == pytest.approx(truth)


def test_level_4_lessons_and_balance():
    def flow(i, t):
        return level4.play(i, t)[1]

    def run(*trades):
        cash = [L4_START_CASH]
        for i, t in enumerate(trades):
            cash.append(cash[-1] + flow(i, t))
        return min(cash)
    assert flow(0, (1, 0)) < flow(0, (0, 0)) < flow(0, (1, 1))     # futures alone fail
    assert flow(1, (0, 1)) < flow(1, (0, 0))                       # locked in the panic
    assert abs(flow(2, (0, 1)) - flow(2, (0, 0))) < 300_000        # swap ignores WTI
    assert run(*[(0, 0)] * 3) < L4_MIN_CASH and run(*[(0, 1)] * 3) < L4_MIN_CASH
    assert run(*[(1, 1)] * 3) > L4_MIN_CASH
    assert run((1, 1), (1, 0), (1, 1)) >= run(*[(1, 1)] * 3)


def test_random_discount_events_mention_the_swap():
    """Whenever the discount really moves, the desk talks about the swap choice."""
    checked = 0
    for number in range(10):
        game = g.Game(number)
        for i in range(50):
            r = game.round(i)
            if abs(r.after.market.differential - r.start.market.differential) < 2:
                continue
            for t in (m.Ticket(futures=1), m.Ticket(futures=1, swap=0.5)):
                lines, _ = desk.conversation(g.play(r, t), r.start, r, t)
                assert any("swap" in text for _, text in lines)
                checked += 1
    assert checked > 100


def test_swap_market_events_change_the_markup():
    assert sum(e.swap != (0, 0) for t in TOPICS.values() for e in t.events) >= 5
    extras = {r.start.swap_extra for n in range(10) for r in map(g.Game(n).round, range(60))}
    assert max(extras) > 1 and min(extras) < 0


def test_always_buying_the_swap_is_not_free():
    pnl = [sum(basis.swap_month(r.start.market, r.after.market, 1, r.start.swap_extra))
           for n in range(40) for r in map(g.Game(n).round, range(40))]
    assert sum(pnl) < 0
