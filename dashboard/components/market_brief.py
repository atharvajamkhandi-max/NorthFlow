"""Market overview linking the selected classification directly to stock charts."""
from config.settings import DATA_DIR
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dashboard.components.carbon_chart import render_chart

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
    archive = pd.read_csv(DATA_DIR / "overview_indices.csv")
    archive = archive[archive.date <= end]
    indices = sorted(set(indices).union(archive.index_name))
    qualified = ranks[ranks.constituent_count >= 5]
    leaders = qualified[qualified.final_action.isin(["BUY","STRONG BUY"])]
    cards = st.columns(3)
    cards[0].metric("Market regime", str(regime).replace("_"," ").title(),border=True)
    cards[1].metric("Buy-rated groups", f"{len(leaders)} / {len(qualified)}",border=True)
    cards[2].metric("Eligible stocks", f"{universe['eligible_count']:,}",border=True)
    section = st.segmented_control("Market brief view", ["Benchmark", "Participation", "Group leaderboard"],default="Benchmark", label_visibility="collapsed")
    if section == "Participation":
        st.subheader("How widely are stocks participating?")
        st.caption("Each group has at least five constituents. The bars count groups by the share of their stocks trading above EMA 50.")
        breadth = pd.to_numeric(qualified.breadth_50, errors="coerce").dropna()
        if breadth.empty:
            st.info("No group breadth observations for this session.")
            return
        labels = ["0–25%", ">25–50%", ">50–75%", ">75–100%"]
        counts = pd.cut(breadth, [0,25,50,75,100], labels=labels, include_lowest=True).value_counts(sort=False)
        fig = go.Figure(go.Bar(x=labels, y=counts.values, text=counts.values, textposition="auto",
                              marker_color=t["accent"], hovertemplate="%{x} above EMA 50<br>%{y} groups<extra></extra>"))
        fig.update_layout(height=280, margin=dict(l=0,r=0,t=8,b=0), yaxis_title="Groups",
                          paper_bgcolor=t["card_bg"], plot_bgcolor=t["card_bg"])
        render_chart(fig, config={"displayModeBar":False})
        return
    if section != "Group leaderboard":
        if not indices:
            st.caption("No benchmark closes for this session.")
        else:
            controls = st.columns(2)
            index = controls[0].selectbox("Benchmark", indices, index=indices.index("NIFTY SMALLCAP 250") if "NIFTY SMALLCAP 250" in indices else 0)
            window = controls[1].segmented_control("Chart window", [20, 60, 90], default=60, format_func=lambda n:f"{n} sessions") or 60
            with db.get_connection() as conn:
                benchmark = pd.read_sql_query("SELECT date, close FROM market_benchmark WHERE index_name=? AND date<=? AND close>0 ORDER BY date DESC LIMIT ?",
                                              conn,params=[index,end,window]).sort_values("date")
            if index in set(archive.index_name):
                benchmark = archive.loc[archive.index_name == index].sort_values("date").tail(window)
            if benchmark.empty:
                st.info("No positive closes in this window.")
                return
            last = benchmark.iloc[-1]
            st.metric(index, f"{last.close:,.2f}", f"{(last.close/benchmark.close.iloc[0]-1)*100:+.2f}% over {len(benchmark)} closes")
            st.caption(f"{benchmark.date.iloc[0]} through {last.date}")
            fig = go.Figure(go.Scatter(x=benchmark.date, y=benchmark.close, mode="lines",
                line=dict(color=t["accent"],width=2.4),fill="tozeroy",fillcolor="rgba(111,190,140,.10)",
                hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>"))
            fig.update_layout(height=270, margin=dict(l=0,r=0,t=4,b=0), yaxis_rangemode="normal",
                yaxis_range=[benchmark.close.min()*.995, benchmark.close.max()*1.005],
                yaxis_side="right", xaxis_nticks=4, paper_bgcolor=t["card_bg"], plot_bgcolor=t["card_bg"])
            render_chart(fig, config={"displayModeBar":False})
        return
    st.subheader(f"Compare {meta['plural'].lower()}")
    focus = st.segmented_control("Rank groups by", ["Strength", "Breadth", "5D return"], default="Strength") or "Strength"
    st.caption("Open a group to compare its stocks. Breadth is the share above EMA 50.")
    if qualified.empty:
        st.info("No group has five eligible constituents.")
    ordered = qualified.sort_values({"Strength":"current_strength","Breadth":"breadth_50","5D return":"avg_return_5d"}[focus],ascending=False).reset_index(drop=True)
    key = "brief_group_table"
    def select_group():
        rows = st.session_state[key]["selection"]["rows"]
        if rows:
            open_group(ordered.iloc[rows[0]].entity_name)
    st.dataframe(ordered[["entity_name","current_strength","breadth_50","avg_return_5d","constituent_count"]],
                 key=key, on_select=select_group,selection_mode="single-row",hide_index=True,height=365,
                 column_config={"entity_name":meta["label"],"current_strength":st.column_config.ProgressColumn("Strength",min_value=0,max_value=100),
                                "breadth_50":st.column_config.ProgressColumn("Above EMA 50",format="%.0f%%",min_value=0,max_value=100),
                                "avg_return_5d":st.column_config.NumberColumn("5D return",format="%.1f%%"),"constituent_count":"Stocks"})
    with st.expander("How the model ranks industries"):
        from config.model_v3_2_frozen import FROZEN_INDUSTRY_FACTOR_WEIGHTS
        weights = FROZEN_INDUSTRY_FACTOR_WEIGHTS
        st.write(f"The frozen industry specification assigns {weights['breadth_50']:.0%} to breadth above EMA 50, {weights['relative_strength_20d']:.0%} to 20-session relative strength, {weights['breadth_20']:.0%} to breadth above EMA 20 and {weights['volume_strength']:.0%} to volume strength.")
        st.caption("Breadth measures how many constituents participate. Select Detailed rankings for the full universe, including small groups.")
