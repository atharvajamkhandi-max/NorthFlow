"""Shared page title, trading session and appearance control."""
from datetime import date
import streamlit as st

from dashboard.components.theme import get_theme_mode, set_theme_mode


def render_topbar(latest_date: str, page_title: str = "Market overview"):
    try:
        formatted = date.fromisoformat(str(latest_date)).strftime("%d %b %Y")
    except ValueError:
        formatted = str(latest_date)
    title, session, appearance = st.columns([5, 2, 1], vertical_alignment="center")
    title.subheader(page_title)
    session.caption(formatted)
    dark = get_theme_mode() == "dark"
    appearance.button("Light" if dark else "Dark", key=f"theme_{page_title}",
                      icon=":material/light_mode:" if dark else ":material/dark_mode:",
                      on_click=set_theme_mode, args=("light" if dark else "dark",))
