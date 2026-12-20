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


@st.cache_data(ttl=300, max_entries=8, show_spinner=False)
def quality_scan(selected_date):
    """Evaluate all active symbols before applying user filters or holding periods."""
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
    recent = bars[bars.date.isin(dates[-21:])].copy()
    recent["value"] = recent.close * recent.volume / 1e7
    previous = recent[recent.date < end].groupby("symbol")
    stocks["median_cr"] = previous.value.median()
    stocks["days_5cr"] = previous.value.apply(lambda x: x.ge(5).sum())
    stocks["shares"] = previous.volume.median()
    liquid = stocks.median_cr.ge(10) & stocks.days_5cr.ge(16) & stocks.shares.ge(50000)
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
            study = evaluate(b,14,listing_date=listings.get(sym),latest_only=True)
        except ValueError:
            stocks.at[sym,"reason"] = "Invalid price history"
            continue
        r = study.iloc[-1]
        patterns = [key for key in FAMILIES if r[key]]
        quiet = b.volume.iloc[-6:-1].median() < .85*b.volume.iloc[-21:-6].median()
        rebound = price > b.high.iloc[-2] and r.RSI > study.RSI.iloc[-2]
        if quiet and rebound and efficiency>.2 and b.low.iloc[-4:].min() <= r["EMA 21"]*1.015 and price>r["EMA 21"]:
            patterns.append("EMA 21 pullback")
        if r["Base-to-Boost"] and price <= r["Resistance reference"] and not quiet:
            patterns.remove("Base-to-Boost")
        stocks.loc[sym,["rsi14","volume_ratio","pattern","current_price"]] = [
            r.RSI,r["Relative volume"]," + ".join(patterns),price]
        row = stocks.loc[sym]
        if not patterns or r["Hidden Bearish"]:
            reason = "No qualifying pattern or bearish conflict"
        elif not (rebound and 40<=r.RSI<=78 and price>r["EMA 21"]):
            reason = "Await price and RSI reclaim"
        elif not (efficiency>=.12 or (quiet and quarter>.10) or ipo):
            reason = "Choppy or declining prior advance"
        elif not (r["Relative volume"]>=1.2 or (quiet and r["Relative volume"]>=.9)):
            reason = "Insufficient demand volume"
        elif not (row.rs_20d>0 and row.leadership_score>=50):
            reason = "Weak relative strength or leadership"
        elif row.peer_count>=3 and row.breadth<.35:
            reason = "Weak industry participation"
        else:
            reason = "Qualified"
        stocks.at[sym,"reason"] = reason
        if reason!="Qualified":
            continue
        stop = min(r["Stop reference"],b.low.iloc[-1]-.25*r.ATR)
        entry = price*1.003
        risk = entry-stop
        highs = b.high.iloc[-64:-1]
        pivots = highs[highs.eq(highs.rolling(5,center=True).max())]
        supply = pivots[pivots>entry].min()
        if highs.max()>entry:
            supply = min(highs.max(),supply)
        target = min(entry+2*risk,supply)
        if risk<=0 or target-entry<1.8*risk:
            stocks.at[sym,"reason"] = "Overhead supply too close"
            continue
        score = (.35*row.leadership_score + 20*max(0,efficiency) +
                 15*min(r["Relative volume"]/2,1) + 15*float(quiet) +
                 15*(row.breadth if row.peer_count>=3 else .5))
        levels = dict(buy_zone_min=price,buy_zone_max=entry,stop_loss_price=stop,
                      stop_loss_pct=100*risk/entry,target_1_price=target,
                      target_1_pct=100*(target/entry-1),target_2_price=entry+3*risk,
                      target_2_pct=300*risk/entry,rr_ratio=(target-entry)/risk,
                      rank_score=score,quiet=bool(quiet))
        for key,value in levels.items():
            stocks.at[sym,key]=value
    return stocks.reset_index()


