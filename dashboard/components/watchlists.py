"""Personal watchlists are stored in the visitor's browser. Prices use the selected NSE session."""
from contextlib import closing
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from database.db import Database
from dashboard.components.theme import get_theme_mode
from dashboard.components.topbar import render_topbar
from dashboard.components.delivery import with_reported_delivery


@st.cache_data(ttl=300, max_entries=8)
def quotes(end):
    with closing(Database().get_connection()) as conn:
        rows = pd.read_sql_query("""
            SELECT s.symbol, s.company_name, d.date, d.series, d.volume, d.close, d.delivery_percentage,
                   m.return_1d, m.volume_ratio
            FROM stocks s LEFT JOIN daily_prices d ON d.symbol=s.symbol AND d.date=?
            LEFT JOIN stock_metrics m ON m.symbol=s.symbol AND m.date=?
            WHERE s.active=1 ORDER BY s.symbol
        """, conn, params=[end, end])
    return with_reported_delivery(rows).drop(columns=["date","series","volume"]).drop_duplicates("symbol").set_index("symbol").to_json(orient="index")


def render_watchlists(end):
    render_topbar(end, page_title="Watchlists & alerts")
    st.caption("Personal lists are saved in this browser. Price levels are checked against the selected session’s closing price when you open this page.")
    assets = Path(__file__).resolve().parents[1] / "assets"
    page = (assets / "watchlists.html").read_text(encoding="utf-8")
    page = page.replace("/*STORE*/", (assets / "company_mark.js").read_text(encoding="utf-8") + "\n" + (assets / "watch_store.js").read_text(encoding="utf-8"))
    page = page.replace("/*QUOTES*/",quotes(end).replace("<","\\u003c")).replace("/*MODE*/",json.dumps(get_theme_mode()))
    st.iframe(page,height=570)
