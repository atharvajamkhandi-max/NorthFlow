import json
import streamlit as st
from dashboard.components.signal_desk import ASSETS, chart_bars, get_theme_mode, index_strip, _load_lwc_script_tag


def terminal(picks,audit,day):
    symbols=tuple(picks.symbol)
    bars=chart_bars(symbols,day)
    fields=["symbol","company_name","macro_sector","industry","rank_score","pattern","state","rsi14","volume_ratio","leadership_score","current_price"]
    data=dict(rows=json.loads(picks[fields].to_json(orient="records")),
              peers=json.loads(audit[fields[:4]+["reason"]].to_json(orient="records")),
              bars={s:v[-200:] for s,v in bars.items()},day=day)
    html=(ASSETS/"setup_terminal.html").read_text(encoding="utf8")
    scripts="\n".join((ASSETS/name).read_text(encoding="utf8") for name in
                       ["company_mark.js","watch_store.js","setup_terminal.js"])
    html=html.replace("THEME",get_theme_mode()).replace("<!--engine-->",_load_lwc_script_tag()).replace("<!--indices-->",index_strip(day))
    st.iframe(html.replace("/*logic*/",scripts).replace("/*data*/",json.dumps(data,allow_nan=False).replace("<","\\u003c")),height=755)


def render_quality_picks_dashboard(db, selected_date: str):
    from dashboard.components.picks_tracker_service import compute_structural_quality_picks, horizon_review
    title, tabs = st.columns([1,1],vertical_alignment="center")
    title.html(f'<div class="nf-heading">Setups &amp; Entries<small>{selected_date} · Swing &amp; Positional Radar</small></div>')
    options = {"Daily":"DAILY","Weekly":"WEEKLY","Monthly":"MONTHLY","Long term":"LONG_TERM"}
    choice = tabs.segmented_control("Rank by horizon",list(options),default="Monthly",label_visibility="collapsed") or "Weekly"
    horizon = options[choice]
    from dashboard.components.universe_service import get_current_universe_context
    universe = get_current_universe_context(selected_date)
    picks_df = compute_structural_quality_picks(selected_date, horizon,
                 universe["eligible_symbols"] if universe["is_filtered"] else None)
    audit=horizon_review(selected_date,horizon)
    audit=audit[audit.symbol.isin(universe["eligible_symbols"])]
    if not picks_df.empty:
        terminal(picks_df,audit,selected_date)
    else:
        st.info("No qualified setups for this session and universe.")
    with st.expander("How stocks qualify"):
        st.write("Seven-session averages through the selected close must exceed INR 1 crore traded value and reach 40,000 shares. Daily patterns require trend context. The horizon changes ranking across the same radar. Daily and weekly emphasize 5- and 20-session relative strength. Longer views weight quarterly performance.")
        st.caption("Forming setups stay visible. A reclaim means price closed above the previous high with rising RSI 14. Scores measure trend, leadership, industry breadth, volume and price response.")
    st.caption(f"{len(audit):,} active symbols in scope · {len(picks_df)} matches · Daily candles through {selected_date}")
    with st.expander("Check any stock"):
        query=st.text_input("Symbol or company",key="audit_"+horizon).strip()
        if query:
            audit=audit[audit.symbol.str.contains(query,case=False,regex=False) | audit.company_name.str.contains(query,case=False,regex=False)]
        fields=["symbol","reason","pattern","avg_cr","shares","rsi14","efficiency","volume_ratio","breadth","leadership_score","rank_score"]
        st.dataframe(audit.reindex(columns=fields).round(2),hide_index=True)
        st.caption("Average value in crore and shares use seven sessions. Efficiency measures net advance divided by total price movement. Breadth measures liquid industry peers with positive five-day relative strength.")
    if picks_df.empty:
        st.info("No setups passed all checks for this holding period.")
        return

    st.download_button("Export radar",picks_df.to_csv(index=False),file_name=f"radar-{selected_date}.csv")
    if st.toggle("Open classic chart gallery"):
        from dashboard.components.chart_grid import show_gallery
        show_gallery(picks_df,selected_date,"radar_"+horizon)
