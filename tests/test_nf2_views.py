"""North Flow 2 view data contract."""

import sqlite3

import pandas as pd

from northflow2.insights import display_rows, ipo_base, sector_history


def test_session_history_rejects_stale_scores():
    with sqlite3.connect(":memory:") as db:
        db.execute("create table daily_prices(date text)")
        days = pd.bdate_range("2026-02-01", periods=13).strftime("%Y-%m-%d").tolist()
        db.executemany("insert into daily_prices values (?)", [(d,) for d in days * 2])

        def score(day):
            data = pd.DataFrame(
                {"macro_sector": ["Health"], "current_strength": [62.1]}
            )
            return data, {"selected_date": days[-1] if day == days[4] else day}

        scores = sector_history(db, days[-2], score)
        assert list(scores) == days[2:-1]
        assert scores[days[4]] == {}
        assert scores[days[3]] == {"HEALTH": 62.1}


def test_constituents_only_fill_missing_display_labels():
    with sqlite3.connect(":memory:") as db:
        db.execute(
            "create table stock_classification_master_v3(symbol,sector,industry)"
        )
        db.execute(
            "insert into stock_classification_master_v3 values ('A','Retail','Stores')"
        )
        rows = [
            {"symbol": "A", "macro_sector": "Unclassified", "industry": "Clothing"},
            {"symbol": "B", "macro_sector": "Unclassified"},
        ]
        result = display_rows(db, rows)
        assert result[0] == {
            "symbol": "A",
            "macro_sector": "Retail",
            "industry": "Clothing",
        }
        assert result[1]["macro_sector"] == "Unclassified"


def test_ipo_base_and_launchpad_use_completed_prior_bars():
    days = pd.bdate_range("2026-02-02", periods=18).strftime("%Y-%m-%d").tolist()
    bars = pd.DataFrame(
        dict(date=days, open=100.0, high=102.0, low=98.0, close=101.0, volume=50000)
    )
    assert ipo_base(bars, days[-1], days[0]) == "In base"
    assert ipo_base(bars, days[-1], None) is None
    assert ipo_base(bars.tail(7), days[-1], days[-7]) is None
    assert ipo_base(bars, days[-1], "2020-01-01") is None
    assert ipo_base(bars, days[-2], days[0]) is None
    bars.loc[17, ["high", "close"]] = [130.0, 108.0]
    assert ipo_base(bars, days[-1], days[0]) == "IPO Launchpad"
    bars.loc[10, "low"] = 80.0
    assert ipo_base(bars, days[-1], days[0]) is None
