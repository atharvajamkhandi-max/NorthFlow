from streamlit.testing.v1 import AppTest


def test_screen_and_custom_rules():
    app = AppTest.from_string("""
import streamlit as st
st.session_state.setdefault("screen_strategy","Model screen")
from database.db import Database
from dashboard.stock_screener import render_stock_screener
db = Database()
render_stock_screener(db,db.get_existing_price_dates()[-1])
""", default_timeout=45).run()
    assert not app.exception
    app.text_input(key="scr_search").set_value("Bank").run()
    assert not app.exception
    next(b for b in app.button if b.label=="Apply rule").click().run()
    assert app.session_state["extra_rules"]
    app.button(key="remove_rule_0").click().run()
    assert not app.exception and not app.session_state["extra_rules"]
