from pathlib import Path
import pandas as pd
import streamlit as st
from dashboard.components.setup_groups import snapshot, listing_dates, ALL_FAMILIES, show_gallery


def render_groups(rows,end):
    left,right,filters = st.columns([1,2,1],vertical_alignment="bottom")
    tf = left.segmented_control("Setup timeframe",["Daily","Weekly"],default="Daily") or "Daily"
    chosen = right.multiselect("Setup type",ALL_FAMILIES,placeholder="All setup groups")
    with filters.popover("Qualification filters",icon=":material/tune:"):
        st.caption("Seven-session averages above INR 1 crore and at least 40,000 shares.")
        volume_only = st.checkbox("Require price + volume confirmation")
        hot_only = st.checkbox("Require at least two active industry peers")
    st.caption("Research candidates · RSI 14 · completed bars · support watch and confirmation shown separately. Existing model recommendations remain in Model screen.")
    with st.expander("Setup definitions"):
        st.markdown("""- **North Reset** — prior buying, RSI pullback near support.
- **Hidden Spring** — higher closing-price low with lower confirmed RSI trough.
- **Third-Touch Launch** — response to a rising line drawn from two earlier confirmed lows.
- **Base-to-Boost** — prior advance followed by a tight base or its breakout.
- **IPO Launchpad** — base breakout within a verified first year of listing.
- **Tappa Continuation** — strong RSI impulse, reset near 60, trend/support holding.
- **Coil Release** — three shrinking price ranges with quieter volume, then clearance.
- **Hidden Bearish** — lower closing-price high with higher RSI peak; review/avoid only.""")
    if not listing_dates():
        st.caption("IPO Launchpad requires verified listing dates; no IPO dates are inferred from the start of stored history.")
    signals=snapshot(end,tf,tuple(sorted(rows.symbol.unique())))
    if signals.empty:
        st.info("No setup candidates with sufficient complete OHLCV history.")
        return
    if chosen:
        signals=signals[signals[chosen].any(axis=1)]
    from dashboard.components.picks_tracker_service import session_liquidity
    signals["Average INR Cr"]=signals.symbol.map(session_liquidity(end).avg_cr)
    if volume_only:
        signals=signals[signals["Price confirmed"] & signals["Volume confirmed"]]
    active=rows.loc[rows.return_1d.gt(0) & rows.volume_ratio.ge(1.5)]
    peers=active.groupby("industry").symbol.agg(set).to_dict()
    matches=rows.merge(signals,on="symbol")
    matches["Active peers"]=[len(peers.get(ind,set())-{sym}) for ind,sym in zip(matches.industry,matches.symbol)]
    if hot_only:
        matches=matches[matches["Active peers"].ge(2)]
    st.caption(f"{len(matches)} matches · Sector peers are measured in the selected universe. Traded value is close × volume, not verified exchange turnover.")
    if matches.empty:
        st.info("No candidates pass these filters.")
        return
    cols=["symbol","Setup","Timeframe","Signal bar","Entry state","RSI","Close",
          "Relative volume","Average INR Cr","Active peers"]
    from dashboard.components.scan_widgets import cards,matrix
    counts=matches.Setup.str.split(" + ",regex=False).explode().value_counts()
    cards([("Candidates",len(matches),tf),("Top pattern",counts.index[0],f"{counts.iloc[0]} matches"),
           ("Confirmed",int((matches["Price confirmed"] & matches["Volume confirmed"]).sum()),"Price and volume"),
           ("Mean volume",f"{matches['Relative volume'].mean():.2f}×","Relative to prior 20 bars")])
    table=matches[cols].rename(columns={"symbol":"Symbol","Entry state":"State","Relative volume":"Rel vol","Average INR Cr":"Avg ₹ Cr"})
    table["Signal bar"]=pd.to_datetime(table["Signal bar"]).dt.strftime("%d %b %y")
    matrix(table,end,"Active setup groups","setup_list")
    st.download_button("Export setup watchlist",matches[cols].to_csv(index=False),file_name=f"northflow-setups-{end}.csv",mime="text/csv")
    if st.toggle("Inspect setup charts"):
        show_gallery(matches,end,"setup_groups")
    with st.expander("Backtest and rule status"):
        report=Path("research/setup_validation.md")
        st.markdown(report.read_text(encoding="utf-8") if report.exists() else "Validation has not been run.")
