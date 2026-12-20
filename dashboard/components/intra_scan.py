"""Scan completed intraday closes supplied by a market data export."""
import io
from urllib.parse import quote
import requests
from config.settings import DATA_DIR
import pandas as pd
import streamlit as st

from dashboard.components.swing_momentum import hidden, oscillator


@st.cache_data(ttl=600, max_entries=128, show_spinner=False)
def recent(symbol, minutes):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(symbol + ".NS", safe="")
    reply = requests.get(url, params={"range":"1mo","interval":f"{minutes}m"}, timeout=6)
    reply.raise_for_status()
    data = reply.json()["chart"]["result"][0]
    start = pd.to_datetime(data["timestamp"],unit="s",utc=True).tz_convert("Asia/Kolkata").tz_localize(None)
    finish = start.normalize()+pd.Timedelta(hours=15,minutes=30)
    bars = pd.DataFrame({"bar_end":(start+pd.Timedelta(minutes=minutes)).where(start+pd.Timedelta(minutes=minutes)<finish,finish),
                         "symbol":symbol,"minutes":minutes,"close":data["indicators"]["quote"][0]["close"]})
    for col in ("open","high","low","volume"):
        bars[col] = data["indicators"]["quote"][0][col]
    return bars.loc[start<finish].dropna()


