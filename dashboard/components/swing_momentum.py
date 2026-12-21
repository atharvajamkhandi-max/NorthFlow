"""Daily close-based swing research using only bars through the selected session."""
import numpy as np
import pandas as pd
import streamlit as st

from dashboard.components.technical_history import prices, continuous_window
from dashboard.components.chart_grid import show_gallery


@st.cache_data(max_entries=12, ttl=300, show_spinner=False)
def scan(end, timeframe="Daily"):
    bars = continuous_window(prices(), end)
    if bars.empty or bars.index[-1] != pd.Timestamp(end):
        return pd.DataFrame()
    if timeframe == "Weekly":
        bars = bars.resample("W-FRI").last().loc[:end]
    if len(bars) < 120:
        return pd.DataFrame()
    bars = bars.loc[:, bars.tail(120).notna().all()]
    if bars.empty:
        return pd.DataFrame()
    # Use a common uninterrupted warmup across all eligible symbols.
    bars = bars.tail(120)
    return classify(bars)


SETUPS = ["Hidden divergence", "RSI floor reclaim", "Stage two base", "Stage two breakout"]


def oscillator(bars, period):
    change = bars.diff()
    gain = change.clip(lower=0)
    loss = -change.clip(upper=0)
    def wilder(moves):
        seeded = moves.iloc[period:].copy()
        seeded.iloc[0] = moves.iloc[1:period+1].mean()
        return seeded.ewm(alpha=1/period, adjust=False).mean()
    up, down = wilder(gain), wilder(loss)
    return 100 * up / (up + down).replace(0, np.nan)


def hidden(bars, rsi):
    # RSI troughs confirmed by two subsequent bars. Compare closes on those same bars.
    low = rsi.eq(rsi.rolling(5, center=True).min()) & rsi.lt(rsi.shift(1))
    flags = low.tail(35).to_numpy()
    positions = np.arange(len(flags))[:, None]
    last = np.where(flags, positions, -1).max(axis=0)
    first = np.where(flags & (positions < last), positions, -1).max(axis=0)
    cols = np.arange(len(last))
    price, strength = bars.tail(35).to_numpy(), rsi.tail(35).to_numpy()
    return pd.Series((first >= 0) & (last >= len(flags)-8) &
                     (price[last,cols] > price[first,cols]) &
                     (strength[last,cols] < strength[first,cols]), index=bars.columns)


def classify(bars):
    rsi = oscillator(bars, 14)
    close = bars.iloc[-1]
    ema = bars.ewm(span=50, adjust=False).mean()
    trend = (close > ema.iloc[-1]) & (ema.iloc[-1] > ema.iloc[-11])
    support = rsi.iloc[-6:-1].min()
    reclaim = (close > bars.iloc[-3:-1].max()) & (rsi.iloc[-1] > rsi.iloc[-2])
    bounce = trend & support.between(38,45) & rsi.iloc[-1].between(45,80) & reclaim
    base = bars.iloc[-21:-1]
    breakout = trend & (bars.iloc[-21] > bars.iloc[-61]*1.10) & (base.max()/base.min() <= 1.15) & (close > base.max())
    forming = trend & (bars.iloc[-21] > bars.iloc[-61]*1.10) & (base.max()/base.min() <= 1.15) & close.between(base.min(),base.max())
    divergence = hidden(bars,rsi) & trend & reclaim
    result = pd.DataFrame({"RSI floor reclaim":bounce,"Hidden divergence":divergence,
                           "Stage two base":forming,"Stage two breakout":breakout,"RSI 14":rsi.iloc[-1],"Recent RSI low":support})
    return result.loc[bounce | divergence | forming | breakout].rename_axis("symbol").reset_index()