def horizon_review(selected_date,horizon):
    rows=quality_scan(selected_date).copy()
    if "stop_loss_pct" not in rows:
        return rows
    limit={"DAILY":4,"WEEKLY":5.5,"MONTHLY":10,"LONG_TERM":10}[horizon]
    fits=rows.stop_loss_pct.between(.6,limit) & rows.target_1_pct.ge(2)
    if horizon=="DAILY":
        fits &= rows.rs_5d.gt(0) & rows.volume_ratio.ge(1.4)
    elif horizon=="WEEKLY":
        fits &= rows.rs_20d.ge(1)
    else:
        fits &= rows.quarter_return.gt(.1) & rows.rs_20d.ge(4 if horizon=="MONTHLY" else 6)
    rows.loc[rows.reason.eq("Qualified") & ~fits,"reason"]="Outside horizon risk or strength limits"
    return rows


def structural_candidates(selected_date,horizon):
    rows=horizon_review(selected_date,horizon)
    picks=rows[rows.reason.eq("Qualified")].copy()
    if picks.empty:
        return picks
    picks["horizon_label"]=horizon
    picks["strategy_rule"]="Review the reclaim near the signal close. Recheck risk above the entry range. Targets use 2R and 3R projections with the first capped at observed supply."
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


@st.cache_data(ttl=300)
def compute_structural_trade_lifecycle_ledger(selected_date: str) -> pd.DataFrame:
    """
    Evaluates historical structural setups against realized price action up to selected_date.
    Fast rolling 5-session window with sub-100ms response time.
    """
    db = Database()
    dates = db.get_existing_price_dates()
    if len(dates) < 3:
        return pd.DataFrame()
        
    recent_dates = [d for d in dates if d <= selected_date][-5:]
    if len(recent_dates) < 2:
        return pd.DataFrame()
        
    conn = db.get_connection()
    start_d = recent_dates[0]
    
    df_prices = pd.read_sql("""
        SELECT symbol, date, high, low, close
        FROM daily_prices
        WHERE date >= ? AND date <= ?
        ORDER BY symbol, date ASC
    """, conn, params=[start_d, selected_date])
    
    if df_prices.empty:
        return pd.DataFrame()

    price_map = {}
    for sym, grp in df_prices.groupby('symbol'):
        price_map[sym] = grp.set_index('date').to_dict('index')

    all_tracked = []

    for d in recent_dates[:-1]:
        try:
            d_setups = compute_structural_quality_picks(d, horizon="DAILY")
            w_setups = compute_structural_quality_picks(d, horizon="WEEKLY")
            session_setups = pd.concat([d_setups, w_setups], ignore_index=True).drop_duplicates("symbol") if not d_setups.empty or not w_setups.empty else pd.DataFrame()
        except Exception:
            session_setups = pd.DataFrame()
            
        if session_setups.empty:
            continue
            
        for _, s in session_setups.iterrows():
            sym = s['symbol']
            entry_p = s['current_price']
            t1 = s['target_1_price']
            t2 = s['target_2_price']
            sl = s['stop_loss_price']
            
            sub_dates = [sd for sd in recent_dates if sd > d]
            if not sub_dates:
                continue
                
            sym_history = price_map.get(sym, {})
            trade_status = "🟢 ACTIVE (In Trade)"
            exit_price = entry_p
            exit_date = selected_date
            max_gain = 0.0
            
            for sd in sub_dates:
                bar = sym_history.get(sd, None)
                if not bar:
                    continue
                h_p = bar['high']
                l_p = bar['low']
                c_p = bar['close']
                exit_price = c_p
                exit_date = sd
                
                gain_pct = ((h_p - entry_p) / entry_p) * 100.0
                if gain_pct > max_gain:
                    max_gain = gain_pct
                    
                if h_p >= t2:
                    trade_status = "🏆 TARGET 2 HIT (Major Resistance)"
                    break
                elif h_p >= t1:
                    trade_status = "🎯 TARGET 1 HIT (Resistance Reached)"
                elif l_p <= sl:
                    trade_status = "🛑 STOP LOSS HIT (Support Broken)"
                    break

            latest_bar = sym_history.get(selected_date, {'close': exit_price})
            curr_p = latest_bar['close']
            current_pnl = ((curr_p - entry_p) / entry_p) * 100.0
            
            all_tracked.append({
                "entry_date": d,
                "symbol": sym,
                "company_name": s['company_name'],
                "industry": s['industry'],
                "pattern": s['pattern'],
                "entry_price": entry_p,
                "stop_loss_price": sl,
                "target_1_price": t1,
                "target_2_price": t2,
                "current_price": curr_p,
                "current_pnl_pct": current_pnl,
                "max_gain_pct": max_gain,
                "status": trade_status,
                "rr_ratio": s['rr_ratio']
            })

    if not all_tracked:
        return pd.DataFrame()
        
    df_ledger = pd.DataFrame(all_tracked)
    return df_ledger.sort_values(by='entry_date', ascending=False).reset_index(drop=True)


