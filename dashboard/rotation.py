"""Observed relative-strength rotation across the selected equity universe."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dashboard.components.carbon_chart import render_chart

from database.db import Database
from dashboard.components.global_state import get_hierarchy_metadata
from dashboard.components.market_brief import open_group
from dashboard.components.theme import get_theme_tokens
from dashboard.components.topbar import render_topbar
from dashboard.components.universe_service import get_current_universe_context, render_universe_status_chip


@st.cache_data(ttl=300, max_entries=24, show_spinner=False)
def rotation_history(end, column, symbols):
    if column not in ("macro_sector", "industry", "basic_industry"):
        raise ValueError("Unknown classification")
    with Database().get_connection() as conn:
        data = pd.read_sql_query(f"""
            SELECT m.date, s.{column} AS name, m.symbol, m.rs_20d, m.rs_5d
            FROM stock_metrics m JOIN stocks s ON s.symbol=m.symbol
            WHERE s.active=1 AND s.{column} IS NOT NULL AND m.rs_20d IS NOT NULL AND m.rs_5d IS NOT NULL
            AND m.date IN (SELECT DISTINCT date FROM stock_metrics WHERE date<=? ORDER BY date DESC LIMIT 10)
            """, conn, params=[end])
    if symbols is not None:
        data = data[data.symbol.isin(symbols)]
    return data.groupby(["date","name"], as_index=False).agg(
        long_rs=("rs_20d","mean"), short_rs=("rs_5d","mean"), stocks=("symbol","nunique"))


def render_rotation_map(db, selected_date):
    meta = get_hierarchy_metadata()
    t = get_theme_tokens()
    render_topbar(selected_date, page_title="Rotation map")
    universe = get_current_universe_context(selected_date)
    render_universe_status_chip(universe)
    history = rotation_history(selected_date, meta["col"], universe["eligible_symbols_tuple"] if universe["is_filtered"] else None)
    if history.empty:
        st.info("No dated relative-strength observations for this selection.")
        return
    date_col, size_col = st.columns([2,1])
    dates = sorted(history.date.unique())
    date = date_col.select_slider("Replay session", dates, value=dates[-1]) if len(dates)>1 else dates[0]
    minimum = size_col.number_input("Minimum stocks per group", 1, value=5, key="rot_min_stocks")
    frame = history[(history.date==date) & (history.stocks>=minimum)].copy()
    if frame.empty:
        st.info("Lower the minimum stock count to see groups in this session.")
        return
    frame["phase"] = "Lagging"
    frame.loc[frame.short_rs.ge(0), "phase"] = "Recovering"
    frame.loc[frame.long_rs.ge(0), "phase"] = "Cooling"
    frame.loc[frame.long_rs.ge(0) & frame.short_rs.ge(0), "phase"] = "Leading"
    colors = {"Leading":t["positive"], "Recovering":"#53a8de", "Cooling":t["warning"], "Lagging":t["negative"]}
    st.caption("Each dot is a group. Right means stronger 20-session relative performance. Up means stronger five-session relative performance.")
    chart_col, detail = st.columns([2.3,1])
    with detail:
        name = st.selectbox("Trace a group", frame.sort_values("short_rs",ascending=False).name)
        row = frame[frame.name.eq(name)].iloc[0]
        with st.container(border=True):
            st.markdown(f"**{name}**")
            st.caption(f"{row.phase} · {row.stocks} stocks · {date}")
            st.metric("20-session relative strength", f"{row.long_rs:+.2f}%")
            st.metric("5-session relative strength", f"{row.short_rs:+.2f}%")
        st.button("Screen this group", on_click=open_group,args=(name,))
        if date != selected_date:
            st.caption(f"The screener opens on the active session, {selected_date}.")
    fig = go.Figure()
    for phase, color in colors.items():
        group = frame[frame.phase.eq(phase)]
        fig.add_scatter(x=group.long_rs,y=group.short_rs,mode="markers",name=f"{phase} · {len(group)}",
            text=group.name,marker=dict(size=9,color=color,opacity=.72),
            hovertemplate="%{text}<br>20D RS %{x:.2f}%<br>5D RS %{y:.2f}%<extra></extra>")
    trail = history[(history.name==name)&(history.date<=date)&(history.stocks>=minimum)].set_index("date").reindex([d for d in dates if d<=date])
    fig.add_scatter(x=trail.long_rs,y=trail.short_rs,text=trail.index,mode="lines+markers",
        name=name,line=dict(color=t["text_primary"],width=2),marker=dict(size=5),
        hovertemplate="%{text}<br>20D RS %{x:.2f}%<br>5D RS %{y:.2f}%<extra></extra>")
    fig.add_scatter(x=[row.long_rs],y=[row.short_rs],mode="markers",marker=dict(size=16,symbol="diamond-open",color=t["accent"]),showlegend=False,hoverinfo="skip")
    fig.add_hline(y=0,line_color=t["text_muted"],line_dash="dot")
    fig.add_vline(x=0,line_color=t["text_muted"],line_dash="dot")
    fig.update_layout(height=445,margin=dict(l=5,r=8,t=10,b=5),legend=dict(orientation="h",y=-.2),
        xaxis_title="20-session relative strength (%)",yaxis_title="5-session relative strength (%)",
        paper_bgcolor=t["card_bg"],plot_bgcolor=t["card_bg"],font_color=t["text_primary"])
    render_chart(fig,container=chart_col,config={"displaylogo":False})
    chart_col.caption("Trail follows recorded sessions. The diamond marks the selected date.")
