"""Infinite mode screen: random months until the capital runs out."""
from random import randint

import streamlit as st

import book_screen as book
import combined as m
import endless as g
from ui import breakdown_chart, cash_panel, level

FLOORS = [0.85, 0.90, 0.95]
KINDS = ["None", "Puts", "Collar"]
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"
RULES = {"No hedge": m.Ticket(), "50% futures, 50% CDS": m.Ticket(futures=0.5, cds=0.5),
         "100% futures, 100% CDS": m.Ticket(futures=1, cds=1),
         "100% futures, swap and CDS": m.Ticket(futures=1, cds=1, swap=1)}


# ---------------------------------------------------------------- saving
def pack(ticket):
    """One ticket as six letters, so a run fits in the page address."""
    parts = [round(ticket.futures * 10), KINDS.index(ticket.option_kind),
             round(ticket.options * 10), FLOORS.index(ticket.floor), round(ticket.cds * 10),
             round(ticket.swap * 10)]
    return "".join(DIGITS[p] for p in parts)


def unpack(text):
    f, k, n, fl, d, w = (DIGITS.index(x) for x in text)
    return m.Ticket(f / 10, KINDS[k], n / 10, FLOORS[fl], d / 10, w / 10)


def save():
    s = st.session_state
    st.query_params["game"] = f"{s.inf_game.number}-" + "".join(map(pack, s.inf_tickets))


def load():
    """Pick a run back up from the page address after a refresh."""
    try:
        number, text = st.query_params["game"].split("-")
        tickets = [unpack(text[k:k + 6]) for k in range(0, len(text), 6)]
        start(int(number), tickets)
    except (KeyError, ValueError, IndexError):
        st.query_params.clear()


# ---------------------------------------------------------------- moves
def start(number, tickets=()):
    s = st.session_state
    s.inf_game, s.inf_tickets = g.Game(number), list(tickets)
    cash, _ = g.replay(s.inf_game, s.inf_tickets)
    s.inf_showing = cash[-1] < g.MIN_CASH
    seen = s.setdefault("inf_seen", set())
    s.inf_first_try = number not in seen or bool(tickets)
    seen.add(number)
    save()


def new_game():
    typed = st.session_state.get("inf_number")
    start(int(typed) if typed else randint(1, 99_999))


def restart():
    """Back to the start screen."""
    st.session_state.pop("inf_game", None)
    st.query_params.clear()


def lock_in(ticket):
    st.session_state.inf_tickets.append(ticket)
    st.session_state.inf_showing = True
    save()


def next_round():
    st.session_state.inf_showing = False


def running():
    """True if there is an unfinished run to go back to."""
    s = st.session_state
    if "inf_game" not in s and "game" in st.query_params:
        load()
    return "inf_game" in s and g.replay(s.inf_game, s.inf_tickets)[0][-1] >= g.MIN_CASH


# ---------------------------------------------------------------- screens
def start_screen():
    st.subheader("Infinite mode")
    st.markdown(rf"""
You run the same firm as Level 5: an Alberta oil field, \$20M of bonds and every tool. The
months are random, and they keep coming until your capital falls below **{level(g.MIN_CASH)}**.

- **Your score** is how many months you survive, then how much you pay the owners.
- **Capital above {level(g.MAX_CASH)}** is paid to the owners each month, so you cannot
  build a cushion and relax.
- **The desk hears rumours.** Some are about the wrong thing, and even a good one never tells
  you which way it will go.
- **It gets harder.** Moves get bigger, events overlap, rumours get worse and field costs rise.
- **Your issuer can default.** If you survive it, you buy a new issuer's bonds.
""".replace("$", r"\$").replace(r"\\$", r"\$"))
    st.number_input("Game number (optional)", 1, 99_999, value=None, key="inf_number",
                    placeholder="Random",
                    help="The same number always gives the same events, so you can replay "
                         "a game or challenge a friend.")
    st.button("Start", type="primary", on_click=new_game)


