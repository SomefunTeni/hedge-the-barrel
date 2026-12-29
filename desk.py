"""The desk: four colleagues who explain the P&L using the player's own numbers.

Every line is built from the month's results, so it stays true for any ticket.
"""
import basis
import combined as m
import credit as c
import options as o
from engine import cash_margin
from ui import level

AVATARS = {"Maya": "🛢️", "Dev": "📈", "Priya": "🏦", "Omar": "🧭"}
ROLES = {"Maya": "oil", "Dev": "options", "Priya": "credit", "Omar": "head of risk"}
EXPERT = {"Normal month": "Omar", "Rising costs": "Omar", "Oil price": "Maya", "Alberta basis": "Maya",
          "Roll and curve": "Maya", "Volatility": "Dev", "Time and carry": "Dev",
          "Interest rates": "Priya", "Credit spread": "Priya", "Default": "Priya"}
SMALL = 5_000              # anything under this shows as $0.00M


def dollars(x):
    """$13 for whole numbers, $13.50 otherwise."""
    return f"${x:.0f}" if abs(x - round(x)) < 0.005 else f"${x:.2f}"


def made(x):
    if abs(x) < SMALL:
        return "came out flat"
    return f"{'made' if x > 0 else 'lost'} {level(abs(x))}"


def explain(cause, rows, start, month, ticket):
    """What the expert on this cause says about it."""
    row, end = rows[cause], month.after
    a, b = start.market, end.market
    hedges = row["Futures"] + row["Options"]

    if cause == "Normal month":
        text = (f"This is what the field {'earns' if row['Barrels'] >= 0 else 'loses'} "
                f"after costs if prices never move: {level(abs(row['Barrels']))}. ")
        if row["Barrels"] > cash_margin(a) + 1:
            return text + (f"It would have been {level(-cash_margin(a))}, but prices are so "
                           "low that we paused drilling to save cash.")
        return text + "Every other bar is what the month did on top of that."

    if cause == "Rising costs":
        return ("Field costs creep up every month you survive. No hedge can stop that, so "
                "even a perfect hedge only buys you time.")

    if cause == "Oil price":
        move = b.wti - a.wti
        if move == 0:
            return "WTI ended exactly where it began, so there was no oil move to hedge."
        text = (f"WTI {'rose' if move > 0 else 'fell'} {dollars(abs(move))}, so your barrels "
                f"{made(row['Barrels'])}. ")
        if abs(hedges) < SMALL:
            return text + "You had almost nothing working against that, so you felt all of it."
        share = -hedges / row["Barrels"]
        text += f"Your oil hedges {made(hedges)}. "
        if share > 1.02:
            return text + ("That is more than the barrels moved. The extra is only a "
                           "hedge if it is standing in for your bonds.")
        return text + f"Together they cancelled {share:.0%} of the move."

    if cause == "Alberta basis":
        gap = b.differential - a.differential
        locked = basis.locked_gap(a, start.swap_extra)
        if gap == 0:
            return "The Alberta discount did not move, so basis was quiet this month."
        text = (f"The Alberta discount went from {dollars(a.differential)} to "
                f"{dollars(b.differential)}, so your barrels {made(row['Barrels'])}. "
                f"Futures and options are on WTI, so neither one reacts to this. ")
        if not ticket.swap:
            after_cost = m.BARRELS * (b.differential - locked)
            return text + (f"You had no discount swap. Locking all your output would have "
                           f"{made(after_cost)}, after its markup.")
        text += (f"Your swap locked {ticket.swap:.0%} of output at {dollars(locked)}, so it "
                 f"{made(row['Swap'])} on the move")
        if ticket.swap > 1.02:
            return text + (". Above 100%, the extra is only a hedge if it is standing in "
                           "for your bonds.")
        if gap > 0:
            return text + f". It covered {ticket.swap:.0%} of the damage."
        return text + (". That is the price of being protected: you gave up "
                       f"{ticket.swap:.0%} of the good news.")

    if cause == "Roll and curve":
        if abs(hedges) < SMALL:
            return "You had little or nothing in futures or options, so the curve barely touched you."
        spot, contract = b.wti - a.wti, b.wti + b.curve - o.two_month(a)
        text = (f"Spot moved {spot:+.2f}, but the contract you traded moved "
                f"{contract:+.2f}. That gap is this bar, and your hedges {made(hedges)} "
                f"on it. ")
        helped = a.curve > 0
        text += ("You started in contango, which helps a seller: the contract starts "
                 "above spot and slides down to meet it." if helped else
                 "You started in backwardation, which costs a seller: the contract "
                 "starts below spot and climbs up to meet it.")
        if helped != (hedges > 0):
            text += " This month the curve changing shape mattered more than that."
        return text

    if cause == "Volatility":
        if ticket.option_kind == "None" or ticket.options == 0:
            return "No options on the ticket, so volatility could not touch you."
        text = (f"Implied volatility went from {start.vol:.0%} to {end.vol:.0%}, and your "
                f"options {made(row['Options'])} on it. ")
        if ticket.option_kind == "Puts":
            return text + "You own the puts, so you want volatility to rise after you buy."
        return text + ("In a collar you own one option and have sold another, so the two "
                       "partly cancel.")

    if cause == "Time and carry":
        parts = [f"The bonds {made(row['Bonds'])} from the coupon and time passing."
                 if not month.default else "The bonds missed their coupon."]
        if ticket.cds:
            parts.append(f"CDS cost you {level(abs(row['CDS']))} in premium.")
        if ticket.swap:
            parts.append(f"The discount swap's markup cost {level(abs(row['Swap']))}.")
        if ticket.option_kind == "Puts" and ticket.options:
            parts.append(f"Your puts {made(row['Options'])} to time decay.")
        elif ticket.option_kind == "Collar" and ticket.options:
            parts.append(f"The collar {made(row['Options'])}, because the call you sold "
                         "decays in your favour.")
        return " ".join(parts)

    if cause == "Interest rates":
        if month.default:
            return "Rates stopped mattering for these bonds the moment the company defaulted."
        move = (end.rate - start.rate) * 100
        if move == 0:
            return "Rates did not move, so this bar is empty."
        return (f"Rates went from {start.rate:.2%} to {end.rate:.2%}. Bond prices move the "
                f"other way, so yours {made(row['Bonds'])}. CDS insures against default, "
                f"so it does nothing for you here.")

    if cause == "Credit spread":
        if month.default:
            return "The spread is gone. A defaulted bond trades on what you can recover."
        text = (f"The issuer's leverage went from {c.leverage(start):.0%} to "
                f"{c.leverage(end):.0%}, which took its spread from "
                f"{c.spread(start) * 1e4:,.0f} to {c.spread(end) * 1e4:,.0f} bp. ")
        if end.mood > start.mood * 1.03:
            text += "Lenders also became more nervous, which widened it further. "
        elif end.mood < start.mood * 0.97:
            text += "Lenders also became calmer, which helped. "
        text += f"The bonds {made(row['Bonds'])}"
        if not ticket.cds:
            return text + " and you had no CDS against them."
        text += f" and the CDS {made(row['CDS'])}."
        if abs(row["CDS"]) > 1.1 * abs(row["Bonds"]) and abs(row["Bonds"]) > SMALL:
            text += " The hedge moved more than the bonds, so you had too much of it."
        return text

    if not month.default:
        return "No default this month."
    text = (f"The bonds fell to 40 cents, so they {made(row['Bonds'])}. ")
    if not ticket.cds:
        return text + "With no CDS, there was nothing to pay you back."
    return text + (f"The CDS paid {level(row['CDS'])}. Futures and options "
                   "never respond to a default.")


