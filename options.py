"""Hedge the Barrel - Level 2 maths: options on futures, priced with Black-76.

One round = one month. Every Level 2 hedge uses the TWO-month future. You open
the hedge at the start of the month and close it at the end, when one month is
left. That leftover life is why volatility matters to your P&L.
"""
from dataclasses import dataclass
from math import exp, log, sqrt
from statistics import NormalDist

from engine import BARRELS, LOT, cash_margin, lots_for

RATE = 0.03                # flat interest rate
T_OPEN = 2 / 12            # years left when you open the hedge
T_CLOSE = 1 / 12           # years left when you close it
N = NormalDist().cdf


def black76(kind, future, strike, vol, years):
    """Price of a European option on a future, $/bbl."""
    spread = vol * sqrt(years)
    d1 = log(future / strike) / spread + spread / 2
    d2 = d1 - spread
    if kind == "call":
        value = future * N(d1) - strike * N(d2)
    else:
        value = strike * N(-d2) - future * N(-d1)
    return exp(-RATE * years) * value


def zero_cost_call_strike(future, put_strike, vol, years=T_OPEN):
    """The call strike whose premium exactly pays for the put (bisection search)."""
    target = black76("put", future, put_strike, vol, years)
    low, high = future, future * 3
    for _ in range(60):
        mid = (low + high) / 2
        if black76("call", future, mid, vol, years) > target:
            low = mid          # call still too valuable: move the strike up
        else:
            high = mid
    return (low + high) / 2


@dataclass(frozen=True)
class Hedge:
    kind: str              # "Futures", "Puts" or "Collar"
    lots: int
    entry: float           # two-month future when the hedge was opened
    floor: float | None = None
    cap: float | None = None

    def value(self, future, vol, years):
        """What the position is worth now, $/bbl."""
        if self.kind == "Futures":
            return self.entry - future
        put = black76("put", future, self.floor, vol, years)
        if self.kind == "Puts":
            return put
        return put - black76("call", future, self.cap, vol, years)


def two_month(market):
    return market.wti + 2 * market.curve


def open_hedge(kind, market, vol, ratio, floor_pct):
    future = two_month(market)
    lots = lots_for(ratio)
    if kind == "Futures":
        return Hedge(kind, lots, future)
    floor = round(future * floor_pct)
    cap = zero_cost_call_strike(future, floor, vol) if kind == "Collar" else None
    return Hedge(kind, lots, future, floor, cap)


def premium(hedge, vol):
    """Cash paid up front, $."""
    return hedge.lots * LOT * hedge.value(hedge.entry, vol, T_OPEN)


def time_decay(hedge, vol):
    """The month's P&L if the future and volatility do not move at all, $."""
    return hedge.lots * LOT * (hedge.value(hedge.entry, vol, T_CLOSE)
                               - hedge.value(hedge.entry, vol, T_OPEN))


def futures_equivalent(hedge, vol):
    """Delta: how many short futures this hedge behaves like today."""
    bump = 0.01
    slope = (hedge.value(hedge.entry + bump, vol, T_OPEN)
             - hedge.value(hedge.entry - bump, vol, T_OPEN)) / (2 * bump)
    return round(-slope * hedge.lots)


@dataclass(frozen=True)
class OptionResult:
    oil_physical: float    # barrels sold at a new WTI price
    oil_hedge: float       # the hedge's gain or loss on that same move
    roll: float            # the future moved differently from spot
    volatility: float
    time: float
    cash_flow: float       # the month's actual cash, after all costs

    @property
    def hedge_total(self):
        return self.oil_hedge + self.roll + self.volatility + self.time

    @property
    def total(self):
        return self.oil_physical + self.hedge_total


def play_option_month(start, vol0, end, vol1, hedge):
    """Change one input at a time and record how the hedge's value moves.

    Order: time, oil price, roll and curve, volatility. The rows always add up to
    the true P&L, but a different order would split it a little differently.
    """
    barrels = hedge.lots * LOT
    f0 = two_month(start)
    f_oil = f0 + (end.wti - start.wti)      # future if the curve had not moved
    f1 = end.wti + end.curve                # the same contract, one month to go

    opened = hedge.value(f0, vol0, T_OPEN)
    after_time = hedge.value(f0, vol0, T_CLOSE)
    after_oil = hedge.value(f_oil, vol0, T_CLOSE)
    after_roll = hedge.value(f1, vol0, T_CLOSE)
    closed = hedge.value(f1, vol1, T_CLOSE)

    return OptionResult(
        oil_physical=BARRELS * (end.wti - start.wti),
        oil_hedge=barrels * (after_oil - after_time),
        roll=barrels * (after_roll - after_oil),
        volatility=barrels * (closed - after_roll),
        time=barrels * (after_time - opened),
        cash_flow=cash_margin(end) + barrels * (closed - opened),
    )
