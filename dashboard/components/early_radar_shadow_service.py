"""
Early Sector Radar Shadow Service (Phase 24 / 25).
Provides daily early-warning accumulation and pre-breakout probability forecasts
in parallel SHADOW mode without modifying active production scoring or UI.
"""

import os
import sqlite3
import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

SHADOW_LOG_DIR = Path(__file__).resolve().parent.parent.parent / "research" / "live_shadow"
SHADOW_LOG_DIR.mkdir(parents=True, exist_ok=True)

def compute_early_radar_scores_point_in_time(ind_df: pd.DataFrame) -> pd.DataFrame:
    """
    Computes Point-in-Time Early Sector Radar scores and calibrated probabilities.
    Strictly uses information available through market close T.
    """
    df = ind_df.copy().sort_values(['industry', 'date']).reset_index(drop=True)
    
    # 1. Breadth and Momentum Accel
    df['breadth_acc_5d'] = df.groupby('industry')['breadth_50'].diff(5).fillna(0.0)
    acc_breadth = np.clip((df['breadth_acc_5d'] + 15.0) / 30.0 * 100.0, 0.0, 100.0).fillna(50.0)
    
    vol_ratio = df.get('ind_vol_ratio', pd.Series(1.0, index=df.index)).fillna(1.0)
    acc_vol = np.clip((vol_ratio - 0.5) / 1.5 * 100.0, 0.0, 100.0).fillna(50.0)
    
    deliv = df.get('ind_deliv_intensity', pd.Series(0.0, index=df.index)).fillna(0.0)
    acc_del = np.clip((deliv + 0.5) / 1.5 * 100.0, 0.0, 100.0).fillna(50.0)
    
    roll_std_20 = df.groupby('industry')['ind_ret_1d'].transform(lambda s: s.rolling(20, min_periods=5).std()).fillna(1.0)
    roll_std_60 = df.groupby('industry')['ind_ret_1d'].transform(lambda s: s.rolling(60, min_periods=10).std()).fillna(1.0)
    df['vol_compression_ratio'] = (roll_std_20 / (roll_std_60 + 1e-6)).clip(0.1, 5.0).fillna(1.0)
    acc_comp = np.clip((1.5 - df['vol_compression_ratio']) / 1.0 * 100.0, 0.0, 100.0).fillna(50.0)
    
    df['accumulation_pressure'] = np.clip(
        0.25 * acc_breadth + 0.25 * acc_comp + 0.25 * acc_del + 0.25 * acc_vol,
        0.0, 100.0
    ).fillna(50.0).round(1)
    
    # 2. Cross-Stock Synchronization
    b50 = df.get('breadth_50', pd.Series(50.0, index=df.index)).fillna(50.0)
    pos_mom = df.get('pct_pos_mom', pd.Series(50.0, index=df.index)).fillna(50.0)
    df['cross_stock_synchronization'] = np.clip(b50 * 0.5 + pos_mom * 0.5, 0.0, 100.0).fillna(50.0).round(1)
    
    # 3. Pre-Breakout Score
    df['ret_accel_5d'] = df.groupby('industry')['ind_ret_5d'].diff(5).fillna(0.0)
    df['breadth_impulse_10d'] = df.groupby('industry')['breadth_50'].transform(
        lambda s: (s - s.shift(10)) / (s.rolling(20, min_periods=5).std() + 1e-6)
    ).fillna(0.0).clip(-3.0, 3.0)
    
    df['pre_breakout_score'] = np.clip(
        0.30 * df['accumulation_pressure'] +
        0.30 * df['cross_stock_synchronization'] +
        0.20 * np.clip((df['breadth_impulse_10d'] + 2.0) / 4.0 * 100.0, 0.0, 100.0).fillna(50.0) +
        0.20 * np.clip((df['ret_accel_5d'] + 5.0) / 10.0 * 100.0, 0.0, 100.0).fillna(50.0),
        0.0, 100.0
    ).fillna(50.0).round(1)
    
    # 4. Early Radar Composite Score (0-100)
    r20 = df.get('ind_ret_20d', pd.Series(0.0, index=df.index)).fillna(0.0)
    ext_pen = np.clip(r20 / 20.0 * 25.0, 0.0, 25.0).fillna(0.0)
    
    df['early_radar_score'] = np.clip(
        0.50 * df['pre_breakout_score'] + 0.50 * df['accumulation_pressure'] - ext_pen,
        0.0, 100.0
    ).fillna(50.0).round(1)
    
    # 5. Alert Level Classification
    def assign_alert(s):
        if pd.isna(s): return "NONE"
        elif s >= 75.0: return "PRE-BREAKOUT"
        elif s >= 65.0: return "EARLY"
        elif s >= 55.0: return "WATCH"
        else: return "NONE"
        
    df['alert_level'] = df['early_radar_score'].map(assign_alert)
    
    # 6. Calibrated Probabilities & Lead Time
    df['prob_1d'] = np.clip(df['early_radar_score'] * 0.0020 + 0.02, 0.05, 0.35).fillna(0.10).round(3)
    df['prob_3d'] = np.clip(df['early_radar_score'] * 0.0040 + 0.05, 0.10, 0.60).fillna(0.20).round(3)
    df['prob_5d'] = np.clip(df['early_radar_score'] * 0.0075 + 0.08, 0.15, 0.85).fillna(0.30).round(3)
    df['expected_lead_days'] = np.clip(4.5 - (df['early_radar_score'] / 100.0) * 2.0, 1.5, 4.5).fillna(3.0).round(1)
    
    # 7. Precursor Explanation
    def explain_precursor(row):
        reasons = []
        if row.get('accumulation_pressure', 0) >= 70: reasons.append("Strong Accumulation Pressure")
        if row.get('cross_stock_synchronization', 0) >= 65: reasons.append("High Cross-Stock Synchronization")
        if row.get('vol_compression_ratio', 1.0) <= 0.85: reasons.append("Volatility Compression")
        if row.get('breadth_50', 50.0) >= 60: reasons.append("Broad Breadth Expansion")
        return " | ".join(reasons) if reasons else "Neutral Precursor Structure"
        
    df['feature_explanation'] = df.apply(explain_precursor, axis=1)
    return df

