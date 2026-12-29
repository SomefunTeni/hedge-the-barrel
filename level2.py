"""Level 2 screen: puts and collars."""
import altair as alt
import pandas as pd
import streamlit as st

import options as o
from scenarios import L2_EVENTS, L2_MIN_CASH, L2_START_CASH, l2_before
from ui import breakdown_chart, cash_panel, level, money

KINDS = ["Futures", "Puts", "Collar"]
WHAT_IT_DOES = {
    "Futures": "Locks the price. No premium, no upside.",
    "Puts": "Sets a floor and keeps the upside. You pay a premium.",
    "Collar": "Keeps your price inside a range. No premium, but you give up gains above the cap.",
}


def restart():
    st.session_state.l2_trades = []     # one (kind, ratio, floor_pct) per round
    st.session_state.l2_showing = False


def lock_in(trade):
    st.session_state.l2_trades.append(trade)
    st.session_state.l2_showing = True


def next_round():
    st.session_state.l2_showing = False


def play(i, trade):
    kind, ratio, floor_pct = trade
    start, vol0 = l2_before(i)
    event = L2_EVENTS[i]
    hedge = o.open_hedge(kind, start, vol0, ratio, floor_pct)
    return hedge, o.play_option_month(start, vol0, event.after, event.vol_after, hedge)


def replay(trades):
    cash = [L2_START_CASH]
    for i, trade in enumerate(trades):
        cash.append(cash[-1] + play(i, trade)[1].cash_flow)
    return cash


def show_market(market, vol, future, before=None):
    """before = (wti, future, curve, alberta, vol) at the start of the month."""
    now = (market.wti, future, market.curve, market.realised, vol * 100)
    shape = "contango" if market.curve > 0 else "backwardation"
    names = ["WTI spot, $/bbl", "Hedge contract, $/bbl", f"Curve ({shape}), $/bbl",
             "Alberta price, $/bbl", "Implied volatility"]
    formats = ["{:.2f}", "{:.2f}", "{:+.2f}", "{:.2f}", "{:.0f}%"]
    for k, col in enumerate(st.columns(5)):
        change = None if before is None else f"{now[k] - before[k]:+.2f}"
        if change and k == 4:
            change = f"{now[k] - before[k]:+.0f} pts"
        col.metric(names[k], formats[k].format(now[k]), change, delta_color="off")
    return now


def describe(hedge):
    if hedge.kind == "Futures":
        return f"short {hedge.lots} futures at {hedge.entry:.2f}"
    if hedge.kind == "Puts":
        return f"{hedge.lots} puts with a {hedge.floor:.0f} floor"
    return f"{hedge.lots} collars, floor {hedge.floor:.0f} and cap {hedge.cap:.2f}"


def show_result(i, trade, cash):
    event = L2_EVENTS[i]
    start, vol0 = l2_before(i)
    hedge, r = play(i, trade)
    kind, ratio, floor_pct = trade

    st.subheader(event.headline)
    st.write(event.what_happened)
    before = (start.wti, o.two_month(start), start.curve, start.realised, vol0 * 100)
    show_market(event.after, event.vol_after, event.after.future, before)

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown(f"**Where the P&L came from** ({describe(hedge)})")
        st.altair_chart(breakdown_chart({
            "Oil price": r.oil_physical + r.oil_hedge, "Roll and curve": r.roll,
            "Volatility": r.volatility, "Time decay": r.time, "Total": r.total}))
    with right:
        st.markdown("**Barrels against the hedge**")
        st.table(pd.DataFrame(
            [["Oil price", money(r.oil_physical), money(r.oil_hedge),
              money(r.oil_physical + r.oil_hedge)],
             ["Roll and curve", "", money(r.roll), money(r.roll)],
             ["Volatility", "", money(r.volatility), money(r.volatility)],
             ["Time decay", "", money(r.time), money(r.time)],
             ["Total", money(r.oil_physical), money(r.hedge_total), money(r.total)]],
            columns=["Cause", "Barrels", "Hedge", "Net"]).set_index("Cause"))
        st.caption("Measured against selling the month's oil at the starting price.")

    st.info(f"**Lesson:** {event.lesson}")

    st.markdown(f"**Same month, different hedge** (cash flow, {ratio:.0%} covered)")
    cols = st.columns(4)
    cols[0].metric("No hedge", money(play(i, ("Futures", 0, floor_pct))[1].cash_flow))
    for col, k in zip(cols[1:], KINDS):
        col.metric(k + (" (you)" if k == kind and ratio > 0 else ""),
                   money(play(i, (k, ratio, floor_pct))[1].cash_flow))
    st.markdown(f"Cash went from {level(cash[i])} to **{level(cash[i + 1])}**."
                .replace("$", r"\$"))