def render_quality_picks_dashboard(db: Database, selected_date: str):
    """
    Institutional UI for Pre-Breakout Support/Resistance Strategy & Accountability Ledger.
    """
    t = get_theme_tokens()
    
    from dashboard.components.topbar import render_topbar
    render_topbar(selected_date, page_title="Swing setups")
    with st.expander("How stocks qualify"):
        st.write("Prior 20 sessions require median daily close times volume of INR 10 crore, at least 16 days above or at 5 crore and median volume of 50,000 shares. Daily RSI 14 must rise through a price reclaim above yesterday's high and EMA 21. Relative strength, leadership, prior trend and industry peers also count.")
        st.write("Maximum entry is 0.3% above close. Risk limits are 0.6% to 4% daily, 5.5% weekly or 10% longer. The first objective needs 2% upside and 1.8R. Scores rank evidence and have no probability interpretation.")
        st.caption("The setup chart shows proposed levels. The lifecycle ledger assumes entry at the signal close and checks subsequent daily highs and lows against the targets and stop.")

    # Segmented Control for instantaneous tab loading
    horizons = ["⚡ Daily Momentum (1-3D)", "📅 Weekly Swing (1-2W)", "🗓️ Monthly Position (1-3M)",
                "💎 Long-Term Compounders (6-12M)", "📊 Trade Lifecycle & Accuracy Ledger"]
    labels = dict(zip(horizons, ["Daily","Weekly","Monthly","Long term","Trade ledger"]))
    sel_tab = st.segmented_control("Holding period", horizons, default=horizons[0],
                                   format_func=labels.get,key="trade_strategy_horizon_pill") or horizons[0]

    if sel_tab == "⚡ Daily Momentum (1-3D)":
        render_structural_horizon_view(selected_date, horizon="DAILY", t=t)
    elif sel_tab == "📅 Weekly Swing (1-2W)":
        render_structural_horizon_view(selected_date, horizon="WEEKLY", t=t)
    elif sel_tab == "🗓️ Monthly Position (1-3M)":
        render_structural_horizon_view(selected_date, horizon="MONTHLY", t=t)
    elif sel_tab == "💎 Long-Term Compounders (6-12M)":
        render_structural_horizon_view(selected_date, horizon="LONG_TERM", t=t)
    else:
        render_structural_trade_ledger_view(selected_date, t=t)


