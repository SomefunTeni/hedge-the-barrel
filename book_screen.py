"""The combined-book screen, shared by Level 5 and infinite mode."""
import pandas as pd
import streamlit as st

import basis
import combined as m
import credit as c
import desk
import level2
import options as o
from ui import breakdown_chart, level, money

FIRST_TICKET = m.Ticket(0.5, "None", 0.5, 0.9, 0.5)
ALTERNATIVES = {"No hedge": m.Ticket(), "100% futures": m.Ticket(futures=1),
                "100% puts": m.Ticket(option_kind="Puts", options=1),
                "100% collar": m.Ticket(option_kind="Collar", options=1),
                "100% swap": m.Ticket(swap=1), "100% CDS": m.Ticket(cds=1),
                "All but options": m.Ticket(futures=1, cds=1, swap=1)}


def say(lines):
    for speaker, text in lines:
        with st.chat_message(speaker, avatar=desk.AVATARS[speaker]):
            st.markdown(f"**{speaker}**, {desk.ROLES[speaker]}  \n{text}"
                        .replace("$", r"\$"))


def show_state(state, coupon, old=None, defaulted=False):
    def numbers(s):
        a = s.market
        return [a.wti, a.realised, a.curve, s.vol * 100, c.leverage(s) * 100,
                c.spread(s) * 1e4, s.rate * 100, c.bond_now(s, coupon) * 100]

    shape = "contango" if state.market.curve > 0 else "backwardation"
    names = ["WTI spot, $/bbl", "Alberta price, $/bbl", f"Curve ({shape}), $/bbl",
             "Implied volatility", "Issuer leverage", "Credit spread, bp",
             "Interest rate", "Bond price, % of face"]
    formats = ["{:.2f}", "{:.2f}", "{:+.2f}", "{:.0f}%", "{:.0f}%", "{:,.0f}",
               "{:.2f}%", "{:.1f}"]
    changes = ["{:+.2f}", "{:+.2f}", "{:+.2f}", "{:+.0f} pts", "{:+.0f} pts", "{:+,.0f}",
               "{:+.2f} pts", "{:+.1f}"]
    now, was = numbers(state), numbers(old) if old else None
    cols = st.columns(4) + st.columns(4)
    for k, col in enumerate(cols):
        text = formats[k].format(now[k])
        change = changes[k].format(now[k] - was[k]) if was else None
        if defaulted and k in (4, 5):
            text, change = "Default", None
        if defaulted and k == 7:
            text = f"{c.RECOVERY * 100:.1f}"
            change = f"{c.RECOVERY * 100 - was[k]:+.1f}"
        col.metric(names[k], text, change, delta_color="off")


def words(state, t):
    futures, options = m.open_positions(state, t)
    parts = [level2.describe(futures)] if futures.lots else []
    if options:
        parts.append(level2.describe(options))
    if t.swap:
        locked = basis.locked_gap(state.market, state.swap_extra)
        parts.append(f"discount swap on {t.swap:.0%} at {locked:.2f}")
    if t.cds:
        parts.append(f"CDS on {t.cds:.0%} of the bonds")
    return ", ".join(parts) or "no hedges"


def pnl_table(rows):
    table = []
    for cause, row in rows.items():
        if any(abs(x) >= 1 for x in row.values()):
            table.append([cause] + [money(row[b]) if abs(row[b]) >= 1 else ""
                                    for b in m.BOOKS] + [money(m.net(row))])
    table.append(["Total"] + [money(sum(r[b] for r in rows.values())) for b in m.BOOKS]
                 + [money(m.total(rows))])
    st.table(pd.DataFrame(table, columns=["Cause"] + m.BOOKS + ["Net"]).set_index("Cause"))