def final_price(hedge, vol, oil):
    """Oil price you end up with per hedged barrel, if held to expiry."""
    if hedge.kind == "Futures":
        return hedge.entry
    if hedge.kind == "Puts":
        return max(oil, hedge.floor) - o.premium(hedge, vol) / (hedge.lots * o.LOT)
    return min(max(oil, hedge.floor), hedge.cap)


def explain(hedge, vol):
    """A picture and three worked examples of the chosen hedge."""
    low, mid = round(hedge.entry * 0.75), round(hedge.entry)
    high = round((hedge.cap or hedge.entry) * 1.15)
    if hedge.kind == "Futures":
        how = "You have agreed your selling price today, whatever oil does."
        why = ["Locked in", "Locked in", "Locked in, so you miss the rally"]
    elif hedge.kind == "Puts":
        how = ("A put is insurance. You pay a premium, and if oil ends below the floor "
               "the insurance makes up the difference.")
        why = ["The floor, less the premium", "The market price, less the premium",
               "You keep the rally, less the premium"]
    else:
        how = (f"A collar is two trades. **You buy a put**, which guarantees you at least "
               f"{hedge.floor:.0f}. **You sell a call**, which hands over anything above "
               f"{hedge.cap:.2f}. The buyer of that call pays you exactly what the put "
               f"costs, so you pay nothing up front.")
        why = ["The put tops you up to the floor", "Inside the range, nothing happens",
               "The call takes everything above the cap"]

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown(f"**How it works.** {how}")
        st.table(pd.DataFrame(
            [[f"{oil:.2f}", f"{final_price(hedge, vol, oil):.2f}", reason]
             for oil, reason in zip([low, mid, high], why)],
            columns=["If oil ends at", "You get", "Why"]).set_index("If oil ends at"))
        st.caption("Per hedged barrel, WTI, if held to expiry. In the game you close it "
                   "after a month, so the numbers land close to this, not exactly on it.")
    with right:
        span = [low - 5 + k * (high + 10 - low) / 100 for k in range(101)]
        names = ["No hedge", hedge.kind]
        df = pd.DataFrame([{"Oil": x, "Price": y, "Line": n} for x in span
                           for n, y in zip(names, (x, final_price(hedge, vol, x)))])
        colour = alt.Color("Line:N", sort=names, title=None,
                           scale=alt.Scale(domain=names, range=["#8a8a8a", "#2a78d6"]),
                           legend=alt.Legend(orient="top"))
        lines = alt.Chart(df).mark_line(strokeWidth=3).encode(
            x=alt.X("Oil:Q", title="Where oil ends, $/bbl", scale=alt.Scale(zero=False)),
            y=alt.Y("Price:Q", title="Price you get, $/bbl", scale=alt.Scale(zero=False)),
            color=colour,
            strokeDash=alt.StrokeDash("Line:N", sort=names, legend=None,
                                      scale=alt.Scale(domain=names,
                                                      range=[[5, 4], [1, 0]])),
            tooltip=[alt.Tooltip("Line", title="Hedge"), alt.Tooltip("Oil", format=".2f"),
                     alt.Tooltip("Price", title="You get", format=".2f")])
        st.altair_chart(lines.properties(height=270))


