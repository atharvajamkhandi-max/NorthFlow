import pandas as pd
from analytics.screen_shadow import outcomes, scorecard


def test_future_high_sessions():
    days = pd.date_range("2026-01-01",periods=21).strftime("%Y-%m-%d")
    highs = pd.DataFrame({"A":[200]+[105]*15+[107]*5,"B":[100]*20+[None]},index=days)
    ledger = pd.DataFrame({"date":[days[0],days[0],days[1]],"symbol":["A","B","A"],"close":100,"screen":"sample"})
    rows = outcomes(ledger,highs)
    assert rows.status20.tolist()==["Complete","Incomplete","Pending"]
    assert round(rows.peak15.iloc[0])==5
    assert scorecard(rows,20).loc["sample","hit7"]==100
    assert scorecard(rows,15).loc["sample","hit7"]==33.33
    assert scorecard(rows,15).loc["sample","hit5"]==66.67


def test_mood_render():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_string("""
from dashboard.components.market_mood import render
from database.db import Database
render(Database().get_existing_price_dates()[-1])
""",default_timeout=60).run()
    assert not app.exception
    assert app.get("iframe")
