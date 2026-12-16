import pandas as pd
import pytest

from dashboard.components.technical_history import continuous_window, studies


def test_studies_require_full_warmup_and_match_recursive_ema():
    days = pd.bdate_range("2024-01-01", periods=220)
    closes = pd.Series(range(1, 221), index=days, dtype=float)
    values = studies(closes)
    for period in (9, 20, 21, 50, 100, 200):
        line = values[f"EMA {period}"]
        assert line.first_valid_index() == days[period - 1]
        expected = closes.iloc[0]
        for price in closes.iloc[1:]:
            expected += (price - expected) * 2 / (period + 1)
        assert line.iloc[-1] == pytest.approx(expected)
    assert values["RSI 14"].iloc[-1] == 100
    assert values["Signal"].first_valid_index() == days[33]
    assert values["Histogram"].iloc[-1] == pytest.approx(values["MACD"].iloc[-1] - values["Signal"].iloc[-1])


def test_asof_cutoff_and_archive_gap_restart():
    first = pd.bdate_range("2024-01-01", periods=25)
    later = pd.bdate_range("2024-03-01", periods=10)
    frame = pd.DataFrame({"ABC":range(35)}, index=first.append(later))
    assert continuous_window(frame, str(first[-1].date())).index.equals(first)
    observed = continuous_window(frame, str(later[4].date()))
    assert observed.index.equals(later[:5])
    assert studies(observed.ABC)["EMA 9"].isna().all()
