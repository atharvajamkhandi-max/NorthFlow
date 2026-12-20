"""Compact sector rankings with drill-down and the full filtered result set."""
from html import escape

import pandas as pd
import streamlit as st


def render_directory(sectors):
    pages = (len(sectors) + 7) // 8
    page = st.selectbox("Results page", range(pages), format_func=lambda i: f"{i * 8 + 1}–{min((i + 1) * 8, len(sectors))} of {len(sectors)} sectors")
    for row in sectors.iloc[page * 8:(page + 1) * 8].itertuples():
        name = str(row.sector)
        with st.container(border=True):
            detail, action = st.columns([5, 1], vertical_alignment="center")
            score = "—" if pd.isna(row.strength_score) else f"{row.strength_score:.0f}"
            move = "—" if pd.isna(row.avg_return_5d) else f"{row.avg_return_5d:+.2f}%"
            direction = "gain" if row.avg_return_5d >= 0 else "loss"
            bar = "" if pd.isna(row.strength_score) else (
                f'<meter min="0" max="100" value="{float(row.strength_score)}" aria-label="Strength"></meter>'
            )
            state_class = {"LEADING": "gain", "ACCUMULATION": "gain", "WEAK": "loss",
                           "DISTRIBUTION": "loss"}.get(str(row.flow_state), "")
            detail.html(f"""<div class="sector-result">
              <div class="sector-name"><small>#{row.Rank} · {int(row.stock_count)} equities</small>
                <strong>{escape(name.title())}</strong></div>
              <span class="flow-pill {state_class}">{escape(str(row.flow_state).title())}</span>
              <div><small>Strength</small><b>{score}</b>{bar}</div>
              <div><small>5D return</small><b class="{direction}">{move}</b></div>
            </div>""")
            if action.button("Explore", key=f"directory_open_{name}", icon=":material/arrow_forward:"):
                st.session_state["explorer_active_sector"] = name
                st.rerun()
