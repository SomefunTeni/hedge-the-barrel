"""The infinite mode random engine. No Streamlit in here.

A game number fixes the whole story, whatever the player does. As months pass,
moves get bigger, events start to overlap and the desk's rumours get worse.
"""
from dataclasses import dataclass
from math import exp, sqrt
from random import Random

import combined as m
import credit as c
from credit import State
from engine import Market
from events import DECK, DEFAULTS, TOPICS

START_CASH = 16_000_000
MIN_CASH = 10_000_000
WORST_MONTH = -500_000      # the field pauses drilling rather than lose more than this
COST_STEP, COST_LIMIT = 25_000, 1_800_000
MAX_CASH = 20_000_000      # anything above this is paid out to the owners

NORMAL_DISCOUNT, NORMAL_VOL, NORMAL_RATE = 13.0, 0.32, 0.045


def move_size(i):
    return min(0.8 + 0.03 * i, 2.4)


def overlap_chance(i):
    return min(0.02 * i, 0.6)


def rumour_chance(i):
    """Chance that one of the desk's rumours is on the right topic."""
    return max(0.65 - 0.01 * i, 0.35)


@dataclass(frozen=True)
class Round:
    month: int             # counts from 0
    start: State
    after: State
    coupon: float
    events: tuple          # (headline, story) pairs
    chatter: tuple         # (speaker, line) pairs shown before the trade
    heard: bool            # did a rumour point at the right topic?
    default: bool = False
    new_bond: bool = False # the last issuer defaulted, so this is a new one


def clamp(x, low, high):
    return max(low, min(high, x))


def lean(change, now, normal):
    """Shrink moves away from normal and stretch moves back. Never flips the sign."""
    ratio = sqrt(now / normal)
    return change * clamp(1 / ratio if change > 0 else ratio, 0.5, 1.8)


