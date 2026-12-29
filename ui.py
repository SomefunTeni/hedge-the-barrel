"""Small display helpers shared by every level."""
import altair as alt
import pandas as pd
import streamlit as st


def money(x):
    """Signed $ millions, e.g. +$2.70M."""
    if abs(x) < 5_000:
        return "$0.00M"
    return f"{'+' if x > 0 else '-'}${abs(x) / 1e6:.2f}M"


def level(x):
    return f"{'-' if x < 0 else ''}${abs(x) / 1e6:.2f}M"


def breakdown_chart(causes, title="Net effect on the month, $ millions"):
    """Bar chart from a dict of cause -> net $ effect."""
    df = pd.DataFrame({"Cause": list(causes), "Net": list(causes.values())})
    df["Label"] = df["Net"].map(money)
    df["Millions"] = df["Net"] / 1e6
    df["LabelAt"] = df["Millions"].clip(lower=0)    # labels sit right of the bar or zero
    y = alt.Y("Cause:N", sort=None, title=None)
    bars = alt.Chart(df).mark_bar(size=20, cornerRadiusEnd=4).encode(
        x=alt.X("Millions:Q", title=title,
                scale=alt.Scale(padding=45)),
        y=y,
        color=alt.condition("datum.Millions >= 0", alt.value("#2a78d6"), alt.value("#e34948")),
        tooltip=["Cause", alt.Tooltip("Label", title="Net")],
    )
    text = alt.Chart(df).mark_text(align="left", dx=6, fontSize=13, color="#808080").encode(
        x="LabelAt:Q", y=y, text="Label")
    return (bars + text).properties(height=60 + 38 * len(df))


def cash_panel(cash, minimum, rounds, name="Cash"):
    """Cash after every round so far, against the minimum. cash[0] is the start.

    rounds = total rounds, or None for a game with no end (shows the last 12).
    """
    now, cushion = cash[-1], cash[-1] - minimum
    start_cushion = cash[0] - minimum
    if cushion < 0:
        status = ":red[**Breached.** You are below the minimum.]"
    elif cushion < 0.35 * start_cushion:
        status = f":orange[**Tight.** Only {level(cushion)} above the minimum.]"
    else:
        status = f":green[**Safe.** {level(cushion)} above the minimum.]"

    names = ["Start"] + [f"Month {k}" for k in range(1, len(cash))]
    df = pd.DataFrame({"Month": names, "Cash": [c / 1e6 for c in cash],
                       "Label": [level(c) for c in cash]}).tail(12)
    order = list(df["Month"])
    if rounds:
        order += [f"Month {k}" for k in range(len(cash), rounds + 1)]

    left, right = st.columns([1, 3], vertical_alignment="center")
    with left:
        st.metric(name, level(now), money(now - cash[-2]) if len(cash) > 1 else None)
        st.markdown(status.replace("$", r"\$"))
        st.caption(f"Dashed line: {level(minimum)} minimum".replace("$", r"\$"))
    with right:
        x = alt.X("Month:N", sort=None, title=None, scale=alt.Scale(domain=order),
                  axis=alt.Axis(labelAngle=0))
        top = max(max(cash), minimum) / 1e6 * 1.2
        y = alt.Y("Cash:Q", title=None, axis=None,
                  scale=alt.Scale(domain=[min(0, min(cash) / 1e6 * 1.2), top]))
        bars = alt.Chart(df).mark_bar(size=44 if len(order) <= 6 else 30, cornerRadiusEnd=4).encode(
            x=x, y=y, tooltip=["Month", alt.Tooltip("Label", title=name)],
            color=alt.condition(alt.datum.Cash >= minimum / 1e6,
                                alt.value("#2a78d6"), alt.value("#e34948")))
        text = alt.Chart(df).mark_text(dy=-9, fontSize=13, color="#808080").encode(
            x=x, y=y, text="Label")
        line_df = pd.DataFrame({"Cash": [minimum / 1e6]})
        line = alt.Chart(line_df).mark_rule(
            color="#e34948", strokeDash=[6, 4], size=2).encode(y=y)
        st.altair_chart((bars + line + text).properties(height=170))
