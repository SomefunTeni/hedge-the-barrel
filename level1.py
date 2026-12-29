"""Level 1 screen: futures."""
import pandas as pd
import streamlit as st

import engine as e
from scenarios import EVENTS, market_before
from ui import breakdown_chart, cash_panel, level, money


def restart():
    st.session_state.hedges = []        # one hedge ratio per round played
    st.session_state.showing_result = False


def lock_in():
    st.session_state.hedges.append(st.session_state.hedge_pct / 100)
    st.session_state.showing_result = True


def next_round():
    st.session_state.showing_result = False


def replay(hedges):
    """Cash balance after each round. Everything is rebuilt from the hedge choices."""
    cash = [e.START_CASH]
    for i, h in enumerate(hedges):
        cash.append(cash[-1] + e.play_month(market_before(i), EVENTS[i].after, h).cash_flow)
    return cash


def show_market(m, previous=None):
    def change(now, before):
        return None if previous is None else f"{now - before:+.2f}"

    p = previous or m
    shape = "contango" if m.curve > 0 else "backwardation"
    a, b, c, d = st.columns(4)
    a.metric("WTI spot, $/bbl", f"{m.wti:.2f}", change(m.wti, p.wti), delta_color="off")
    b.metric("One-month future, $/bbl", f"{m.future:.2f}", change(m.future, p.future),
             delta_color="off")
    c.metric(f"Curve ({shape}), $/bbl", f"{m.curve:+.2f}", change(m.curve, p.curve),
             delta_color="off", help="One-month future minus spot.")
    d.metric("Alberta price, $/bbl", f"{m.realised:.2f}", change(m.realised, p.realised),
             delta_color="off", help="What you are paid: WTI minus the Alberta differential.")


def show_result(i, hedge, cash):
    event, start = EVENTS[i], market_before(i)
    r = e.play_month(start, event.after, hedge)

    st.subheader(event.headline)
    st.write(event.what_happened)
    show_market(event.after, start)

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown(f"**Where the P&L came from** (you hedged {hedge:.0%})")
        st.altair_chart(breakdown_chart({
            "Oil price": r.oil_physical + r.oil_futures, "Roll": r.roll,
            "Basis": r.basis, "Total": r.total}))
    with right:
        st.markdown("**Barrels against futures**")
        st.table(pd.DataFrame(
            [["Oil price", money(r.oil_physical), money(r.oil_futures),
              money(r.oil_physical + r.oil_futures)],
             ["Roll", "", money(r.roll), money(r.roll)],
             ["Basis", money(r.basis), "", money(r.basis)],
             ["Total", money(r.physical), money(r.futures), money(r.total)]],
            columns=["Cause", "Barrels", "Futures", "Net"]).set_index("Cause"))
        st.caption("Measured against selling the month's oil at the starting price. "
                   "Volatility and time decay arrive with options in Level 2, credit "
                   "spread in Level 3. Level 4 shows how to hedge basis.")

    st.info(f"**Lesson:** {event.lesson}")

    st.markdown("**Same month, different hedge**")
    choices = sorted({0.0, 0.5, 1.0, hedge})
    for col, h in zip(st.columns(len(choices)), choices):
        flow = e.play_month(start, event.after, h).cash_flow
        col.metric(f"{h:.0%} hedged" + (" (you)" if h == hedge else ""), money(flow),
                   help="The month's cash flow after operating costs, interest and capex.")
    st.markdown(f"Cash went from {level(cash[i])} to **{level(cash[i + 1])}**."
                .replace("$", r"\$"))


def show_maths():
    with st.expander("The model, and what it leaves out"):
        st.markdown(rf"""
**P&L on the short, per barrel:** `F0 - S1 = -(S1 - S0) + (F0 - S0)`, which is oil price plus roll.

**Contango pays a short hedger.** You sell above spot and the future falls to meet it.
Contango is a cost for someone who is *long* futures; backwardation is the cost for you.

**The company:** {e.BARRELS:,} barrels a month, \${e.OPERATING_COST:.0f}/bbl operating cost,
\${e.FIXED_COST / 1e6:.1f}M a month of interest and capex.

**Left out on purpose:**
- Margin calls. A real short pays cash daily as oil rises, before the barrels are sold.
- Expiry timing. Real WTI futures expire before the delivery month, and producers often
  hedge with swaps on the monthly average price.
- Hedging the Alberta differential, which is possible in practice.
- Bid-offer, credit limits, CAD/USD and tax. Prices are scripted, not forecast.
""")


def page():
    if "hedges" not in st.session_state:
        restart()

    hedges = st.session_state.hedges
    cash = replay(hedges)
    showing = st.session_state.showing_result
    i = len(hedges) - 1 if showing else len(hedges)
    breached = cash[-1] < e.MIN_CASH
    finished = showing and (breached or len(hedges) == len(EVENTS))

    st.caption(f"Level 1: futures. Month {i + 1} of {len(EVENTS)}.")
    cash_panel(cash, e.MIN_CASH, len(EVENTS))

    if showing:
        show_result(i, hedges[i], cash)
        if breached:
            st.error("Cash is below the lenders' minimum. You have breached your covenant.")
        elif finished:
            st.success("You made it through all three months above the lenders' minimum. "
                       "Level 2 adds options: switch levels at the top.")
        if finished:
            st.button("Play again", type="primary", on_click=restart)
        else:
            st.button("Next month", type="primary", on_click=next_round)
    else:
        if i == 0:
            st.write("You run the hedging desk for an indebted Alberta oil producer. Pick a "
                     "hedge, then see what the month brings. Keep cash above the minimum.")
        now = market_before(i)
        show_market(now)
        st.markdown(f"**Desk briefing:** {EVENTS[i].briefing}")

        pct = st.slider("How much of this month's output do you sell forward?",
                        0, 150, 50, step=10, format="%d%%", key="hedge_pct")
        ratio = pct / 100
        lots = e.lots_for(ratio)
        roll = lots * e.LOT * now.curve
        st.markdown(f"Short **{lots} contracts** at {now.future:.2f}. "
                    f"Roll on this curve: **{money(roll)}**.".replace("$", r"\$"))
        if ratio > 1:
            st.warning("Above 100% you have sold more oil than you produce. The extra is a "
                       "bet that oil falls, not a hedge.")
        st.button("Lock in the hedge", type="primary", on_click=lock_in)

    show_maths()
