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
    for col in ("high","low"):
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
    timeframe = st.segmented_control("Bar length", ["15 minutes", "1 hour"], default="15 minutes") or "15 minutes"
    st.caption("Wilder RSI 9 on completed bars.")
    setup = st.selectbox("Intraday setup", ["RSI 40–45 after buying","Hidden divergence","RSI at support"])
    threshold = st.slider("Maximum RSI at support",5,60,40) if setup=="RSI at support" else 40
    if setup=="RSI at support":
        st.caption("Checks the latest two bars for a momentum pullback closing inside an unfilled bullish three-candle gap or within 0.5% of a completed 1h or 3h EMA 9. CSV gaps require high and low columns.")
    if setup=="RSI 40–45 after buying":
        st.caption("Fresh arrival: the previous RSI was above 45 and the latest is 40–45. Buying proxy: in the prior 20 bars RSI reached 70+, held at or above 40 for at least 16 bars, and price advanced from the start of that window to the RSI peak.")
    source = st.radio("Bar source", ["Archived examples","Recent NSE symbols","Upload CSV"], horizontal=True)
    if source == "Archived examples":
        file = DATA_DIR / "intra_examples.csv"
        st.caption("Aurionpro, Hubtown, Parag Milk and Quick Heal · archived Yahoo Finance bars · select a session within the archive.")
    elif source == "Recent NSE symbols":
        from analytics.canonical_v3_2_service import get_canonical_stock_quant_score
        ranked = get_canonical_stock_quant_score(end)
        pool = sorted(universe["eligible_symbols"])
        defaults = ranked.loc[ranked.symbol.isin(pool) & ranked.return_1d.gt(0)].nlargest(12,"volume_ratio").symbol.drop_duplicates().tolist() if not ranked.empty else []
        symbols = st.multiselect("Stocks to scan", pool, default=defaults, max_selections=12, help="Prefilled with up to 12 advancing stocks ranked by relative volume for the selected session.")
        frames = []
        for symbol in symbols:
            try:
                frames.append(recent(symbol,15 if timeframe=="15 minutes" else 60))
            except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
                st.warning(f"Intraday data unavailable for {symbol}.")
        if not frames:
            return
        file = io.StringIO(pd.concat(frames).to_csv(index=False))
    else:
        file = st.file_uploader("Completed intraday bars (CSV)", type=["csv"])
        st.caption("Columns: symbol, bar_end, minutes, close. Use exchange-local Indian time and 15 or 60 for minutes. Supply at least 44 completed bars per symbol.")
        if file is None:
            return
    try:
        data = pd.read_csv(file)
        if not {"symbol","bar_end","minutes","close"}.issubset(data.columns):
            raise ValueError("Required columns: symbol, bar_end, minutes, close.")
        for col in {"high","low"}.intersection(data.columns):
            data[col] = pd.to_numeric(data[col], errors="raise")
        data["bar_end"] = pd.to_datetime(data.bar_end, errors="raise")
        if data.bar_end.dt.tz is not None:
            data["bar_end"] = data.bar_end.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        cutoff = min(pd.Timestamp(end)+pd.Timedelta(days=1)-pd.Timedelta(seconds=1),
                     pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None))
        data = data[data.minutes.eq(15 if timeframe=="15 minutes" else 60) & data.bar_end.le(cutoff)].copy()
        data["close"] = pd.to_numeric(data.close, errors="raise")
        if data.duplicated(["symbol","bar_end"]).any() or not data.close.gt(0).all():
            raise ValueError("Each symbol needs unique bar times and positive closes.")
    except (ValueError, AttributeError) as exc:
        st.error(str(exc))
        return
    if universe["is_filtered"]:
        data = data[data.symbol.isin(universe["eligible_symbols"])]
    found = []
    eligible = 0
    for symbol, group in data.groupby("symbol"):
        bars = group.set_index("bar_end").sort_index()
        if len(bars)<44 or bars.index[-1].date()!=pd.Timestamp(end).date():
            continue
        eligible += 1
        rsi = oscillator(bars[["close"]],9)
        if setup=="RSI at support":
            hit = support_test(bars, threshold)
            if hit:
                found.append({"Symbol":symbol,"Bar end":bars.index[-1],"Support":hit[0],"Status":hit[1],"Tested at":hit[2],"RSI 9":rsi.close.iloc[-1]})
        elif setup=="RSI 40–45 after buying":
            prior = rsi.close.iloc[-21:-1]
            current = rsi.close.iloc[-1]
            if (40 <= current <= 45 and prior.iloc[-1] > 45 and prior.max() >= 70
                    and prior.ge(40).sum() >= 16 and bars.close.at[prior.idxmax()] > bars.close.at[prior.index[0]]):
                found.append({"Symbol": symbol, "Bar end": bars.index[-1], "Close": bars.close.iloc[-1],
                              "RSI 9": current, "Previous RSI": prior.iloc[-1], "Prior peak RSI": prior.max()})
        elif hidden(bars[["close"]],rsi).iloc[0]:
            found.append({"Symbol":symbol,"Bar end":bars.index[-1],"Close":bars.close.iloc[-1],"RSI 9":rsi.close.iloc[-1]})
    st.caption(f"{eligible} symbols with sufficient bars on the selected date · {len(found)} matches")
    if found:
        st.dataframe(pd.DataFrame(found).sort_values("Bar end",ascending=False), hide_index=True)
