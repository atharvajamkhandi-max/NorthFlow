from streamlit.testing.v1 import AppTest


def test_stock_desk_filtered_session():
    desk = AppTest.from_string("""
from dashboard.components.signal_desk import render_signal_desk
from database.db import Database
render_signal_desk(Database().get_existing_price_dates()[-1])
""", default_timeout=45).run()
    assert not desk.exception
    desk.text_input(key="desk_find").set_value("RELIANCE").run()
    assert not desk.exception