def choose_hedge(i):
    market, vol = l2_before(i)
    show_market(market, vol, o.two_month(market))
    st.markdown(f"**Desk briefing:** {L2_EVENTS[i].briefing}")

    left, right = st.columns(2, gap="large")
    with left:
        kind = st.radio("Which hedge?", KINDS, captions=[WHAT_IT_DOES[k] for k in KINDS],
                        index=1, key="l2_kind")
    with right:
        pct = st.slider("How much of this month's output do you hedge?", 0, 150, 100,
                        step=10, format="%d%%", key="l2_pct")
        floor = 90
        if kind != "Futures":
            floor = st.select_slider("Floor, as a share of the futures price",
                                     [85, 90, 95], value=90, key="l2_floor",
                                     format_func=lambda x: f"{x}%")

    trade = (kind, pct / 100, floor / 100)
    hedge = o.open_hedge(kind, market, vol, trade[1], trade[2])
    if hedge.lots == 0:
        st.markdown("No hedge this month.")
    else:
        line = (f"You are trading **{describe(hedge)}**. Right now it moves like "
                f"**{o.futures_equivalent(hedge, vol)} short futures**.")
        if kind == "Puts":
            line += (f" Premium: **{level(o.premium(hedge, vol))}**. If nothing moves, "
                     f"time decay is **{money(o.time_decay(hedge, vol))}**.")
        st.markdown(line.replace("$", r"\$"))
        explain(hedge, vol)
    if pct > 100:
        st.warning("Above 100% you have hedged more oil than you produce. The extra is a "
                   "bet, not a hedge.")
    st.button("Lock in the hedge", type="primary", on_click=lock_in, args=(trade,))


def show_maths():
    with st.expander("The model, and what it leaves out"):
        st.markdown(r"""
**Pricing:** Black-76, the standard model for European options on futures, with a flat 3% rate.

**The trade:** every hedge uses the two-month future. You open it now and close it at month
end with one month left, so the option still has time value and volatility still matters.

**The breakdown** changes one input at a time: time, oil price, roll and curve, volatility.
It always adds up exactly. A different order would split the rows slightly differently.

**The collar's cap** is the call strike whose premium exactly pays for the put.

**Left out on purpose:**
- Volatility skew. One volatility prices every strike; real crash puts usually cost more.
- Early exercise. Listed WTI options are American; these are European.
- Margin calls on futures and on the call you sold, bid-offer and credit limits.
- Moves in the Alberta differential, which is held at 13. That was Level 1's lesson.
- Volatility and prices are scripted, not forecast.
""")


def page():
    if "l2_trades" not in st.session_state:
        restart()
    trades = st.session_state.l2_trades
    cash = replay(trades)
    showing = st.session_state.l2_showing
    i = len(trades) - 1 if showing else len(trades)
    breached = cash[-1] < L2_MIN_CASH
    finished = showing and (breached or len(trades) == len(L2_EVENTS))

    st.caption(f"Level 2: options. Month {i + 1} of {len(L2_EVENTS)}.")
    cash_panel(cash, L2_MIN_CASH, len(L2_EVENTS))
    if showing:
        show_result(i, trades[i], cash)
        if breached:
            st.error("Cash is below the lenders' minimum. You have breached your covenant.")
        elif finished:
            st.success("You made it through all three months above the lenders' minimum. "
                       "Level 3 moves to the producer's bonds: switch levels at the top.")
        if finished:
            st.button("Play again", type="primary", on_click=restart)
        else:
            st.button("Next month", type="primary", on_click=next_round)
    else:
        if i == 0:
            st.write("Same producer, new tools. You can now buy a price floor, or pay for "
                     "it by giving up some upside.")
        choose_hedge(i)
    show_maths()