class Game:
    def __init__(self, number):
        self.number = number
        self.rng = Random(number)
        self.deck = []
        self.normal_oil = 74.0         # drifts, and the player never sees it
        self.rounds = []
        self.state = State(Market(74.0, 0.20, 13.0), 0.32, 0.045)
        self.coupon = self.state.rate + c.spread(self.state)
        self.new_bond = False

    def round(self, i):
        while len(self.rounds) <= i:
            self.rounds.append(self._next(len(self.rounds)))
        return self.rounds[i]

    def _draw(self, i, avoid=None):
        """Next event in the shuffled deck. No repeats until the deck runs out."""
        for _ in range(2):
            for k, (topic, n) in enumerate(self.deck):
                too_early = TOPICS[topic].events[n].default and i < 5
                if topic != avoid and not too_early:
                    self.deck.pop(k)
                    return topic, TOPICS[topic].events[n]
            fresh = list(DECK)
            self.rng.shuffle(fresh)
            self.deck += fresh

    def _next(self, i):
        rng, start = self.rng, self.state
        drawn = [self._draw(i)]
        if rng.random() < overlap_chance(i) and not drawn[0][1].default:
            second = self._draw(i, avoid=drawn[0][0])
            if second[1].default:
                self.deck.append((second[0], TOPICS[second[0]].events.index(second[1])))
            else:
                drawn.append(second)
        topics = [t for t, _ in drawn]
        events = [e for _, e in drawn]

        # What the desk says: maybe one right topic, and the rest are red herrings.
        heard = rng.random() < rumour_chance(i)
        others = [t for t in TOPICS if t not in topics]
        rumours = rng.sample(others, 1 if heard else 2)
        if heard:
            rumours.append(rng.choice(topics))
        rng.shuffle(rumours)
        chatter = tuple((TOPICS[t].speaker, rng.choice(TOPICS[t].leads)) for t in rumours)

        after = self._move(start, events, i)
        default = any(e.default for e in events)
        told = [(e.headline, e.story) for e in events]
        if not default and i >= 3:
            # Real defaults are rarer than spreads imply, because lenders want paying
            # for the risk. Half the implied chance is used here.
            yearly = (c.intensity(start) + c.intensity(after)) / 2
            if rng.random() < 1 - exp(-0.5 * yearly / 12):
                default = True
                told.append(rng.choice(DEFAULTS))

        result = Round(i, start, after, self.coupon, tuple(told), chatter, heard, default,
                       self.new_bond)
        self.state, self.new_bond = after, default
        if default:
            self._buy_new_bond()
        return result

    def _move(self, s, events, i):
        rng, size, a = self.rng, move_size(i), s.market
        self.normal_oil = clamp(self.normal_oil * exp(rng.gauss(0, 0.04)), 68, 95)
        oil = curve = diff = vol = rate = 0.0
        debt, mood, extra = s.debt, s.mood ** 0.8, 0.6 * s.swap_extra
        for e in events:
            move = lean(rng.uniform(*e.oil) * size, a.wti, self.normal_oil)
            # Moves shrink near the extremes, so a headline never hits a wall.
            move *= clamp((170 - a.wti) / 50 if move > 0 else (a.wti - 18) / 25, 0.05, 1)
            oil += move
            curve += rng.uniform(*e.curve) * size if e.curve else -0.06 * move
            diff += lean(rng.uniform(*e.diff) * size ** 0.3, a.differential, NORMAL_DISCOUNT)
            if e.vol:
                vol += rng.uniform(*e.vol) * size
            else:
                vol += 0.35 * move if move > 0 else -1.1 * move
            rate += lean(rng.uniform(*e.rate) * min(size, 1.4), s.rate, NORMAL_RATE)
            extra += rng.uniform(*e.swap)
            debt *= rng.uniform(*e.debt) ** size
            mood *= rng.uniform(*e.mood) ** size

        calm = NORMAL_DISCOUNT + 0.8 * (a.differential - NORMAL_DISCOUNT)
        market = Market(
            wti=round(clamp(a.wti * (1 + max(oil, -55) / 100), 20, 175), 1),
            curve=round(clamp(0.75 * a.curve + curve + rng.uniform(-0.15, 0.15), -4, 4), 2),
            differential=round(clamp(calm + diff, 5, 40), 1))
        return State(
            market,
            vol=round(clamp(NORMAL_VOL + 0.7 * (s.vol - NORMAL_VOL) + vol / 100, 0.18, 1.2), 2),
            rate=round(clamp(s.rate + rate / 100, 0.01, 0.09), 4),
            debt=clamp(debt, 80e6, 800e6),
            mood=clamp(mood, 0.4, 3.0),
            swap_extra=round(clamp(extra, -0.35, 3.0), 2))

    def _buy_new_bond(self):
        """Swap the defaulted bond for $20M of a new issuer's bonds, bought at par."""
        s = self.state
        value = s.debt / c.leverage(s)
        self.state = State(s.market, s.vol, s.rate,
                           debt=value * self.rng.uniform(0.45, 0.62), mood=s.mood,
                           swap_extra=s.swap_extra)
        self.coupon = self.state.rate + c.spread(self.state)


def rising_costs(i):
    """Extra field costs in month i, $. They stop a full hedge from lasting forever."""
    return min(COST_STEP * i, COST_LIMIT)


def play(r, ticket):
    rows = m.play(r.start, r.after, r.coupon, ticket, r.default, WORST_MONTH)
    extra = dict.fromkeys(m.BOOKS, 0.0)
    extra["Barrels"] = -rising_costs(r.month)
    normal = rows.pop("Normal month")
    return {"Normal month": normal, "Rising costs": extra, **rows}


def settle(cash, result):
    """Capital after the month, and what goes to the owners."""
    cash += result
    paid = max(0.0, cash - MAX_CASH)
    return cash - paid, paid


def replay(game, tickets):
    """Capital after each month, and the running total paid to the owners."""
    cash, paid = [START_CASH], [0.0]
    for i, ticket in enumerate(tickets):
        now, out = settle(cash[-1], m.total(play(game.round(i), ticket)))
        cash.append(now)
        paid.append(paid[-1] + out)
    return cash, paid


def survive(number, pick, limit=300):
    """Months a fixed rule lasts in one game, and what it paid out."""
    game, cash, paid = Game(number), START_CASH, 0.0
    for i in range(limit):
        r = game.round(i)
        cash, out = settle(cash, m.total(play(r, pick(r))))
        paid += out
        if cash < MIN_CASH:
            return i + 1, paid
    return limit, paid
