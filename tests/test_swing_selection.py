import pandas as pd
from dashboard.components import picks_tracker_service as picks


def test_selection_keeps_all_qualifiers_in_universe(monkeypatch):
    frame = pd.DataFrame({"symbol": list("ABCDEFGHI"), "rank_score": range(9)})
    monkeypatch.setattr(picks, "structural_candidates", lambda *args: frame)
    result = picks.compute_structural_quality_picks("2026-12-18", "WEEKLY", list("BCDEFGHI"))
    assert result.symbol.tolist() == list("BCDEFGHI")
    assert result["rank"].tolist() == list(range(1, 9))


def test_scan_uses_sustained_liquidity_and_entry_risk():
    day = picks.Database().get_existing_price_dates()[-1]
    rows = picks.quality_scan(day)
    assert rows.symbol.is_unique
    selected = picks.compute_structural_quality_picks(day, "WEEKLY")
    assert len(rows) > 0
    if selected.empty:
        assert not picks.horizon_review(day, "WEEKLY").reason.eq("Qualified").any()
        return
    assert selected.median_cr.ge(10).all()
    assert selected.days_5cr.ge(16).all()
    assert selected.shares.ge(50000).all()
    assert selected.rsi14.between(40,78).all()
    assert ((selected.target_1_price-selected.buy_zone_max) /
            (selected.buy_zone_max-selected.stop_loss_price)).ge(1.8).all()
