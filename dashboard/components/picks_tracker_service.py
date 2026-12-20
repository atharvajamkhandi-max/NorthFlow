"""Daily OHLCV setup qualification and retrospective tracking."""
import pandas as pd
import numpy as np
import streamlit as st
import textwrap
from typing import Dict, Any, List, Optional
from database.db import Database
from dashboard.components.theme import get_theme_tokens

from analytics.setup_patterns import evaluate, FAMILIES
from dashboard.components.setup_groups import history, listing_dates


def seven_day_means(trades):
    daily = trades.drop_duplicates(["symbol","date"]).groupby("symbol")
    means = daily[["turnover","volume"]].mean()
    means = means.where(daily[["turnover","volume"]].count().eq(7))
    return pd.DataFrame({"avg_cr": means.turnover / 1e7, "shares": means.volume})


@st.cache_data(ttl=300, show_spinner=False)
def session_liquidity(selected_date):
    with Database().get_connection() as conn:
        trades = pd.read_sql("""SELECT date,symbol,turnover,volume FROM daily_prices
            WHERE date IN (SELECT DISTINCT date FROM daily_prices WHERE date<=?
                           ORDER BY date DESC LIMIT 7)""",conn,params=[selected_date])
    stats = seven_day_means(trades)
    stats["eligible"] = stats.avg_cr.gt(1) & stats.shares.ge(40000)
    return stats


@st.cache_data(ttl=300, max_entries=8, show_spinner=False)
def quality_scan(selected_date):
    """Evaluate all active symbols before applying user filters or holding periods."""
    from dashboard.components.scan_cache import read_scan
    saved = read_scan(str(selected_date))
    if saved is not None:
        return saved
    return calculate_scan(selected_date)


def calculate_scan(selected_date):
    with Database().get_connection() as conn:
        stocks = pd.read_sql("""SELECT s.symbol,s.company_name,s.industry,s.macro_sector,
            m.rs_5d,m.rs_20d,m.leadership_score
            FROM stocks s LEFT JOIN stock_metrics m ON m.symbol=s.symbol AND m.date=?
            WHERE s.active=1""", conn, params=[selected_date]).set_index("symbol")
    data = history()
    end = pd.Timestamp(selected_date)
    dates = pd.DatetimeIndex(data.date.unique()).sort_values()
    dates = dates[dates <= end][-180:]
    bars = data[data.date.isin(dates)]
    stocks["reason"] = "Missing current session or insufficient history"
    if len(dates)<30 or dates[-1]!=end:
        return stocks.reset_index()
    stocks = stocks.join(session_liquidity(selected_date))
    liquid = stocks.eligible.eq(True)
    stocks.loc[~liquid,"reason"] = "Liquidity below minimum"
    rising = stocks.rs_5d.gt(0) & liquid
    peers = rising.groupby(stocks.industry)
    stocks["peer_count"] = liquid.groupby(stocks.industry).transform("sum") - liquid.astype(int)
    stocks["breadth"] = (peers.transform("sum") - rising.astype(int)) / stocks.peer_count.clip(lower=1)
    listings = listing_dates()
    for sym,g in bars[bars.symbol.isin(stocks.index[liquid])].groupby("symbol"):
        b = g.set_index("date").sort_index()
        ipo = sym in listings and 14 <= (end-listings[sym]).days <= 365
        minimum = 30 if ipo else 65
        if len(b)<minimum or not b.index[-minimum:].equals(dates[-minimum:]):
            continue
        gaps = np.flatnonzero(b.index.to_series().diff().dt.days.gt(10))
        if gaps.size:
            b = b.iloc[gaps[-1]:]
        if len(b)<minimum:
            continue
        c = b.close
        price = c.iloc[-1]
        # Measure the advance preceding the pullback, excluding the trigger candle.
        leg = c.iloc[-26:-5]
        travel = leg.diff().abs().sum()
        efficiency = (leg.iloc[-1]-leg.iloc[0])/travel if travel else 0
        quarter = price/c.iloc[-64]-1 if len(c)>=64 else np.nan
        stocks.loc[sym,["efficiency","quarter_return"]] = [efficiency,quarter]
        try:
            study = evaluate(b,14,listing_date=listings.get(sym),latest_only=True, levels=False)
        except ValueError:
            stocks.at[sym,"reason"] = "Invalid price history"
            continue
        r = study.iloc[-1]
        patterns = [key for key in FAMILIES if r[key]]
        quiet = b.volume.iloc[-6:-1].median() < .85*b.volume.iloc[-21:-6].median()
        rebound = price > b.high.iloc[-2] and r.RSI > study.RSI.iloc[-2]
        if quiet and rebound and efficiency>.2 and b.low.iloc[-4:].min() <= r["EMA 21"]*1.015 and price>r["EMA 21"]:
            patterns.append("EMA 21 pullback")
        if study.RSI.iloc[-21:-1].max() >= 70 and 38 <= r.RSI <= 48:
            if "North Reset" not in patterns:
                patterns.append("RSI cooldown")
        tight = c.tail(5).max() <= 1.05*c.tail(5).min()
        trend = price > r["EMA 21"] > study["EMA 21"].iloc[-6]
        if quiet and tight and trend and 50 <= r.RSI <= 70 and c.iloc[-6] > 1.08*c.iloc[-26]:
            patterns.append("Tight flag")
        if r["Base-to-Boost"] and not quiet and r["Relative volume"] < 1.2:
            patterns.remove("Base-to-Boost")
        row = stocks.loc[sym]
        peer_strength = row.breadth if row.peer_count >= 3 else .5
        score = (25*np.clip(np.nan_to_num(row.leadership_score)/100,0,1)
                 + 15*max(0,efficiency) + 15*peer_strength
                 + 10*float(quiet) + 10*float(rebound)
                 + 10*float(trend) + 10*min(r["Relative volume"]/2,1)
                 + 5*float(row.rs_20d>0))
        reason = "Qualified"
        if not patterns:
            reason = "No pattern"
        elif r["Hidden Bearish"]:
            reason = "Bearish divergence conflict"
        elif not (trend or efficiency>.12 or quarter>.1 or ipo):
            reason = "Weak prior trend"
        metrics = dict(rsi14=r.RSI, volume_ratio=r["Relative volume"],
                       pattern=" + ".join(patterns), current_price=price,
                       quiet=quiet, rank_score=score, reason=reason,
                       state="Reclaim" if rebound else "Forming")
        for key,value in metrics.items():
            stocks.at[sym,key]=value
    return stocks.reset_index()