def render_structural_horizon_view(selected_date: str, horizon: str, t: Dict[str, str]):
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
        fields=["symbol","reason","pattern","median_cr","days_5cr","shares","rsi14","efficiency","volume_ratio","breadth","leadership_score","rank_score"]
        st.dataframe(audit.reindex(columns=fields).round(2),hide_index=True)
        st.caption("Median value in crore and median shares use 20 prior sessions. Efficiency measures net advance divided by total price movement. Breadth measures liquid industry peers with positive five-day relative strength.")
    if picks_df.empty:
        st.info("No setups passed all checks for this holding period.")
        return

    with st.expander("Compare evidence for all matches"):
        st.dataframe(picks_df[["rank","symbol","pattern","median_cr","rsi14","efficiency","quiet","volume_ratio","breadth","rr_ratio","rank_score"]].round(2),hide_index=True)
        st.caption("Quiet means median volume contracted by more than 15% before the signal. The ranking score combines leadership, trend efficiency, demand volume, contraction and peer strength.")
    review = st.segmented_control("Setup display", ["Stock desk", "Compare setups", "Trade details"], default="Stock desk", key=f"setup_view_{horizon}")
    if review in (None, "Stock desk"):
        from dashboard.components.signal_desk import inline_results
        inline_results(picks_df, selected_date, f"setup_focus_{horizon}")
        return
    if review == "Compare setups":
        from dashboard.components.chart_grid import chart_grid
        chart_grid(picks_df, selected_date, f"setups_{horizon}")
        return

    with st.expander("🕯️ TradingView Setup Chart & Price Levels (Buy Zone · Stop-Loss · Targets)", expanded=True):
        from dashboard.components.tv_chart import render_tv_stock_inspector
        pick_opts = [
            f"#{int(row['rank']):02d} {row['symbol']} — {row['pattern']} (R:R 1:{row['rr_ratio']:.1f})"
            for _, row in picks_df.iterrows()
        ]
        sel_pick_lbl = st.selectbox("Select Setup to Visualize on Chart", pick_opts, index=0, key=f"tv_pick_sel_{horizon}")
        pick_row = picks_df.iloc[pick_opts.index(sel_pick_lbl)]
        render_tv_stock_inspector(
            db=Database(),
            symbol=str(pick_row["symbol"]),
            selected_date=selected_date,
            trade_levels={
                "buy_zone_min": float(pick_row["buy_zone_min"]),
                "buy_zone_max": float(pick_row["buy_zone_max"]),
                "stop_loss_price": float(pick_row["stop_loss_price"]),
                "target_1_price": float(pick_row["target_1_price"]),
                "target_2_price": float(pick_row["target_2_price"]),
            },
            key_prefix=f"tv_pick_{horizon}_{pick_row['symbol']}",
            default_timeframe="6M",
            chart_height=410,
        )

    for idx, r in picks_df.iterrows():
        rr_badge_col = t["positive"] if r['rr_ratio'] >= 3.0 else t["accent"]
        
        card_html = f"""
        <div style="background: {t['card_bg']}; border: 1px solid {t['card_border']}; border-radius: 8px; padding: 16px 20px; margin-bottom: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
        <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 10px; margin-bottom: 12px;">
        <div>
        <div style="display: flex; align-items: center; gap: 10px;">
        <span style="background: {t['accent_muted']}; color: {t['accent']}; border: 1px solid {t['accent']}; padding: 2px 8px; border-radius: 4px; font-weight: 800; font-size: 0.75rem; font-family: 'JetBrains Mono';">#{r['rank']:02d}</span>
        <span style="font-size: 1.20rem; font-weight: 800; color: {t['text_primary']}; font-family: 'JetBrains Mono';">{r['symbol']}</span>
        <span style="font-size: 0.85rem; color: {t['text_muted']}; font-weight: 600;">{r['company_name'][:30]}</span>
        </div>
        <div style="font-size: 0.74rem; color: {t['text_muted']}; margin-top: 3px;">Sector: <b style="color: {t['text_secondary']};">{r['macro_sector']}</b> · Industry: <b style="color: {t['text_secondary']};">{r['industry']}</b></div>
        </div>
        
        <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
        <span style="background: rgba(16, 185, 129, 0.12); color: {t['positive']}; border: 1px solid rgba(16, 185, 129, 0.30); padding: 3px 10px; border-radius: 4px; font-size: 0.72rem; font-weight: 800; font-family: 'JetBrains Mono';">SETUP: {r['pattern']}</span>
        <span style="background: {t['secondary_bg']}; color: {rr_badge_col}; border: 1px solid {t['card_border']}; padding: 3px 10px; border-radius: 4px; font-size: 0.72rem; font-weight: 800; font-family: 'JetBrains Mono';">R:R = 1 : {r['rr_ratio']:.1f}</span>
        </div>
        </div>
        
        <!-- PRICE LEVELS MATRIX -->
        <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; background: {t['secondary_bg']}; padding: 10px 14px; border-radius: 6px; border: 1px solid {t['card_border']}; margin-bottom: 12px;">
        <div class="card-metric-col">
        <div class="card-metric-label">BUY ACCUMULATE ZONE</div>
        <div class="card-metric-value" style="color: {t['text_primary']};">₹{r['buy_zone_min']:.2f} - ₹{r['buy_zone_max']:.2f}</div>
        <div style="font-size: 0.60rem; color: {t['text_dim']}; font-family: 'JetBrains Mono';">CMP: ₹{r['current_price']:.2f}</div>
        </div>
        
        <div class="card-metric-col">
        <div class="card-metric-label">STRUCTURAL STOP-LOSS</div>
        <div class="card-metric-value" style="color: {t['negative']};">₹{r['stop_loss_price']:.2f}</div>
        <div style="font-size: 0.60rem; color: {t['negative']}; font-family: 'JetBrains Mono';">Risk: -{r['stop_loss_pct']:.2f}% (Below Support)</div>
        </div>
        
        <div class="card-metric-col">
        <div class="card-metric-label">TARGET 1 (OVERHEAD RESISTANCE)</div>
        <div class="card-metric-value" style="color: {t['positive']};">₹{r['target_1_price']:.2f}</div>
        <div style="font-size: 0.60rem; color: {t['positive']}; font-family: 'JetBrains Mono';">Reward: +{r['target_1_pct']:.2f}% (Book 50%)</div>
        </div>
        
        <div class="card-metric-col">
        <div class="card-metric-label">TARGET 2 (EXPANSION RESISTANCE)</div>
        <div class="card-metric-value" style="color: {t['positive']};">₹{r['target_2_price']:.2f}</div>
        <div style="font-size: 0.60rem; color: {t['positive']}; font-family: 'JetBrains Mono';">Reward: +{r['target_2_pct']:.2f}% (Trail 50%)</div>
        </div>
        </div>
        
        <!-- TRADE STRATEGY & EXECUTION PLAYBOOK -->
        <div style="background: {t['card_bg']}; border-left: 3px solid {t['accent']}; padding: 8px 12px; border-radius: 0 4px 4px 0; font-size: 0.74rem; color: {t['text_secondary']}; line-height: 1.4;">
        <b>🎯 Trade Strategy & Execution Playbook:</b> {r['strategy_rule']}<br>
        <span>Median daily value INR {r['median_cr']:.1f} Cr | RSI 14 {r['rsi14']:.1f} | Relative volume {r['volume_ratio']:.2f}x | Efficiency {r['efficiency']:.2f}</span>
        </div>
        </div>
        """
        st.markdown(textwrap.dedent(card_html).strip(), unsafe_allow_html=True)


