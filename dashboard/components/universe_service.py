"""
dashboard/components/universe_service.py
NorthFlow Point-in-Time User Market Universe Filtering Service.
Provides verified, zero-lookahead universe filtering for analytical views.
Enforces strict separation: Analytical View Filter vs Frozen Production Model.
"""

import streamlit as st
import pandas as pd
from typing import Dict, Any, Set, Tuple, List, Optional
from database.db import Database

CAP_BANDS = {
    "All market caps": (None, None),
    "Below ₹500 Cr": (0, 500),
    "₹500 to <₹5,000 Cr": (500, 5000),
    "₹5,000 to <₹20,000 Cr": (5000, 20000),
    "₹20,000 to <₹50,000 Cr": (20000, 50000),
    "₹50,000 Cr and above": (50000, None),
}

def cap_filter(key):
    mode = st.selectbox("Market cap", [*CAP_BANDS, "Custom range"], key=key)
    if mode != "Custom range":
        return mode
    state = st.session_state
    low, high, bar = (key + suffix for suffix in ("_low", "_high", "_bar"))
    stops = (0, 500, 1000, 2500, 5000, 10000, 20000, 25000, 50000, 75000,
             100000, 200000, 500000, 1000000, 2500000, "No limit")

    initial = state.pop(bar + "_reset", (0, "No limit"))
    if state.pop(bar + "_changed", False):
        state.pop(bar, None)

    def slide():
        a, b = state[bar]
        state[low] = float(a) if a != "No limit" else float(stops[-2])
        state[high] = float(b) if b != "No limit" else None

    def resize(changed):
        a, b = state[low], state[high]
        if b is not None and b < a:
            if changed == low:
                state[high] = b = a
            else:
                state[low] = a = b
        state[bar + "_changed"] = True
        state[bar + "_reset"] = (max(x for x in stops[:-1] if x <= a),
                      next((x for x in stops[:-1] if b is not None and x >= b), "No limit"))

    st.select_slider("Range · ₹ crore", stops, value=initial, key=bar,
                     format_func=lambda x: x if isinstance(x, str) else f"{x:,}", on_change=slide)
    st.number_input("Minimum (₹ Cr)", min_value=0.0, key=low, on_change=resize, args=(low,))
    st.number_input("Maximum (₹ Cr)", min_value=0.0, value=None, placeholder="No limit",
                    key=high, on_change=resize, args=(high,))
    return selected_cap(key)


def selected_cap(key):
    state = st.session_state
    mode = state.get(key, "All market caps")
    if mode != "Custom range":
        return mode
    a, b = state.get(key+"_low", 0), state.get(key+"_high")
    return (a, b) if a or b is not None else "All market caps"


def cap_mask(caps, band):
    custom = isinstance(band, tuple)
    lower, upper = band if custom else CAP_BANDS[band]
    valid = caps.gt(0) & caps.ge(lower or 0)
    if upper is not None:
        valid &= caps.le(upper) if custom else caps.lt(upper)
    return valid


CLASSIFICATIONS = {"macro_sector": "Macro sector", "industry": "Major industry", "basic_industry": "Subindustry"}

@st.cache_data(max_entries=4, ttl=300, show_spinner=False)
def classification_paths():
    with Database().get_connection() as conn:
        return pd.read_sql("SELECT DISTINCT macro_sector, industry, basic_industry FROM stocks WHERE active=1", conn)

def render_classification_filters():
    paths = classification_paths()
    for column, label in CLASSIFICATIONS.items():
        options = sorted(value for value in paths[column].dropna().unique() if value.strip())
        key = f"class_filter_{column}"
        previous = st.session_state.get(key, [])
        valid = [value for value in previous if value in options]
        if previous != valid:
            st.session_state[key] = valid
        selected = st.multiselect(label, options, key=key, placeholder=f"All {label.lower()} groups")
        if selected:
            paths = paths[paths[column].isin(selected)]