def horizon_review(selected_date,horizon):
    rows=quality_scan(selected_date).copy()
    if "rank_score" not in rows:
        return rows
    strength = {"DAILY":"rs_5d","WEEKLY":"rs_20d",
                "MONTHLY":"quarter_return","LONG_TERM":"quarter_return"}[horizon]
    weight = {"DAILY":.25,"WEEKLY":.2,"MONTHLY":.3,"LONG_TERM":.4}[horizon]
    percentile = rows[strength].rank(pct=True).fillna(0)
    rows["rank_score"] = rows.rank_score*(1-weight) + 100*weight*percentile
    return rows


def structural_candidates(selected_date,horizon):
    rows=horizon_review(selected_date,horizon)
    picks=rows[rows.reason.eq("Qualified")].copy()
    if picks.empty:
        return picks
    return picks.sort_values(["rank_score","symbol"],ascending=[False,True])


def compute_structural_quality_picks(selected_date, horizon="DAILY", eligible_symbols=None):
    ranked = structural_candidates(selected_date, horizon)
    if ranked.empty:
        return ranked
    if eligible_symbols is not None:
        ranked = ranked[ranked.symbol.isin(eligible_symbols)]
    df_res = ranked.reset_index(drop=True)
    df_res['rank'] = np.arange(1, len(df_res) + 1)
    return df_res


def render_quality_picks_dashboard(db: Database, selected_date: str):
    from dashboard.components.topbar import render_topbar
    render_topbar(selected_date,page_title="Swing setups")
    options = {"Daily":"DAILY","Weekly":"WEEKLY","Monthly":"MONTHLY","Long term":"LONG_TERM"}
    choice = st.segmented_control("Rank by horizon",list(options),default="Weekly") or "Weekly"
    horizon = options[choice]
    with st.expander("How stocks qualify"):
        st.write("Seven-session averages through the selected close must exceed INR 1 crore traded value and reach 40,000 shares. Daily patterns require trend context. The horizon changes ranking across the same radar. Daily and weekly emphasize 5- and 20-session relative strength. Longer views weight quarterly performance.")
        st.caption("Forming setups stay visible. A reclaim means price closed above the previous high with rising RSI 14. Scores measure trend, leadership, industry breadth, volume and price response.")
    from dashboard.components.universe_service import get_current_universe_context
    universe = get_current_universe_context(selected_date)
    picks_df = compute_structural_quality_picks(selected_date, horizon,
                 universe["eligible_symbols"] if universe["is_filtered"] else None)
    audit=horizon_review(selected_date,horizon)
    audit=audit[audit.symbol.isin(universe["eligible_symbols"])]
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

    choices = sorted({tag for tags in picks_df.pattern for tag in tags.split(" + ")})
    chosen = st.multiselect("Setup type",choices)
    if chosen:
        picks_df = picks_df[picks_df.pattern.map(lambda tags: bool(set(tags.split(" + ")).intersection(chosen)))]
    minimum = st.slider("Minimum setup score",0,100,0,5)
    picks_df = picks_df[picks_df.rank_score.ge(minimum)]
    if picks_df.empty:
        st.info("No matches at this score.")
        return
    fields=["rank","symbol","pattern","state","rank_score","industry","rsi14","volume_ratio","avg_cr","shares","breadth","efficiency"]
    table=picks_df[fields].round(2).rename(columns={"avg_cr":"Avg INR Cr","shares":"Avg shares","rank_score":"Score"})
    st.dataframe(table,hide_index=True,height=260)
    st.download_button("Export radar",table.to_csv(index=False),file_name=f"radar-{selected_date}.csv")
    from dashboard.components.chart_grid import show_gallery
    show_gallery(picks_df,selected_date,"radar_"+horizon)
