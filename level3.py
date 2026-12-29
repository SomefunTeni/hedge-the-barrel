"""Level 3 screen: the producer's bonds and CDS."""
import pandas as pd
import streamlit as st

import credit as c
import options as o
from level2 import describe
from scenarios import L3_COUPON, L3_EVENTS, L3_MIN_CASH, L3_START_CASH, l3_before
from ui import breakdown_chart, cash_panel, level, money

OIL_KINDS = ["None", "Futures", "Puts", "Collar"]


def restart():
    st.session_state.l3_trades = []
    st.session_state.l3_showing = False


def lock_in(trade):
    st.session_state.l3_trades.append(trade)
    st.session_state.l3_showing = True


def next_round():
    st.session_state.l3_showing = False


def play(i, trade):
    return c.play_credit_month(l3_before(i), L3_EVENTS[i].after, L3_COUPON, trade)


def replay(trades):
    cash = [L3_START_CASH]
    for i, trade in enumerate(trades):
        cash.append(cash[-1] + c.total(play(i, trade)))
    return cash


def show_state(state, before=None):
    def numbers(s):
        return [s.market.wti, s.market.realised, c.leverage(s) * 100,
                c.spread(s) * 10_000, s.rate * 100, c.bond_now(s, L3_COUPON) * 100]

    names = ["WTI spot, $/bbl", "Alberta price, $/bbl", "Company leverage",
             "Credit spread, bp", "Interest rate", "Bond price, % of face"]
    helps = [None, "What the producer is actually paid.",
             "Debt as a share of what the company is worth.",
             "Yearly cost of insuring the bonds. 100 bp = 1%.", None, None]
    formats = ["{:.2f}", "{:.2f}", "{:.0f}%", "{:,.0f}", "{:.2f}%", "{:.1f}"]
    changes = ["{:+.2f}", "{:+.2f}", "{:+.0f} pts", "{:+,.0f}", "{:+.2f} pts", "{:+.1f}"]
    now, old = numbers(state), numbers(before) if before else None
    for k, col in enumerate(st.columns(6)):
        col.metric(names[k], formats[k].format(now[k]),
                   changes[k].format(now[k] - old[k]) if old else None,
                   delta_color="off", help=helps[k])


def words(state, trade):
    parts = []
    if trade.cds_ratio:
        parts.append(f"CDS on {trade.cds_ratio:.0%}")
    if trade.oil_kind != "None" and trade.oil_lots:
        parts.append(describe(c.open_oil_hedge(state, trade)))
    return " + ".join(parts) or "no hedge"


def show_result(i, trade, cash):
    event, start = L3_EVENTS[i], l3_before(i)
    rows = play(i, trade)

    st.subheader(event.headline)
    st.write(event.what_happened)
    show_state(event.after, start)

    used = {k: v for k, v in rows.items() if any(abs(x) >= 1 for x in v.values())}
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown(f"**Where the P&L came from** ({words(start, trade)})")
        nets = {k: sum(v.values()) for k, v in used.items()}
        st.altair_chart(breakdown_chart({**nets, "Total": c.total(rows)}))
    with right:
        st.markdown("**Bonds against the hedges**")
        books = ["Bonds", "CDS", "Oil hedge"]
        table = [[k] + [money(v[b]) if abs(v[b]) >= 1 else "" for b in books]
                 + [money(sum(v.values()))] for k, v in used.items()]
        table.append(["Total"] + [money(sum(v[b] for v in rows.values())) for b in books]
                     + [money(c.total(rows))])
        st.table(pd.DataFrame(table, columns=["Cause"] + books + ["Net"])
                 .set_index("Cause"))

    st.info(f"**Lesson:** {event.lesson}")

    futures = c.matching_futures(start, L3_COUPON)
    st.markdown("**Same month, different hedge**")
    options = {"No hedge": c.Trade(0, "None", 0), "100% CDS": c.Trade(1, "None", 0),
               f"{futures} short futures": c.Trade(0, "Futures", futures), "You": trade}
    for col, (name, t) in zip(st.columns(4), options.items()):
        col.metric(name, money(c.total(play(i, t))))
    st.markdown(f"Desk capital went from {level(cash[i])} to **{level(cash[i + 1])}**."
                .replace("$", r"\$"))