# Standard Universe Presets
UNIVERSE_PRESETS = {
    "all": {
        "label": "All Equities (Universal)",
        "short_label": "ALL EQUITIES",
        "include_sme": True,
        "min_mcap_cr": 0.0,
        "min_turnover_lakhs": 0.0,
        "description": "All 3,028 listed equities and SME platform securities"
    },
    "no_sme": {
        "label": "Exclude SME Platform",
        "short_label": "SME OFF",
        "include_sme": False,
        "min_mcap_cr": 0.0,
        "min_turnover_lakhs": 0.0,
        "description": "Excludes SME series (SM/ST), mainboard equities only"
    },
    "mcap_100": {
        "label": "Market Cap ≥ ₹100 Cr",
        "short_label": "≥ ₹100 Cr",
        "include_sme": False,
        "min_mcap_cr": 100.0,
        "min_turnover_lakhs": 0.0,
        "description": "Companies with market capitalization ≥ ₹100 Cr"
    },
    "mcap_200": {
        "label": "Market Cap ≥ ₹200 Cr",
        "short_label": "≥ ₹200 Cr",
        "include_sme": False,
        "min_mcap_cr": 200.0,
        "min_turnover_lakhs": 0.0,
        "description": "Companies with market capitalization ≥ ₹200 Cr"
    },
    "mcap_300": {
        "label": "Market Cap ≥ ₹300 Cr",
        "short_label": "≥ ₹300 Cr",
        "include_sme": False,
        "min_mcap_cr": 300.0,
        "min_turnover_lakhs": 0.0,
        "description": "Companies with market capitalization ≥ ₹300 Cr"
    },
    "mcap_500": {
        "label": "Market Cap ≥ ₹500 Cr (Micro-Cap+)",
        "short_label": "≥ ₹500 Cr",
        "include_sme": False,
        "min_mcap_cr": 500.0,
        "min_turnover_lakhs": 0.0,
        "description": "Companies with market capitalization ≥ ₹500 Cr (SME excluded)"
    },
    "mcap_750": {
        "label": "Market Cap ≥ ₹750 Cr",
        "short_label": "≥ ₹750 Cr",
        "include_sme": False,
        "min_mcap_cr": 750.0,
        "min_turnover_lakhs": 0.0,
        "description": "Companies with market capitalization ≥ ₹750 Cr"
    },
    "mcap_1000": {
        "label": "Market Cap ≥ ₹1,000 Cr (Small-Cap+)",
        "short_label": "≥ ₹1,000 Cr",
        "include_sme": False,
        "min_mcap_cr": 1000.0,
        "min_turnover_lakhs": 0.0,
        "description": "Institutional core universe: Market Cap ≥ ₹1,000 Cr"
    },
    "mcap_2500": {
        "label": "Market Cap ≥ ₹2,500 Cr",
        "short_label": "≥ ₹2,500 Cr",
        "include_sme": False,
        "min_mcap_cr": 2500.0,
        "min_turnover_lakhs": 0.0,
        "description": "Established small/mid-caps ≥ ₹2,500 Cr"
    },
    "mcap_5000": {
        "label": "Market Cap ≥ ₹5,000 Cr (Mid-Cap+)",
        "short_label": "≥ ₹5,000 Cr",
        "include_sme": False,
        "min_mcap_cr": 5000.0,
        "min_turnover_lakhs": 0.0,
        "description": "Established leaders: Market Cap ≥ ₹5,000 Cr"
    },
    "mcap_10000": {
        "label": "Market Cap ≥ ₹10,000 Cr",
        "short_label": "≥ ₹10,000 Cr",
        "include_sme": False,
        "min_mcap_cr": 10000.0,
        "min_turnover_lakhs": 0.0,
        "description": "Prominent mid/large-caps ≥ ₹10,000 Cr"
    },
    "mcap_20000": {
        "label": "Market Cap ≥ ₹20,000 Cr (Large-Cap)",
        "short_label": "≥ ₹20,000 Cr",
        "include_sme": False,
        "min_mcap_cr": 20000.0,
        "min_turnover_lakhs": 0.0,
        "description": "Large-cap bluechips ≥ ₹20,000 Cr"
    },
    "mcap_50000": {
        "label": "Market Cap ≥ ₹50,000 Cr (Mega-Cap)",
        "short_label": "≥ ₹50,000 Cr",
        "include_sme": False,
        "min_mcap_cr": 50000.0,
        "min_turnover_lakhs": 0.0,
        "description": "Mega-cap leaders ≥ ₹50,000 Cr"
    },
    "liquid_1cr": {
        "label": "Liquid Only (≥ ₹1 Cr/day)",
        "short_label": "≥ ₹1 Cr/day",
        "include_sme": False,
        "min_mcap_cr": 0.0,
        "min_turnover_lakhs": 100.0,
        "description": "20D Average daily turnover ≥ ₹1.00 Crore"
    },
    "liquid_5cr": {
        "label": "Highly Liquid (≥ ₹5 Cr/day)",
        "short_label": "≥ ₹5 Cr/day",
        "include_sme": False,
        "min_mcap_cr": 0.0,
        "min_turnover_lakhs": 500.0,
        "description": "20D Average daily turnover ≥ ₹5.00 Crores"
    },
    "custom": {
        "label": "Custom Filter",
        "short_label": "CUSTOM",
        "include_sme": True,
        "min_mcap_cr": 0.0,
        "min_turnover_lakhs": 0.0,
        "description": "User-defined Market Cap & Liquidity parameters"
    }
}

