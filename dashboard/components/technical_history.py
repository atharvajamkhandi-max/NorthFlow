"""Point-in-time technical studies on repository trading-session closes."""
import pandas as pd
import plotly.express as px
import streamlit as st
from dashboard.components.carbon_chart import render_chart

from config.settings import DATA_DIR
from database.db import Database
from dashboard.components.tv_chart import _wilder_rsi

PERIODS = (9, 20, 21, 50, 100, 200)


@st.cache_resource(show_spinner="Reading archived NSE closes…")
def archived_prices():
    frames = [pd.read_parquet(path, columns=["date", "symbol", "close"])
              for path in sorted((DATA_DIR / "bhavcopy_cache").glob("*.parquet"))]
    frames.append(pd.read_parquet(DATA_DIR / "archived_closes.parquet"))
    return to_matrix(pd.concat(frames, ignore_index=True))


def to_matrix(rows):
    rows = rows.drop_duplicates(["date", "symbol"], keep="last").copy()
    rows["date"] = pd.to_datetime(rows["date"])
    matrix = rows.pivot(index="date", columns="symbol", values="close").sort_index()
    return matrix.where(matrix > 0)


@st.cache_resource(ttl=300, show_spinner=False, max_entries=1)
def prices():
    with Database().get_connection() as conn:
        recent = pd.read_sql_query("SELECT date, symbol, close FROM daily_prices", conn)
    live = to_matrix(recent)
    archive = archived_prices()
    return pd.concat([archive.loc[~archive.index.isin(live.index)], live]).sort_index()


def continuous_window(matrix, end):
    window = matrix.loc[:end]
    gaps = window.index.to_series().diff().dt.days.gt(7)
    if gaps.any():
        window = window.loc[gaps[gaps].index[-1]:]
    return window


def studies(close):
    close = close.dropna()
    frame = pd.DataFrame({"Close": close})
    for n in PERIODS:
        frame[f"EMA {n}"] = close.ewm(span=n, adjust=False, min_periods=n).mean()
    frame["RSI 14"] = _wilder_rsi(close)
    fast = close.ewm(span=12, adjust=False, min_periods=12).mean()
    slow = close.ewm(span=26, adjust=False, min_periods=26).mean()
    frame["MACD"] = fast - slow
    frame["Signal"] = frame["MACD"].ewm(span=9, adjust=False, min_periods=9).mean()
    frame["Histogram"] = frame["MACD"] - frame["Signal"]
    return frame


@st.cache_data(ttl=300, max_entries=24, show_spinner=False)
def ema_snapshot(end, period):
    window = continuous_window(prices(), end)
    if window.empty or window.index[-1] != pd.Timestamp(end):
        return pd.DataFrame(columns=["Close", "EMA", "Distance %"])
    ema = window.ewm(span=period, adjust=False, ignore_na=True, min_periods=period).mean().iloc[-1]
    result = pd.DataFrame({"Close": window.iloc[-1], "EMA": ema}).dropna()
    result["Distance %"] = (result.Close / result.EMA - 1) * 100
    return result


def technical_detail(symbol, end, key):
    matrix = prices()
    if symbol not in matrix:
        st.info("No archived closes for this symbol.")
        return
    window = continuous_window(matrix[[symbol]], end)
    data = studies(window[symbol])
    if data.empty:
        st.info("No closes through this session.")
        return
    st.caption(f"NSE closing prices · {len(data):,} observations · {data.index[0]:%d %b %Y} – {data.index[-1]:%d %b %Y}")
    chosen = st.multiselect("Moving averages", PERIODS, default=[9, 21, 50], key=f"{key}_periods")
    render_chart(px.line(data[["Close", *[f"EMA {n}" for n in chosen]]].tail(160), height=230))
    momentum = st.segmented_control("Momentum study", ["RSI", "MACD"], default="RSI", key=f"{key}_momentum")
    cols = ["MACD", "Signal", "Histogram"] if momentum == "MACD" else ["RSI 14"]
    if data[cols].dropna(how="all").empty:
        st.caption("More closes are needed for this study.")
    else:
        render_chart(px.line(data[cols].tail(160), height=160))
    last = data.iloc[-1].rename("Value").to_frame()
    st.dataframe(last, column_config={"Value": st.column_config.NumberColumn(format="%.2f")})
    st.caption("EMA uses unadjusted NSE daily closes. Splits and other corporate actions can cause discontinuities. RSI uses Wilder smoothing over 14 changes. MACD uses EMA 12 minus EMA 26, with a 9-period signal. Missing values indicate insufficient observations. Calculations restart after market-wide archive gaps longer than a week.")