def filter_trade_view(frame, selected_date):
    from dashboard.components.universe_service import get_current_universe_context
    universe = get_current_universe_context(selected_date)
    if not frame.empty and universe["is_filtered"]:
        return frame[frame.symbol.isin(universe["eligible_symbols"])]
    return frame

def render_structural_trade_ledger_view(selected_date: str, t: Dict[str, str]):
    df_ledger = compute_structural_trade_lifecycle_ledger(selected_date)
    df_ledger = filter_trade_view(df_ledger, selected_date)
    
    if df_ledger.empty:
        st.info("No historical structural trades in tracking window.")
        return

    total_trades = len(df_ledger)
    target_hits = (df_ledger['status'].str.contains('TARGET')).sum()
    sl_hits = (df_ledger['status'].str.contains('STOP LOSS')).sum()
    closed_trades = df_ledger[~df_ledger['status'].str.contains('ACTIVE')]
    win_rate = (target_hits / max(len(closed_trades), 1)) * 100.0 if not closed_trades.empty else 0.0
    avg_pnl = df_ledger['current_pnl_pct'].mean()
    
    st.markdown(f"""
    <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 16px;">
    <div style="background: {t['card_bg']}; border: 1px solid {t['card_border']}; padding: 10px 14px; border-radius: 6px;">
    <div style="font-size: 0.65rem; color: {t['text_dim']}; font-weight: 700;">TOTAL TRACKED TRADES</div>
    <div style="font-size: 1.3rem; font-weight: 800; color: {t['text_primary']}; font-family: 'JetBrains Mono';">{total_trades}</div>
    </div>
    <div style="background: {t['card_bg']}; border: 1px solid {t['card_border']}; padding: 10px 14px; border-radius: 6px;">
    <div style="font-size: 0.65rem; color: {t['text_dim']}; font-weight: 700;">RESISTANCE TARGET HIT RATE</div>
    <div style="font-size: 1.3rem; font-weight: 800; color: {t['positive']}; font-family: 'JetBrains Mono';">{win_rate:.1f}% <span style="font-size: 0.70rem; color: {t['text_muted']};">({target_hits}/{len(closed_trades)})</span></div>
    </div>
    <div style="background: {t['card_bg']}; border: 1px solid {t['card_border']}; padding: 10px 14px; border-radius: 6px;">
    <div style="font-size: 0.65rem; color: {t['text_dim']}; font-weight: 700;">SUPPORT STOPPED OUT</div>
    <div style="font-size: 1.3rem; font-weight: 800; color: {t['negative']}; font-family: 'JetBrains Mono';">{sl_hits}</div>
    </div>
    <div style="background: {t['card_bg']}; border: 1px solid {t['card_border']}; padding: 10px 14px; border-radius: 6px;">
    <div style="font-size: 0.65rem; color: {t['text_dim']}; font-weight: 700;">AVG REALIZED P&L</div>
    <div style="font-size: 1.3rem; font-weight: 800; color: {t['positive'] if avg_pnl > 0 else t['negative']}; font-family: 'JetBrains Mono';">{avg_pnl:+.2f}%</div>
    </div>
    </div>
    """, unsafe_allow_html=True)

    disp_df = df_ledger[[
        'entry_date', 'symbol', 'company_name', 'pattern',
        'entry_price', 'stop_loss_price', 'target_1_price', 'target_2_price',
        'current_price', 'current_pnl_pct', 'max_gain_pct', 'status'
    ]].copy()
    
    disp_df.columns = [
        'Entry Date', 'Symbol', 'Company', 'Pattern',
        'Entry (₹)', 'Stop Support (₹)', 'Target 1 Res (₹)', 'Target 2 Res (₹)',
        'Current (₹)', 'P&L %', 'Max Gain %', 'Status'
    ]
    
    st.dataframe(
        disp_df.style.format({
            'Entry (₹)': '₹{:.2f}',
            'Stop Support (₹)': '₹{:.2f}',
            'Target 1 Res (₹)': '₹{:.2f}',
            'Target 2 Res (₹)': '₹{:.2f}',
            'Current (₹)': '₹{:.2f}',
            'P&L %': '{:+.2f}%',
            'Max Gain %': '{:+.2f}%'
        }),
        use_container_width=True,
        height=380
    )

    with st.expander("🕯️ Track Trade Entry & Target/SL Path on TradingView Chart", expanded=True):
        from dashboard.components.tv_chart import render_tv_stock_inspector
        ledger_opts = [
            f"{r['entry_date']} | {r['symbol']} ({r['current_pnl_pct']:+.2f}%) — {r['status']}"
            for _, r in df_ledger.iterrows()
        ]
        sel_tr_lbl = st.selectbox("Select Tracked Trade to Inspect", ledger_opts, index=0, key="tv_ledger_trade_sel")
        tr_row = df_ledger.iloc[ledger_opts.index(sel_tr_lbl)]
        render_tv_stock_inspector(
            db=Database(),
            symbol=str(tr_row["symbol"]),
            selected_date=selected_date,
            trade_levels={
                "entry_date": str(tr_row["entry_date"]),
                "entry_price": float(tr_row["entry_price"]),
                "stop_loss_price": float(tr_row["stop_loss_price"]),
                "target_1_price": float(tr_row["target_1_price"]),
                "target_2_price": float(tr_row["target_2_price"]),
            },
            key_prefix=f"tv_ledger_{tr_row['symbol']}_{tr_row['entry_date']}",
            default_timeframe="6M",
            chart_height=410,
        )
