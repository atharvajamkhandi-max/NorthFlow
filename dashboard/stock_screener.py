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

RULE_FIELDS = {"Model score":"stock_strength_score", "20D RS %":"rs_20d", "Rel volume":"volume_ratio",
               "Delivery %":"delivery_percentage", "5D return %":"return_5d", "Setup":"setup",
               "20D breakout (1=yes)":"is_breakout_20d"}


def restore_screen(name):
    st.session_state.update(st.session_state.saved_screens[name])
    st.session_state.last_screen_mode = st.session_state.screen_strategy


def reset_filter(key, value):
    st.session_state[key] = value


def remove_rule(index):
    st.session_state.extra_rules = [rule for i,rule in enumerate(st.session_state.extra_rules) if i != index]


def render_stock_screener(db: Database, selected_date: str):
    t = get_theme_tokens()
    meta = get_hierarchy_metadata()
    level_label = meta["label"]
    level_col = meta["col"]
    badge_html = render_hierarchy_badge_inline()

    from dashboard.components.split_screen import observations, render_split, summary
    from dashboard.components.signal_desk import index_strip
    title, actions = st.columns([1, 1.45], vertical_alignment="center")
    custom=st.session_state.get("screen_strategy","Custom screen") in (None,"Custom screen")
    heading="Stock Screener / Custom Scan Builder" if custom else "Stock Screener"
    title.html(f'<div class="nf-heading">{heading}<small>Indian markets · {selected_date} · NSE close</small></div>')
    action_bar = actions.container(horizontal=True, horizontal_alignment="right", gap="small")
    if custom:
        with action_bar.popover("Scanner guide",icon=":material/menu_book:"):
            st.write("Edit either side, then run. ALL requires every rule. ANY requires one. Bars ago 0 uses the latest completed bar. Crosses compare with the preceding bar on the same timeframe.")
            st.write("Weekly bars end Friday and monthly bars at calendar month end. Missing history cannot pass a comparison. Volume SMA includes the current bar. Relative volume uses the preceding average. RSI uses Wilder smoothing. Charts show unshifted studies for the selected timeframe.")
            st.write("Save stores rules in this browser. Share downloads a JSON file for someone else to import and run against their selected universe and session.")
        with action_bar.popover("Examples",icon=":material/lightbulb:"):
            st.write("Trend + momentum · Weekly EMA 21 > Weekly EMA 50 and Daily RSI 14 > Number 55.")
            st.write("Breakout · Daily Close > Daily Highest high 20 with the right side set to 1 bar ago.")
    if action_bar.button("Refresh", icon=":material/refresh:"):
        observations.clear()
        index_strip.clear()
        st.rerun()
    with action_bar.popover("Shadow", icon=":material/science:"):
        if st.toggle("Compare top 20", key="screen_shadow"):
            from dashboard.components.split_screen import shadow_panel
            shadow_panel(selected_date)
    telemetry = st.container()
    indices, fullscreen = st.columns([8,1])
    indices.html(f'<div class="nf-tape">{index_strip(selected_date)}</div>')
    if fullscreen.toggle("Full screen", key="screen_focus"):
        st.html("<style>[data-testid=stSidebar],[data-testid=stHeader]{display:none!important}</style>")

    from analytics.canonical_v3_2_service import get_canonical_stock_quant_score
    from dashboard.components.universe_service import get_current_universe_context, render_universe_status_chip
    u_ctx = get_current_universe_context(selected_date)
    mode = st.segmented_control("Screener workspace", ["Model screen", "Setup groups", "Swing momentum", "INTRA", "Historical EMA scan", "Breakout scan", "Custom screen", "Research radar"], format_func=lambda name: {
        "Model screen": ":material/calculate: Model Screen", "Setup groups": ":material/database: Setup Groups",
        "Swing momentum": ":material/bolt: Swing Momentum", "INTRA": ":material/timer: INTRA",
        "Historical EMA scan": ":material/trending_up: Historical EMA Scan", "Breakout scan": ":material/grid_view: Breakout Scan",
        "Custom screen": ":material/settings: Custom Screen", "Research radar": ":material/radar: Radar"
    }[name], key="screen_strategy", default="Custom screen", label_visibility="collapsed")
    if mode in (None,"Custom screen"):
        from dashboard.components.custom_builder import render
        render(selected_date,u_ctx)
        return
    if mode == "Research radar":
        from dashboard.components.research_radar import render
        render(selected_date, u_ctx)
        return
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
        from dashboard.components.group_results import render_groups
        render_groups(df_stocks, selected_date)
        return

    if mode == "Swing momentum":
        from dashboard.components.swing_momentum import render_swing
        render_swing(df_stocks, selected_date)
        return

    active = st.session_state
    if active.get("last_screen_mode") != mode:
        active.last_screen_mode = mode
    active.setdefault("extra_rules", [])
    active.setdefault("saved_screens", {})
    with action_bar.popover("Save screen", icon=":material/save:"):
        name = st.text_input("Screen name", placeholder="My momentum scan")
        if st.button("Save for this session", disabled=not name.strip()):
            active.saved_screens[name.strip()] = {
                key: active[key] for key in active if key.startswith("scr_") and key not in
                ("scr_open_chart", "scr_equities", "scr_shortlist", "scr_chart_active")}
            active.saved_screens[name.strip()]["extra_rules"] = list(active.extra_rules)
            active.saved_screens[name.strip()]["screen_strategy"] = mode
        for saved in active.saved_screens:
            st.button(f"Load {saved}", key=f"load_screen_{saved}",
                      on_click=restore_screen, args=(saved,))
    rules_bar = st.container(horizontal=True, gap="small", key="rule_chips")
    toolbar = st.container(horizontal=True, vertical_alignment="center", gap="small")
    request = st.session_state.pop("screener_group", None)
    if request:
        active.extra_rules = []
        field, group = request
        st.session_state.update(scr_sec_sel=group if field == "macro_sector" else "All Macro Sectors",
                                scr_hier_sel=group if field != "macro_sector" else f"All {meta['plural']}",
                                scr_min_score=0.0, scr_search="", scr_act_sel="All Actions",
                                scr_trend_sel="All Trends", scr_ema_rule="Any", scr_min_volume=0.0,
                                scr_quick_scan="All matches")
    search_sym = toolbar.text_input("Find a stock", placeholder="Search symbol, company or sector…", key="scr_search", label_visibility="collapsed", width=220)
    controls = toolbar.popover("Filters")
    quick = controls.segmented_control("Quick scan", ["All matches", "Volume expansion", "Trend leaders", "Fresh breakouts", "Ranked EMA 20"],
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
        period = period_col.selectbox("EMA period", [9, 20, 21, 50, 100, 200], index=1, key="scr_period")
        rule = rule_col.segmented_control("Close relative to EMA", ["Any", "Above", "Below"], default="Any", key="scr_ema_rule")
        min_volume = st.number_input("Minimum relative volume (×)", min_value=0.0, step=0.25,
                                     key="scr_min_volume", help="Use 2 for volume at least twice the stock’s baseline. Zero includes all volumes.")

    from analytics.setup_patterns import ALL_FAMILIES
    setup_filter = controls.multiselect("Setup type (research)", ALL_FAMILIES, key="scr_setup_types")
    fresh = observations(selected_date)
    df_stocks = df_stocks.merge(fresh, on="symbol", how="inner", validate="one_to_one")
    df_stocks["setup"] = np.select([
        df_stocks.is_breakout_20d.eq(1), df_stocks.volume_ratio.gt(2),
        df_stocks.low.le(df_stocks.ema20) & df_stocks.close.gt(df_stocks.ema20)
    ], ["20D breakout", "Vol spike", "EMA 20 reclaim"], default="—")
    if quick == "Ranked EMA 20":
        df_stocks = df_stocks[(df_stocks.low<=df_stocks.ema20)&(df_stocks.close>df_stocks.ema20)&(df_stocks.volume>0)].sort_values(
            ["stock_strength_score","symbol"],ascending=[False,True]).head(20)
        st.caption("Top 20 EMA 20 reclaims by v3.2 within the universe, before additional filters.")
    if mode == "Breakout scan":
        df_stocks = df_stocks[df_stocks.is_breakout_20d.eq(1)]
    with rules_bar:
        for field_key, current, default in [
            ("scr_sec_sel", sel_sec, "All Macro Sectors"),
            ("scr_hier_sel", sel_hier, f"All {meta['plural']}"),
            ("scr_act_sel", sel_action, "All Actions"),
            ("scr_trend_sel", sel_trend, "All Trends"),
            ("scr_quick_scan", quick, "All matches"),
            ("scr_ema_rule", rule, "Any"),
            ("scr_setup_types", setup_filter, []),
        ]:
            if current and current != default:
                label = ", ".join(current) if isinstance(current, list) else current
                if field_key == "scr_ema_rule":
                    label = f"{current} EMA {period}"
                st.button(f"{label} ×", key=f"chip_{field_key}", on_click=reset_filter, args=(field_key,default))
        if min_lead_score:
            st.button(f"Score ≥ {min_lead_score:g}  ×", on_click=reset_filter, args=("scr_min_score",0.0))
        if min_volume:
            st.button(f"Rel vol ≥ {min_volume:g}×  ×", on_click=reset_filter, args=("scr_min_volume",0.0))
        if mode == "Breakout scan":
            st.button("20D breakout  ×", on_click=reset_filter, args=("screen_strategy","Model screen"))
        for i, (field, op, value) in enumerate(active.extra_rules):
            st.button(f"{field} {op} {value}  ×", key=f"remove_rule_{i}", on_click=remove_rule, args=(i,))
        with st.popover("＋ Add filter rule"):
            field = st.selectbox("Field", list(RULE_FIELDS))
            if field == "Setup":
                op = "="
                value = st.selectbox("Pattern", ["20D breakout","Vol spike","EMA 20 reclaim"])
            else:
                op = st.selectbox("Operator", [">", "≥", "<", "≤"])
                value = st.number_input("Threshold", value=0.0, step=0.5)
            if st.button("Apply rule"):
                if (field, op, value) not in active.extra_rules:
                    active.extra_rules = [*active.extra_rules,(field,op,value)]
                st.rerun()
    for field, op, value in active.extra_rules:
        column = df_stocks[RULE_FIELDS[field]]
        compare = {">":column.gt, "≥":column.ge, "<":column.lt, "≤":column.le, "=":column.eq}
        df_stocks = df_stocks[compare[op](value)]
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
            filtered_df['company_name'].str.lower().str.contains(q, regex=False, na=False) |
            filtered_df.macro_sector.str.contains(q, case=False, regex=False, na=False) |
            filtered_df.industry.str.contains(q, case=False, regex=False, na=False)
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
    sort_by = toolbar.selectbox("Rank matches by", list(order), key="scr_rank_by", label_visibility="collapsed", width=145)
    filtered_df = filtered_df.sort_values([order[sort_by], "symbol"],
                                         ascending=[sort_by == "1D decline", True]).reset_index(drop=True)
    filtered_df['Rank'] = np.arange(1, len(filtered_df) + 1)

    with telemetry:
        summary(filtered_df, u_ctx["eligible_count"])
    display = toolbar.selectbox("View", ["Split desk","Classic views"], label_visibility="collapsed", width=115)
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

    df_disp["Delivery %"] = filtered_df.delivery_percentage
    df_disp["Setup"] = filtered_df.setup
    df_disp["Market cap (Cr)"] = filtered_df.cap
    action_bar.download_button("Export CSV", df_disp.to_csv(index=False).encode("utf-8-sig"),
                               icon=":material/download:", file_name=f"screen-{selected_date}.csv", mime="text/csv", on_click="ignore")
    symbols = df_disp["Symbol"].drop_duplicates().tolist()
    with toolbar.popover("Compare"):
        shortlist = st.multiselect("Chart shortlist", symbols, key="scr_shortlist")
        if len(shortlist) > 1:
            st.dataframe(df_disp[df_disp.Symbol.isin(shortlist)].set_index("Symbol").T, height=260)
        review, export = st.columns(2)
        if review.button("Review shortlist", disabled=not shortlist):
            st.session_state["scr_open_chart"] = shortlist[0]
        from dashboard.components.excel_export import excel_bytes
        export.download_button("Download Excel", excel_bytes(df_disp), file_name=f"northflow-screen-{selected_date}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        export.download_button("Export filtered results", df_disp.to_csv(index=False).encode("utf-8-sig"),
                               file_name=f"northflow-screen-{selected_date}.csv", mime="text/csv")

    from dashboard.components.chart_grid import show_gallery
    with toolbar.popover("Bulk action"):
        st.download_button("Download symbols", "\n".join(symbols), "symbols.txt", key="bulk_symbols")
        st.download_button("TradingView list", ",".join("NSE:"+s for s in symbols), "tradingview.txt", key="bulk_tv")
    if display == "Split desk":
        render_split(filtered_df, selected_date)
        gallery = True
    else:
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
