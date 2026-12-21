"""
Main Streamlit Application Entrypoint.
NORTHFLOW — Indian Market Intelligence Terminal.
Professional Quantitative Trading & Research Platform.
Production Architecture: MODEL_V3.2_FROZEN (Active & Frozen).
Coverage Universe: 3,363 Equities & SMEs (Active Market Universe).
Phase 71.3: Institutional Light Theme Polish & Grouped Sidebar Navigation Rail.
"""

import logging
import sqlite3
import sys
from pathlib import Path
import streamlit as st

# Setup page config
st.set_page_config(
    page_title="NORTHFLOW | Indian Market Intelligence",
    page_icon="↗",
    layout="wide",
    initial_sidebar_state="auto"
)

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from database.db import Database, dashboard_snapshot
from database.dashboard_snapshot import published_snapshot
from dashboard.components.theme import apply_terminal_theme
from dashboard.components.branding import render_northflow_sidebar_header, render_northflow_trust_footer
from dashboard.components.global_state import (
    init_global_state,
    render_global_hierarchy_selector,
    render_market_universe_selector,
    get_hierarchy_metadata
)
from dashboard.components.universe_service import get_current_universe_context, render_universe_status_chip
from dashboard.components.trading_calendar import render_trading_session_calendar
from dashboard.components.navigation import render_grouped_navigation

from dashboard.overview import render_overview
from dashboard.industry_flow import render_industry_flow
from dashboard.emerging import render_emerging
from dashboard.rotation import render_rotation_map
from dashboard.industries_explorer import render_industries_explorer
from dashboard.industry_detail import render_industry_detail
from dashboard.phase13_intelligence_terminal import render_phase13_intelligence_terminal
from dashboard.stock_screener import render_stock_screener
from dashboard.data_quality import render_data_quality
from dashboard.settings_view import render_settings_view

@st.cache_resource(ttl=120, show_spinner=False)
def cached_published_snapshot():
    return published_snapshot()


