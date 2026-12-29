"""The scripted story. Prices are illustrative, not historical. Edit freely."""
from dataclasses import dataclass

from credit import State, spread
from engine import Market

OPENING = Market(wti=70.0, curve=0.60, differential=13.0)


@dataclass(frozen=True)
class Event:
    briefing: str          # shown BEFORE the player hedges: a hint, not the answer
    headline: str          # shown after
    what_happened: str
    after: Market          # the market at month end; also the start of the next round
    lesson: str


EVENTS = [
    Event(
        briefing="OPEC meets this month. Storage is comfortable and most analysts "
                 "expect no change.",
        headline="OPEC announces a surprise production cut",
        what_happened="WTI jumps. Buyers want barrels now, so the curve flips from "
                      "contango to backwardation.",
        after=Market(wti=83.0, curve=-1.00, differential=13.0),
        lesson="A losing hedge can still be a good hedge: futures lose money "
               "exactly when your barrels gain it.",
    ),
    Event(
        briefing="Oil is strong, but factory data is softening. The curve is now "
                 "backwardated, so you can only sell forward below today's price.",
        headline="Recession scare: weak data hits every commodity",
        what_happened="WTI drops hard on demand fears. Unsold barrels build up and the "
                      "curve falls back into contango.",
        after=Market(wti=64.0, curve=0.90, differential=12.0),
        lesson="In backwardation a producer pays roll to hedge, and in a crash that "
               "cost is small next to the protection.",
    ),
    Event(
        briefing="Prices are low and cash matters. The export pipeline out of Alberta "
                 "is running full.",
        headline="Export pipeline outage strands Alberta crude",
        what_happened="US buyers lose Canadian supply, so WTI rises. Alberta barrels "
                      "cannot get out, so the local discount more than doubles.",
        after=Market(wti=67.0, curve=-0.50, differential=28.0),
        lesson="WTI futures hedge WTI, not your barrel: the Alberta differential is "
               "basis risk, and this hedge never covered it.",
    ),
]


def market_before(round_index):
    return OPENING if round_index == 0 else EVENTS[round_index - 1].after


# ---------------------------------------------------------------- Level 2
@dataclass(frozen=True)
class OptionEvent:
    briefing: str
    headline: str
    what_happened: str
    after: Market
    vol_after: float       # implied volatility at month end, 0.55 = 55% a year
    lesson: str


# The Alberta differential stays at 13 so the options are the only new idea.
L2_START_CASH = 6_000_000
L2_MIN_CASH = 2_000_000
L2_OPENING = Market(wti=76.0, curve=-0.40, differential=13.0)
L2_OPENING_VOL = 0.32

L2_EVENTS = [
    OptionEvent(
        briefing="Markets are calm and options are fairly cheap. A few economists are "
                 "cutting their growth forecasts.",
        headline="Recession fears: oil crashes and volatility spikes",
        what_happened="WTI drops hard. Everyone wants protection at once, so option "
                      "prices jump as well.",
        after=Market(wti=62.0, curve=0.80, differential=13.0),
        vol_after=0.55,
        lesson="Puts gain twice in a crash, from the price and from volatility. Futures "
               "still pay more: no premium, and they protect from the first dollar.",
    ),
    OptionEvent(
        briefing="Everyone is scared. Volatility is 55%, so protection costs far more "
                 "than it did last month.",
        headline="The panic fades: oil drifts lower and volatility collapses",
        what_happened="WTI slips a little further, but nothing dramatic happens and "
                      "fear drains out of option prices.",
        after=Market(wti=60.0, curve=0.60, differential=13.0),
        vol_after=0.32,
        lesson="You can be right about direction and still lose on a put, if you "
               "overpaid for volatility.",
    ),
    OptionEvent(
        briefing="Prices are low and cash is tight. OPEC has called an emergency "
                 "meeting.",
        headline="OPEC makes a deep emergency cut and oil surges",
        what_happened="WTI rallies hard and the curve flips to backwardation.",
        after=Market(wti=78.0, curve=-0.80, differential=13.0),
        vol_after=0.38,
        lesson="A put can only lose its premium, so you keep the rally. Futures give it "
               "away, and a collar gives away everything above the cap.",
    ),
]


def l2_before(round_index):
    """Market and volatility at the start of a Level 2 round."""
    if round_index == 0:
        return L2_OPENING, L2_OPENING_VOL
    event = L2_EVENTS[round_index - 1]
    return event.after, event.vol_after


# ---------------------------------------------------------------- Level 3
@dataclass(frozen=True)
class CreditEvent:
    briefing: str
    headline: str
    what_happened: str
    after: State           # oil market, volatility, interest rate and company debt
    lesson: str


