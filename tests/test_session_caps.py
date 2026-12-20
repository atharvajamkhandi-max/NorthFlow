from analytics.session_caps import session_caps
from dashboard.components.universe_service import CAP_BANDS, resolve_user_universe


def test_december_large_cap_filter_uses_exchange_values():
    date = "2026-12-18"
    caps = session_caps(date)
    assert 17000 < caps["AADHARHFC"] < 18000
    band = next(label for label, bounds in CAP_BANDS.items() if bounds == (50000, None))
    symbols = resolve_user_universe(date, True, 0, 0, band)["eligible_symbols"]
    assert "BAJAJHLDNG" in symbols and "AADHARHFC" not in symbols
    assert caps.reindex(sorted(symbols)).ge(50000).all()
