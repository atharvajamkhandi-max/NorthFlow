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
    return bars.loc[start<finish].dropna()


def render_intra(end, universe):
    timeframe = st.segmented_control("Bar length", ["15 minutes", "1 hour"], default="15 minutes") or "15 minutes"
    st.caption("Hidden bullish divergence Â· Wilder RSI 9 Â· compares closes at confirmed RSI troughs.")
    source = st.radio("Bar source", ["Archived examples","Recent NSE symbols","Upload CSV"], horizontal=True)
    if source == "Archived examples":
        file = DATA_DIR / "intra_examples.csv"
        st.caption("Quick Heal and Parag Milk · archived Yahoo Finance bars · select a session within the archive.")
    elif source == "Recent NSE symbols":
        symbols = st.multiselect("Stocks to scan", sorted(universe["eligible_symbols"]), max_selections=12)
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
        data = pd.read_csv(file, usecols=["symbol","bar_end","minutes","close"])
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
        bars = group.set_index("bar_end").sort_index()[["close"]]
        if len(bars)<44 or bars.index[-1].date()!=pd.Timestamp(end).date():
            continue
        eligible += 1
        rsi = oscillator(bars,9)
        if hidden(bars,rsi).iloc[0]:
            found.append({"Symbol":symbol,"Bar end":bars.index[-1],"Close":bars.close.iloc[-1],"RSI 9":rsi.close.iloc[-1]})
    st.caption(f"{eligible} symbols with sufficient bars on the selected date Â· {len(found)} matches")
    if found:
        st.dataframe(pd.DataFrame(found).sort_values("Bar end",ascending=False), hide_index=True)
