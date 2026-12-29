"""Hedge the Barrel - Level 3 maths: the producer's bonds and CDS.

The chain:  Alberta price falls -> company worth less -> leverage rises
            -> default intensity rises -> credit spread widens -> bond falls

With a constant default intensity and continuous payments, the fair CDS spread is
exactly  intensity x (1 - recovery).
"""
from dataclasses import dataclass, replace
from math import exp

import options as o
from engine import BARRELS, LOT

FACE = 20_000_000          # bonds the desk owns
RECOVERY = 0.40            # what a bondholder gets back after a default
YEARS = 5.0
MONTH = 1 / 12

DEBT = 300_000_000
VALUE_PER_DOLLAR = 14_000_000   # company value gained per $1 on the Alberta price
ZERO_VALUE_PRICE = 19.0         # Alberta price at which the company is worth nothing
BASE_INTENSITY = 0.083          # default intensity when leverage is 50%


@dataclass(frozen=True)
class State:
    market: object         # engine.Market
    vol: float
    rate: float
    debt: float = DEBT
    mood: float = 1.0      # lenders' nerves: above 1 widens every spread
    swap_extra: float = 0.0   # extra $/bbl that dealers charge on the discount swap


def leverage(state):
    """Debt as a share of company value."""
    value = VALUE_PER_DOLLAR * max(state.market.realised - ZERO_VALUE_PRICE, 1.0)
    return state.debt / value


def intensity(state):
    """Yearly default intensity. Doubling leverage makes it four times bigger.

    Above 0.35 it levels off towards 1.0. Without that, CDS on a nearly dead company
    could cost more per month than it would ever pay out.
    """
    raw = BASE_INTENSITY * (leverage(state) / 0.50) ** 2 * state.mood
    if raw <= 0.35:
        return raw
    return 0.35 + 0.65 * (1 - exp(-(raw - 0.35) / 0.65))


def spread(state):
    return intensity(state) * (1 - RECOVERY)


def annuity(rate, lam, years):
    """Value of $1 a year, paid until maturity or default."""
    y = rate + lam
    return (1 - exp(-y * years)) / y


def bond_price(coupon, rate, lam, years):
    """Price per $1 of face: coupons + face if it survives + recovery if it defaults."""
    a = annuity(rate, lam, years)
    return coupon * a + exp(-(rate + lam) * years) + RECOVERY * lam * a


def cds_value(contract_spread, rate, lam, years):
    """Value of bought protection, per $1 covered."""
    return (lam * (1 - RECOVERY) - contract_spread) * annuity(rate, lam, years)


@dataclass(frozen=True)
class Trade:
    cds_ratio: float       # share of the bonds covered by CDS
    oil_kind: str          # "None", "Futures", "Puts" or "Collar"
    oil_lots: int


def open_oil_hedge(state, trade):
    lots = 0 if trade.oil_kind == "None" else trade.oil_lots
    kind = "Futures" if trade.oil_kind == "None" else trade.oil_kind
    return o.open_hedge(kind, state.market, state.vol, lots * LOT / BARRELS, 0.90)


def bond_now(state, coupon):
    return bond_price(coupon, state.rate, intensity(state), YEARS)


def matching_futures(state, coupon):
    """Short futures that offset the bonds for a small oil move, to the nearest 10."""
    m = state.market

    def price(shift):
        moved = replace(m, wti=m.wti + shift)
        return bond_now(replace(state, market=moved), coupon)

    per_dollar = FACE * (price(0.5) - price(-0.5))
    return round(per_dollar / LOT / 10) * 10


def matching_cds(state, coupon):
    """CDS cover that offsets the bonds for a small spread move, to the nearest 10%."""
    lam, bump = intensity(state), 0.0001
    k = spread(state)
    bond = (bond_price(coupon, state.rate, lam + bump, YEARS)
            - bond_price(coupon, state.rate, lam - bump, YEARS))
    cds = (cds_value(k, state.rate, lam + bump, YEARS)
           - cds_value(k, state.rate, lam - bump, YEARS))
    return round(-bond / cds, 1)


def default_test(state, coupon, trade):
    """Bond loss and CDS payout if the company defaulted right now, $."""
    return (FACE * (RECOVERY - bond_now(state, coupon)),
            FACE * trade.cds_ratio * (1 - RECOVERY))


def play_credit_month(start, end, coupon, trade, default=False):
    """P&L by cause. Returns {cause: {"Bonds": $, "CDS": $, "Oil hedge": $}}.

    Inputs change one at a time: time, interest rates, credit spread. The oil hedge
    uses the Level 2 breakdown. The rows add up to the true P&L.
    """
    lam0, lam1 = intensity(start), intensity(end)
    r0, r1 = start.rate, end.rate
    covered = FACE * trade.cds_ratio
    k = spread(start)              # CDS is bought at today's fair spread
    left = YEARS - MONTH
    p0 = bond_price(coupon, r0, lam0, YEARS)

    causes = ["Time and carry", "Interest rates", "Credit spread", "Default",
              "Oil price", "Roll and curve", "Volatility"]
    out = {c: {"Bonds": 0.0, "CDS": 0.0, "Oil hedge": 0.0} for c in causes}

    out["Time and carry"]["CDS"] = -covered * k * MONTH
    if default:
        # The coupon is missed, the bond drops to recovery, and CDS pays the gap to par.
        out["Default"]["Bonds"] = FACE * (RECOVERY - p0)
        out["Default"]["CDS"] = covered * (1 - RECOVERY)
    else:
        p_time = bond_price(coupon, r0, lam0, left)
        p_rate = bond_price(coupon, r1, lam0, left)
        p_end = bond_price(coupon, r1, lam1, left)
        out["Time and carry"]["Bonds"] = FACE * (coupon * MONTH + p_time - p0)
        out["Interest rates"]["Bonds"] = FACE * (p_rate - p_time)
        out["Credit spread"]["Bonds"] = FACE * (p_end - p_rate)
        # At a fair spread the CDS is worth zero, so rates alone do not move it.
        out["Credit spread"]["CDS"] = covered * cds_value(k, r1, lam1, left)

    h = o.play_option_month(start.market, start.vol, end.market, end.vol,
                            open_oil_hedge(start, trade))
    out["Time and carry"]["Oil hedge"] = h.time
    out["Oil price"]["Oil hedge"] = h.oil_hedge
    out["Roll and curve"]["Oil hedge"] = h.roll
    out["Volatility"]["Oil hedge"] = h.volatility
    return out


def total(rows):
    return sum(sum(row.values()) for row in rows.values())
