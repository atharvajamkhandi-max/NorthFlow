"""Shared page navigation with stable internal routes."""
import streamlit as st

WORKSPACE = [
    ("Stock desk", "Stock desk", "show_chart"),
    ("⚡ Stock Screener", "Stock screener", "filter_alt"),
    ("🎯 Quality Picks & Trade Tracker", "Setups & entries", "track_changes"),
    ("Watchlists", "Watchlists & alerts", "bookmark"),
]
GROUPS = {
    "Market & industry": [
        ("Market mood", "Market mood", "pie_chart_outline"),
        ("🏭 Industries Explorer", "Sector directory", "account_tree"),
        ("📈 Market Overview", "Market overview", "space_dashboard"),
        ("🌊 Industry Flow", "Industry flow", "waterfall_chart"),
        ("🔄 Rotation Map", "Rotation map", "explore"),
        ("🚀 Emerging Rotations", "Emerging rotations", "moving"),
        ("🎯 Industry Intelligence", "Industry intelligence", "analytics"),
    ],
    "Model research": [
        ("Suggestion history", "Suggestion history", "history"),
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

    def links(items):
        with st.container(gap=None):
            for route, label, icon in items:
                st.button(label, key=f"navitem_{icon}_{route}", icon=f":material/{icon}:",
                          type="primary" if current == route else "tertiary",
                          on_click=set_page, args=(route,), width="stretch")

    with st.sidebar:
        links(WORKSPACE)
        with st.container(gap="small"):
            with st.expander("Market & industry"):
                links(GROUPS["Market & industry"])
            with st.expander("Research & tools"):
                for group in ("Model research", "System"):
                    st.caption(group)
                    links(GROUPS[group])
    return current
