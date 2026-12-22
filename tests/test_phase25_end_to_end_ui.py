"""
End-to-End Forensic UI & Reachability Test for Early Sector Radar.
Verifies server HTTP response, sidebar routing, and data generation.
Phase 65B: Early Sector Radar is streamlined into dedicated sidebar navigation.
"""

import urllib.request
import pytest
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

def test_streamlit_server_is_live_and_responding():
    """Verify Streamlit server on port 8501 is running and returns HTTP 200."""
    url = "http://localhost:8501"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=5) as response:
        assert response.status == 200
        html = response.read().decode('utf-8')
        assert "Streamlit" in html or "FLOW" in html or len(html) > 500

def test_app_py_contains_top_level_radar_navigation():
    """The legacy radar route must open Early accumulation in Rotation radar."""
    from dashboard.components.navigation import GROUPS, LEGACY
    route, key, section = LEGACY["📡 Early Sector Radar (Shadow)"]
    assert (route, "Rotation radar", "radar") in GROUPS["Market"]
    app = (BASE_DIR/"app.py").read_text(encoding="utf8")
    emerging = (BASE_DIR/"dashboard/emerging.py").read_text(encoding="utf8")
    assert route in app and "render_emerging(db, selected_date)" in app
    assert key in emerging and section in emerging
    assert "render_early_sector_radar_ui(selected_date, section=section)" in emerging

def test_phase13_terminal_contains_simplified_core_tabs():
    """Ensure all original views and the merged rankings remain reachable."""
    import ast
    content=(BASE_DIR/"dashboard/phase13_intelligence_terminal.py").read_text(encoding="utf8")
    pages=next(ast.literal_eval(node.value) for node in ast.walk(ast.parse(content))
               if isinstance(node,ast.Assign) and any(getattr(t,"id","")=="pages" for t in node.targets))
    assert pages == ["Signals","Flow rankings","Group profile","Compare groups","Methodology"]
    assert "render_group_profile(profile)" in content
    assert "render_flow_rankings(db, selected_date, df_agg, u_ctx)" in content
    assert "Cross-Sectional Comparison Radar" in content
    assert "Multi-Segment Conglomerates" not in content

def test_emerging_page_contains_radar_block():
    """Verify emerging.py has the Early Sector Radar precursor block."""
    emg_file = BASE_DIR / "dashboard" / "emerging.py"
    content = emg_file.read_text(encoding="utf-8")
    assert "render_early_sector_radar_ui" in content

def test_radar_service_produces_non_empty_top10_for_latest_date(historical_session):
    """Verify Early Radar service produces valid non-empty Top 10 for a retained historical session."""
    from dashboard.components.early_radar_shadow_service import (
        load_point_in_time_industry_history,
        compute_early_radar_scores_point_in_time
    )
    df_hist = load_point_in_time_industry_history(historical_session)
    assert not df_hist.empty
    df_scored = compute_early_radar_scores_point_in_time(df_hist)
    df_today = df_scored[df_scored['date'] == pd.to_datetime(historical_session)]
    assert len(df_today) >= 10
    assert "early_radar_score" in df_today.columns
    assert "alert_level" in df_today.columns
