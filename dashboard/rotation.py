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
    view = st.segmented_control("Rotation view", ["Historical", "Projected"], default="Historical")
    if view == "Projected":
        from dashboard.components.hierarchy_service import get_aggregated_hierarchy_intelligence
        symbols = universe["eligible_symbols_tuple"] if universe["is_filtered"] else None
        data, _ = get_aggregated_hierarchy_intelligence(selected_date, hierarchy_level_key=None, eligible_symbols=symbols)
        if data.empty:
            st.info("No eligible groups for the selected session.")
            return
        st.caption("Momentum wheel projections are model estimates. Historical shows observed relative strength.")
        render_wheel(data, meta["label"])
        return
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


def render_wheel(df_agg, level_label):
    import textwrap
    from dashboard.components.charts import plot_industry_rotation_trail
    from dashboard.components.global_state import render_hierarchy_badge_inline
    badge_html = render_hierarchy_badge_inline()
    # 1. ROTATION MOMENTUM WHEEL WITH PROMINENT GUIDE
    st.markdown(textwrap.dedent(f"""<div class="flow-card">
<div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
<div>
<span style="font-weight: 800; font-size: 0.95rem; color: var(--nf-ink); letter-spacing: 0.04em;">🔄 {level_label.upper()} ROTATION MOMENTUM WHEEL (PAST → PRESENT → PROJECTED)</span>
<span style="font-size: 0.70rem; color: var(--nf-muted); margin-left: 8px;">(Tracks clockwise sector rotation through 4 institutional phases)</span>
</div>
<div>{badge_html}</div>
</div>
"""), unsafe_allow_html=True)

    if not df_agg.empty:
        wheel_options = ["🌟 Balanced Quadrant Movers (Full Clockwise Cycle)"] + df_agg['entity_name'].tolist()
        selected_wheel_item = st.selectbox("Focus / Highlight Industry on Momentum Wheel:", wheel_options, index=0, key="rot_wheel_select")
        hl_name = None if selected_wheel_item.startswith("🌟") else selected_wheel_item

        fig_rot = plot_industry_rotation_trail(df_agg, label_col="entity_name", highlight_name=hl_name)
        render_chart(fig_rot, use_container_width=True, config={'displayModeBar': False})

    # Plain English 4-Phase How-To-Read Guide
    st.markdown(textwrap.dedent("""<div style="background: var(--nf-panel); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; padding: 12px 16px; margin-top: 6px;">
<div style="font-size: 0.78rem; font-weight: 800; color: var(--nf-accent); margin-bottom: 6px;">
💡 HOW TO READ THIS ROTATION WHEEL:
</div>
<div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; font-size: 0.74rem; color: var(--nf-muted);">
<div>
<span style="color: #0EA5E9; font-weight: 700;">1. 🔵 IMPROVING (Top-Left):</span><br>
Money is starting to enter. <b>Early accumulation phase</b> — price is still recovering while flow surges.
</div>
<div>
<span style="color: #10B981; font-weight: 700;">2. 🟢 LEADING (Top-Right):</span><br>
Money is already strong. <b>Established market leaders</b> — both price and money flow are outperforming.
</div>
<div>
<span style="color: #F59E0B; font-weight: 700;">3. 🟡 WEAKENING (Bottom-Right):</span><br>
Money flow is slowing. <b>Profit taking phase</b> — price is high but buying momentum is fading.
</div>
<div>
<span style="color: #EF4444; font-weight: 700;">4. 🔴 LAGGING (Bottom-Left):</span><br>
Money flow and strength are weak. <b>Underperforming basket</b> — under pressure vs Nifty 500.
</div>
</div>
<div style="font-size: 0.70rem; color: var(--nf-muted); margin-top: 8px; border-top: 1px solid rgba(255,255,255,0.06); padding-top: 5px;">
<b>Trail Vector:</b> ⚪ Past (5 Days Ago) ➔ 🔷 Today (Current Live) ➔ ⭐ Projected (Next 20-Day Model Forecast Path)
</div>
</div>
</div>"""), unsafe_allow_html=True)

    st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)
