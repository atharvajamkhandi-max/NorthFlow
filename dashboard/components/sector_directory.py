"""Sector directory and market context for the selected NSE session."""
from contextlib import closing
from html import escape

import pandas as pd
import streamlit as st

from database.db import Database

STATES = ("LEADING", "ACCUMULATION", "IMPROVING", "WEAKENING", "LAGGING")


@st.cache_data(ttl=300, max_entries=12, show_spinner=False)
def sector_history(day, symbols):
    with closing(Database().get_connection()) as db:
        frame = pd.read_sql_query("""
            SELECT m.date,m.symbol,v.sector,m.above_20ema,m.return_1d
            FROM stock_metrics m JOIN stock_classification_master_v3 v ON m.symbol=v.symbol
            WHERE m.date IN (SELECT DISTINCT date FROM stock_metrics WHERE date<=?
                              ORDER BY date DESC LIMIT 6)
        """, db, params=[day])
    return frame[frame.symbol.isin(symbols)].groupby(["date", "sector"]).agg(
        breadth=("above_20ema","mean"), move=("return_1d","mean")).reset_index()


def spark(values):
    if len(values) < 2:
        return "Waiting for a second session"
    span = max(max(values) - min(values), 1)
    points = [((i * 100 / (len(values) - 1)), 90 - 80 * (v - min(values)) / span)
              for i, v in enumerate(values)]
    edge = ", ".join(f"{x:.2f}% {y:.2f}%" for x, y in points)
    outline = ", ".join(f"{x:.2f}% {y+4:.2f}%" for x,y in reversed(points))
    return f"""<div style="position:relative;height:52px;margin-top:5px">
      <div style="position:absolute;inset:0;background:linear-gradient(currentColor,transparent);opacity:.3;clip-path:polygon({edge},100% 100%,0 100%)"></div>
      <div style="position:absolute;inset:0;background:currentColor;clip-path:polygon({edge},{outline})"></div>
      </div>"""


def render_widgets(frame, raw, day):
    counts = frame.flow_state.value_counts()
    total = len(frame)
    bars, legend, summary = [], [], []
    for state in STATES:
        count = int(counts.get(state, 0))
        color = f"var(--{state})"
        bars.append(f'<i style="background:{color};width:{count/total:.3%}"></i>')
        legend.append(f'<span><i style="background:{color}"></i>{state.title()}<b>{count}</b></span>')
        summary.append(f'<span style="color:{color}">{count}</span> {state.title()}')
    history = sector_history(day, tuple(sorted(raw.symbol.unique())))
    series = history.groupby("date").breadth.mean().dropna().mul(100).tolist()
    trend = "Insufficient history"
    tone = "positive"
    if len(series) > 1:
        delta = series[-1] - series[0]
        tone = "positive" if delta >= 0 else "negative"
        trend = f"{len(series)-1} sessions · {delta:+.1f} pp"
    moves = history.pivot(index="sector", columns="date", values="move")
    tiles = []
    for item in frame.nlargest(5, "avg_return_1d").itertuples():
        cells = []
        for value in moves.reindex([item.sector]).iloc[0]:
            hue = "positive" if value >= 0 else "negative"
            opacity = min(1, .2 + abs(value)/5) if pd.notna(value) else 0
            cells.append(f'<i class="{hue}" style="opacity:{opacity}"></i>')
        tiles.append(f'<div class="heat-row"><span>{"".join(cells)}</span>'
                     f'<label>{escape(item.sector.title())}</label><b>{item.avg_return_1d:+.2f}%</b></div>')
    leaders = counts.get("LEADING",0) + counts.get("ACCUMULATION",0)
    st.html(f"""<div class="pulse">
      <div><b>{total}</b> Total sectors</div><div><b>{raw.symbol.nunique():,}</b> Equities covered</div>
      <div><b>{leaders}</b> Leading / accumulating</div><div>Mean breadth <b>{frame.breadth_20.mean():.1f}%</b></div>
      <div>{" · ".join(summary)}</div></div>
      <div class="telemetry">
      <section><strong>Sector momentum · Top 5 by 1D return</strong>{"".join(tiles)}</section>
      <section><strong>Flow state distribution</strong><div class="statebar">{"".join(bars)}</div>
      <div class="legend">{"".join(legend)}</div></section>
      <section><strong>Sector breadth trend</strong>Above EMA 20 · <span class="{tone}">{trend}</span>
      <div class="{tone}">{spark(series)}</div></section></div>""")


def render_directory(sectors):
    pages = (len(sectors)+7)//8
    with st.container(key="rankings", gap=None):
        body = st.container(gap=None)
        page = st.selectbox("Results page", range(pages), label_visibility="collapsed",
                            format_func=lambda i: f"Showing {i*8+1}–{min((i+1)*8,len(sectors))} of {len(sectors)} sectors    ·    Page {i+1} of {pages}")
        with body:
            st.html('<div class="rankline rankhead"><span>Rank &amp; sector name</span><span>Equities</span>'
                    '<span>Flow state</span><span>Strength score</span><span>5D return</span>'
                    '<span>1M · 20D</span><span>Breadth › EMA 20</span><span>Top stock</span></div>')
            for row in sectors.iloc[page*8:(page+1)*8].itertuples():
                detail, action = st.columns([11,1], gap=None, vertical_alignment="center")
                tone = row.flow_state if row.flow_state in STATES else "LAGGING"
                breadth = getattr(row,"breadth_20",None)
                label = "—"
                if pd.notna(breadth):
                    level = "High" if breadth >= 70 else "Med" if breadth >= 50 else "Mod"
                    label = f"{breadth:.1f}% ({level})"
                returns = []
                for value in [row.avg_return_5d, getattr(row,"avg_return_20d",None)]:
                    if pd.isna(value):
                        returns.append("<span>—</span>")
                    else:
                        color = "positive" if value >= 0 else "negative"
                        returns.append(f'<span class="{color}">{value:+.2f}%</span>')
                detail.html(f"""<div class="rankline" style="--tone:var(--{tone})">
                    <strong title="{escape(row.sector)}">#{row.Rank} · {escape(row.sector.title())}</strong>
                    <span>{row.stock_count}</span><span><b class="statepill">{tone}</b></span>
                    <span>{row.strength_score:.0f} /100 <i class="scorebar" style="--score:{row.strength_score}%"></i></span>
                    {"".join(returns)}<span>{label}</span><span>{escape(str(getattr(row,"leader","—")))}</span></div>""")
                if action.button("Explore →", key=f"directory_open_{row.sector}"):
                    st.session_state["explorer_active_sector"] = row.sector
                    st.rerun()