L3_START_CASH = 10_000_000
L3_MIN_CASH = 4_000_000
L3_OPENING = State(Market(wti=74.0, curve=-0.40, differential=13.0), vol=0.32, rate=0.04)

L3_EVENTS = [
    CreditEvent(
        briefing="The economy is running hot. Oil demand is strong and the Fed meets "
                 "this month.",
        headline="The Fed hikes, and oil climbs on strong demand",
        what_happened="Interest rates jump, which hurts every bond. Higher oil makes "
                      "your producer safer, so its credit spread narrows.",
        after=State(Market(wti=78.0, curve=-0.60, differential=13.0), 0.30, 0.0475),
        lesson="A bond carries two risks, interest rates and credit. CDS only covers "
               "the credit one.",
    ),
    CreditEvent(
        briefing="Oil is strong and the producer looks healthy. Its export pipeline is "
                 "overdue for maintenance.",
        headline="Export pipeline outage: WTI rises, Alberta crude sinks",
        what_happened="The producer earns the Alberta price, not WTI. Its income drops "
                      "while the oil headline looks good.",
        after=State(Market(wti=81.0, curve=-0.90, differential=27.0), 0.34, 0.0475),
        lesson="An oil hedge only stands in for credit. Here WTI rose while the company "
               "got riskier, so only the CDS helped.",
    ),
    CreditEvent(
        briefing="The pipeline is being repaired, but demand forecasts are being cut "
                 "around the world.",
        headline="Oil crashes and lenders panic",
        what_happened="The company is worth barely more than its debt. Its credit "
                      "spread more than doubles.",
        after=State(Market(wti=56.0, curve=0.90, differential=15.0), 0.60, 0.045),
        lesson="Oil down, leverage up, spread wider, bond down. It is one move, so CDS, "
               "futures and puts all pay.",
    ),
    CreditEvent(
        briefing="Everyone expects a default. CDS on your producer has never cost more, "
                 "and its board is in talks all week.",
        headline="Rescue: new investors pay down a third of the debt",
        what_happened="Less debt means less leverage. The spread collapses and the "
                      "bonds recover almost everything they lost.",
        after=State(Market(wti=64.0, curve=0.30, differential=13.0), 0.40, 0.045,
                    debt=200_000_000),
        lesson="Once bonds are cheap, 100% CDS is more than a hedge, because the CDS "
               "moves further than the bonds do.",
    ),
]

L3_COUPON = L3_OPENING.rate + spread(L3_OPENING)    # so the bonds start at par


def l3_before(round_index):
    return L3_OPENING if round_index == 0 else L3_EVENTS[round_index - 1].after


# ---------------------------------------------------------------- Level 4
L4_START_CASH = 5_000_000
L4_MIN_CASH = 3_000_000
L4_OPENING = Market(wti=75.0, curve=0.40, differential=13.0)

L4_EVENTS = [
    Event(
        briefing="Oil looks steady. The export pipeline out of Alberta is overdue for "
                 "maintenance, and everyone has known that for a year.",
        headline="The Alberta export pipeline breaks",
        what_happened="WTI rises because US buyers lose supply. Alberta barrels are "
                      "stranded, so the discount doubles.",
        after=Market(wti=78.0, curve=-0.60, differential=27.0),
        lesson="Your price has two parts, WTI and the Alberta discount. Futures lock the "
               "first, the swap locks the second, and you need both to lock your price.",
    ),
    Event(
        briefing="The pipeline is still down. The discount is huge and everyone wants to "
                 "lock it in before it gets worse.",
        headline="The pipeline is repaired within weeks",
        what_happened="Alberta barrels flow again and the discount falls back to normal.",
        after=Market(wti=77.0, curve=-0.50, differential=14.0),
        lesson="A hedge bought in a panic locks in the panic. If you lock a wide discount "
               "and it narrows, you pay for the difference.",
    ),
    Event(
        briefing="The discount is calm again and the swap is cheap. Growth forecasts are "
                 "slipping around the world.",
        headline="Oil crashes while the discount barely moves",
        what_happened="WTI drops hard on demand fears. Alberta crude falls with it, dollar "
                      "for dollar.",
        after=Market(wti=58.0, curve=0.80, differential=15.0),
        lesson="The swap only covers the discount. When WTI itself falls, it does almost "
               "nothing, so match each hedge to the risk you are worried about.",
    ),
]


def l4_before(round_index):
    return L4_OPENING if round_index == 0 else L4_EVENTS[round_index - 1].after
