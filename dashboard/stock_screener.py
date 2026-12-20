"""
Stock Screener Page: Cross-Industry & Subsector Quantitative Stock Screener.
Phase 71.1: Sanitized Monospace Screener Table & Theme Responsiveness.
"""

import streamlit as st
import pandas as pd
import numpy as np
import textwrap
from database.db import Database
from dashboard.components.topbar import render_topbar
from dashboard.components.global_state import get_hierarchy_metadata, render_hierarchy_badge_inline
from dashboard.components.theme import get_theme_tokens, get_theme_mode

def render_stock_screener(db: Database, selected_date: str):
    t = get_theme_tokens()
    meta = get_hierarchy_metadata()
    level_label = meta["label"]
    level_col = meta["col"]
    badge_html = render_hierarchy_badge_inline()

    render_topbar(selected_date, page_title="Stock screener")

    from analytics.canonical_v3_2_service import get_canonical_stock_quant_score
    from dashboard.components.universe_service import get_current_universe_context, render_universe_status_chip
    u_ctx = get_current_universe_context(selected_date)
    toolbar = st.container(horizontal=True, vertical_alignment="bottom")
    mode = toolbar.segmented_control("Screener workspace", ["Model screen", "Setup groups", "Swing momentum", "INTRA", "Historical EMA scan"], default="Model screen", label_visibility="collapsed")
    if mode == "INTRA":
        from dashboard.components.intra_scan import render_intra
        render_intra(selected_date, u_ctx)
        return
    if mode == "Historical EMA scan":
        from dashboard.components.archive_scan import render_archive_scan
        render_archive_scan(selected_date, u_ctx)
        return

    df_stocks = get_canonical_stock_quant_score(selected_date)
    if u_ctx["is_filtered"]:
        if not df_stocks.empty:
            df_stocks = df_stocks[df_stocks['symbol'].isin(u_ctx['eligible_symbols'])].copy()
        else:
            df_stocks = pd.DataFrame()

    if df_stocks.empty or u_ctx["eligible_count"] == 0:
        st.warning(f"No eligible equities found in the active market universe ({u_ctx['chip_label']}) for session {selected_date}.")
        return

    if mode == "Setup groups":
        from dashboard.components.setup_groups import render_groups
        render_groups(df_stocks, selected_date)
        return

    if mode == "Swing momentum":
        from dashboard.components.swing_momentum import render_swing
        render_swing(df_stocks, selected_date)
        return

    request = st.session_state.pop("screener_group", None)
    if request:
        field, group = request
        st.session_state.update(scr_sec_sel=group if field == "macro_sector" else "All Macro Sectors",
                                scr_hier_sel=group if field != "macro_sector" else f"All {meta['plural']}",
                                scr_min_score=0.0, scr_search="", scr_act_sel="All Actions",
                                scr_trend_sel="All Trends", scr_ema_rule="Any", scr_min_volume=0.0,
                                scr_quick_scan="All matches")
    search_sym = toolbar.text_input("Find a stock", placeholder="Symbol or company name", key="scr_search", label_visibility="collapsed", width=225)
    controls = toolbar.popover("Filters & sort")
    quick = controls.segmented_control("Quick scan", ["All matches", "Volume expansion", "Trend leaders", "Fresh breakouts"],
                                 default="All matches",key="scr_quick_scan")

    with controls:
        # Filter Controls Bar (Row 1)
        f_c1, f_c2, f_c3 = st.columns([1.5, 1.5, 1.5])
        with f_c1:
            sec_list = ["All Macro Sectors"] + sorted(df_stocks['macro_sector'].dropna().unique().tolist())
            sel_sec = st.selectbox("Macro sector", sec_list, index=0, key="scr_sec_sel")
        with f_c2:
            if sel_sec != "All Macro Sectors":
                sub_list = [f"All {meta['plural']}"] + sorted(df_stocks[df_stocks['macro_sector'] == sel_sec][level_col].dropna().unique().tolist())
            else:
                sub_list = [f"All {meta['plural']}"] + sorted(df_stocks[level_col].dropna().unique().tolist())
            sel_hier = st.selectbox(level_label, sub_list, index=0, key="scr_hier_sel")
        with f_c3:
            sel_action = st.selectbox("Model action", ["All Actions", "STRONG BUY", "BUY", "WATCH", "NEUTRAL", "REDUCE", "AVOID"], index=0, key="scr_act_sel")

        # Filter Controls Bar (Row 2)
        f_c4, f_c5 = st.columns(2)
        with f_c4:
            min_lead_score = st.slider("Min Stock Strength", min_value=0.0, max_value=95.0, value=50.0, step=5.0, key="scr_min_score")
        with f_c5:
            sel_trend = st.selectbox("Trend Alignment", ["All Trends", "Above 50 EMA (Bullish)", "Below 50 EMA (Bearish)", "20D Breakouts Only"], index=0, key="scr_trend_sel")
        period_col, rule_col = st.columns(2)
        period = period_col.selectbox("EMA period", [9, 20, 21, 50, 100, 200], index=1)
        rule = rule_col.segmented_control("Close relative to EMA", ["Any", "Above", "Below"], default="Any", key="scr_ema_rule")
        min_volume = st.number_input("Minimum relative volume (×)", min_value=0.0, step=0.25,
                                     key="scr_min_volume", help="Use 2 for volume at least twice the stock’s baseline. Zero includes all volumes.")

    from analytics.setup_patterns import ALL_FAMILIES
    setup_filter = controls.multiselect("Setup type (research)", ALL_FAMILIES, key="scr_setup_types")
    filtered_df = df_stocks[df_stocks['stock_strength_score'] >= min_lead_score].copy()
    if setup_filter:
        from dashboard.components.setup_groups import snapshot
        setups = snapshot(selected_date, "Daily", tuple(sorted(df_stocks.symbol.unique())))
        if setups.empty:
            filtered_df = filtered_df.iloc[:0]
        else:
            qualified = setups.loc[setups[setup_filter].any(axis=1), "symbol"]
            filtered_df = filtered_df[filtered_df.symbol.isin(qualified)]
        st.caption("Daily research setup filter active. Open Setup groups for watch/confirmation states and risk references.")

    if quick == "Volume expansion":
        st.caption("Relative volume of at least 2×.")
        filtered_df = filtered_df[filtered_df.volume_ratio.ge(2)]
    elif quick == "Trend leaders":
        st.caption("Above EMA 20 and EMA 50 with positive 20-session relative strength.")
        filtered_df = filtered_df[filtered_df.above_20ema.eq(1) & filtered_df.above_50ema.eq(1) & filtered_df.rs_20d.gt(0)]
    elif quick == "Fresh breakouts":
        st.caption("Stocks flagged by the model’s 20-session breakout indicator.")
        filtered_df = filtered_df[filtered_df.is_breakout_20d.eq(1)]
    if min_volume > 0:
        filtered_df = filtered_df[filtered_df.volume_ratio.ge(min_volume)]

    if sel_sec != "All Macro Sectors":
        filtered_df = filtered_df[filtered_df['macro_sector'] == sel_sec]

    if sel_hier != f"All {meta['plural']}":
        filtered_df = filtered_df[filtered_df[level_col] == sel_hier]

    if sel_action != "All Actions":
        filtered_df = filtered_df[filtered_df['final_action'] == sel_action]

    if sel_trend == "Above 50 EMA (Bullish)":
        filtered_df = filtered_df[filtered_df['above_50ema'] == 1]
    elif sel_trend == "Below 50 EMA (Bearish)":
        filtered_df = filtered_df[filtered_df['above_50ema'] == 0]
    elif sel_trend == "20D Breakouts Only":
        filtered_df = filtered_df[filtered_df['is_breakout_20d'] == 1]

    if search_sym.strip():
        q = search_sym.strip().lower()
        filtered_df = filtered_df[
            filtered_df['symbol'].str.lower().str.contains(q, regex=False, na=False) |
            filtered_df['company_name'].str.lower().str.contains(q, regex=False, na=False)
        ]

    if rule in ("Above", "Below"):
        from dashboard.components.technical_history import ema_snapshot
        snapshot = ema_snapshot(selected_date, period)
        available = filtered_df["symbol"].isin(snapshot.index).sum()
        st.caption(f"EMA {period} available for {available:,} of {len(filtered_df):,} filtered stocks on {selected_date}.")
        matches = snapshot["Distance %"] > 0 if rule == "Above" else snapshot["Distance %"] < 0
        filtered_df = filtered_df[filtered_df.symbol.isin(snapshot.index[matches])]

    order = {"Model score": "stock_strength_score", "Relative volume": "volume_ratio",
             "20D relative strength": "rs_20d", "1D gain": "return_1d", "1D decline": "return_1d"}
    sort_by = controls.selectbox("Rank matches by", list(order), key="scr_rank_by")
    filtered_df = filtered_df.sort_values([order[sort_by], "symbol"],
                                         ascending=[sort_by == "1D decline", True]).reset_index(drop=True)
    filtered_df['Rank'] = np.arange(1, len(filtered_df) + 1)

    sub_html = f"""<div style="display: flex; justify-content: space-between; align-items: center; margin: 12px 0 8px 0;">
<span style="font-size: 0.9rem; font-weight: 700; color: {t['text_muted']};">MATCHING EQUITIES: <b style="color: {t['accent']};">{len(filtered_df)}</b> / {len(df_stocks)}</span>
</div>"""
    st.markdown(textwrap.dedent(sub_html).strip(), unsafe_allow_html=True)

    if filtered_df.empty:
        st.info("No equities match the selected criteria.")
        return

    if level_col == "macro_sector":
        disp_cols = [
            'Rank', 'symbol', 'company_name', 'macro_sector',
            'close_price', 'stock_strength_score', 'return_1d', 'return_5d', 'return_20d',
            'rs_20d', 'volume_ratio', 'final_action'
        ]
        rename_map = {
            'symbol': 'Symbol',
            'company_name': 'Company Name',
            'macro_sector': 'Macro Sector',
            'close_price': 'Price (Rs)',
            'stock_strength_score': 'Score',
            'return_1d': '1D %',
            'return_5d': '5D %',
            'return_20d': '20D %',
            'rs_20d': '20D RS',
            'volume_ratio': 'Vol Ratio',
            'final_action': 'Action'
        }
    else:
        disp_cols = [
            'Rank', 'symbol', 'company_name', 'macro_sector', level_col,
            'close_price', 'stock_strength_score', 'return_1d', 'return_5d', 'return_20d',
            'rs_20d', 'volume_ratio', 'final_action'
        ]
        rename_map = {
            'symbol': 'Symbol',
            'company_name': 'Company Name',
            'macro_sector': 'Sector',
            level_col: level_label,
            'close_price': 'Price (Rs)',
            'stock_strength_score': 'Score',
            'return_1d': '1D %',
            'return_5d': '5D %',
            'return_20d': '20D %',
            'rs_20d': '20D RS',
            'volume_ratio': 'Vol Ratio',
            'final_action': 'Action'
        }

    df_disp = filtered_df[[c for c in disp_cols if c in filtered_df.columns]].rename(columns=rename_map)

    symbols = df_disp["Symbol"].drop_duplicates().tolist()
    with toolbar.popover("Compare / export"):
        shortlist = st.multiselect("Chart shortlist", symbols, key="scr_shortlist")
        review, export = st.columns(2)
        if review.button("Review shortlist", disabled=not shortlist):
            st.session_state["scr_open_chart"] = shortlist[0]
        from dashboard.components.excel_export import excel_bytes
        export.download_button("Download Excel", excel_bytes(df_disp), file_name=f"northflow-screen-{selected_date}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        export.download_button("Export filtered results", df_disp.to_csv(index=False).encode("utf-8-sig"),
                               file_name=f"northflow-screen-{selected_date}.csv", mime="text/csv")

    from dashboard.components.chart_grid import show_gallery
    gallery = show_gallery(filtered_df, selected_date, "screener")
    table_key = "scr_equities"

    def select_stock():
        cells = st.session_state[table_key]["selection"]["cells"]
        if cells:
            row, column = cells[0]
            if column in ("Symbol", "Company Name") and 0 <= row < len(df_disp):
                st.session_state["scr_open_chart"] = df_disp.iloc[row]["Symbol"]

    def clear_selection():
        if table_key in st.session_state:
            st.session_state[table_key] = {"selection": {"cells": []}}

    if not gallery:
        st.caption("Click a symbol or company name to open its chart.")
        st.dataframe(
            key=table_key,
            on_select=select_stock,
            selection_mode="single-cell",
            data=df_disp,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Score": st.column_config.ProgressColumn("Score", format="%d", min_value=0, max_value=100),
                "Price (Rs)": st.column_config.NumberColumn("Price (Rs)", format="Rs %.2f"),
                "1D %": st.column_config.NumberColumn("1D %", format="%.2f%%"),
                "5D %": st.column_config.NumberColumn("5D %", format="%.2f%%"),
                "20D %": st.column_config.NumberColumn("20D %", format="%.2f%%"),
                "20D RS": st.column_config.NumberColumn("20D RS", format="%.2f%%"),
                "Vol Ratio": st.column_config.NumberColumn("Vol Ratio", format="%.2fx"),
            }
        )

    symbol = st.session_state.pop("scr_open_chart", None)
    if symbol in symbols:
        from dashboard.components.tv_chart import render_tv_stock_inspector

        review_symbols = shortlist if symbol in shortlist else [symbol]
        active_key = "scr_chart_active"
        st.session_state[active_key] = symbol

        @st.dialog("Stock chart", width="large", on_dismiss=clear_selection)
        def show_chart():
            current = st.session_state[active_key]
            if len(review_symbols) > 1:
                index = review_symbols.index(current)
                previous, following = st.columns(2)
                def move_to(position):
                    st.session_state[active_key] = review_symbols[position]

                previous.button("Previous stock", disabled=index == 0,
                                on_click=move_to, args=(index - 1,))
                following.button("Next stock", disabled=index == len(review_symbols) - 1,
                                 on_click=move_to, args=(index + 1,))
                current = st.selectbox("Shortlist", review_symbols, key=active_key)
                st.caption(f"{review_symbols.index(current) + 1} of {len(review_symbols)} · {selected_date}")
            else:
                st.subheader(current)
            render_tv_stock_inspector(
                db=db,
                symbol=current,
                selected_date=selected_date,
                key_prefix=f"scr_tv_{current}",
                chart_height=480,
                show_rsi=True,
                default_ema200=True,
            )

        show_chart()
