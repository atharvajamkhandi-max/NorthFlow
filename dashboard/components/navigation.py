"""Shared page navigation with stable internal routes."""
import streamlit as st

WORKSPACE = [
    ("Stock desk", "Stock desk", "show_chart"),
    ("⚡ Stock Screener", "Stock screener", "filter_alt"),
    ("🎯 Quality Picks & Trade Tracker", "Setups & entries", "track_changes"),
    ("Watchlists", "Watchlists & alerts", "bookmark"),
]
GROUPS = {
    "Trade": WORKSPACE,
    "Market": [
        ("Market mood", "Market mood", "pie_chart_outline"),
        ("🏭 Industries Explorer", "Sector directory", "account_tree"),
        ("🎯 Industry Intelligence", "Industry intelligence", "analytics"),
        ("🚀 Emerging Rotations", "Rotation radar", "radar"),
        ("🔄 Rotation Map", "Rotation map", "explore"),
    ],
    "Research": [
        ("Suggestion history", "Strategy performance", "history"),
        ("Model performance", "Model performance", "science"),
        ("Settings & system", "Settings & system", "settings"),
    ],
}

# Restore existing sessions at the corresponding merged view.
LEGACY = {
    "📡 Early Sector Radar (Shadow)": ("🚀 Emerging Rotations", "rotation_panel", "Early accumulation"),
    "🔮 Live Forward Validation (Shadow)": ("Model performance", "model_panel", "Forward validation"),
    "🧠 Historical Decision Memory": ("Model performance", "model_panel", "Decision history"),
    "🛡️ Data Health": ("Settings & system", "system_panel", "Data health"),
    "⚙️ Settings & Methodology": ("Settings & system", "system_panel", "Methodology"),
}


def set_page(route):
    st.session_state["nav_page"] = route


def _switch_group():
    group = st.session_state["workspace_tabs"]
    if group:
        set_page(st.session_state.get("last_" + group, GROUPS[group][0][0]))


def render_grouped_navigation():
    current = st.session_state.get("nav_page", WORKSPACE[0][0])
    if current in LEGACY:
        current, key, view = LEGACY[current]
        st.session_state[key] = view
    owners = {route: group for group, items in GROUPS.items() for route, _, _ in items}
    if current not in owners:
        current = WORKSPACE[0][0]
    set_page(current)
    group = owners[current]
    st.session_state["last_" + group] = current
    if st.session_state.get("workspace_tabs") != group:
        st.session_state["workspace_tabs"] = group
    with st.sidebar:
        st.segmented_control("Workspace", list(GROUPS), key="workspace_tabs",
                             on_change=_switch_group, label_visibility="collapsed", width="stretch")
        with st.container(gap=None):
            for route, label, icon in GROUPS[group]:
                st.button(label, key=f"navitem_{icon}_{route}", icon=f":material/{icon}:",
                          type="primary" if current == route else "tertiary",
                          on_click=set_page, args=(route,), width="stretch")
    return current