def choose_hedge(i):
    state = l3_before(i)
    show_state(state)
    st.markdown(f"**Desk briefing:** {L3_EVENTS[i].briefing}")

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**CDS: insure the bonds directly**")
        pct = st.slider("How much of the bonds do you insure?", 0, 150, 50, step=10,
                        format="%d%%", key="l3_cds")
        cost = c.FACE * pct / 100 * c.spread(state) / 12
        st.markdown(f"Costs **{level(cost)}** this month. "
                    f"To offset a small spread move you need about "
                    f"**{c.matching_cds(state, L3_COUPON):.0%}**.".replace("$", r"\$"))
    with right:
        st.markdown("**Oil hedge: bet that oil and the bonds fall together**")
        kind = st.radio("Which oil hedge?", OIL_KINDS, horizontal=True, key="l3_kind")
        lots = 0
        if kind != "None":
            lots = st.slider("How many contracts?", 0, 500, 100, step=20, key="l3_lots")
        st.markdown(f"To offset a small oil move you need about "
                    f"**{c.matching_futures(state, L3_COUPON)} short futures**.")
        if lots and kind != "Futures":
            hedge = c.open_oil_hedge(state, c.Trade(0, kind, lots))
            st.markdown(f"Your {describe(hedge)} move like "
                        f"**{o.futures_equivalent(hedge, state.vol)} short futures**.")

    trade = c.Trade(pct / 100, kind, lots)
    loss, payout = c.default_test(state, L3_COUPON, trade)
    st.markdown(f"**If the producer defaulted today:** bonds {money(loss)}, CDS "
                f"{money(payout)}, net **{money(loss + payout)}**.".replace("$", r"\$"))
    st.button("Lock in the hedge", type="primary", on_click=lock_in, args=(trade,))


def show_maths():
    with st.expander("The model, and what it leaves out"):
        st.markdown(rf"""
**The chain:** the Alberta price falls, the company is worth less, leverage rises, default
gets more likely, the credit spread widens and the bonds fall.

**Leverage:** debt of \${c.DEBT / 1e6:.0f}M divided by company value. Value is
\${c.VALUE_PER_DOLLAR / 1e6:.0f}M for each dollar the Alberta price is above \${c.ZERO_VALUE_PRICE:.0f}.

**Default intensity** is {c.BASE_INTENSITY:.1%} a year at 50% leverage and rises with leverage squared, levelling off near distress.

**Credit spread** = default intensity x (1 - recovery), with recovery at {c.RECOVERY:.0%}.

**The position:** \${c.FACE / 1e6:.0f}M face value of five-year bonds. CDS is bought at the fair
spread each month and closed at month end.

**Left out on purpose:**
- Defaults never happen in this scripted story. The check above the button shows the damage.
- The company numbers are invented, and the leverage link is an assumption, not a fit to data.
- Bonds and CDS always agree here. In real panics they can drift apart.
- Real CDS uses a standard coupon plus an upfront payment. Margin and bid-offer are ignored.
- The producer's own hedging, which would make its credit safer.
""")


def page():
    if "l3_trades" not in st.session_state:
        restart()
    trades = st.session_state.l3_trades
    cash = replay(trades)
    showing = st.session_state.l3_showing
    i = len(trades) - 1 if showing else len(trades)
    breached = cash[-1] < L3_MIN_CASH
    finished = showing and (breached or len(trades) == len(L3_EVENTS))

    st.caption(f"Level 3: credit. Month {i + 1} of {len(L3_EVENTS)}.")
    cash_panel(cash, L3_MIN_CASH, len(L3_EVENTS), "Desk capital")
    if showing:
        show_result(i, trades[i], cash)
        if breached:
            st.error("Desk capital is below the limit. Your boss has shut the position.")
        elif finished:
            st.success("You made it through all four months above the limit. "
                       "Level 4 tackles the Alberta discount: switch levels at the top.")
        if finished:
            st.button("Play again", type="primary", on_click=restart)
        else:
            st.button("Next month", type="primary", on_click=next_round)
    else:
        if i == 0:
            st.write("You have switched seats. You now run a bank's credit desk that owns "
                     r"\$20M of the producer's bonds. If oil sinks the company, it sinks "
                     "your bonds. CDS is insurance that pays you if the company defaults.")
        choose_hedge(i)
    show_maths()
