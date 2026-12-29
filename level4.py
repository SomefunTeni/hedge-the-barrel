"""Level 4 screen: the Alberta discount and the swap that locks it."""
import pandas as pd
import streamlit as st

import basis
import engine as e
from scenarios import L4_EVENTS, L4_MIN_CASH, L4_START_CASH, l4_before
from ui import breakdown_chart, cash_panel, level, money


def restart():
    st.session_state.l4_trades = []     # one (futures share, swap share) per round
    st.session_state.l4_showing = False


def lock_in(trade):
    st.session_state.l4_trades.append(trade)
    st.session_state.l4_showing = True


def next_round():
    st.session_state.l4_showing = False


def play(i, trade):
    """P&L rows {cause: (barrels, futures, swap)} and the month's cash flow."""
    futures, swap = trade
    start, end = l4_before(i), L4_EVENTS[i].after
    r = e.play_month(start, end, futures)
    gain, cost = basis.swap_month(start, end, swap)
    rows = {"Oil price": (r.oil_physical, r.oil_futures, 0.0),
            "Roll": (0.0, r.roll, 0.0),
            "Alberta discount": (r.basis, 0.0, gain),
            "Swap markup": (0.0, 0.0, cost)}
    return rows, r.cash_flow + gain + cost


def replay(trades):
    cash = [L4_START_CASH]
    for i, trade in enumerate(trades):
        cash.append(cash[-1] + play(i, trade)[1])
    return cash


def show_market(now, before=None):
    names = ["WTI spot, $/bbl", "One-month future, $/bbl", "Alberta discount, $/bbl",
             "Alberta price, $/bbl"]
    helps = [None, None, "WTI minus the Alberta price.", "What you are actually paid."]

    def numbers(m):
        return m.wti, m.future, m.differential, m.realised

    for k, col in enumerate(st.columns(4)):
        change = f"{numbers(now)[k] - numbers(before)[k]:+.2f}" if before else None
        col.metric(names[k], f"{numbers(now)[k]:.2f}", change, delta_color="off",
                   help=helps[k])


def words(trade):
    futures, swap = trade
    parts = [f"{futures:.0%} futures"] if futures else []
    if swap:
        parts.append(f"{swap:.0%} discount swap")
    return " and ".join(parts) or "no hedge"


def show_result(i, trade, cash):
    event, start = L4_EVENTS[i], l4_before(i)
    rows, flow = play(i, trade)
    st.subheader(event.headline)
    st.write(event.what_happened)
    show_market(event.after, start)

    left, right = st.columns(2, gap="large")
    total = sum(map(sum, rows.values()))
    with left:
        st.markdown(f"**Where the P&L came from** ({words(trade)})")
        st.altair_chart(breakdown_chart({**{k: sum(v) for k, v in rows.items()},
                                         "Total": total}))
    with right:
        st.markdown("**Barrels against the hedges**")
        table = [[k] + [money(x) if abs(x) >= 1 else "" for x in v] + [money(sum(v))]
                 for k, v in rows.items()]
        table.append(["Total"] + [money(sum(column)) for column in zip(*rows.values())]
                     + [money(total)])
        st.table(pd.DataFrame(table, columns=["Cause", "Barrels", "Futures", "Swap", "Net"])
                 .set_index("Cause"))
        st.caption("Measured against selling the month's oil at the starting price.")

    st.info(f"**Lesson:** {event.lesson}")

    st.markdown("**Same month, different hedge** (cash flow)")
    options = {"No hedge": (0, 0), "100% futures": (1, 0), "100% swap": (0, 1),
               "100% of both": (1, 1), "You": trade}
    for col, (name, t) in zip(st.columns(5), options.items()):
        col.metric(name, money(play(i, t)[1]))
    st.markdown(f"Cash went from {level(cash[i])} to **{level(cash[i + 1])}**."
                .replace("$", r"\$"))