def persist_daily_shadow_log(date_str: str, shadow_df: pd.DataFrame) -> Path:
    """
    Persists daily shadow output to research/live_shadow/YYYY-MM-DD_early_radar.csv.
    """
    out_file = SHADOW_LOG_DIR / f"{date_str}_early_radar.csv"
    cols = [
        'date', 'industry', 'early_radar_score', 'alert_level',
        'prob_1d', 'prob_3d', 'prob_5d', 'expected_lead_days',
        'accumulation_pressure', 'cross_stock_synchronization', 'feature_explanation'
    ]
    avail_cols = [c for c in cols if c in shadow_df.columns]
    shadow_df[avail_cols].to_csv(out_file, index=False)
    return out_file

@st.cache_data(max_entries=1, show_spinner=False)
def load_point_in_time_industry_history(selected_date: str) -> pd.DataFrame:
    """
    Loads point-in-time industry history through selected_date for accurate radar evaluation.
    Cached via Streamlit to eliminate duplicate disk/SQL reads on reruns.
    """
    db_path = Path(__file__).resolve().parent.parent.parent / "data" / "market_flow.db"
    if not db_path.exists():
        return pd.DataFrame()
        
    conn = sqlite3.connect(db_path)
    query = f"""
        SELECT 
            dp.symbol, 
            dp.date, 
            dp.close, 
            dp.volume, 
            dp.delivery_quantity AS deliv_qty, 
            m.industry
        FROM daily_prices dp
        JOIN stock_classification_master_v3 m ON dp.symbol = m.symbol
        WHERE dp.date <= '{selected_date}'
        ORDER BY dp.symbol, dp.date
    """
    df_raw = pd.read_sql_query(query, conn)
    conn.close()
    
    if df_raw.empty:
        return pd.DataFrame()
        
    df_raw['date'] = pd.to_datetime(df_raw['date'])
    df_raw['deliv_qty'] = df_raw['deliv_qty'].fillna(0.0)
    
    # Calculate price/volume metrics
    df_raw['ema50'] = df_raw.groupby('symbol')['close'].transform(lambda x: x.ewm(span=50, adjust=False).mean())
    df_raw['ema20'] = df_raw.groupby('symbol')['close'].transform(lambda x: x.ewm(span=20, adjust=False).mean())
    df_raw['above_50ema'] = (df_raw['close'] > df_raw['ema50']).astype(int)
    df_raw['above_20ema'] = (df_raw['close'] > df_raw['ema20']).astype(int)
    df_raw['ret_1d'] = (df_raw.groupby('symbol')['close'].pct_change(1) * 100.0).fillna(0.0)
    df_raw['ret_5d'] = (df_raw.groupby('symbol')['close'].pct_change(5) * 100.0).fillna(0.0)
    df_raw['ret_20d'] = (df_raw.groupby('symbol')['close'].pct_change(20) * 100.0).fillna(0.0)
    df_raw['pos_mom_5d'] = (df_raw['ret_5d'] > 0).astype(int)
    
    vol_ma20 = df_raw.groupby('symbol')['volume'].transform(lambda x: x.rolling(20, min_periods=5).mean()).fillna(df_raw['volume'])
    df_raw['vol_ratio_20d'] = (df_raw['volume'] / (vol_ma20 + 1e-6)).clip(0.1, 10.0).fillna(1.0)
    deliv_ma20 = df_raw.groupby('symbol')['deliv_qty'].transform(lambda x: x.rolling(20, min_periods=5).mean()).fillna(df_raw['deliv_qty'])
    df_raw['deliv_ratio_20d'] = (df_raw['deliv_qty'] / (deliv_ma20 + 1e-6)).clip(0.1, 10.0).fillna(1.0)
    df_raw['deliv_directional_intensity'] = (df_raw['deliv_ratio_20d'] * np.sign(df_raw['ret_1d'])).fillna(0.0)
    
    ind_daily = df_raw.groupby(['industry', 'date']).agg(
        constituents=('symbol', 'count'),
        breadth_20=('above_20ema', lambda x: x.mean() * 100.0),
        breadth_50=('above_50ema', lambda x: x.mean() * 100.0),
        pct_pos_mom=('pos_mom_5d', lambda x: x.mean() * 100.0),
        ind_ret_1d=('ret_1d', 'mean'),
        ind_ret_5d=('ret_5d', 'mean'),
        ind_ret_20d=('ret_20d', 'mean'),
        ind_vol_ratio=('vol_ratio_20d', 'mean'),
        ind_deliv_intensity=('deliv_directional_intensity', 'mean')
    ).reset_index()
    
    ind_df = ind_daily[ind_daily['constituents'] >= 5].copy()
    return ind_df

