"""Run with: python -m pytest"""
from itertools import product

import pytest

import combined as m
import desk
import endless as g
import infinite
from events import DECK, DEFAULTS, TOPICS

SAMPLE = [g.Game(k) for k in range(20)]


def middle(pair):
    return sum(pair) / 2


def unhedged(e):
    """Rough effect of one event on an unhedged book, $M."""
    bonds = -4.0 * (middle(e.debt) ** 2 * middle(e.mood) - 1) - 0.75 * middle(e.rate)
    return 0.55 * middle(e.oil) - 0.35 * middle(e.diff) + bonds - 12 * e.default


def test_there_are_over_100_distinct_events():
    headlines = [e.headline for t in TOPICS.values() for e in t.events]
    assert len(DECK) == len(set(headlines)) >= 100
    assert len({e.story for t in TOPICS.values() for e in t.events}) == len(DECK)


@pytest.mark.parametrize("name", TOPICS)
def test_every_topic_can_go_either_way(name):
    effects = [unhedged(e) for e in TOPICS[name].events]
    assert min(effects) < 0 < max(effects)


def test_same_number_gives_the_same_game():
    a, b = g.Game(42), g.Game(42)
    assert [a.round(i) for i in range(40)] == [b.round(i) for i in range(40)]
    assert g.Game(43).round(0) != a.round(0)


def test_no_event_repeats_within_a_typical_run():
    extra = {h for h, _ in DEFAULTS}
    for game in SAMPLE:
        seen = [h for i in range(60) for h, _ in game.round(i).events if h not in extra]
        assert len(seen) == len(set(seen))


def test_single_event_moves_match_their_story():
    lookup = {e.headline: e for t in TOPICS.values() for e in t.events}
    for game in SAMPLE:
        for i in range(60):
            r = game.round(i)
            if len(r.events) == 1:
                low, high = lookup[r.events[0][0]].oil
                move = r.after.market.wti - r.start.market.wti
                if low > 1:
                    assert move > 0
                if high < -1:
                    assert move < 0


def test_it_gets_less_predictable():
    def spread_of(first, last):
        moves = [abs(r.after.market.wti / r.start.market.wti - 1)
                 for game in SAMPLE for r in map(game.round, range(first, last))]
        return sum(moves) / len(moves)
    assert spread_of(40, 60) > 1.4 * spread_of(0, 20)
    assert g.rumour_chance(50) < g.rumour_chance(0)
    assert g.overlap_chance(50) > g.overlap_chance(0)


def test_months_join_up_and_a_default_brings_a_new_bond():
    defaults = 0
    for game in SAMPLE:
        for i in range(60):
            r, following = game.round(i), game.round(i + 1)
            assert following.start.market == r.after.market
            if r.default:
                defaults += 1
                assert following.new_bond
                assert g.c.bond_now(following.start, following.coupon) == pytest.approx(1)
            else:
                assert following.start == r.after and following.coupon == r.coupon
    assert defaults > 0


def test_difficulty():
    def typical(ticket):
        return sorted(g.survive(k, lambda r: ticket)[0] for k in range(60))
    none, mix = typical(m.Ticket()), typical(m.Ticket(futures=1, cds=1))
    assert none[30] < mix[30]          # hedging helps
    assert max(none + mix) < 120       # and no fixed ticket lasts forever


def test_the_desk_can_explain_every_random_month():
    tickets = (m.Ticket(1, "Collar", 0.5, 0.9, 0.5), m.Ticket(1, swap=1, cds=1),
               m.Ticket(swap=1.5))
    for game, t in product(SAMPLE[:8], tickets):
        for i in range(60):
            r = game.round(i)
            rows = g.play(r, t)
            lines, _ = desk.conversation(rows, r.start, r, t, list(rows))
            assert all(who in desk.AVATARS and len(text) > 20 for who, text in lines)


def test_a_saved_run_survives_a_refresh():
    for t in (m.Ticket(), m.Ticket(2, "Collar", 1.3, 0.85, 1.5, 1.2), m.Ticket(0.7, "Puts", 2, 0.95, 0.4)):
        assert infinite.unpack(infinite.pack(t)) == t


def test_cds_never_costs_more_than_it_could_pay():
    worst = max(g.c.spread(game.round(i).start) for game in SAMPLE for i in range(80))
    assert worst / 12 < 0.1 * (1 - g.c.RECOVERY)
