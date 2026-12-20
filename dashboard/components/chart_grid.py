"""A bounded, two-column gallery shared by all stock discovery views."""
import math

import pandas as pd
import streamlit as st
from dashboard.components.signal_desk import chart_bars
from dashboard.components.tv_chart import render_tv_candlestick_chart


def open_chart(symbol):
    st.session_state["nav_page"] = "🕯️ Chart Terminal"
    st.session_state["chart_request"] = symbol


def chart_grid(rows, end, key):
    rows = rows.drop_duplicates("symbol").reset_index(drop=True)
    if rows.empty:
        st.info("No matching stocks for this session.")
        return
    pages = math.ceil(len(rows) / 4)
    page = 1
    if pages > 1:
        page = int(st.number_input("Chart page", 1, pages, key=f"{key}_page"))
    start = (page - 1) * 4
    visible = rows.iloc[start:start + 4]
    st.caption(f"{start + 1}–{start + len(visible)} of {len(rows):,} stocks · daily candles through {end}")
    bars = chart_bars(tuple(visible.symbol), end)
    for i, row in enumerate(visible.itertuples()):
        if i % 2 == 0:
            columns = st.columns(2)
        with columns[i % 2].container(border=True):
            st.markdown(f"**{row.symbol}**")
            st.caption(str(getattr(row, "company_name", row.symbol)))
            group = getattr(row, "basic_industry", None) or getattr(row, "industry", None)
            if pd.notna(group) and group:
                st.caption(str(group))
            stock = pd.DataFrame(bars.get(row.symbol, []), columns=[
                "date", "open", "high", "low", "close", "volume", "delivery_percentage"])
            if stock.empty:
                st.caption("No candles available for this period.")
            else:
                for period in (20, 50):
                    stock[f"ema{period}"] = stock.close.ewm(
                        span=period, adjust=False, min_periods=period).mean()
                render_tv_candlestick_chart(stock.tail(100).reset_index(drop=True),
                                            row.symbol, height=275)
            st.button("Open " + row.symbol + " chart", key=f"{key}_open_{row.symbol}",
                      on_click=open_chart, args=(row.symbol,))


def show_gallery(rows, end, key):
    mode = st.segmented_control("Stock display", ["Stock desk", "Chart grid", "Table"], default="Stock desk",
                                key=f"{key}_display", selection_mode="single", label_visibility="collapsed")
    if mode == "Stock desk" or mode is None:
        from dashboard.components.signal_desk import inline_results
        inline_results(rows, end, key)
        return True
    if mode == "Chart grid":
        chart_grid(rows, end, key)
        return True
    return False