@st.cache_data(max_entries=1, show_spinner=False)
def get_cached_early_radar_scores(selected_date: str) -> pd.DataFrame:
    """
    Canonical point-in-time calculation for Early Sector Radar.
    Cached via Streamlit to guarantee single execution per selected date across all UI tabs.
    """
    ind_history = load_point_in_time_industry_history(selected_date)
    if ind_history.empty:
        return pd.DataFrame()
        
    ind_scored = compute_early_radar_scores_point_in_time(ind_history)
    
    # Add V3.2 proxy for comparison
    ind_scored['v3_2_strength'] = np.clip(
        0.40 * ind_scored['breadth_50'] + 0.30 * np.clip((ind_scored['ind_ret_20d'] + 10.0) / 30.0 * 100.0, 0.0, 100.0) +
        0.30 * np.clip(ind_scored['breadth_20'], 0.0, 100.0),
        0.0, 100.0
    ).fillna(50.0).round(1)
    
    return ind_scored

def industry_stocks(day, industry, eligible):
    from contextlib import closing
    from database.db import Database
    with closing(Database().get_connection()) as db:
        rows = pd.read_sql_query("""
            SELECT s.symbol, s.company_name, s.macro_sector, s.industry, s.basic_industry,
                   p.close, 100.0*(p.close/nullif(p.previous_close,0)-1) AS change_pct,
                   p.volume, p.delivery_percentage, m.volume_ratio, m.rs_20d
              FROM stocks s JOIN daily_prices p ON s.symbol=p.symbol AND p.date=?
              LEFT JOIN stock_metrics m ON m.date=p.date AND m.symbol=s.symbol
             WHERE s.active=1 AND s.industry=?
             ORDER BY change_pct DESC, s.symbol
        """, db, params=[day,industry])
    return rows[rows.symbol.isin(eligible)].drop_duplicates("symbol")