def summary(rows):
    """Omar's opening line."""
    moves = {k: m.net(v) for k, v in rows.items() if k not in ("Normal month", "Rising costs")}
    biggest = max(moves, key=lambda k: abs(moves[k]))
    hedges = sum(row[b] for row in rows.values() for b in ("Futures", "Options", "Swap", "CDS"))
    text = f"We {made(m.total(rows))} this month. "
    if abs(moves[biggest]) >= SMALL:
        text += f"The biggest bar was **{biggest}**. "
    if abs(hedges) < SMALL:
        return text + "Hedges made no real difference."
    return text + (f"Your hedges {made(hedges)}, so without them the month would have "
                   f"been {level(m.total(rows) - hedges)}.")


def conversation(rows, start, month, ticket, extra=()):
    """[(speaker, line)]: the summary, the two biggest causes, then any asked for.

    Maya always speaks up when the Alberta discount has made a real move.
    """
    causes = [k for k in m.CAUSES if k != "Normal month"]
    causes.sort(key=lambda k: -max(abs(x) for x in rows[k].values()))
    main = causes[:2]
    gap = month.after.market.differential - start.market.differential
    if abs(gap) >= 2 and "Alberta basis" not in main:
        main.append("Alberta basis")
    chosen = main + [k for k in extra if k not in main]
    lines = [("Omar", summary(rows))]
    lines += [(EXPERT[k], f"**{k}.** {explain(k, rows, start, month, ticket)}")
              for k in chosen]
    return lines, main


def risk_check(oil, crash, surge, default):
    """Omar's reaction to the ticket: P&L if oil falls $1, moves 25%, or a default."""
    if oil < -60_000:
        text = f"You still lose {level(-oil)} for every $1 oil falls. "
    elif oil > 60_000:
        text = (f"You now gain {level(oil)} for every $1 oil falls. That is a bet "
                "against oil, not a hedge. ")
    else:
        text = "For small moves you are close to flat on oil. "
    worst = min(crash, surge)
    if worst < -2_000_000:
        text += (f"A 25% {'crash' if crash < surge else 'surge'} would cost "
                 f"{level(-worst)}. ")
    if default < -1_000_000:
        return text + f"A default today would cost {level(-default)}."
    if default > 1_000_000:
        return text + f"You would profit {level(default)} from a default today."
    return text + "A default today would roughly wash out."


def swap_view(state):
    """Maya on the discount swap, only when there is something worth saying."""
    gap = state.market.differential
    locked = basis.locked_gap(state.market, state.swap_extra)
    text = ""
    if gap >= 18:
        text = (f"The Alberta discount is already {dollars(gap)}. Lock it now and you get "
                f"{dollars(locked)}, so you pay if it calms down. Skip it and you are "
                "exposed if it gets worse. ")
    elif gap <= 9:
        text = (f"The Alberta discount is only {dollars(gap)}, which is tight. The swap locks "
                f"it at {dollars(locked)}. ")
    if state.swap_extra >= 0.4:
        text += (f"Dealers are nervous and charging {dollars(state.swap_extra)} more than "
                 "usual for the swap.")
    return text.strip()