def explain_swap(market):
    """Three worked examples, the way Level 2 explains a collar."""
    locked, gap = basis.locked_gap(market), market.differential
    st.markdown(f"**How the swap works.** You and a dealer agree on a gap of "
                f"**{locked:.2f}**. If the real gap ends wider, the dealer pays you the "
                f"difference. If it ends narrower, you pay the dealer. Either way, your "
                f"discount ends up at {locked:.2f}.")
    ends = [("Wider", gap + 10), ("Unchanged", gap), ("Narrower", max(gap - 10, 5))]
    st.table(pd.DataFrame(
        [[f"{name}: {x:.2f}", f"-{x:.2f}", f"{x - locked:+.2f}", f"-{locked:.2f}"]
         for name, x in ends],
        columns=["If the gap ends", "Market takes off your price", "Swap pays you",
                 "What you really give up"]).set_index("If the gap ends"))
    st.caption(f"Today's gap is {gap:.2f}. The dealer adds a markup of "
               f"{basis.markup(market):.2f}, which grows when the gap is far from normal.")


def choose(i):
    market = l4_before(i)
    show_market(market)
    st.markdown(f"**Desk briefing:** {L4_EVENTS[i].briefing}")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**Futures: lock the WTI part of your price**")
        futures = st.slider("Output sold forward", 0, 150, 100, step=10, format="%d%%",
                            key=f"l4_fut_{i}") / 100
    with right:
        st.markdown("**Discount swap: lock the Alberta part**")
        swap = st.slider("Output with its discount locked", 0, 150, 50, step=10,
                         format="%d%%", key=f"l4_swap_{i}") / 100
    cost = e.BARRELS * swap * basis.markup(market)
    locked = market.future - basis.locked_gap(market)
    st.markdown(f"The swap's markup costs **{level(cost)}** this month. With 100% of both, "
                f"you would lock an Alberta price of **{locked:.2f}**."
                .replace("$", r"\$"))
    explain_swap(market)
    if max(futures, swap) > 1:
        st.warning("Above 100% you have hedged more oil than you produce. The extra is a "
                   "bet, not a hedge.")
    st.button("Lock in the hedge", type="primary", on_click=lock_in, args=((futures, swap),))


def show_maths():
    with st.expander("The model, and what it leaves out"):
        st.markdown(rf"""
**Your price** is WTI minus the Alberta discount. Futures hedge the first part and the swap
hedges the second.

**The swap's markup** is \${basis.BASE_MARKUP:.2f} plus \${basis.STRETCH:.2f} for every dollar the gap is
away from its normal \${basis.NORMAL_GAP:.0f}. That rule is made up for the game. It stands in for
dealers charging more when the market is stressed.

**In real life** this is usually done with WCS differential swaps or futures. WCS, Western
Canadian Select, is the main Alberta heavy oil benchmark.

**Left out on purpose:** real swaps settle on monthly average prices, your own oil may not match
WCS exactly, and dealers want credit limits or collateral. Prices are scripted, not forecast.
""")


def page():
    if "l4_trades" not in st.session_state:
        restart()
    trades = st.session_state.l4_trades
    cash = replay(trades)
    showing = st.session_state.l4_showing
    i = len(trades) - 1 if showing else len(trades)
    breached = cash[-1] < L4_MIN_CASH
    finished = showing and (breached or len(trades) == len(L4_EVENTS))

    st.caption(f"Level 4: the Alberta discount. Month {i + 1} of {len(L4_EVENTS)}.")
    cash_panel(cash, L4_MIN_CASH, len(L4_EVENTS))
    if showing:
        show_result(i, trades[i], cash)
        if breached:
            st.error("Cash is below the lenders' minimum. You have breached your covenant.")
        elif finished:
            st.success("You made it through all three months above the lenders' minimum. "
                       "Level 5 puts every tool on one desk: switch levels at the top.")
        if finished:
            st.button("Play again", type="primary", on_click=restart)
        else:
            st.button("Next month", type="primary", on_click=next_round)
    else:
        if i == 0:
            st.write("You are back at the oil producer from Level 1. Futures could not "
                     "protect you when the Alberta discount moved. Now you have a tool "
                     "that can.")
        choose(i)
    show_maths()