def support_test(bars, threshold):
    close = bars.close
    rsi = oscillator(bars[["close"]],9).close
    for offset in (0,1):
        n = len(bars)-offset
        if rsi.iloc[-1-offset] > threshold or pd.isna(rsi.iloc[-1-offset]):
            continue
        past = bars.iloc[:n-1]
        # Recent advance before the reset, measured on the scan timeframe.
        if past.close.iloc[-12:].max() <= past.close.iloc[-20]:
            continue
        when = bars.index[n-1]
        mark = close.iloc[n-1]
        labels = []
        for hours in (1,3):
            # Session-aligned higher-timeframe bars. Include the short closing bar.
            idx = past.index
            opening = idx.normalize()+pd.Timedelta(hours=9,minutes=15)
            step = pd.Timedelta(hours=hours)
            ends = opening + ((idx-opening-pd.Timedelta(seconds=1)) // step + 1)*step
            finish = idx.normalize()+pd.Timedelta(hours=15,minutes=30)
            ends = ends.where(ends<finish,finish)
            grouped = past.assign(bucket=ends).groupby("bucket")
            completed = grouped.close.last()[past.assign(bucket=ends,stamp=idx).groupby("bucket").stamp.last().eq(grouped.close.last().index).values]
            ema = completed.ewm(span=9,adjust=False,min_periods=9).mean()
            if len(ema) and abs(mark/ema.iloc[-1]-1)<=0.005:
                labels.append(f"{hours}h EMA 9")
        if {"high","low"}.issubset(bars.columns):
            for i in range(max(2,len(past)-40),len(past)):
                floor, ceiling = past.high.iloc[i-2],past.low.iloc[i]
                if floor < ceiling and floor <= mark <= ceiling and not past.low.iloc[i+1:].le(floor).any():
                    labels.append("Bullish FVG")
                    break
        if labels and (not offset or (close.iloc[-1]>mark and rsi.iloc[-1]>rsi.iloc[-2])):
            return ", ".join(labels), "Bounce observed" if offset else "Testing support", when
    return None


def render_intra(end, universe):
    from analytics.intraday_watch import watch
    from concurrent.futures import ThreadPoolExecutor, as_completed
    timeframe = st.segmented_control("Bar length", ["Both", "15 minutes", "1 hour"], default="Both") or "Both"
    periods = [15,60] if timeframe=="Both" else [15 if timeframe=="15 minutes" else 60]
    setup = st.selectbox("Intraday setup", ["North Reset watchlist","Fresh RSI 40–45 arrival","Hidden divergence","RSI at support"])
    with st.popover("Watch zone & confirmation"):
        zone=st.slider("RSI 9 watch zone",min_value=20,max_value=65,value=(38,48))
        recovering=st.checkbox("Include early recovery from the zone",value=True)
        threshold=st.slider("Maximum RSI for support tests",5,60,45)
    st.caption("RSI 9 on completed bars. Prior buying requires RSI 70+, at least 60% of the previous 20 readings at 40+, and a 3% price advance within that window. A candidate can arrive, hold, or begin recovering. These are next-session review candidates, not automatic entries.")
    source = st.radio("Bar source", ["Recent NSE symbols","Archived examples","Upload CSV"], horizontal=True)
    if source == "Archived examples":
        file = DATA_DIR / "intra_examples.csv"
        st.caption("Four archived example stocks only. Select a session in their archive; this is not a market-wide scan.")
    elif source == "Recent NSE symbols":
        from analytics.canonical_v3_2_service import get_canonical_stock_quant_score
        ranked=get_canonical_stock_quant_score(end)
        pool=sorted(universe["eligible_symbols"])
        defaults=ranked.loc[ranked.symbol.isin(pool) & ranked.return_1d.gt(0)].nlargest(12,"volume_ratio").symbol.drop_duplicates().tolist() if not ranked.empty else []
        symbols=st.multiselect("Stocks to scan",pool,default=defaults,max_selections=40,
            help="Default shortlist is up to 12 advancing relative-volume leaders. Select up to 40 stocks; results cover these symbols only.")
        missing=[]
        frames=[]
        with ThreadPoolExecutor(max_workers=4) as executor:
            tasks={executor.submit(recent,symbol,minutes):(symbol,minutes) for symbol in symbols for minutes in periods}
            for future in as_completed(tasks):
                symbol,minutes=tasks[future]
                try:
                    frames.append(future.result())
                except (requests.RequestException,ValueError,KeyError,TypeError,IndexError):
                    missing.append(f"{symbol} ({minutes}m)")
        if missing:
            with st.expander(f"Intraday coverage: {len(frames)} requests succeeded, {len(missing)} unavailable"):
                st.write(", ".join(sorted(missing)))
        if not frames:
            st.info("No intraday bars available. Choose another source or retry later.")
            return
        file=io.StringIO(pd.concat(frames).to_csv(index=False))
    else:
        file=st.file_uploader("Completed intraday bars (CSV)",type=["csv"])
        st.caption("Required: symbol, bar_end, minutes, close. Optional: open, high, low, volume. Use exchange-local bar-end times and minutes 15 or 60, with at least 44 bars per symbol/timeframe.")
        if file is None:
            return
    try:
        data=pd.read_csv(file)
        if not {"symbol","bar_end","minutes","close"}.issubset(data.columns):
            raise ValueError("Required columns: symbol, bar_end, minutes, close.")
        data["symbol"]=data.symbol.astype(str).str.strip().str.upper()
        data["minutes"]=pd.to_numeric(data.minutes,errors="raise")
        for col in {"close","high","low","open","volume"}.intersection(data.columns):
            data[col]=pd.to_numeric(data[col],errors="raise")
        data["bar_end"]=pd.to_datetime(data.bar_end,errors="raise")
        if data.bar_end.dt.tz is not None:
            data["bar_end"]=data.bar_end.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        cutoff=min(pd.Timestamp(end).normalize()+pd.Timedelta(hours=15,minutes=30),
                   pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None))
        data=data[data.minutes.isin(periods) & data.bar_end.le(cutoff)].copy()
        if data.duplicated(["symbol","minutes","bar_end"]).any() or not data.close.gt(0).all():
            raise ValueError("Unique bar-end timestamps and positive closes required.")
        clock=data.bar_end.dt.hour*60+data.bar_end.dt.minute
        data=data[clock.gt(555) & clock.le(930)]
    except (OSError,ValueError,AttributeError) as exc:
        st.error(str(exc))
        return
    data=data[data.symbol.isin(universe["eligible_symbols"])]
    found=[]
    eligible=0
    for (symbol,minutes),group in data.groupby(["symbol","minutes"]):
        bars=group.set_index("bar_end").sort_index()
        # Do not silently bridge long missing-history gaps.
        gaps=bars.index.to_series().diff().dt.total_seconds().gt(4*86400)
        if gaps.any():
            bars=bars.loc[gaps[gaps].index[-1]:]
        if len(bars)<44 or bars.index[-1].date()!=pd.Timestamp(end).date():
            continue
        # For an end-of-day watchlist, require the session's closing bar.
        if cutoff >= cutoff.normalize()+pd.Timedelta(hours=15,minutes=30) and bars.index[-1].time()!=pd.Timestamp("15:30").time():
            continue
        eligible+=1
        strength=oscillator(bars[["close"]],9)
        hit=None
        if setup=="North Reset watchlist":
            hit=watch(bars,zone,recovering)
        elif setup=="RSI at support":
            tested=support_test(bars,threshold)
            if tested:
                hit={"Bar end":bars.index[-1],"Support":tested[0],"Status":tested[1],
                     "Tested at":tested[2],"RSI 9":strength.close.iloc[-1]}
        elif setup=="Fresh RSI 40–45 arrival":
            previous=strength.close.iloc[-21:-1]
            current=strength.close.iloc[-1]
            if (40<=current<=45 and previous.iloc[-1]>45 and previous.max()>=70 and
                previous.ge(40).sum()>=16 and bars.close.at[previous.idxmax()]>bars.close.at[previous.index[0]]):
                hit={"Bar end":bars.index[-1],"RSI 9":current,"Status":"Fresh arrival","Close":bars.close.iloc[-1]}
        elif hidden(bars[["close"]],strength).iloc[0]:
            hit={"Bar end":bars.index[-1],"Close":bars.close.iloc[-1],"RSI 9":strength.close.iloc[-1],"Status":"Divergence watch"}
        if hit:
            found.append({"Symbol":symbol,"Timeframe":"15m" if minutes==15 else "1h",**hit})
    st.caption(f"{eligible} symbol/timeframe pairs with sufficient current-session bars · {len(found)} matches · Selected session {end}")
    if not found:
        st.info("No matches in this data source and watch zone. Missing/stale bars are excluded.")
        return
    result=pd.DataFrame(found).sort_values(["Symbol","Timeframe"])
    if timeframe=="Both":
        st.dataframe(result.pivot(index="Symbol",columns="Timeframe",values="RSI 9").round(2))
        st.caption("Blank cells mean that timeframe did not qualify or lacked data; they are not zero RSI.")
    st.dataframe(result.round(2),hide_index=True)
    st.download_button("Export next-session watchlist",result.to_csv(index=False),
                       file_name=f"northflow-intra-watch-{end}.csv",mime="text/csv")
    st.caption("Recheck the next session's opening gap, support and liquidity before considering entry. Data coverage is the selected symbols only. Archived examples have no volume confirmation.")
