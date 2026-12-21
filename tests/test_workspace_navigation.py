from dashboard.components.navigation import GROUPS, LEGACY


def test_merged_navigation_has_unique_destinations():
    routes = [route for items in GROUPS.values() for route, _, _ in items]
    assert len(routes) == len(set(routes)) == 12
    assert all(target in routes for target, _, _ in LEGACY.values())
    assert not set(routes).intersection(LEGACY)


def test_switch_workspace_and_restore_previous_page():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_string("""
from dashboard.components.navigation import render_grouped_navigation
import streamlit as st
st.text(render_grouped_navigation())
""").run()
    assert app.text[0].value == "Stock desk"
    app.segmented_control[0].set_value("Market").run()
    next(b for b in app.button if b.label == "Rotation radar").click().run()
    radar = app.text[0].value
    app.segmented_control[0].set_value("Research").run()
    assert app.text[0].value == "Suggestion history"
    app.segmented_control[0].set_value("Market").run()
    assert app.text[0].value == radar
    assert not app.exception
