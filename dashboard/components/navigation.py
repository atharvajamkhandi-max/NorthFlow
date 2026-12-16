"""Shared page navigation with stable internal routes."""
import streamlit as st

WORKSPACE = [
    ("Stock desk", "Stock desk", "show_chart"),
    ("🏭 Industries Explorer", "Sector directory", "account_tree"),
    ("⚡ Stock Screener", "Stock screener", "filter_alt"),
    ("🎯 Quality Picks & Trade Tracker", "Setups & entries", "track_changes"),
    ("🕯️ Chart Terminal", "Chart terminal", "candlestick_chart"),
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

    def buttons(items):
        for route, label, icon in items:
            st.button(label, key=f"nav_{route}", icon=f":material/{icon}:",
                      type="primary" if current == route else "secondary",
                      use_container_width=True, on_click=set_page, args=(route,))

    with st.sidebar:
        buttons(WORKSPACE)
        for title, items in GROUPS.items():
            with st.expander(title, expanded=current in {r for r, _, _ in items}):
                buttons(items)
        from dashboard.components.theme import get_theme_mode, set_theme_mode
        light = get_theme_mode() == "light"
        st.button("Carbon mode" if light else "Light mode", key="desk_theme",
                  on_click=set_theme_mode, args=("dark" if light else "light",))
    return current
