"""The Level 5 story: nine months, one lesson each. Prices are illustrative."""
from dataclasses import dataclass

from credit import State, spread
from engine import Market

START_CASH = 12_000_000
MIN_CASH = 10_000_000
RESCUED_DEBT = 200_000_000


@dataclass(frozen=True)
class Month:
    headline: str
    what_happened: str
    chatter: tuple         # (speaker, line) pairs shown BEFORE the player trades
    after: State
    topic: str             # short name for the recap
    lesson: str
    default: bool = False


OPENING = State(Market(wti=72.0, curve=0.80, differential=13.0), vol=0.30, rate=0.04)

MONTHS = [
    Month(
        headline="A quiet month: nothing much happens",
        what_happened="WTI ends where it started. Nobody rings a bell, but the clock "
                      "still ran on everything you own.",
        chatter=(
            ("Maya", "Curve is in contango. Sell the two-month contract and you sell "
                     "above today's price."),
            ("Dev", "Options look fair. Just remember they melt a little every day."),
        ),
        after=State(Market(72.0, 0.70, 13.0), 0.28, 0.04),
        topic="Carry, roll and time decay",
        lesson="Every position earns or costs something while you wait: contango pays a "
               "seller, bonds pay a coupon, and options and CDS bleed.",
    ),
    Month(
        headline="OPEC announces a surprise production cut",
        what_happened="WTI jumps and buyers want barrels now, so the curve flips to "
                      "backwardation. Your bond issuer looks safer too.",
        chatter=(
            ("Maya", "OPEC meets this month. Everyone I speak to expects no change."),
            ("Omar", "Everyone agreeing is what worries me. What do you lose if they "
                     "are wrong in either direction?"),
        ),
        after=State(Market(82.0, -1.00, 13.0), 0.33, 0.04),
        topic="What a hedge is for",
        lesson="Judge a hedge together with what it protects. When oil rallies the hedge "
               "should lose, because your barrels are winning.",
    ),
    Month(
        headline="The Fed hikes by a full point",
        what_happened="Rates jump. Oil barely moves, but every bond in the market falls, "
                      "including yours.",
        chatter=(
            ("Priya", "Inflation came in hot. If the Fed goes big, our bonds feel it "
                      "even if the company is fine."),
            ("Maya", "Curve is backwardated now, so selling forward means selling below "
                     "today's price."),
        ),
        after=State(Market(80.0, -0.90, 13.0), 0.30, 0.05),
        topic="Interest rate risk",
        lesson="A bond carries interest rate risk as well as credit risk. CDS covers "
               "credit only, and nothing on this desk covers rates.",
    ),
    Month(
        headline="Export pipeline outage strands Alberta crude",
        what_happened="WTI rises on lost supply. Alberta barrels cannot get out, so your "
                      "field and your bond issuer both earn far less.",
        chatter=(
            ("Dev", "Oil is strong and volatility is low. Feels like an easy month."),
            ("Priya", "The export pipeline is overdue for maintenance. We own a field "
                      "and a bond at the wrong end of it."),
        ),
        after=State(Market(83.0, -1.10, 28.0), 0.34, 0.05),
        topic="Basis risk",
        lesson="WTI hedges cover WTI. When the Alberta discount widens, your barrels and "
               "your bonds both suffer. Only the discount swap and the CDS help.",
    ),
    Month(
        headline="Recession: oil crashes, volatility spikes, lenders panic",
        what_happened="The pipeline reopens, but it hardly matters. Oil collapses, "
                      "options get expensive and credit spreads blow out together.",
        chatter=(
            ("Maya", "Pipeline is nearly fixed, so the discount could come back in. "
                     "Locking it at this level looks expensive to me."),
            ("Omar", "Demand forecasts are being cut everywhere. Count how many of our "
                     "positions need oil to stay up."),
        ),
        after=State(Market(60.0, 0.90, 15.0), 0.60, 0.045),
        topic="One bet, two books",
        lesson="Your barrels and your bonds were the same bet on oil. Oil down means "
               "leverage up, spreads wider and bonds down, all at once.",
    ),
    Month(
        headline="The panic fades",
        what_happened="Oil slips a little further, but fear drains out of the market and "
                      "option prices collapse.",
        chatter=(
            ("Dev", "Volatility is 60%. Puts cost a fortune, but clients are begging "
                    "for them."),
            ("Maya", "I still think oil goes lower from here."),
        ),
        after=State(Market(58.0, 0.80, 14.0), 0.34, 0.045),
        topic="Paying too much for volatility",
        lesson="With options you can be right about direction and still lose, if you "
               "overpaid for volatility.",
    ),
    Month(
        headline="Rescue: new investors pay down a third of the issuer's debt",
        what_happened="Less debt means less leverage. The credit spread collapses and "
                      "the bonds soar.",
        chatter=(
            ("Priya", "The market is pricing our issuer like it is nearly finished. The "
                      "bonds are cheap and the CDS is very expensive."),
            ("Omar", "Check how much CDS actually offsets a cheap bond. It is less than "
                     "100%."),
        ),
        after=State(Market(66.0, 0.30, 13.0), 0.32, 0.045, RESCUED_DEBT),
        topic="Sizing a credit hedge",
        lesson="Size a hedge by how much it moves, not by face value. Against a cheap "
               "bond, 100% CDS is more than a hedge.",
    ),
    Month(
        headline="Oil surges as OPEC cuts again",
        what_happened="WTI rips higher and the curve snaps back into backwardation.",
        chatter=(
            ("Maya", "Oil has found its feet. Options are cheap again, too."),
            ("Dev", "Three ways to protect the field: give up the upside, sell some of "
                    "it, or pay to keep it. Pick one."),
        ),
        after=State(Market(80.0, -0.90, 13.0), 0.38, 0.045, RESCUED_DEBT),
        topic="Futures, collars and puts",
        lesson="In a rally futures give up all the upside, a collar gives up what is "
               "above the cap, and a put only costs its premium.",
    ),
    Month(
        headline="Your bond issuer defaults: hidden debts found",
        what_happened="Auditors find loans nobody disclosed. The company stops paying, "
                      "with oil still near 80. The bonds drop to 40 cents.",
        chatter=(
            ("Dev", "Credit looks great. CDS on our issuer is the cheapest it has been "
                    "all year, so why bother?"),
            ("Priya", "Their auditor resigned on Friday, for personal reasons, "
                      "apparently."),
        ),
        after=State(Market(77.0, -0.60, 13.0), 0.36, 0.045, RESCUED_DEBT),
        topic="Default",
        lesson="Default can arrive without an oil crash, and only CDS pays for it. "
               "Protection is cheapest when nobody thinks they need it.",
        default=True,
    ),
]

COUPON = OPENING.rate + spread(OPENING)     # so the bonds start at par


def before(i):
    return OPENING if i == 0 else MONTHS[i - 1].after
