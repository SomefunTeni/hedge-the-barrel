"""Hedge the Barrel - Level 5 maths: oil barrels and bonds on one book.

Nothing new is priced here. This file adds up the models from Levels 1 to 4 so one
event hits everything at once. Endless mode can reuse it as it is.
"""
from dataclasses import dataclass, replace

import basis
import credit as c
import options as o
from engine import BARRELS, LOT, cash_margin

BOOKS = ["Barrels", "Futures", "Options", "Swap", "Bonds", "CDS"]
CAUSES = ["Normal month", "Oil price", "Alberta basis", "Roll and curve", "Volatility",
          "Time and carry", "Interest rates", "Credit spread", "Default"]


@dataclass(frozen=True)
class Ticket:
    """Everything the player can set in one month."""
    futures: float = 0.0       # share of output sold forward
    option_kind: str = "None"  # "None", "Puts" or "Collar"
    options: float = 0.0       # share of output covered by options
    floor: float = 0.90        # floor as a share of the futures price
    cds: float = 0.0           # share of the bonds insured
    swap: float = 0.0          # share of output with its Alberta discount locked in


def open_positions(state, ticket):
    """The futures hedge and the options hedge (None if there are no options)."""
    futures = o.open_hedge("Futures", state.market, state.vol, ticket.futures, 0.9)
    options = None
    if ticket.option_kind != "None" and ticket.options > 0:
        options = o.open_hedge(ticket.option_kind, state.market, state.vol,
                               ticket.options, ticket.floor)
    return futures, options


def play(start, end, coupon, ticket, default=False, worst_month=None):
    """One month. Returns {cause: {book: $}}. The rows sum to the change in capital.

    worst_month limits what the field can lose in a normal month (infinite mode).
    """
    rows = {cause: dict.fromkeys(BOOKS, 0.0) for cause in CAUSES}
    a, b = start.market, end.market

    # What the field earns, after costs, if prices do not move.
    margin = cash_margin(a)
    rows["Normal month"]["Barrels"] = (margin if worst_month is None
                                       else max(margin, worst_month))
    rows["Oil price"]["Barrels"] = BARRELS * (b.wti - a.wti)
    rows["Alberta basis"]["Barrels"] = -BARRELS * (b.differential - a.differential)

    for book, hedge in zip(("Futures", "Options"), open_positions(start, ticket)):
        if hedge is None:
            continue
        r = o.play_option_month(a, start.vol, b, end.vol, hedge)
        rows["Oil price"][book] = r.oil_hedge
        rows["Roll and curve"][book] = r.roll
        rows["Volatility"][book] = r.volatility
        rows["Time and carry"][book] = r.time

    rows["Alberta basis"]["Swap"], rows["Time and carry"]["Swap"] = basis.swap_month(
        a, b, ticket.swap, start.swap_extra)

    credit = c.play_credit_month(start, end, coupon, c.Trade(ticket.cds, "None", 0), default)
    for cause in ("Time and carry", "Interest rates", "Credit spread", "Default"):
        for book in ("Bonds", "CDS"):
            rows[cause][book] += credit[cause][book]
    return rows


def net(row):
    return sum(row.values())


def total(rows):
    return sum(net(row) for row in rows.values())


def value_now(state, coupon, ticket, opened, extra=0.0):
    """Value of every position if the world jumped to `state` today, by book, $.

    extra is added to the credit spread (0.01 = 100 bp).
    """
    futures, options = open_positions(opened, ticket)
    price = o.two_month(state.market)
    lam = c.intensity(state) + extra / (1 - c.RECOVERY)
    return {
        "Barrels": BARRELS * state.market.realised,
        "Futures": futures.lots * LOT * futures.value(price, state.vol, o.T_OPEN),
        "Options": options.lots * LOT * options.value(price, state.vol, o.T_OPEN)
        if options else 0.0,
        "Swap": BARRELS * ticket.swap * (state.market.differential
                                         - basis.locked_gap(opened.market,
                                                            opened.swap_extra)),
        "Bonds": c.FACE * c.bond_price(coupon, state.rate, lam, c.YEARS),
        "CDS": c.FACE * ticket.cds * c.cds_value(c.spread(opened), state.rate, lam, c.YEARS),
    }


def shock(state, coupon, ticket, **change):
    """P&L by book from one sudden change.

    oil=$, gap=$ on the Alberta discount, vol=points, rate=points or spread=bp.
    """
    moved = state
    if "oil" in change:
        market = replace(state.market, wti=state.market.wti + change["oil"])
        moved = replace(state, market=market)
    if "gap" in change:
        market = replace(state.market,
                         differential=state.market.differential + change["gap"])
        moved = replace(state, market=market)
    if "rate" in change:
        moved = replace(state, rate=state.rate + change["rate"] / 100)
    if "vol" in change:
        moved = replace(state, vol=state.vol + change["vol"] / 100)
    before = value_now(state, coupon, ticket, state)
    after = value_now(moved, coupon, ticket, state, change.get("spread", 0) / 1e4)
    return {book: after[book] - before[book] for book in BOOKS}
