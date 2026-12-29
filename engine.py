"""Hedge the Barrel - Level 1 maths. No Streamlit in here, so it can be tested alone.

Sign convention: + is money in for the company. The hedge is always a SHORT.
One round = one month. The hedge is the one-month future, held to expiry, when
its price equals spot. So the exact P&L per barrel on the short is:

    F0 - S1  =  -(S1 - S0)   +   (F0 - S0)
                 oil price        roll
"""
from dataclasses import dataclass

BARRELS = 300_000          # one month's output, about 10,000 bbl/day
LOT = 1_000                # barrels in one WTI futures contract
OPERATING_COST = 30.0      # $/bbl: lifting, transport, royalties
FIXED_COST = 7_500_000     # $/month: bond interest and sustaining capex
START_CASH = 5_000_000
MIN_CASH = 4_000_000       # covenant: finish any month below this and you lose


@dataclass(frozen=True)
class Market:
    wti: float             # spot WTI, $/bbl
    curve: float           # one-month future minus spot. + contango, - backwardation
    differential: float    # WTI minus the Alberta price the company is actually paid

    @property
    def future(self):
        return self.wti + self.curve

    @property
    def realised(self):
        return self.wti - self.differential


@dataclass(frozen=True)
class Result:
    oil_physical: float    # barrels sold at a new WTI price
    oil_futures: float     # the short's gain or loss on that same move
    roll: float            # futures only: the curve you sold into
    basis: float           # physical only: the Alberta differential moved
    cash_flow: float       # the month's actual cash, after all costs

    @property
    def physical(self):
        return self.oil_physical + self.basis

    @property
    def futures(self):
        return self.oil_futures + self.roll

    @property
    def total(self):
        return self.physical + self.futures


def cash_margin(market):
    """Month's cash if output is sold at this market's prices, with no hedge."""
    return BARRELS * (market.realised - OPERATING_COST) - FIXED_COST


def lots_for(hedge_ratio):
    return round(hedge_ratio * BARRELS / LOT)


def play_month(start, end, hedge_ratio):
    """P&L is measured against selling the month's output at the starting price."""
    hedged = lots_for(hedge_ratio) * LOT
    oil_move = end.wti - start.wti

    oil_physical = BARRELS * oil_move
    oil_futures = -hedged * oil_move
    roll = hedged * start.curve
    basis = -BARRELS * (end.differential - start.differential)

    # Worked out separately from the breakdown, so the tests can compare the two.
    hedge_payoff = hedged * (start.future - end.wti)
    cash_flow = cash_margin(end) + hedge_payoff
    return Result(oil_physical, oil_futures, roll, basis, cash_flow)
