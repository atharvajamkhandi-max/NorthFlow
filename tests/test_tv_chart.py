"""
Unit tests for TradingView Lightweight Charts™ component data & asset integrity.
"""

from pathlib import Path
import pandas as pd

from database.db import Database
from dashboard.components.tv_chart import (
    _LWC_BUNDLE_PATH,
    _df_to_series_payloads,
    _load_lwc_script_tag,
    load_benchmark_series,
    load_stock_chart_data,
)


def test_lwc_vendored_bundle_present():
    assert _LWC_BUNDLE_PATH.exists(), "Vendored lightweight-charts JS bundle missing"
    assert _LWC_BUNDLE_PATH.stat().st_size > 100_000
    script_tag = _load_lwc_script_tag()
    assert "LightweightCharts" in script_tag
    assert "CandlestickSeries" in script_tag
    assert "createSeriesMarkers" in script_tag


def test_local_db_stock_chart_data_and_payload():
    db = Database()
    dates = db.get_existing_price_dates()
    assert dates, "Expected dates in market_flow.db"
    latest_date = dates[-1]

    df = load_stock_chart_data("INOXINDIA", end_date=latest_date, timeframe="Local DB (~35D)")
    assert not df.empty
    assert list(df["date"]) == sorted(df["date"].tolist())
    assert df["date"].is_unique
    for col in ("open", "high", "low", "close", "ema20", "ema50"):
        assert df[col].notnull().all()

    payload = _df_to_series_payloads(df)
    assert len(payload["candles"]) == len(df)
    assert len(payload["volumes"]) == len(df)
    assert len(payload["ema20"]) == len(df)
    assert latest_date in payload["meta"]


def test_benchmark_series_load():
    db = Database()
    dates = db.get_existing_price_dates()
    df_bm = load_benchmark_series(dates[0], dates[-1])
    assert not df_bm.empty
    assert df_bm["close"].notnull().all()