def build_ticket(state, coupon, last, key):
    """The three-part ticket, starting from last month's settings."""
    pct = {"step": 10, "format": "%d%%"}
    one, two, three, four = st.columns(4, gap="medium")
    with one:
        st.markdown("**Futures**")
        futures = st.slider("Output sold forward", 0, 200, round(last.futures * 100),
                            key=f"{key}_fut", **pct)
        st.caption(f"Two-month contract at {o.two_month(state.market):.2f}. One month's "
                   f"output is 300 contracts.")
    with two:
        st.markdown("**Options**")
        kinds = ["None", "Puts", "Collar"]
        kind = st.radio("Type", kinds, index=kinds.index(last.option_kind),
                        horizontal=True, key=f"{key}_kind")
        covered, floor = round(last.options * 100), round(last.floor * 100)
        if kind != "None":
            covered = st.slider("Output covered", 0, 200, covered, key=f"{key}_opt", **pct)
            floor = st.select_slider("Floor, as a share of the futures price",
                                     [85, 90, 95], value=floor, key=f"{key}_floor",
                                     format_func=lambda x: f"{x}%")
    with three:
        st.markdown("**Discount swap**")
        swap = st.slider("Discount locked", 0, 150, round(last.swap * 100),
                         key=f"{key}_swap", **pct)
        extra = state.swap_extra
        st.caption(f"Locks the gap at {basis.locked_gap(state.market, extra):.2f}, against "
                   f"{state.market.differential:.2f} today.")
    with four:
        st.markdown("**CDS**")
        cds = st.slider("Bonds insured", 0, 150, round(last.cds * 100),
                        key=f"{key}_cds", **pct)
        cost = c.FACE * cds / 100 * c.spread(state) / 12
        st.caption(f"Costs {level(cost)} this month. About "
                   f"{c.matching_cds(state, coupon):.0%} offsets a small spread move."
                   .replace("$", r"\$"))
    ticket = m.Ticket(futures / 100, kind, covered / 100, floor / 100, cds / 100,
                      swap / 100)

    _, options = m.open_positions(state, ticket)
    if options:
        text = f"You are trading **{level2.describe(options)}**."
        if kind == "Puts":
            text += (f" Premium: **{level(o.premium(options, state.vol))}**. If nothing "
                     f"moves, time decay is "
                     f"**{money(o.time_decay(options, state.vol))}**.")
        st.markdown(text.replace("$", r"\$"))
        with st.expander(f"How this {'put' if kind == 'Puts' else 'collar'} works"):
            level2.explain(options, state.vol)
    return ticket


def choose(state, coupon, chatter, last, key, lock_in):
    """Everything the player sees before trading."""
    show_state(state, coupon)
    st.markdown("**On the desk this morning**")
    say(chatter)
    if desk.swap_view(state):
        say([("Maya", desk.swap_view(state))])

    st.subheader("Your ticket")
    ticket = build_ticket(state, coupon, last, key)

    def hit(**change):
        return sum(m.shock(state, coupon, ticket, **change).values())

    st.markdown("**What your whole book does if...**")
    loss, payout = c.default_test(state, coupon, c.Trade(ticket.cds, "None", 0))
    quarter = state.market.wti / 4
    small, crash, surge = hit(oil=-1), hit(oil=-quarter), hit(oil=quarter)
    tests = {"Oil falls $1": small, "Oil crashes 25%": crash, "Oil surges 25%": surge,
             "Volatility +5 pts": hit(vol=5), "Alberta discount +$5": hit(gap=5),
             "Credit spread +100 bp": hit(spread=100), "Interest rates +1 pt": hit(rate=1),
             "Issuer defaults": loss + payout}
    for col, (name, x) in zip(st.columns(4) + st.columns(4), tests.items()):
        col.metric(name.replace("$", r"\$"), money(x))
    say([("Omar", desk.risk_check(small, crash, surge, loss + payout))])
    st.button("Lock in the ticket", type="primary", on_click=lock_in, args=(ticket,))


def show_result(month, start, coupon, ticket, play, key, note=None, lesson=None):
    """Everything after the headlines. play(ticket) returns the month's P&L rows."""
    rows = play(ticket)
    show_state(month.after, coupon, start, month.default)
    st.markdown(f"**Your ticket:** {words(start, ticket)}")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**Where the P&L came from**")
        nets = {k: m.net(v) for k, v in rows.items()
                if any(abs(x) >= 1 for x in v.values())}
        st.altair_chart(breakdown_chart({**nets, "Total": m.total(rows)}))
    with right:
        st.markdown("**The desk talks it through**")
        chat = st.container()
    _, covered = desk.conversation(rows, start, month, ticket)
    others = [k for k in nets if k not in covered]
    asked = st.pills("Ask the desk about another bar", others, key=f"{key}_ask",
                     selection_mode="multi")
    with chat:
        lines = desk.conversation(rows, start, month, ticket, asked or ())[0]
        if note:
            lines[0] = (lines[0][0], f"{lines[0][1]} {note}")
        say(lines)

    if lesson:
        st.info(lesson)
    st.markdown("**The same P&L, position by position**")
    pnl_table(rows)
    st.markdown("**Same month, different ticket**")
    for col, (name, t) in zip(st.columns(4) + st.columns(4), {**ALTERNATIVES, "You": ticket}.items()):
        col.metric(name, money(m.total(play(t))))


def total_by_cause(all_rows):
    """Add up every month's P&L by cause."""
    sums = {}
    for rows in all_rows:
        for cause, row in rows.items():
            sums[cause] = sums.get(cause, 0.0) + m.net(row)
    return sums