@st.cache_data(max_entries=4, ttl=300)
def resolve_user_universe(
    selected_date: str,
    include_sme: bool,
    min_mcap_cr: float,
    min_turnover_lakhs: float,
    cap_band: str | tuple = "All market caps",
    classifications: tuple = (),
) -> Dict[str, Any]:
    """
    Queries and resolves eligible stock symbols based on point-in-time constraints.
    Zero look-ahead: uses stock_metrics and classification master available at selected_date.
    """
    db = Database()
    conn = db.get_connection()

    sql = f"""
    SELECT 
        s.symbol,
        s.company_name,
        s.series,
        s.sme_status,
        s.macro_sector,
        s.industry,
        s.basic_industry,
        scm.market_cap as market_cap_cr,
        COALESCE(scm.index_membership, 'NSE BROAD MARKET (EQ)') as index_membership,
        COALESCE(m.avg_turnover_20d, 0.0) as avg_turnover_20d,
        COALESCE(m.avg_volume_20d, 0.0) as avg_volume_20d
    FROM stocks s
    LEFT JOIN stock_classification_master_v3 scm ON s.symbol = scm.symbol
    LEFT JOIN stock_metrics m ON s.symbol = m.symbol AND m.date = ?
    WHERE s.active = 1;
    """
    df = pd.read_sql(sql, conn, params=[selected_date])

    if df.empty:
        # Fallback to latest available date if specific date is missing metrics
        latest_date = pd.read_sql("SELECT MAX(date) FROM stock_metrics", conn).iloc[0, 0]
        if latest_date and latest_date != selected_date:
            df = pd.read_sql(sql, conn, params=[latest_date])

    total_universe_count = len(df)
    if df.empty:
        return {
            "eligible_symbols": set(),
            "eligible_symbols_tuple": tuple(),
            "eligible_count": 0,
            "total_universe_count": 0,
            "coverage_pct": 0.0,
            "sme_count": 0,
            "is_filtered": True
        }

    # 1. SME Filtering (Canonical sme_status or series SM/ST/SZ or index membership NSE EMERGE)
    sme_mask = (df['sme_status'] == 'SME') | (df['series'].isin(['SM', 'ST', 'SZ'])) | (df['index_membership'] == 'NSE EMERGE (SME)')
    sme_count = int(sme_mask.sum())

    filtered_df = df.copy()
    for column, values in classifications:
        filtered_df = filtered_df[filtered_df[column].isin(values)]
    if not include_sme:
        filtered_df = filtered_df[~sme_mask]

    # 2. Market Cap Filtering
    lower, upper = cap_band if isinstance(cap_band, tuple) else CAP_BANDS[cap_band]
    if lower is not None or min_mcap_cr > 0:
        from analytics.session_caps import session_caps
        verified = session_caps(selected_date)
        filtered_df["market_cap_cr"] = filtered_df.symbol.map(verified)
        if verified.empty:
            st.warning("NSE market caps are unavailable for this session. Select another session to use a cap filter.")
    if lower is not None:
        cap = filtered_df["market_cap_cr"]
        in_band = cap_mask(cap, cap_band)
        filtered_df = filtered_df[in_band]
    if min_mcap_cr > 0.0:
        filtered_df = filtered_df[filtered_df['market_cap_cr'] >= min_mcap_cr]

    # 3. Liquidity Filtering (Turnover in Lakhs = Rupees / 100,000)
    if min_turnover_lakhs > 0.0:
        turnover_rs_threshold = min_turnover_lakhs * 100000.0
        filtered_df = filtered_df[filtered_df['avg_turnover_20d'] >= turnover_rs_threshold]

    eligible_symbols_set = set(filtered_df['symbol'].tolist())
    eligible_count = len(eligible_symbols_set)
    coverage_pct = round((eligible_count / max(total_universe_count, 1)) * 100.0, 1)

    is_filtered = (eligible_count < total_universe_count) or (not include_sme) or (min_mcap_cr > 0.0) or (min_turnover_lakhs > 0.0)

    return {
        "eligible_symbols": eligible_symbols_set,
        "eligible_symbols_tuple": tuple(sorted(list(eligible_symbols_set))),
        "eligible_count": eligible_count,
        "total_universe_count": total_universe_count,
        "coverage_pct": coverage_pct,
        "sme_count": sme_count,
        "is_filtered": is_filtered
    }