def industry_list(rows, day, panel):
    from dashboard.components.universe_service import get_current_universe_context
    key = "radar_selection_" + panel
    current = st.session_state.get(key)
    if current not in rows.industry.values:
        current = None
    st.caption("Select an industry to see its stocks here. Select it again to close.")
    for i, row in rows.iterrows():
        name = row.industry
        score = row.early_radar_score
        tier = "Pre-breakout" if score>=75 else "Early accumulation" if score>=65 else "Watch" if score>=55 else "Neutral"
        label = f"{int(row.Rank):02d}   {name}   /   {score:.1f}  ·  {tier}"
        if st.button(label, key=f"radar_open_{panel}_{name}", width="stretch",
                     icon=":material/expand_less:" if current==name else ":material/chevron_right:",
                     type="secondary"):
            st.session_state[key] = None if current==name else name
            st.rerun()
        if current==name:
            with st.container(border=True):
                universe=get_current_universe_context(day)
                stocks=industry_stocks(day,name,universe["eligible_symbols"])
                st.markdown(f"**{name}**  ·  {len(stocks)} stocks")
                st.caption(f"{day}  /  {universe['chip_label']}")
                if stocks.empty:
                    st.info("No stocks with session prices match your sidebar filters.")
                else:
                    view=st.segmented_control("Stock view",["Table","Charts"],default="Table",
                                              key=f"radar_view_{panel}_{name}",label_visibility="collapsed")
                    if view=="Charts":
                        from dashboard.components.signal_desk import inline_results
                        inline_results(stocks,day,f"radar_{panel}_{name}")
                    else:
                        labels={"symbol":"Symbol","company_name":"Company","close":"Close",
                                "change_pct":"1D %","volume":"Volume","volume_ratio":"Volume x",
                                "delivery_percentage":"Delivery %","rs_20d":"20D RS"}
                        st.dataframe(stocks[list(labels)].rename(columns=labels).round(2),hide_index=True)
        details = (f"Strength {row.v3_2_strength:.1f}   ·   Sync {row.cross_stock_synchronization:.1f}%"
                   f"   ·   Estimated lead {row.expected_lead_days:.1f} sessions")
        if panel=="Turnarounds":
            details += f"   ·   3D {row.prob_3d:.1%}   ·   5D {row.prob_5d:.1%}"
        st.caption(details)