def main():
    dashboard_snapshot.set(None)
    # Initialize global state & inject NorthFlow theme
    init_global_state()
    apply_terminal_theme()

    render_northflow_sidebar_header()
    page = render_grouped_navigation()
    db = Database()
    try:
        dates = db.get_existing_price_dates()
    except sqlite3.DatabaseError:
        logging.exception("Could not read deployed market database")
        try:
            dashboard_snapshot.set(cached_published_snapshot())
            db = Database()
            dates = db.get_existing_price_dates()
        except Exception:
            logging.exception("Could not load published market database")
            st.error("End-of-day data is temporarily unavailable.")
            return
    if not dates:
        st.warning("No end-of-day sessions are available.")
        return

    from dashboard.components.universe_service import CAP_BANDS
    with st.sidebar.expander("Stock filters"):
        st.selectbox("Market cap", list(CAP_BANDS), key="global_market_cap",
                         help="Baseline market capitalization in ₹ crore. Applies alongside the classification filters.")
        from dashboard.components.universe_service import render_classification_filters
        render_classification_filters()
    with st.sidebar.expander("Session & universe"):
        selected_date = render_trading_session_calendar(db)
        render_global_hierarchy_selector()
        render_market_universe_selector(selected_date)

    from dashboard.components.theme import get_theme_mode, set_theme_mode
    light = get_theme_mode() == "light"
    st.sidebar.button("Carbon mode" if light else "Light mode", key="desk_theme",
                      on_click=set_theme_mode, args=("dark" if light else "light",))

    # Route page
    if page == "Market mood":
        from dashboard.components.market_mood import render
        render(selected_date)
    elif page == "Suggestion history":
        from dashboard.components.split_screen import shadow_panel
        st.subheader("Suggestion history")
        shadow_panel(selected_date)
    elif page == "Stock desk":
        from dashboard.components.signal_desk import render_signal_desk
        full_screen = st.session_state.get("desk_full_screen", False)
        focus_style = """
            [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
            [data-testid="stHeader"] {display:none!important}
            [data-testid="stMain"] {width:100%!important;margin:0!important}
            .stMainBlockContainer.block-container {padding-top:.5rem!important}
        """ if full_screen else ""
        st.html("""<style>
            .stMainBlockContainer.block-container {max-width:none!important;padding:2.4rem clamp(8px,1vw,18px) .5rem!important}
            [data-testid="stHeader"] {height:2.2rem!important}
            .st-key-desk_heading {align-items:center!important;gap:.5rem 1.4rem!important}
            .desk-heading strong{font:650 17px system-ui;letter-spacing:-.4px}
            .desk-heading small{display:block;font-size:11px;color:var(--nf-muted)}
            .breadth,.desk-widgets,.desk-widgets>div,.nf-tape{display:flex;align-items:center;gap:7px}
            .breadth{flex-wrap:wrap;font-size:12px;font-variant-numeric:tabular-nums}
            .breadth>div,.desk-widgets>div{padding:6px 9px;background:var(--nf-panel);border:1px solid var(--nf-rule);border-radius:12px}
            .breadth b{font-size:16px;margin-right:4px}
            .advance span,.desk-widgets .up,.nf-tape .up{color:var(--nf-up)}
            .advance em,.desk-widgets .down,.nf-tape .down{color:var(--nf-down)}
            .advance em,.nf-tape em{font-style:normal}
            .split{background:var(--nf-down);height:5px;border-radius:6px;overflow:hidden;margin-top:4px}
            .split i{display:block;height:100%;background:var(--nf-up)}
            .nf-tape{overflow:auto;white-space:nowrap;font-size:11px;color:var(--nf-muted);gap:24px;margin-bottom:8px}
            .nf-tape b{color:var(--nf-ink)}
            .desk-widgets{flex-wrap:wrap;font-size:13px}
            .desk-widgets>div{min-height:72px;flex-wrap:wrap}
            .desk-widgets>div:last-child{flex:1 1 230px;gap:5px 20px}
            .desk-widgets small{font-size:11px;color:var(--nf-muted);width:100%}
            .health-ring{display:grid;place-items:center;border-radius:50%;width:52px;height:52px;background:radial-gradient(closest-side,var(--nf-panel) 78%,transparent 80%),conic-gradient(var(--nf-up) var(--share),var(--nf-rule) 0)}
            .st-key-stock_workspace iframe {display:block;width:100%;height:max(608px,calc(100dvh - 300px))!important}
            @media(max-width:680px){.st-key-desk_heading {gap:.25rem .8rem!important}.st-key-stock_workspace iframe{height:720px!important}}
        """ + focus_style + "</style>")
        render_signal_desk(selected_date)
    elif page == "Watchlists":
        from dashboard.components.watchlists import render_watchlists
        render_watchlists(selected_date)
    elif page == "🕯️ Chart Terminal":
        from dashboard.chart_terminal import render_chart_terminal
        render_chart_terminal(db, selected_date)
    elif page == "🎯 Quality Picks & Trade Tracker":
        from dashboard.components.picks_tracker_service import render_quality_picks_dashboard
        render_quality_picks_dashboard(db, selected_date)
    elif page == "🎯 Industry Intelligence":
        render_phase13_intelligence_terminal(db, selected_date)
    elif page == "🔮 Live Forward Validation (Shadow)":
        from dashboard.live_forward_validation_ui import render_live_forward_validation_ui
        render_live_forward_validation_ui(selected_date)
    elif page == "📡 Early Sector Radar (Shadow)":
        from dashboard.components.early_radar_shadow_service import render_early_sector_radar_ui
        render_early_sector_radar_ui(selected_date)
    elif page == "🧠 Historical Decision Memory":
        from dashboard.decision_memory import render_decision_memory_ui
        render_decision_memory_ui(db, selected_date)
    elif page == "📈 Market Overview":
        render_overview(db, selected_date)
    elif page == "🌊 Industry Flow":
        render_industry_flow(db, selected_date)
    elif page == "🚀 Emerging Rotations":
        render_emerging(db, selected_date)
    elif page == "🔄 Rotation Map":
        render_rotation_map(db, selected_date)
    elif page == "🏭 Industries Explorer":
        render_industries_explorer(db, selected_date)
    elif page == "⚡ Stock Screener":
        render_stock_screener(db, selected_date)
    elif page == "🛡️ Data Health":
        render_data_quality(db)
    elif page == "⚙️ Settings & Methodology":
        render_settings_view(db)

    # NorthFlow Trust Footer
    render_northflow_trust_footer()

if __name__ == "__main__":
    main()
