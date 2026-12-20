import pandas as pd
from dashboard.components import picks_tracker_service as picks


def test_selection_keeps_all_qualifiers_in_universe(monkeypatch):
    frame = pd.DataFrame({"symbol": list("ABCDEFGHI"), "rank_score": range(9)})
    monkeypatch.setattr(picks, "structural_candidates", lambda *args: frame)
    result = picks.compute_structural_quality_picks("2026-12-18", "WEEKLY", list("BCDEFGHI"))
    assert result.symbol.tolist() == list("BCDEFGHI")
    assert result["rank"].tolist() == list(range(1, 9))


def test_seven_session_average_includes_spikes_and_strict_boundary():
    bars = pd.DataFrame({"date": range(7), "symbol":"ABC", "volume":40000,
                         "turnover":[0]*6+[70000000]})
    means = picks.seven_day_means(bars)
    assert means.loc["ABC","avg_cr"] == 1
    assert means.loc["ABC","shares"] == 40000
    bars.loc[6,"turnover"] += 1
    assert picks.seven_day_means(bars).loc["ABC","avg_cr"] > 1
    assert pd.isna(picks.seven_day_means(bars.iloc[:-1]).loc["ABC","avg_cr"])
