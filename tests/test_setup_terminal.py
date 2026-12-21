from streamlit.testing.v1 import AppTest


def test_setup_terminal():
    app=AppTest.from_string("""
from dashboard.components.setup_terminal import render_quality_picks_dashboard
from database.db import Database
db=Database()
render_quality_picks_dashboard(db,db.get_existing_price_dates()[-1])
""",default_timeout=90).run()
    assert not app.exception
    assert app.get("iframe")
