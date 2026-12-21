"""Shared page navigation with stable internal routes."""
import streamlit as st

WORKSPACE = [
    ("Stock desk", "Stock desk", "show_chart"),
    ("Market mood", "Market mood", "pie_chart_outline"),
    ("🏭 Industries Explorer", "Sector directory", "account_tree"),
    ("⚡ Stock Screener", "Stock screener", "filter_alt"),
    ("🎯 Quality Picks & Trade Tracker", "Setups & entries", "track_changes"),
    ("Watchlists", "Watchlists & alerts", "bookmark"),
]
GROUPS = {
    "Market & industry": [
        ("📈 Market Overview", "Market overview", "space_dashboard"),
        ("🌊 Industry Flow", "Industry flow", "waterfall_chart"),
        ("🔄 Rotation Map", "Rotation map", "explore"),
        ("🚀 Emerging Rotations", "Emerging rotations", "moving"),
        ("🎯 Industry Intelligence", "Industry intelligence", "analytics"),
    ],
    "Model research": [
        ("Suggestion history", "Suggestion history", "history"),
        ("Stock desk", "Stock workspace", "show_chart"),
        ("📡 Early Sector Radar (Shadow)", "Early radar · shadow", "radar"),
        ("🔮 Live Forward Validation (Shadow)", "Forward validation · shadow", "science"),
        ("🧠 Historical Decision Memory", "Decision history", "history"),
    ],
    "System": [
        ("🛡️ Data Health", "Data health", "monitor_heart"),
        ("⚙️ Settings & Methodology", "Methodology", "menu_book"),
    ],
}


def set_page(route):
    st.session_state["nav_page"] = route


def render_grouped_navigation():
    current = st.session_state.setdefault("nav_page", WORKSPACE[0][0])

    if not any(route == current for group in [WORKSPACE, *GROUPS.values()] for route, _, _ in group):
        current = WORKSPACE[0][0]
        set_page(current)

    pages = {route: label for route, label, _ in WORKSPACE + GROUPS["Market & industry"]}

    def change_page():
        set_page(st.session_state["sidebar_destination"])

    with st.sidebar:
        st.session_state["sidebar_destination"] = current if current in pages else None
        st.selectbox("Go to page", list(pages), format_func=pages.get, index=None,
                     placeholder="Choose a trading page", key="sidebar_destination", on_change=change_page)
        with st.container(gap=None):
            for route, label, icon in WORKSPACE:
                st.button(label, key=f"navitem_{icon}", icon=f":material/{icon}:",
                          type="primary" if current == route else "tertiary",
                          on_click=set_page, args=(route,), width="stretch")
        with st.popover("Research & tools"):
            for group in ("Model research", "System"):
                st.caption(group)
                for route, label, icon in GROUPS[group]:
                    st.button(label, key=f"tools_{route}", icon=f":material/{icon}:",
                              type="primary" if current == route else "secondary",
                              on_click=set_page, args=(route,))
    return current