def render_swing(rows, end):
    left,right,threshold=st.columns([1,2,1])
    timeframe = left.radio("Swing timeframe", ["Daily","Weekly"], horizontal=True)
    st.caption("RSI 14 on closes. Weekly uses Friday-ending weeks through the selected date. Sector heat uses the selected daily session.")
    with st.expander("How stocks qualify"):
        st.write("All setups require price above a rising 50-bar EMA. Floor reclaim looks for RSI 38–45 in the previous five bars, then rising RSI at 45–80 and a close above the previous two closes. Hidden divergence compares closes at two confirmed RSI troughs within 35 bars: the second close is higher and its RSI is lower, at any RSI level, followed by a price reclaim. Stage two breakout looks for a prior 10% advance and a close above a 20-bar base no wider than 15%.")
    group = right.selectbox(f"{timeframe} setup", ["All setups", *SETUPS])
    signals = scan(end, timeframe)
    if group in SETUPS and not signals.empty:
        signals = signals[signals[group]]
    if signals.empty:
        st.info("No qualifying setups with sufficient price history.")
        return
    matches = rows.merge(signals,on="symbol")
    if matches.empty:
        st.info("No qualifying setups in the selected universe.")
        return
    from dashboard.components.picks_tracker_service import session_liquidity
    stats=session_liquidity(end)
    matches=matches[matches.symbol.isin(stats.index[stats.eligible])].copy()
    if matches.empty:
        st.info("No matches passed the seven-session liquidity filter.")
        return
    # Measure participation among same-industry peers, excluding the candidate.
    active = rows.loc[rows.return_1d.gt(0) & rows.volume_ratio.ge(1.5)]
    leaders = active.groupby("industry").symbol.agg(set).to_dict()
    peers = [sorted(leaders.get(group, set()) - {symbol})
             for group, symbol in zip(matches.industry, matches.symbol)]
    matches["Active peers"] = [len(names) for names in peers]
    matches["Sector heat"] = ["Hot" if len(names) >= 2 else "Unconfirmed" for names in peers]
    matches["Volume leaders"] = [", ".join(names) or "—" for names in peers]
    breadth = rows.groupby("macro_sector").above_50ema.mean().mul(100)
    matches["Sector above EMA 50 (%)"] = matches.macro_sector.map(breadth)
    matches["Setup"] = matches.apply(lambda r: " + ".join(k for k in SETUPS if r[k]),axis=1)
    matches = matches.sort_values(["Active peers","Sector above EMA 50 (%)","rs_20d"],ascending=False)
    st.caption(f"{len(matches)} {timeframe.lower()} candidates · Sector participation measured within the selected universe")
    from dashboard.components.scan_widgets import cards,matrix
    from dashboard.components.split_screen import observations
    floor=threshold.number_input("Minimum RS percentile",0,100,0)
    ranks=rows.set_index("symbol").rs_20d.rank(pct=True)*100
    matches["RS rank"]=matches.symbol.map(ranks)
    matches=matches[matches["RS rank"]>=floor].copy()
    matches["Delivery %"]=matches.symbol.map(observations(end).set_index("symbol").delivery_percentage)
    cards([("Momentum leaders",int(matches["RS rank"].ge(85).sum()),"Top 15% by 20D RS"),
           ("Volume surges",int(matches.volume_ratio.ge(2).sum()),"At least 2× average"),
           ("Base breakouts",int(matches["Stage two breakout"].sum()),timeframe),
           ("Hot industries",matches.loc[matches["Sector heat"]=="Hot","industry"].nunique(),"Two or more active peers")])
    table=matches[["symbol","company_name","RS rank","return_1d","return_5d","Setup","Sector heat","volume_ratio","Delivery %","RSI 14"]].rename(columns={"symbol":"Symbol","company_name":"Company","return_1d":"1D %","return_5d":"5D %","Sector heat":"Heat","volume_ratio":"Rel vol"})
    matrix(table,end,"Swing momentum · "+timeframe,"swing_results")
    if st.toggle("Show peer details and charts"):
        st.dataframe(matches[["symbol","Active peers","Volume leaders","Recent RSI low","macro_sector","Sector above EMA 50 (%)"]],hide_index=True)
        show_gallery(matches,end,"swing_momentum")
