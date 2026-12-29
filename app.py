"""Hedge the Barrel.   Run with: streamlit run app.py"""
import streamlit as st

import infinite
import level1
import level2
import level3
import level4
import level5
from ui import level

st.set_page_config(page_title="Hedge the Barrel", page_icon="🛢️", layout="wide")

LEVELS = {"Level 1: futures": level1, "Level 2: options": level2,
          "Level 3: credit": level3, "Level 4: the Alberta discount": level4,
          "Level 5: the whole desk": level5}


def go(screen):
    st.session_state.screen = screen


def home():
    st.title("Hedge the Barrel")
    st.write("Oil moves, and everything you own moves with it. Your job is to keep the firm "
             "alive.")
    left, right = st.columns(2, gap="large")
    unfinished = infinite.running()
    with left.container(border=True, height="stretch"):
        st.subheader("Tutorial")
        st.write("Five levels that teach futures, options, credit and the Alberta "
                 "discount, then put them all on one desk. Start here if you are new.")
        st.button("Play the tutorial", on_click=go, args=("tutorial",),
                  type="secondary" if unfinished else "primary")
    with right.container(border=True, height="stretch"):
        st.subheader("Infinite mode")
        st.write("Every tool, random events and no finish line. See how many months you can "
                 "survive.")
        st.button("Continue your run" if unfinished else "Play infinite mode",
                  on_click=go, args=("infinite",), type="primary")
        if "inf_best" in st.session_state:
            months, paid, number = st.session_state.inf_best
            st.caption(f"Best run: {months} months, {level(paid)} paid out, game {number}."
                       .replace("$", r"\$"))


def top_bar(restart, label="Restart"):
    title, back, again = st.columns([5, 1, 1], vertical_alignment="bottom")
    title.title("Hedge the Barrel")
    back.button("Home", on_click=go, args=("home",))
    again.button(label, on_click=restart)


screen = st.session_state.setdefault("screen", "home")
if screen == "home":
    home()
elif screen == "tutorial":
    names = list(LEVELS)
    if "level" not in st.session_state:     # come back to the level you left
        st.session_state.level = st.session_state.get("last_level", names[0])
    top_bar(LEVELS[st.session_state.level].restart)
    choice = st.radio("Level", names, horizontal=True, key="level",
                      label_visibility="collapsed")
    st.session_state.last_level = choice
    LEVELS[choice].page()
else:
    infinite.running()      # picks a saved run back up after a refresh
    top_bar(infinite.restart, "End run")
    infinite.page()
