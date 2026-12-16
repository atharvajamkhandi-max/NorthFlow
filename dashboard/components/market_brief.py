"""Market overview linking the selected classification directly to stock charts."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.global_state import get_hierarchy_metadata
from dashboard.components.theme import get_theme_tokens


def open_group(group):
    st.session_state["screener_group"] = (get_hierarchy_metadata()["col"], group)
    st.session_state["nav_page"] = "⚡ Stock Screener"


def render_market_brief(db, end, ranks, regime, universe):
    t = get_theme_tokens()
    meta = get_hierarchy_metadata()
    with db.get_connection() as conn:
        indices = pd.read_sql_query("SELECT DISTINCT index_name FROM market_benchmark WHERE date<=? ORDER BY index_name",
                                    conn, params=[end]).index_name.tolist()
    left, right = st.columns([1, 1.35])
    with left:
        st.caption(f"NSE EQUITIES   /   {pd.Timestamp(end):%d %B %Y}".upper())
        st.markdown("## Market pulse")
        st.markdown(f"### {str(regime).replace('_',' ').title()}")
        qualified = ranks[ranks.constituent_count >= 5]
        leaders = qualified[qualified.final_action.isin(["BUY", "STRONG BUY"])]
        st.write(f"{len(leaders)} of {len(qualified)} groups with at least five stocks carry a Buy or Strong Buy rating.")
        st.caption(f"{universe['eligible_count']:,} eligible stocks · {meta['label']}")
    with right.container(border=True):
        if not indices:
            st.caption("No benchmark closes for this session.")
        else:
            index = st.selectbox("Benchmark", indices, index=indices.index("NIFTY SMALLCAP 250") if "NIFTY SMALLCAP 250" in indices else 0)
            window = st.segmented_control("Chart window", [20, 60, 90], default=60, format_func=lambda n:f"{n} sessions") or 60
            with db.get_connection() as conn:
                benchmark = pd.read_sql_query("SELECT date, close FROM market_benchmark WHERE index_name=? AND date<=? AND close>0 ORDER BY date DESC LIMIT ?",
                                              conn,params=[index,end,window]).sort_values("date")
            if benchmark.empty:
                st.info("No positive closes in this window.")
                return
            last = benchmark.iloc[-1]
            st.metric(index, f"{last.close:,.2f}", f"{(last.close/benchmark.close.iloc[0]-1)*100:+.2f}% over {len(benchmark)} closes")
            st.caption(f"{benchmark.date.iloc[0]} through {last.date}")
            fig = go.Figure(go.Scatter(x=benchmark.date, y=benchmark.close, mode="lines",
                line=dict(color=t["accent"],width=2.4),fill="tozeroy",fillcolor="rgba(111,190,140,.10)",
                hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>"))
            fig.update_layout(height=150, margin=dict(l=0,r=0,t=4,b=0), yaxis_rangemode="normal",
                yaxis_range=[benchmark.close.min()*.995, benchmark.close.max()*1.005],
                yaxis_side="right", xaxis_nticks=4, paper_bgcolor=t["card_bg"], plot_bgcolor=t["card_bg"])
            st.plotly_chart(fig, config={"displayModeBar":False})
    st.subheader(f"Compare {meta['plural'].lower()}")
    focus = st.segmented_control("Rank groups by", ["Strength", "Breadth", "5D return"], default="Strength") or "Strength"
    st.caption("Open a group to compare its stocks. Breadth is the share above EMA 50.")
    if qualified.empty:
        st.info("No group has five eligible constituents.")
    for row in qualified.nlargest(6, {"Strength":"current_strength","Breadth":"breadth_50","5D return":"avg_return_5d"}[focus]).itertuples():
        name, score, breadth, count = st.columns([3.5,1.3,1.5,1])
        name.button(str(row.entity_name), key=f"brief_{row.entity_name}", on_click=open_group,
                    args=(row.entity_name,), use_container_width=True)
        score.markdown(f"**{row.current_strength:.0f}** / 100")
        breadth.caption(f"{row.breadth_50:.0f}% above EMA 50")
        count.caption(f"{row.avg_return_5d:+.1f}% · 5D")
    with st.expander("How the model ranks industries"):
        from config.model_v3_2_frozen import FROZEN_INDUSTRY_FACTOR_WEIGHTS
        weights = FROZEN_INDUSTRY_FACTOR_WEIGHTS
        st.write(f"The frozen industry specification assigns {weights['breadth_50']:.0%} to breadth above EMA 50, {weights['relative_strength_20d']:.0%} to 20-session relative strength, {weights['breadth_20']:.0%} to breadth above EMA 20 and {weights['volume_strength']:.0%} to volume strength.")
        st.caption("Breadth measures how many constituents participate. Select Detailed rankings for the full universe, including small groups.")