def show_result(i, r, ticket, cash, paid):
    for headline, story in r.events:
        st.subheader(headline)
        st.write(story)
    note = ("One of this morning's rumours was on the right topic." if r.heard else
            "Nobody on the desk saw this coming.")
    book.show_result(r, r.start, r.coupon, ticket, lambda t: g.play(r, t),
                     f"inf_{st.session_state.inf_game.number}_{i}", note=note)
    text = f"Capital went from {level(cash[i])} to **{level(cash[i + 1])}**."
    if paid[i + 1] > paid[i]:
        text += f" The owners were paid **{level(paid[i + 1] - paid[i])}**."
    st.markdown(text.replace("$", r"\$"))


def game_over(game, tickets, cash, paid):
    s, months = st.session_state, len(tickets)
    st.error(f"Capital is below the minimum. You lasted **{months} "
             f"month{'s' if months != 1 else ''}** and paid the owners "
             f"**{level(paid[-1])}**.".replace("$", r"\$"))
    score = (months, paid[-1], game.number)
    if s.inf_first_try and score > s.get("inf_best", (0, 0, 0)):
        s.inf_best = score

    st.subheader("Your whole run")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**What made and lost you money**")
        sums = book.total_by_cause(g.play(game.round(i), t) for i, t in enumerate(tickets))
        st.altair_chart(breakdown_chart({**sums, "Total": sum(sums.values())},
                                        "Net effect on the whole run, $ millions"))
    with right:
        st.markdown("**Simple rules in this same game**")
        for name, t in RULES.items():
            lasted, out = g.survive(game.number, lambda r, t=t: t)
            st.metric(name, f"{lasted} months", f"{level(out)} to owners",
                      delta_color="off", delta_arrow="off")
        st.metric("You", f"{months} months", f"{level(paid[-1])} to owners",
                  delta_color="off", delta_arrow="off")
    one, two, _ = st.columns([1, 1, 3])
    one.button("New game", type="primary", on_click=start, args=(randint(1, 99_999),))
    two.button("Replay this game", on_click=start, args=(game.number,),
               help="Replays do not count towards your best run.")


def show_maths():
    with st.expander("How the random months work"):
        st.markdown(rf"""
**The deck:** {len(g.DECK)} events, shuffled. None repeats until the whole deck has been used.
Each event sets a direction, and its size is random.

**Prices** drift back towards a normal level that slowly changes, so extremes tend not to last.

**Defaults** use the bond's own default intensity, at half the rate the spread implies, because
part of a real spread is payment for taking the risk. Hidden fraud can also strike at any spread.

**Paused drilling:** when prices are very low, a normal month never costs the field more than
{level(-g.WORST_MONTH)}.

**This is a game, not a forecast.** Event sizes and probabilities are invented and tuned for
difficulty. The pricing models and their limits are the same as in Level 5.
""".replace("$", r"\$"))


def page():
    if "inf_game" not in st.session_state:
        start_screen()
        return
    s = st.session_state
    game, tickets = s.inf_game, s.inf_tickets
    cash, paid = g.replay(game, tickets)
    i = len(tickets) - 1 if s.inf_showing else len(tickets)
    r = game.round(i)

    st.caption(f"Infinite mode. Game {game.number}. Month {i + 1}. Paid to owners so far: "
               f"{level(paid[-1])}. Capital above {level(g.MAX_CASH)} is paid out."
               .replace("$", r"\$"))
    cash_panel(cash, g.MIN_CASH, None, "Firm capital")
    if s.inf_showing:
        show_result(i, r, tickets[i], cash, paid)
        if cash[-1] < g.MIN_CASH:
            game_over(game, tickets, cash, paid)
        else:
            st.button("Next month", type="primary", on_click=next_round)
    else:
        if r.new_bond:
            st.info("The defaulted bonds are gone. The firm has bought $20M of bonds from a "
                    "new issuer, at full price.".replace("$", r"\$"))
        last = tickets[-1] if tickets else book.FIRST_TICKET
        book.choose(r.start, r.coupon, r.chatter, last, f"inf_{game.number}_{i}", lock_in)
    show_maths()
