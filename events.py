"""The infinite mode event deck. SPOILERS: play first, read later.

Events are grouped by topic. Before you trade, the desk only mentions topics, and
every topic holds events that help an unhedged book and events that hurt it.

Effects are (low, high) ranges:
    oil    % change in WTI                 rate   change in interest rate, % points
    diff   $ change in Alberta discount    debt   issuer debt is multiplied by this
    vol    points of volatility            mood   lenders' nerves, multiplied by this
    curve  $ change in the monthly curve     swap   $ change in the discount swap's markup
Curve and volatility follow the oil move unless an event sets them.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    headline: str
    story: str
    oil: tuple = (-0.8, 0.8)
    diff: tuple = (0, 0)
    vol: tuple | None = None
    curve: tuple | None = None
    rate: tuple = (0, 0)
    debt: tuple = (1, 1)
    mood: tuple = (1, 1)
    swap: tuple = (0, 0)
    default: bool = False


@dataclass(frozen=True)
class Topic:
    speaker: str
    leads: tuple           # what the desk might say beforehand: never a direction
    events: tuple


E = Event
TOPICS = {
    "opec": Topic("Maya", (
        "OPEC meets this week. My contacts are split on what comes out.",
        "Two OPEC delegates told me opposite stories today.",
        "OPEC moved its meeting forward. Nobody will say why."), (
        E("OPEC announces a deep surprise cut", "Less supply is coming, which pushes WTI up.", oil=(9, 16)),
        E("OPEC agrees to pump more", "Extra barrels are on the way, which pushes WTI down.", oil=(-12, -6)),
        E("OPEC talks collapse and members pump freely", "With no deal, everyone fights for market share and WTI sinks.", oil=(-18, -9)),
        E("OPEC cracks down on members who cheat", "Quotas finally get enforced, so real supply shrinks and WTI gains.", oil=(4, 8)))),
    "asia": Topic("Maya", (
        "Asian import numbers land this week. Estimates are all over the place.",
        "Tanker trackers see odd patterns heading into Asia.",
        "Everyone is asking me about Asian demand. I have no strong view."), (
        E("Asian refiners run at record rates", "Refiners need more crude, which lifts WTI.", oil=(5, 9)),
        E("Asian factory output slumps", "Weaker industry burns less fuel, which drags WTI down.", oil=(-9, -4)),
        E("Asia launches a huge building programme", "Construction means diesel, and diesel means crude. WTI rises.", oil=(6, 11)),
        E("Asian stockpiling quietly stops", "A big buyer steps away, so prompt barrels pile up and the curve softens.", oil=(-7, -3), curve=(0.5, 1.1)))),
    "storm": Topic("Maya", (
        "There is a storm forming in the Gulf. The forecast tracks disagree.",
        "Gulf operators are watching the weather. So am I.",
        "The storm models changed again this morning."), (
        E("Hurricane shuts offshore platforms", "Production goes offline, which lifts WTI.", oil=(5, 10), vol=(5, 11)),
        E("Hurricane floods Gulf refineries", "The wells are fine but nobody can process the crude, so WTI and Alberta oil both weaken.", oil=(-7, -3), diff=(2, 5)),
        E("Storm turns away at the last minute", "The fear premium drains out of oil and options.", oil=(-4, -2), vol=(-7, -3)),
        E("Storm wrecks a fuel import hub", "Cities scramble for local fuel, refiners bid for crude and WTI climbs.", oil=(3, 6), vol=(2, 6)))),
    "shipping": Topic("Maya", (
        "Shipping insurers are repricing a key route. Could be routine.",
        "Tanker captains are getting conflicting orders.",
        "There is naval traffic near a major oil route. It happens most years."), (
        E("Key tanker route closes", "A chunk of world supply is stuck, which sends WTI up.", oil=(8, 15), vol=(6, 13)),
        E("Ceasefire reopens tanker lanes", "Stranded cargoes start moving, so WTI drops and nerves settle.", oil=(-9, -4), vol=(-7, -2)),
        E("Tankers take the long way round", "Longer trips tie up oil at sea, which supports WTI.", oil=(3, 6)),
        E("Governments release emergency reserves", "Extra barrels hit the market together, which pushes WTI down.", oil=(-8, -4)))),
    "fed": Topic("Priya", (
        "The Fed decides this week. The market is priced for a coin flip.",
        "Two Fed officials contradicted each other last night.",
        "Rates traders have stopped taking my calls. Something is up."), (
        E("The Fed hikes hard", "Higher rates push bond prices down and cool demand a little.", rate=(0.5, 1.0), oil=(-3, 0)),
        E("The Fed cuts rates", "Lower rates lift bond prices and help demand.", rate=(-0.75, -0.4), oil=(1, 4)),
        E("The Fed holds, but warns of more hikes", "Nothing changed today, yet market rates climb anyway.", rate=(0.2, 0.5)),
        E("The Fed makes an emergency cut", "Rates fall, but the panic behind it hits oil and credit.", rate=(-1.25, -0.75), oil=(-10, -5), mood=(1.2, 1.5)))),
    "inflation": Topic("Priya", (
        "Inflation data is due. Economists have the widest range I have seen.",
        "Rent, food and wages are all pointing different ways.",
        "My rates model gave me two answers today."), (
        E("Inflation comes in hot", "Rates climb and commodities catch a bid.", rate=(0.3, 0.7), oil=(1, 4)),
        E("Inflation cools", "Rates ease and lenders relax.", rate=(-0.5, -0.25), mood=(0.85, 0.95)),
        E("Prices rise while growth stalls", "The worst mix: higher rates, weaker oil and nervous lenders.", rate=(0.3, 0.6), oil=(-6, -3), mood=(1.1, 1.3)),
        E("Soft landing: growth holds, inflation fades", "Rates dip, demand holds up and credit spreads tighten.", rate=(-0.3, -0.1), oil=(2, 5), mood=(0.8, 0.9)))),
    "pipeline": Topic("Maya", (
        "Engineers are on site at the main Alberta export line.",
        "The Alberta pipeline operator has called a press conference.",
        "Shippers on the export line got a notice today. It is one vague paragraph."), (
        E("Alberta export pipeline ruptures", "Alberta barrels are stranded, so the discount blows out while WTI firms.", diff=(8, 16), oil=(1, 4), swap=(0.5, 1.2)),
        E("New export capacity opens early", "Alberta crude can reach more buyers, so the discount narrows.", diff=(-6, -3), swap=(-0.2, -0.05)),
        E("Regulator orders the pipeline to run slower", "Less Alberta oil gets out, which widens the discount.", diff=(4, 8)),
        E("Pipeline upgrade finishes ahead of plan", "More room on the line narrows the discount.", diff=(-5, -2)))),
    "fire": Topic("Maya", (
        "It is a dry month in northern Alberta. Crews are on standby.",
        "I can smell smoke in Calgary, but that tells us nothing about oil.",
        "There are evacuation notices near some Alberta sites."), (
        E("Wildfires shut oil sands sites", "Less Alberta supply makes the remaining barrels scarcer, so the discount narrows.", diff=(-6, -3), oil=(1, 3)),
        E("Wildfire knocks out a pumping station", "Wells still run but the oil cannot leave, so the discount widens.", diff=(5, 10)),
        E("Smoke halts Alberta rail loading", "A back-up route closes, and stranded barrels widen the discount.", diff=(3, 6)),
        E("Fire reaches your bond issuer's wells", "Your field is fine, but the issuer loses assets and its leverage jumps.", debt=(1.15, 1.35)))),
    "rail": Topic("Maya", (
        "Rail talks are going late into the night.",
        "Crude-by-rail bookings look strange this week.",
        "The railways are being very quiet about Alberta loadings."), (
        E("Rail workers strike", "Alberta loses its back-up export route, so the discount widens.", diff=(4, 8)),
        E("Rail deal adds extra oil trains", "More barrels can leave Alberta, which narrows the discount.", diff=(-4, -2)),
        E("Derailment brings strict speed limits", "Trains slow down, exports drop and the discount widens.", diff=(3, 7)),
        E("Tank car glut makes rail cheap", "Cheaper transport lets Alberta sellers keep more of the price.", diff=(-3, -1.5)))),
    "refinery": Topic("Maya", (
        "A big Midwest refinery has gone quiet. It buys a lot of Alberta crude.",
        "Refiners are changing their crude orders. I cannot tell which way.",
        "Contractors are arriving at a heavy oil refinery."), (
        E("Fire shuts a major Midwest refinery", "Alberta loses a top customer, so the discount widens.", diff=(5, 10), oil=(-3, -1)),
        E("Refinery starts a new heavy oil unit", "A new buyer for Alberta crude narrows the discount.", diff=(-5, -3)),
        E("Refinery maintenance drags on", "Crude backs up everywhere, and Alberta feels it most.", oil=(-4, -2), diff=(2, 4), curve=(0.3, 0.8)),
        E("Refineries restart weeks early", "Hungry refiners lift WTI and narrow the Alberta discount.", oil=(1, 3), diff=(-4, -2)))),
    "heavy": Topic("Maya", (
        "Diplomats are discussing a rival heavy oil producer.",
        "Gulf refiners are quietly testing different heavy crudes.",
        "A cargo of rival heavy oil changed course twice yesterday."), (
        E("Sanctions hit a rival heavy oil producer", "Refiners turn to Alberta instead, so the discount narrows.", diff=(-7, -3), oil=(2, 5)),
        E("Sanctions on rival heavy oil are lifted", "Alberta faces new competition, which widens the discount.", diff=(3, 7), oil=(-5, -2)),
        E("Rival heavy oil field fails", "Buyers need a replacement, and Alberta has one.", diff=(-5, -2), oil=(2, 4)),
        E("Rival producer slashes its heavy oil price", "Alberta has to match it, so the discount widens.", diff=(3, 6)))),
    "storage": Topic("Maya", (
        "The Cushing tank numbers leak on Tuesday. The last three were all wrong.",
        "Someone is leasing a lot of storage. I do not know who.",
        "Satellite photos of the tanks are too cloudy to read."), (
        E("Cushing tanks are almost full", "Nobody wants oil today, so WTI falls and the curve swings towards contango.", oil=(-9, -4), curve=(0.9, 1.8)),
        E("Cushing tanks run nearly empty", "Buyers fight for prompt barrels, so WTI jumps and the curve swings towards backwardation.", oil=(4, 8), curve=(-1.8, -0.9)),
        E("Inventory error: millions of barrels never existed", "The market is tighter than anyone thought, which lifts WTI.", oil=(3, 6)),
        E("Old storage oil floods back out", "Barrels held for months hit the market at once, pushing WTI down.", oil=(-6, -3)))),
    "shale": Topic("Maya", (
        "Shale companies report this week. The whispers do not agree.",
        "Rig counts and output are telling different stories.",
        "A shale boss cancelled lunch with me. Twice."), (
        E("Shale output hits a record", "More US supply pushes WTI down.", oil=(-8, -4)),
        E("Shale drillers park their rigs", "Future supply shrinks, which lifts WTI.", oil=(4, 7)),
        E("Shale mergers put growth on hold", "Bigger companies drill less, which supports WTI.", oil=(2, 5)),
        E("New drilling method slashes shale costs", "Cheap supply is coming, which hits WTI.", oil=(-10, -5)))),
    "options": Topic("Dev", (
        "Someone is trading oil options in huge size. I cannot see who.",
        "Option prices moved today with no news at all.",
        "The options market feels jumpy. It could easily be nothing."), (
        E("Volatility fund blows up", "Forced buying of options sends volatility soaring.", oil=(-3, 1), vol=(15, 30)),
        E("Option sellers flood the market", "Everyone is selling insurance, so volatility drops.", oil=(0.2, 1.5), vol=(-12, -6)),
        E("Producers rush to buy back their hedges", "A wave of futures buying lifts WTI and volatility.", oil=(3, 6), vol=(3, 7)),
        E("Flash crash in oil futures", "Stop orders trigger each other, WTI dives and volatility spikes.", oil=(-13, -7), vol=(10, 20)))),
    "funds": Topic("Dev", (
        "Hedge fund positions in oil look stretched, but they can stay that way for months.",
        "A large fund is moving its oil book this week.",
        "Margin desks are working late."), (
        E("Funds dump their oil positions", "Crowded trades unwind at once and WTI slides.", oil=(-9, -4)),
        E("Short squeeze in oil", "Traders betting on a fall are forced to buy, which sends WTI up.", oil=(7, 13), vol=(3, 8)),
        E("Index funds roll early", "Selling hits the nearest contracts, softening WTI and the curve.", oil=(-2.5, -0.5), curve=(0.6, 1.2)),
        E("Trend followers pile into oil", "Computer-driven buying pushes WTI higher.", oil=(3, 6)))),
    "credit": Topic("Priya", (
        "Two bond deals were pulled today, and two others were oversubscribed.",
        "Credit investors are jumpy. They were jumpy last month too.",
        "A big lender has called an all-hands meeting."), (
        E("Credit markets freeze", "Lenders demand far more to hold risky bonds, so every spread widens.", mood=(1.4, 1.9), oil=(-4, -1)),
        E("Money floods into high-yield bonds", "Investors chase income, so spreads tighten.", mood=(0.6, 0.8)),
        E("A large energy company goes bankrupt", "It is not yours, but lenders now fear the whole sector.", mood=(1.2, 1.5)),
        E("Rating agency upgrades the energy sector", "Lenders relax and spreads tighten.", mood=(0.75, 0.9)))),
    "financing": Topic("Priya", (
        "Bankers were seen at your bond issuer's office.",
        "Your issuer has asked the exchange to pause trading in its shares.",
        "Your issuer's finance chief has cancelled her holiday."), (
        E("Your issuer sells shares to repay debt", "Less debt means less leverage, so its bonds get safer.", debt=(0.7, 0.85)),
        E("Your issuer borrows to buy a rival", "More debt means more leverage, so its bonds get riskier.", debt=(1.2, 1.45)),
        E("Your issuer refinances with days to spare", "Lenders breathe out and the spread tightens.", mood=(0.8, 0.93)),
        E("Your issuer borrows to pay a special dividend", "Shareholders cheer. Bondholders get a riskier company.", debt=(1.15, 1.3)))),
    "operations": Topic("Priya", (
        "Your issuer has an operations update due. No hints so far.",
        "Engineers have been flying in and out of your issuer's main site.",
        "Your issuer moved its results forward by a week."), (
        E("Your issuer finds a major new field", "The company is worth more against its debt, so leverage falls.", debt=(0.78, 0.9)),
        E("Your issuer writes down its reserves", "The company is worth less against its debt, so leverage jumps.", debt=(1.15, 1.4)),
        E("Your issuer faces a huge spill bill", "Clean-up costs land on top of its debt.", debt=(1.1, 1.3)),
        E("Your issuer's cost cuts pay off", "Spare cash goes to lenders and leverage falls.", debt=(0.84, 0.93)))),
    "books": Topic("Priya", (
        "Your issuer's accounts are a few days late. That happens.",
        "A blogger has written forty pages about your issuer. I have not finished it.",
        "Your issuer has hired a second accounting firm."), (
        E("Your issuer defaults: hidden debts found", "Nobody disclosed the loans. The bonds drop to 40 cents.", default=True),
        E("Audit clears your issuer completely", "The doubts vanish and the spread tightens.", mood=(0.75, 0.88)),
        E("Accounting errors found at your issuer", "It survives, but it owes more than it said.", debt=(1.15, 1.35)),
        E("Attack on your issuer turns out to be wrong", "The critics apologise and lenders come back.", mood=(0.78, 0.9)))),
    "takeover": Topic("Priya", (
        "There is deal chatter around your issuer. There usually is.",
        "A private jet landed near your issuer's head office.",
        "Lawyers I know are suddenly too busy for coffee."), (
        E("A stronger company buys your issuer", "The debt now has a richer owner behind it, so the bonds soar.", debt=(0.55, 0.7)),
        E("Buyer walks away from your issuer", "Advisers still need paying, and lenders wonder what the buyer saw.", debt=(1.05, 1.15), mood=(1.1, 1.25)),
        E("Your issuer is bought with borrowed money", "The new owner loads the company with debt.", debt=(1.35, 1.6)),
        E("Your issuer sells fields to repay lenders", "A smaller company, but a much safer one.", debt=(0.7, 0.82)))),
    "future": Topic("Omar", (
        "A long-term fuel demand report is out this week. The authors disagree in public.",
        "Transport ministers are meeting. The agenda is one word: fuel.",
        "Carmakers are briefing journalists tonight."), (
        E("Battery breakthrough stuns carmakers", "Long-run oil demand looks weaker, which hits WTI.", oil=(-7, -3)),
        E("Electric car sales slump", "Drivers stick with petrol, which supports WTI.", oil=(2, 5)),
        E("Air travel smashes records", "Jet fuel demand lifts WTI.", oil=(3, 6)),
        E("Strict new fuel rules announced", "Cars will burn less, which weighs on WTI.", oil=(-5, -2)))),
    "winter": Topic("Maya", (
        "The long-range weather forecast flipped again.",
        "Two weather services, two completely different months.",
        "Heating fuel traders are glued to the forecast."), (
        E("Deep freeze stops Texas wells", "Frozen equipment cuts supply and lifts WTI.", oil=(4, 8)),
        E("The mildest month in decades", "Nobody needs heating fuel, so WTI slips.", oil=(-6, -3)),
        E("Blizzard blocks Alberta exports", "Oil cannot leave the province, so the discount widens.", diff=(4, 9)),
        E("Early thaw halts Alberta drilling", "Muddy roads stop new wells, so scarcer barrels narrow the discount.", diff=(-4, -2), oil=(0.5, 2)))),
    "growth": Topic("Omar", (
        "Growth figures are due. I have heard brilliant and I have heard terrible.",
        "Company bosses are cancelling interviews this week.",
        "Shops look busy and factories look empty. Make sense of that."), (
        E("Recession confirmed", "Demand drops, oil sinks, and lenders run for cover.", oil=(-24, -14), mood=(1.25, 1.5)),
        E("The economy booms", "Demand jumps and lenders relax, though rates edge up.", oil=(6, 10), mood=(0.8, 0.9), rate=(0.1, 0.3)),
        E("A large bank fails", "Fear spreads: oil and credit fall together while rates drop.", oil=(-12, -6), mood=(1.3, 1.6), rate=(-0.5, -0.25)),
        E("Surprise trade deal lifts growth", "More trade means more fuel, which lifts WTI.", oil=(4, 7)))),
    "tariff": Topic("Omar", (
        "Trade officials are meeting about energy. Both sides look pleased, oddly.",
        "Border agents have new paperwork for oil shipments.",
        "A trade announcement is due on Thursday, or possibly Friday."), (
        E("Tariff placed on Canadian crude", "Alberta sellers absorb part of the cost, so the discount widens.", diff=(4, 9), swap=(0.3, 0.8)),
        E("Canadian crude wins a tariff exemption", "A worry disappears and the discount narrows.", diff=(-5, -2)),
        E("Trade fight spreads worldwide", "Less trade burns less fuel, so WTI falls.", oil=(-8, -4)),
        E("US buyers stock up before a tariff", "A rush for Alberta barrels narrows the discount.", diff=(-5, -2), oil=(1, 3)))),
    "unrest": Topic("Maya", (
        "Phones are down in an oil-producing capital. It might be the weather.",
        "Embassy staff are on the move in an oil country. I have seen that end both ways.",
        "Oilfield unions overseas are voting tonight."), (
        E("Unrest shuts fields in a major producer", "Supply disappears, which sends WTI up.", oil=(6, 12), vol=(4, 9)),
        E("Peace deal brings lost barrels back", "Exports restart, which pushes WTI down.", oil=(-8, -4)),
        E("Sabotage hits an overseas pipeline", "Exports stop for weeks, which lifts WTI.", oil=(4, 8)),
        E("Overseas oil strike ends early", "Workers return, supply recovers and WTI eases.", oil=(-5, -2.5)))),
    "dollar": Topic("Priya", (
        "Currency desks are unusually busy. The dollar could break either way.",
        "A central bank I follow has gone completely silent.",
        "Emerging market bonds are moving, and I cannot find a reason."), (
        E("The dollar surges", "Oil gets pricier for the rest of the world, so WTI slips.", oil=(-5, -2), rate=(0.1, 0.3)),
        E("The dollar slides", "Oil gets cheaper abroad, which lifts WTI.", oil=(2, 5), rate=(-0.2, -0.05)),
        E("Currency crisis in emerging markets", "Demand weakens and lenders pull back everywhere.", oil=(-9, -5), mood=(1.15, 1.35)),
        E("Central banks calm the markets together", "Nerves settle, so spreads and volatility ease.", oil=(0.5, 2), mood=(0.82, 0.93), vol=(-6, -2)))),
    "systems": Topic("Dev", (
        "Our data feed dropped twice today. IT says it is fine.",
        "Security teams across the industry are on a call right now.",
        "Trading algorithms are behaving oddly. Mine included."), (
        E("Cyberattack freezes Alberta pipeline controls", "Operators shut the line to be safe, so Alberta barrels are stranded.", diff=(6, 12), oil=(1, 4), swap=(0.5, 1.2)),
        E("Exchange outage strands traders", "Nobody could trade out, so everyone pays up for protection.", oil=(-2, -0.5), vol=(6, 12)),
        E("Satellite count finds extra oil", "Tanks hold more than reported, which pushes WTI down.", oil=(-6, -3)),
        E("Runaway algorithm buys oil all night", "WTI leaps before anyone finds the switch.", oil=(6, 12), vol=(5, 11)))),
    "swaps": Topic("Maya", (
        "Two dealers quoted me very different prices for the Alberta discount swap.",
        "Dealers are taking ages to price the Alberta discount today.",
        "Someone is trading the Alberta discount in size. I cannot see which side."), (
        E("Dealers pull back from the discount swap", "Sellers of protection vanish, so the gap widens and the swap gets dearer.", diff=(1.5, 4), swap=(1.0, 2.2)),
        E("New dealers fight for Alberta swap business", "Competition makes the swap cheaper and helps narrow the gap.", diff=(-3, -1.5), swap=(-0.35, -0.15)),
        E("Rival producers rush to lock in the discount", "Everyone wants the same protection, which widens the gap and lifts the swap's price.", diff=(3, 6), swap=(0.4, 1.0)),
        E("A refiner bets big on Alberta crude", "Heavy buying narrows the discount, which hurts anyone who locked in a wide one.", diff=(-6, -3)))),
    "quiet": Topic("Omar", (
        "I have nothing for you today. That is what bothers me.",
        "No meetings, no data, no news. Set your ticket anyway.",
        "The phones have not rung all morning."), (
        E("Nothing happens", "Markets drift, but the clock still runs on everything you own."),
        E("Thin trading in a holiday month", "Few traders, small moves and slowly melting options.", oil=(-1.5, -0.2), vol=(-4, -1)),
        E("Feared crisis never arrives", "The warning is withdrawn and markets sigh with relief.", oil=(0.3, 1.8), vol=(-5, -2)),
        E("Traders wait for next month", "Everybody expects something soon. It was not this month.", vol=(1, 3)))),
}

DEFAULTS = (
    ("Your issuer misses its bond payment", "The cash ran out. The bonds drop to 40 cents."),
    ("Your issuer files for creditor protection", "Its lenders lost patience. The bonds drop to 40 cents."),
    ("Your issuer's bank pulls its credit line", "It cannot pay without it, so it defaults. The bonds drop to 40 cents."),
    ("Rescue talks for your issuer fail", "No buyer, no loan, no payment. The bonds drop to 40 cents."),
)

DECK = [(topic, k) for topic, t in TOPICS.items() for k in range(len(t.events))]
