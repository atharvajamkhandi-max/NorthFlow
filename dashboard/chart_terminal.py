"""
TradingView Interactive Chart Terminal & Trade Level Visual Tracker.
Allows searching any active NSE stock, inspecting OHLCV candlesticks, EMAs,
delivery percentage, NIFTY Smallcap 250 comparison, and plotting custom Entry/SL/Target levels.
"""

from __future__ import annotations

import textwrap
import pandas as pd
import streamlit as st
from dashboard.components.carbon_chart import render_chart

from database.db import Database
from dashboard.components.topbar import render_topbar
from dashboard.components.theme import get_theme_tokens
from dashboard.components.tv_chart import render_tv_stock_inspector
from dashboard.components.universe_service import (
    get_current_universe_context,
    render_universe_status_chip,
)


def render_chart_terminal(db: Database, selected_date: str):
    t = get_theme_tokens()
    render_topbar(selected_date, page_title="TradingView Chart Terminal & Visual Tracker")

    u_ctx = get_current_universe_context(selected_date)
    render_universe_status_chip(u_ctx)

    if u_ctx["is_filtered"] and u_ctx["eligible_count"] == 0:
        st.info(
            f"No eligible equities found in the active market universe ({u_ctx['chip_label']}) "
            f"for session {selected_date}."
        )
        return

    with db.get_connection() as conn:
        if u_ctx["is_filtered"] and u_ctx["eligible_symbols"]:
            sym_list = list(u_ctx["eligible_symbols"])
            ph = ",".join(["?"] * len(sym_list))
            sql = f"""
                SELECT s.symbol, s.company_name, s.macro_sector, s.industry,
                       COALESCE(m.close, 0.0) AS close,
                       COALESCE(m.leadership_score, 0.0) AS leadership_score,
                       COALESCE(m.rs_20d, 0.0) AS rs_20d,
                       COALESCE(m.is_breakout_20d, 0) AS is_breakout_20d
                FROM stocks s
                LEFT JOIN stock_metrics m ON s.symbol = m.symbol AND m.date = ?
                WHERE s.active = 1 AND s.symbol IN ({ph})
                ORDER BY COALESCE(m.leadership_score, 0.0) DESC, s.symbol ASC
            """
            df_univ = pd.read_sql_query(sql, conn, params=[selected_date] + sym_list)
        else:
            sql = """
                SELECT s.symbol, s.company_name, s.macro_sector, s.industry,
                       COALESCE(m.close, 0.0) AS close,
                       COALESCE(m.leadership_score, 0.0) AS leadership_score,
                       COALESCE(m.rs_20d, 0.0) AS rs_20d,
                       COALESCE(m.is_breakout_20d, 0) AS is_breakout_20d
                FROM stocks s
                LEFT JOIN stock_metrics m ON s.symbol = m.symbol AND m.date = ?
                WHERE s.active = 1
                ORDER BY COALESCE(m.leadership_score, 0.0) DESC, s.symbol ASC
            """
            df_univ = pd.read_sql_query(sql, conn, params=[selected_date])

    if df_univ.empty:
        st.warning(f"No equity records found for session {selected_date}.")
        return

    # Build display options: "SYMBOL — Company Name (Industry)"
    df_univ["label"] = (
        df_univ["symbol"].astype(str)
        + " — "
        + df_univ["company_name"].fillna("").str.slice(0, 34)
        + " ("
        + df_univ["industry"].fillna("-")
        + ")"
    )
    options = df_univ["label"].tolist()
    sym_by_label = dict(zip(df_univ["label"], df_univ["symbol"]))
    label_by_sym = dict(zip(df_univ["symbol"], df_univ["label"]))

    incoming = st.session_state.pop("chart_request", None)
    if incoming in label_by_sym:
        st.session_state["tv_terminal_symbol"] = incoming
        st.session_state["tv_terminal_quick_mode"] = "All Universe (By Score)"
        st.session_state["tv_terminal_stock_select"] = label_by_sym[incoming]

    # Quick discovery filter + stock selector
    c_sel, c_preset = st.columns([2.6, 1.4])
    with c_preset:
        quick_mode = st.selectbox(
            "Quick Discovery List",
            ["All Universe (By Score)", "Top 20D Breakouts", "Top 20D Relative Strength"],
            index=0,
            key="tv_terminal_quick_mode",
        )
        if quick_mode == "Top 20D Breakouts":
            sub_opts = df_univ[df_univ["is_breakout_20d"] == 1]["label"].tolist() or options
        elif quick_mode == "Top 20D Relative Strength":
            sub_opts = df_univ.sort_values("rs_20d", ascending=False)["label"].head(100).tolist()
        else:
            sub_opts = options

    default_sym = st.session_state.get("tv_terminal_symbol")
    default_label = label_by_sym.get(default_sym)
    default_idx = sub_opts.index(default_label) if default_label in sub_opts else 0

    with c_sel:
        chosen_label = st.selectbox(
            "Select / Search NSE Stock",
            sub_opts,
            index=default_idx,
            key="tv_terminal_stock_select",
        )
    chosen_symbol = sym_by_label[chosen_label]
    st.session_state["tv_terminal_symbol"] = chosen_symbol

    # Optional visual trade tracker levels
    trade_levels = None
    with st.expander("🎯 Plot Entry / Stop-Loss / Target Price Lines on Chart (Optional Tracker)", expanded=False):
        row_info = df_univ[df_univ["symbol"] == chosen_symbol].iloc[0]
        cmp_default = float(row_info["close"]) if float(row_info["close"]) > 0 else 100.0
        p1, p2, p3, p4, p5 = st.columns([0.9, 1.0, 1.0, 1.0, 1.0])
        with p1:
            enable_levels = st.checkbox("Show Levels", value=False, key=f"tv_lv_on_{chosen_symbol}")
        with p2:
            entry_p = st.number_input("Entry (₹)", value=round(cmp_default, 2), min_value=0.05, step=1.0, key=f"tv_lv_ent_{chosen_symbol}")
        with p3:
            sl_p = st.number_input("Stop-Loss (₹)", value=round(cmp_default * 0.96, 2), min_value=0.05, step=1.0, key=f"tv_lv_sl_{chosen_symbol}")
        with p4:
            t1_p = st.number_input("Target 1 (₹)", value=round(cmp_default * 1.06, 2), min_value=0.05, step=1.0, key=f"tv_lv_t1_{chosen_symbol}")
        with p5:
            t2_p = st.number_input("Target 2 (₹)", value=round(cmp_default * 1.12, 2), min_value=0.05, step=1.0, key=f"tv_lv_t2_{chosen_symbol}")

        if enable_levels and entry_p > 0:
            risk_pct = max((entry_p - sl_p) / entry_p * 100.0, 0.0)
            rew1_pct = (t1_p - entry_p) / entry_p * 100.0
            rew2_pct = (t2_p - entry_p) / entry_p * 100.0
            rr = (rew1_pct / risk_pct) if risk_pct > 0 else 0.0
            st.caption(
                f"Risk: **-{risk_pct:.2f}%** · Target 1: **+{rew1_pct:.2f}%** · "
                f"Target 2: **+{rew2_pct:.2f}%** · R:R = **1 : {rr:.2f}**"
            )
            trade_levels = {
                "entry_price": entry_p,
                "stop_loss_price": sl_p,
                "target_1_price": t1_p,
                "target_2_price": t2_p,
            }

    view = st.segmented_control("Chart workspace", ["Price chart","Delivery trend","Session records"],default="Price chart") or "Price chart"
    if view == "Price chart":
        # Render TradingView Candlestick Chart
        render_tv_stock_inspector(
            db=db,
            symbol=chosen_symbol,
            selected_date=selected_date,
            trade_levels=trade_levels,
            key_prefix=f"tv_term_{chosen_symbol}",
            default_timeframe="6M",
            chart_height=470,
        )

        return

    # Recent NSE Bhavcopy & Delivery table from local SQLite
    with db.get_connection() as conn:
        df_recent = pd.read_sql_query(
            """
            SELECT date, symbol, series, open, high, low, close, previous_close, volume, delivery_percentage
            FROM daily_prices
            WHERE symbol = ? AND date <= ?
            ORDER BY date DESC
            LIMIT 20
            """,
            conn,
            params=[chosen_symbol, selected_date],
        )

    from dashboard.components.delivery import with_reported_delivery
    df_recent = with_reported_delivery(df_recent)
    if view == "Delivery trend":
        valid=df_recent.sort_values("date").set_index("date").delivery_percentage
        if valid.dropna().empty:
            st.info("No reported delivery percentages in this window.")
            return
        st.caption(f"{chosen_symbol} · delivered quantity as a share of traded quantity · {valid.count()} reported sessions")
        import plotly.graph_objects as go
        palette = get_theme_tokens()
        fig=go.Figure(go.Scatter(x=valid.index,y=valid,mode="lines+markers",connectgaps=False,
                                 line=dict(color=palette["accent"]),hovertemplate="%{x}<br>%{y:.1f}% delivered<extra></extra>"))
        fig.update_layout(height=295,margin=dict(l=8,r=12,b=10,t=10),yaxis=dict(range=[0,100],ticksuffix="%"),
                          paper_bgcolor=palette["card_bg"],plot_bgcolor=palette["card_bg"],font_color=palette["text_secondary"])
        render_chart(fig,config={"displayModeBar":False})
        return

    if not df_recent.empty:
        st.markdown("##### 📋 Recent NSE Bhavcopy Sessions (Last 20 Days)")
        df_disp = df_recent.drop(columns=["symbol","series"]).rename(columns={
            "date": "Date",
            "open": "Open",
            "high": "High",
            "low": "Low",
            "close": "Close",
            "previous_close": "Prev Close",
            "volume": "Volume",
            "delivery_percentage": "Delivery %",
        })
        st.dataframe(
            df_disp,
            use_container_width=True,
            hide_index=True,
            height=280,
            column_config={
                "Open": st.column_config.NumberColumn("Open", format="₹%.2f"),
                "High": st.column_config.NumberColumn("High", format="₹%.2f"),
                "Low": st.column_config.NumberColumn("Low", format="₹%.2f"),
                "Close": st.column_config.NumberColumn("Close", format="₹%.2f"),
                "Prev Close": st.column_config.NumberColumn("Prev Close", format="₹%.2f"),
                "Volume": st.column_config.NumberColumn("Volume", format="%d"),
                "Delivery %": st.column_config.NumberColumn("Delivery %", format="%.1f%%"),
            },
        )
