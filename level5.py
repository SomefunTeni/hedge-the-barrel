"""Level 5 screen: oil and credit together, with every tool."""
import streamlit as st

import book_screen as book
import combined as m
import credit as c
from story5 import COUPON, MIN_CASH, MONTHS, START_CASH, before
from ui import breakdown_chart, cash_panel, level


def restart():
    st.session_state.l5_tickets = []
    st.session_state.l5_showing = False


def lock_in(ticket):
    st.session_state.l5_tickets.append(ticket)
    st.session_state.l5_showing = True


def next_round():
    st.session_state.l5_showing = False


def play(i, ticket):
    return m.play(before(i), MONTHS[i].after, COUPON, ticket, MONTHS[i].default)


def replay(tickets):
    cash = [START_CASH]
    for i, ticket in enumerate(tickets):
        cash.append(cash[-1] + m.total(play(i, ticket)))
    return cash


def show_result(i, ticket, cash):
    month = MONTHS[i]
    st.subheader(month.headline)
    st.write(month.what_happened)
    book.show_result(month, before(i), COUPON, ticket, lambda t: play(i, t), f"l5_{i}",
                     lesson=f"**Lesson {i + 1} of {len(MONTHS)}:** {month.lesson}")
    st.markdown(f"Capital went from {level(cash[i])} to **{level(cash[i + 1])}**."
                .replace("$", r"\$"))


def recap(tickets, cash):
    """The end of the game: lessons met, and what drove the whole run."""
    st.subheader("Your whole run")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**What made and lost you money, all months together**")
        sums = book.total_by_cause(play(i, t) for i, t in enumerate(tickets))
        st.altair_chart(breakdown_chart({**sums, "Total": cash[-1] - cash[0]},
                                        "Net effect on the whole run, $ millions"))
    with right:
        st.markdown("**What you covered**")
        st.markdown("\n".join(f"{k + 1}. **{x.topic}.** {x.lesson}"
                              for k, x in enumerate(MONTHS[:len(tickets)])))


def show_maths():
    with st.expander("The model, and what it leaves out"):
        st.markdown(rf"""
**Your firm** owns an Alberta oil field (300,000 barrels a month) and \${c.FACE / 1e6:.0f}M of
bonds issued by a different Alberta producer. Both depend on the Alberta oil price.

**Nothing new is priced here.** Futures work as in Levels 1 and 2, options use Black-76, and
the bonds and CDS use the Level 3 chain from oil price to leverage to credit spread. The
discount swap works as in Level 4.

**Capital** counts the month's cash from the field plus the change in value of everything else.
Every hedge is opened at the start of the month and closed at the end.

**The default** is scripted, and its cause is fraud, so the model's spread does not see it coming.

**Left out on purpose:** margin calls, bid-offer, volatility skew, early exercise, an interest
rate hedge, and any gap between bond and CDS prices. Company numbers are invented.
""")


def page():
    if "l5_tickets" not in st.session_state:
        restart()
    tickets = st.session_state.l5_tickets
    cash = replay(tickets)
    showing = st.session_state.l5_showing
    i = len(tickets) - 1 if showing else len(tickets)
    breached = cash[-1] < MIN_CASH
    finished = showing and (breached or len(tickets) == len(MONTHS))

    st.caption(f"Level 5: the whole desk. Month {i + 1} of {len(MONTHS)}.")
    cash_panel(cash, MIN_CASH, len(MONTHS), "Firm capital")
    if showing:
        show_result(i, tickets[i], cash)
        if breached:
            st.error("Capital is below the minimum. The firm's lenders have stepped in.")
        elif finished:
            st.success("You ran the whole desk for nine months and stayed above the "
                       "minimum. You are ready for infinite mode on the home screen.")
        if finished:
            recap(tickets, cash)
            st.button("Play again", type="primary", on_click=restart)
        else:
            st.button("Next month", type="primary", on_click=next_round)
    else:
        if i == 0:
            st.write("Your firm owns an Alberta oil field and "
                     r"\$20M of bonds from another Alberta producer. You run all of its "
                     "risk, with every tool you have learned, for nine months.")
        last = tickets[-1] if tickets else book.FIRST_TICKET
        book.choose(before(i), COUPON, MONTHS[i].chatter, last, f"l5_{i}", lock_in)
    show_maths()
