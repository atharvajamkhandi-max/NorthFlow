from io import BytesIO

import pandas as pd
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from dashboard.components.excel_export import excel_bytes


def test_filtered_workbook_preserves_numbers_and_literal_text():
    data = pd.DataFrame({"Sector": ["A", "=name"], "Strength": [3.5, 8.25]})
    sheet = load_workbook(BytesIO(excel_bytes(data))).active
    assert list(sheet.values) == [("Sector", "Strength"), ("A", 3.5), ("=name", 8.25)]
    assert sheet["A3"].data_type == "s" and sheet.freeze_panes == "A2"


def test_directory_is_paged_and_opens_selected_sector():
    app = AppTest.from_string("""
import streamlit as st
import pandas as pd
from dashboard.components.sector_directory import render_directory
rows = [dict(sector=f"Sector {i}", Rank=i+1, stock_count=12, flow_state="LEADING",
             strength_score=50.0, avg_return_5d=2.0) for i in range(10)]
render_directory(pd.DataFrame(rows))
""").run()
    assert not app.exception and len(app.button) == 8
    app.selectbox[0].set_value(1).run()
    assert len(app.button) == 2
    app.button[0].click().run()
    assert app.session_state["explorer_active_sector"] == "Sector 8"

def test_market_directory_session():
    app = AppTest.from_string("""
from dashboard.industries_explorer import render_industries_explorer
from dashboard.components.theme import apply_terminal_theme
from database.db import Database
apply_terminal_theme()
db = Database()
render_industries_explorer(db, db.get_existing_price_dates()[-1])
""", default_timeout=35).run()
    assert not app.exception
    assert len([b for b in app.button if b.label.startswith("Explore")]) == 8
    app.text_input(key="sector_dir_search").set_value("RELIANCE").run()
    assert not app.exception