def get_current_universe_context(selected_date: str) -> Dict[str, Any]:
    """Retrieves the active user universe context from session state."""
    preset_key = st.session_state.get("universe_preset", "all")
    preset_meta = UNIVERSE_PRESETS.get(preset_key, UNIVERSE_PRESETS["all"])

    if preset_key == "custom":
        include_sme = st.session_state.get("universe_custom_include_sme", True)
        min_mcap_cr = float(st.session_state.get("universe_custom_min_mcap", 0.0))
        min_turnover_lakhs = float(st.session_state.get("universe_custom_min_turnover", 0.0))
    else:
        include_sme = preset_meta["include_sme"]
        min_mcap_cr = preset_meta["min_mcap_cr"]
        min_turnover_lakhs = preset_meta["min_turnover_lakhs"]

    cap_band = selected_cap("global_market_cap")
    classifications = tuple((col, tuple(sorted(st.session_state[f"class_filter_{col}"])))
                            for col in CLASSIFICATIONS if st.session_state.get(f"class_filter_{col}"))
    res = resolve_user_universe(selected_date, include_sme, min_mcap_cr, min_turnover_lakhs, cap_band, classifications)

    # Build descriptive chip label
    chips = [", ".join(values) for _, values in classifications]
    if chips:
        res["is_filtered"] = True
    if cap_band != "All market caps":
        if isinstance(cap_band, tuple):
            a, b = cap_band
            cap_band = f"₹{a:,}–{b:,} Cr" if b is not None else f"≥ ₹{a:,} Cr"
        chips.append(cap_band)
        res["is_filtered"] = True
    if min_mcap_cr > 0:
        chips.append(f"≥ ₹{min_mcap_cr:,.0f} Cr")
    if not include_sme:
        chips.append("SME OFF")
    if min_turnover_lakhs > 0:
        chips.append(f"Turnover ≥ ₹{min_turnover_lakhs/100:.1f}Cr/d")
    
    if not chips:
        chip_label = "ALL EQUITIES (UNIVERSAL)"
    else:
        chip_label = " · ".join(chips)

    res["session_date"] = selected_date
    res["symbols"] = res["eligible_symbols"]
    res["preset_key"] = preset_key
    res["preset_label"] = preset_meta["label"]
    res["short_label"] = preset_meta["short_label"]
    res["chip_label"] = chip_label
    res["cap_band"] = cap_band
    res["classifications"] = classifications
    res["include_sme"] = include_sme
    res["min_mcap_cr"] = min_mcap_cr
    res["min_turnover_lakhs"] = min_turnover_lakhs
    res["universe_id"] = f"{selected_date}_{preset_key}_{min_mcap_cr}_{min_turnover_lakhs}_{include_sme}_{cap_band}_{classifications}"

    return res

def get_active_universe(selected_date: str = None) -> Dict[str, Any]:
    """Alias for get_current_universe_context for explicit active universe contract callers."""
    return get_current_universe_context(selected_date)

def render_universe_status_chip(context: Optional[Dict[str, Any]] = None):
    """Renders the institutional universe status chip near the top of pages."""
    if context is None:
        selected_date = st.session_state.get("selected_trading_date", "2026-08-26")
        context = get_current_universe_context(selected_date)

    st.caption(f"{context['chip_label']} · {context['eligible_count']:,} eligible equities")
