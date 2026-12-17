"""A bounded, two-column gallery shared by all stock discovery views."""
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dashboard.components.carbon_chart import render_chart

from database.db import Database
from dashboard.components.theme import get_theme_tokens


@st.cache_data(ttl=300, max_entries=128, show_spinner=False)
def price_bars(symbols, end):
    marks = ",".join("?" for _ in symbols)
    with Database().get_connection() as conn:
        return pd.read_sql_query(
            f"SELECT symbol,date,open,high,low,close FROM daily_prices WHERE symbol IN ({marks}) AND date<=? ORDER BY symbol,date",
            conn, params=[*symbols, end])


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
    bars = price_bars(tuple(visible.symbol), end)
    t = get_theme_tokens()
    for i, row in enumerate(visible.itertuples()):
        if i % 2 == 0:
            columns = st.columns(2)
        with columns[i % 2].container(border=True):
            st.markdown(f"**{row.symbol}**")
            st.caption(str(getattr(row, "company_name", row.symbol)))
            group = getattr(row, "basic_industry", None) or getattr(row, "industry", None)
            if pd.notna(group) and group:
                st.caption(str(group))
            stock = bars[bars.symbol == row.symbol]
            if stock.empty:
                st.caption("No candles available for this period.")
            else:
                last = stock.iloc[-1]
                st.markdown(f"₹{last.close:,.2f}  ·  {last.date}")
                fig = go.Figure(go.Candlestick(x=stock.date, open=stock.open, high=stock.high,
                    low=stock.low, close=stock.close, increasing_line_color=t["positive"],
                    decreasing_line_color=t["negative"], name=row.symbol))
                fig.update_layout(height=180, margin=dict(l=0,r=4,t=4,b=3),
                    xaxis_rangeslider_visible=False, xaxis_type="category", xaxis_nticks=3,
                    yaxis_side="right", showlegend=False, paper_bgcolor=t["card_bg"],
                    plot_bgcolor=t["card_bg"], font_color=t["text_muted"])
                if hasattr(row, "buy_zone_min"):
                    fig.add_hrect(y0=row.buy_zone_min, y1=row.buy_zone_max, fillcolor=t["positive"],
                                  opacity=.14, line_width=0)
                    for label, price, color in [("Stop", row.stop_loss_price, t["negative"]),
                                                ("T1", row.target_1_price, t["positive"]),
                                                ("T2", row.target_2_price, t["positive"])]:
                        fig.add_hline(y=price, line_color=color, line_dash="dot",
                                      annotation_text=label)
                    st.caption(f"{row.pattern} · Entry ₹{row.buy_zone_min:.2f}–{row.buy_zone_max:.2f} · Target 1 reward/risk {row.rr_ratio:.1f}×")
                render_chart(fig, key=f"{key}_bar_{row.symbol}", config={"displayModeBar":False})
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
