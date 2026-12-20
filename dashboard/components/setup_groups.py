"""Setup research UI and point-in-time OHLCV loader."""
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st
from config.settings import DATA_DIR
from database.db import Database
from analytics.setup_patterns import evaluate, ALL_FAMILIES
from dashboard.components.chart_grid import show_gallery


@st.cache_data(ttl=300, max_entries=1, show_spinner=False)
def history():
    paths = sorted((DATA_DIR / "chart_history").glob("*.parquet"))
    chunks = [pd.read_parquet(p) for p in paths]
    with Database().get_connection() as conn:
        chunks.append(pd.read_sql_query("SELECT date,symbol,open,high,low,close,volume FROM daily_prices",conn))
    data = pd.concat(chunks,ignore_index=True)
    data["date"] = pd.to_datetime(data.date)
    data = data.drop_duplicates(["symbol","date"],keep="last").sort_values(["symbol","date"])
    return data


def listing_dates():
    path = DATA_DIR / "verified_listing_dates.csv"
    if not path.exists():
        return {}
    rows = pd.read_csv(path)
    rows = rows[rows.verified.astype(str).str.lower().eq("true")]
    return dict(zip(rows.symbol,pd.to_datetime(rows.listing_date)))


def timeframe_bars(group, end, timeframe):
    b = group.set_index("date").sort_index().loc[:pd.Timestamp(end)]
    # Reset after long symbol-specific missing-history gaps; do not bridge them.
    gaps = b.index.to_series().diff().dt.days.gt(10)
    if gaps.any():
        b = b.loc[gaps[gaps].index[-1]:]
    if timeframe == "Weekly":
        b = b.resample("W-FRI").agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
        b = b.loc[:pd.Timestamp(end)].dropna()
    return b


@st.cache_data(ttl=300,max_entries=12,show_spinner="Scanning setup structures…")
def snapshot(end, timeframe="Daily", symbols=(), include_all=False):
    data = history()
    if symbols:
        data = data[data.symbol.isin(symbols)]
    dates = listing_dates()
    rows=[]
    for symbol,g in data.groupby("symbol"):
        b = timeframe_bars(g,end,timeframe)
        if len(b)<65 or b.empty:
            continue
        if timeframe=="Daily" and b.index[-1].date()!=pd.Timestamp(end).date():
            continue
        if timeframe=="Weekly" and (pd.Timestamp(end)-b.index[-1]).days>7:
            continue
        try:
            signal = evaluate(b,14,listing_date=dates.get(symbol),latest_only=True).iloc[-1]
        except ValueError:
            continue
        if not include_all and not signal[ALL_FAMILIES].any():
            continue
        row=signal.to_dict()
        row.update(symbol=symbol,Timeframe=timeframe,**{"Signal bar":b.index[-1]})
        row["Setup"] = " + ".join(k for k in ALL_FAMILIES if row[k])
        rows.append(row)
    return pd.DataFrame(rows)


def render_groups(rows,end):
    left,right = st.columns(2)
    tf = left.segmented_control("Setup timeframe",["Daily","Weekly"],default="Daily") or "Daily"
    chosen = right.multiselect("Setup type",ALL_FAMILIES,placeholder="All setup groups")
    with st.popover("Qualification filters"):
        min_value = st.number_input("Minimum median daily traded value (₹ crore)",min_value=0.,value=1.,step=.5)
        volume_only = st.checkbox("Require price + volume confirmation")
        hot_only = st.checkbox("Require at least two active industry peers")
    st.caption("Research candidates · RSI 14 · completed bars · support watch and confirmation shown separately. Existing model recommendations remain in Model screen.")
    st.caption("Initial replay did not establish a profitable daily edge. Setup tags are research watches; the original model score is a separate measure.")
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
    # Daily liquidity stays comparable when the signal timeframe is weekly.
    daily=history()
    daily=daily[daily.date.lt(pd.Timestamp(end))].groupby("symbol").tail(20).copy()
    daily["value"]=daily.close*daily.volume
    liquidity=daily.groupby("symbol").value.median()
    signals["Daily traded value (₹ crore)"]=signals.symbol.map(liquidity)/1e7
    if min_value>0:
        signals=signals[signals["Daily traded value (₹ crore)"].ge(min_value)]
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
    cols=["symbol","Setup","Timeframe","Signal bar","Entry state","RSI","Close","Trigger",
          "Stop reference","Resistance reference","Relative volume","Daily traded value (₹ crore)","Active peers"]
    st.dataframe(matches[cols].round(2),hide_index=True)
    st.download_button("Export setup watchlist",matches[cols].to_csv(index=False),file_name=f"northflow-setups-{end}.csv",mime="text/csv")
    st.caption("Trigger = prior two-bar high; stop reference = defended low minus 0.25 ATR. These are review levels, not pending orders. Hidden Bearish is an avoid/review group, not a long entry.")
    show_gallery(matches,end,"setup_groups")
    with st.expander("Backtest and rule status"):
        report=Path("research/setup_validation.md")
        st.markdown(report.read_text(encoding="utf-8") if report.exists() else "Validation has not been run.")
