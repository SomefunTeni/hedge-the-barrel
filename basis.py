"""Hedge the Barrel - the Alberta discount swap.

The swap locks in the gap between WTI and the Alberta price for one month.
If the gap ends wider than the locked level you are paid the difference, and if
it ends narrower you pay the difference.
"""
from engine import BARRELS

NORMAL_GAP = 13.0
BASE_MARKUP = 0.50         # $/bbl a dealer charges in a calm market
STRETCH = 0.10             # extra markup for each $1 the gap is away from normal


def markup(market, extra=0.0):
    """How far the locked gap sits above today's gap, $/bbl. extra = dealer nerves."""
    return BASE_MARKUP + STRETCH * abs(market.differential - NORMAL_GAP) + extra


def locked_gap(market, extra=0.0):
    return market.differential + markup(market, extra)


def swap_month(start, end, ratio, extra=0.0):
    """(gain on the gap moving, cost of the markup) for one month, $."""
    barrels = BARRELS * ratio
    return (barrels * (end.differential - start.differential),
            -barrels * markup(start, extra))