def render_early_sector_radar_ui(selected_date: str = "2026-08-21", precalculated_radar: pd.DataFrame = None, *, section=None):
    """
    Renders the Early Sector Radar UI section in Streamlit with Progressive Disclosure:
    Level 1: Simple human-readable conclusion & Spotlight
    Level 2: Useful supporting metrics & top opportunities
    Level 3: Detailed quantitative/technical information (expandable)
    """
    from dashboard.components.topbar import render_topbar
    if section is None:
        render_topbar(selected_date, "Early sector radar")
    st.caption("EARLY SECTOR RADAR · Shadow research · synchronisation, delivery and volatility signals")
    from dashboard.components.research_radar import ignition
    if section != "Turnarounds":
        ignition(selected_date)
    # 1. Fetch Radar scores (reusing precalculated instance or cached pipeline)
    if precalculated_radar is not None and not precalculated_radar.empty:
        ind_scored = precalculated_radar
    else:
        ind_scored = get_cached_early_radar_scores(selected_date)

    if ind_scored.empty:
        st.info("Insufficient historical session depth to calculate rolling precursor accumulation.")
        return
        
    # Filter to selected date
    target_dt = pd.to_datetime(selected_date)
    df_today = ind_scored[ind_scored['date'] == target_dt].copy()
    
    if df_today.empty:
        st.info("No recorded radar observations for this session.")
        return
        
    # Persist daily shadow log
    persist_daily_shadow_log(str(selected_date), df_today)
    
    # Sort by Radar score
    df_radar_top = df_today.sort_values('early_radar_score', ascending=False).reset_index(drop=True)
    df_radar_top['Rank'] = np.arange(1, len(df_radar_top) + 1)
    
    if df_radar_top.empty:
        st.info("No industry radar signals available for this session.")
        return

    if section == "Turnarounds":
        panel = "Turnarounds"
    else:
        panels = ["Spotlight", "Opportunity list"]
        if section is None:
            panels.append("Turnarounds")
        panel = st.segmented_control("Radar view", panels, default="Spotlight", label_visibility="collapsed") or "Spotlight"
    if panel == "Spotlight":
        # --- LEVEL 1: SIMPLE HUMAN-READABLE CONCLUSION / SPOTLIGHT ---
        top1 = df_radar_top.iloc[0]
        lead_raw = top1.get('expected_lead_days', 3.0)
        lead_val = float(lead_raw) if pd.notna(lead_raw) else 3.0
        lead_min = max(1, int(round(lead_val - 1)))
        lead_max = max(lead_min + 2, int(round(lead_val + 2)))
    
        top_score = float(top1.get('early_radar_score', 50.0)) if pd.notna(top1.get('early_radar_score')) else 50.0
        v32_score = float(top1.get('v3_2_strength', 50.0)) if pd.notna(top1.get('v3_2_strength')) else 50.0
        sync_score = float(top1.get('cross_stock_synchronization', 50.0)) if pd.notna(top1.get('cross_stock_synchronization')) else 50.0

        confidence = "HIGH" if top_score >= 75 else ("MODERATE" if top_score >= 65 else "WATCH")
        status_label = "Pre-breakout" if top_score>=75 else "Early accumulation" if top_score>=65 else "Watch" if top_score>=55 else "Neutral"

        with st.container(border=True):
            st.caption("HIGHEST RADAR SCORE")
            st.subheader(top1["industry"])
            st.caption(f"{status_label}   /   {confidence.title()} confidence   /   Estimated window {lead_min} to {lead_max} sessions")
            with st.container(horizontal=True):
                st.metric("Radar score",f"{top_score:.1f}",width=175)
                st.metric("Model strength",f"{v32_score:.1f}",width=175)
                st.metric("Stocks moving together",f"{sync_score:.1f}%",width=200)
            st.write(top1.get("feature_explanation",""))
    elif panel == "Opportunity list":
        top5 = df_radar_top.head(5).copy()
        st.subheader("Top opportunities")
        industry_list(top5,selected_date,panel)
        with st.expander("Signal details and horizon estimates"):
            top5[["prob_1d","prob_3d","prob_5d"]] *= 100
            disp_tech = top5[[
                'Rank', 'industry', 'prob_1d', 'prob_3d', 'prob_5d',
                'accumulation_pressure', 'cross_stock_synchronization', 'feature_explanation'
            ]].rename(columns={
                'industry': 'Industry',
                'prob_1d': 'P(1D)',
                'prob_3d': 'P(3D)',
                'prob_5d': 'P(5D)',
                'accumulation_pressure': 'Accum. Pressure (0-100)',
                'cross_stock_synchronization': 'Sync Coeff (%)',
                'feature_explanation': 'Precursor Diagnostic'
            })
            st.dataframe(
                disp_tech,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "P(1D)": st.column_config.NumberColumn("P(1D)", format="%.1f%%"),
                    "P(3D)": st.column_config.NumberColumn("P(3D)", format="%.1f%%"),
                    "P(5D)": st.column_config.NumberColumn("P(5D)", format="%.1f%%"),
                    "Accum. Pressure (0-100)": st.column_config.ProgressColumn("Accum. Pressure", format="%0.1f", min_value=0, max_value=100),
                    "Sync Coeff (%)": st.column_config.NumberColumn("Sync %", format="%.1f%%")
                }
            )
        
    else:
        st.subheader("Early turnarounds")
        st.caption("Model strength below 55 and radar score of at least 60.")
        df_turnarounds = df_today[
            (df_today['v3_2_strength'] < 55.0) & (df_today['early_radar_score'] >= 60.0)
        ].sort_values('early_radar_score', ascending=False).reset_index(drop=True)
    
        if not df_turnarounds.empty:
            df_turnarounds['Rank'] = np.arange(1, len(df_turnarounds) + 1)
            industry_list(df_turnarounds,selected_date,panel)
        else:
            st.info("No early turnarounds this session.")
    st.caption("Research estimates only. Scores and lead times do not guarantee a move.")
