"""
TradingView Lightweight Charts™ v5 Interactive Charting Component for NorthFlow.
Vendors standalone production v5.4.0 IIFE bundle from dashboard/assets/ for zero-CDN
reliability in Streamlit iframes, and preserves required TradingView attribution.
"""

from __future__ import annotations

import datetime
import json
import textwrap
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components

from database.db import Database
from dashboard.components.theme import get_theme_mode, get_theme_tokens

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
_LWC_BUNDLE_PATH = _ASSETS_DIR / "lightweight-charts.standalone.production.js"
_CDN_FALLBACK_URL = (
    "https://cdn.jsdelivr.net/npm/lightweight-charts@5.4.0/dist/"
    "lightweight-charts.standalone.production.js"
)

_TIMEFRAME_DAYS = {
    "Local DB (~35D)": 45,
    "3M": 95,
    "6M": 190,
    "1Y": 370,
    "2Y": 740,
}


@st.cache_resource
def _load_lwc_script_tag() -> str:
    """Loads vendored Lightweight Charts standalone JS once; falls back to CDN tag if missing."""
    focus = "<script>" + (_ASSETS_DIR / "chart_focus.js").read_text(encoding="utf-8") + "</script>"
    if _LWC_BUNDLE_PATH.exists():
        js_code = _LWC_BUNDLE_PATH.read_text(encoding="utf-8")
        return f"<script>{js_code}</script>" + focus
    return f'<script src="{_CDN_FALLBACK_URL}"></script>' + focus


@st.cache_data(max_entries=6, ttl=300, show_spinner=False)
def _fetch_yahoo_ohlcv(symbol: str, yf_range: str = "1y") -> pd.DataFrame:
    """
    Fetches daily OHLCV history for an NSE/BSE symbol via Yahoo Finance chart API.
    Returns empty DataFrame cleanly on network error or unavailable ticker.
    """
    clean_sym = symbol.strip().upper()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    for suffix in (".NS", ".BO"):
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{clean_sym}{suffix}?range={yf_range}&interval=1d"
        try:
            resp = requests.get(url, headers=headers, timeout=6)
            if resp.status_code != 200:
                continue
            payload = resp.json()
            results = payload.get("chart", {}).get("result") or []
            if not results:
                continue
            res0 = results[0]
            timestamps = res0.get("timestamp") or []
            quote_list = res0.get("indicators", {}).get("quote") or []
            if not timestamps or not quote_list:
                continue
            q = quote_list[0]
            df = pd.DataFrame({
                "date": pd.to_datetime(timestamps, unit="s", utc=True)
                .tz_convert("Asia/Kolkata")
                .strftime("%Y-%m-%d"),
                "open": q.get("open"),
                "high": q.get("high"),
                "low": q.get("low"),
                "close": q.get("close"),
                "volume": q.get("volume"),
            })
            df = df.dropna(subset=["close"]).copy()
            if df.empty:
                continue
            for col in ("open", "high", "low", "close", "volume"):
                df[col] = pd.to_numeric(df[col], errors="coerce")
            df["open"] = df["open"].fillna(df["close"])
            df["high"] = df["high"].fillna(df[["open", "close"]].max(axis=1))
            df["low"] = df["low"].fillna(df[["open", "close"]].min(axis=1))
            df["volume"] = df["volume"].fillna(0.0)
            df = df.drop_duplicates(subset=["date"], keep="last").sort_values("date")
            return df.reset_index(drop=True)
        except Exception:
            continue
    return pd.DataFrame()


def _wilder_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gains = delta.clip(lower=0).iloc[period:].copy()
    losses = (-delta).clip(lower=0).iloc[period:].copy()
    if gains.empty:
        return pd.Series(np.nan, index=close.index)
    seed = delta.iloc[1:period + 1]
    gains.iloc[0] = seed.clip(lower=0).mean()
    losses.iloc[0] = (-seed).clip(lower=0).mean()
    gain = gains.ewm(alpha=1 / period, adjust=False).mean()
    loss = losses.ewm(alpha=1 / period, adjust=False).mean()
    total = gain + loss
    return (100 * gain / total).where(total != 0, 50).reindex(close.index)


@st.cache_data(max_entries=6, ttl=60, show_spinner=False)
def load_stock_chart_data(
    symbol: str,
    end_date: str,
    timeframe: str = "6M",
) -> pd.DataFrame:
    """
    Loads point-in-time OHLCV + EMAs (20/50/200) + delivery % for `symbol` up to `end_date`.
    Always prioritizes authoritative NSE SQLite records for dates present in market_flow.db,
    and optionally extends history using Yahoo Finance when a longer timeframe is selected.
    """
    db = Database()
    with db.get_connection() as conn:
        df_local = pd.read_sql_query(
            """
            SELECT p.date, p.open, p.high, p.low, p.close, p.volume,
                   p.delivery_percentage,
                   m.ema20 AS db_ema20, m.ema50 AS db_ema50, m.ema200 AS db_ema200,
                   m.leadership_score, m.rs_20d
            FROM daily_prices p
            LEFT JOIN stock_metrics m ON p.symbol = m.symbol AND p.date = m.date
            WHERE p.symbol = ? AND p.date <= ?
            ORDER BY p.date ASC
            """,
            conn,
            params=[symbol, end_date],
        )

    df_ext = pd.DataFrame()
    if timeframe != "Local DB (~35D)":
        yf_range = "2y" if timeframe == "2Y" else "1y"
        df_ext = _fetch_yahoo_ohlcv(symbol, yf_range=yf_range)
        if not df_ext.empty:
            df_ext = df_ext[df_ext["date"] <= end_date].copy()

    if not df_ext.empty and not df_local.empty:
        # Merge extended history with authoritative SQLite bars (SQLite wins on overlapping dates)
        local_dates = set(df_local["date"].tolist())
        df_ext_only = df_ext[~df_ext["date"].isin(local_dates)].copy()
        df_ext_only["delivery_percentage"] = np.nan
        df_combined = pd.concat(
            [
                df_ext_only[["date", "open", "high", "low", "close", "volume", "delivery_percentage"]],
                df_local[["date", "open", "high", "low", "close", "volume", "delivery_percentage"]],
            ],
            ignore_index=True,
        )
    elif not df_local.empty:
        df_combined = df_local[["date", "open", "high", "low", "close", "volume", "delivery_percentage"]].copy()
    elif not df_ext.empty:
        df_combined = df_ext[["date", "open", "high", "low", "close", "volume", "delivery_percentage"]].copy()
        df_combined["delivery_percentage"] = np.nan
    else:
        return pd.DataFrame()

    df_combined = (
        df_combined.dropna(subset=["close"])
        .drop_duplicates(subset=["date"], keep="last")
        .sort_values("date")
        .reset_index(drop=True)
    )

    for col in ("open", "high", "low", "close", "volume"):
        df_combined[col] = pd.to_numeric(df_combined[col], errors="coerce")
    df_combined["open"] = df_combined["open"].fillna(df_combined["close"])
    df_combined["high"] = df_combined["high"].fillna(df_combined[["open", "close"]].max(axis=1))
    df_combined["low"] = df_combined["low"].fillna(df_combined[["open", "close"]].min(axis=1))
    df_combined["volume"] = df_combined["volume"].fillna(0.0)

    # Compute EMAs over full available window so values are continuous and accurate
    df_combined["ema20"] = df_combined["close"].ewm(span=20, adjust=False).mean()
    df_combined["ema50"] = df_combined["close"].ewm(span=50, adjust=False).mean()
    df_combined["ema200"] = df_combined["close"].ewm(span=200, adjust=False).mean()

    # If only local DB (~35 bars), prefer DB's full-history EMAs where available
    if timeframe == "Local DB (~35D)" and not df_local.empty:
        ema_map = df_local.set_index("date")[["db_ema20", "db_ema50", "db_ema200"]].to_dict("index")
        for idx, row in df_combined.iterrows():
            m_row = ema_map.get(row["date"])
            if m_row:
                if pd.notnull(m_row.get("db_ema20")):
                    df_combined.at[idx, "ema20"] = float(m_row["db_ema20"])
                if pd.notnull(m_row.get("db_ema50")):
                    df_combined.at[idx, "ema50"] = float(m_row["db_ema50"])
                if pd.notnull(m_row.get("db_ema200")):
                    df_combined.at[idx, "ema200"] = float(m_row["db_ema200"])

    df_combined["rsi14"] = _wilder_rsi(df_combined["close"])

    # Slice to requested display window after computing EMAs
    lookback_days = _TIMEFRAME_DAYS.get(timeframe, 190)
    if timeframe != "Local DB (~35D)" and not df_combined.empty:
        end_dt = datetime.datetime.strptime(end_date, "%Y-%m-%d").date()
        cutoff_str = (end_dt - datetime.timedelta(days=lookback_days)).strftime("%Y-%m-%d")
        sliced = df_combined[df_combined["date"] >= cutoff_str]
        if not sliced.empty:
            df_combined = sliced.reset_index(drop=True)

    return df_combined


@st.cache_data(max_entries=6, ttl=120, show_spinner=False)
def load_benchmark_series(start_date: str, end_date: str) -> pd.DataFrame:
    """Loads NIFTY SMALLCAP 250 daily close series from SQLite for relative comparison."""
    db = Database()
    with db.get_connection() as conn:
        df = pd.read_sql_query(
            """
            SELECT date, close
            FROM market_benchmark
            WHERE date >= ? AND date <= ?
            ORDER BY date ASC
            """,
            conn,
            params=[start_date, end_date],
        )
    if df.empty:
        return df
    return df.drop_duplicates(subset=["date"], keep="last").sort_values("date").reset_index(drop=True)


def _df_to_series_payloads(df: pd.DataFrame) -> Dict[str, Any]:
    """Converts an OHLCV + EMA DataFrame into JSON-safe arrays for Lightweight Charts."""
    candles: List[Dict[str, Any]] = []
    volumes: List[Dict[str, Any]] = []
    ema20: List[Dict[str, Any]] = []
    ema50: List[Dict[str, Any]] = []
    ema200: List[Dict[str, Any]] = []
    meta_by_date: Dict[str, Dict[str, Any]] = {}

    for i, r in df.iterrows():
        d_str = str(r["date"])
        o = round(float(r["open"]), 2)
        h = round(float(r["high"]), 2)
        l = round(float(r["low"]), 2)
        c = round(float(r["close"]), 2)
        v = float(r["volume"]) if pd.notnull(r["volume"]) else 0.0
        is_up = c >= o

        candles.append({"time": d_str, "open": o, "high": h, "low": l, "close": c})
        volumes.append({
            "time": d_str,
            "value": round(v, 0),
            "color": "rgba(16, 185, 129, 0.42)" if is_up else "rgba(239, 68, 68, 0.42)",
        })

        e20 = round(float(r["ema20"]), 2) if "ema20" in r and pd.notnull(r["ema20"]) else None
        e50 = round(float(r["ema50"]), 2) if "ema50" in r and pd.notnull(r["ema50"]) else None
        e200 = round(float(r["ema200"]), 2) if "ema200" in r and pd.notnull(r["ema200"]) else None
        deliv = round(float(r["delivery_percentage"]), 1) if "delivery_percentage" in r and pd.notnull(r["delivery_percentage"]) else None

        if e20 is not None:
            ema20.append({"time": d_str, "value": e20})
        if e50 is not None:
            ema50.append({"time": d_str, "value": e50})
        if e200 is not None:
            ema200.append({"time": d_str, "value": e200})

        prev_c = float(df["close"].iloc[i - 1]) if i > 0 else o
        chg_pct = ((c - prev_c) / prev_c * 100.0) if prev_c > 0 else 0.0
        meta_by_date[d_str] = {
            "o": o, "h": h, "l": l, "c": c,
            "chg": round(chg_pct, 2),
            "v": int(v),
            "ema20": e20, "ema50": e50, "ema200": e200,
            "deliv": deliv,
        }

    return {
        "candles": candles,
        "volumes": volumes,
        "ema20": ema20,
        "ema50": ema50,
        "ema200": ema200,
        "meta": meta_by_date,
    }


def render_tv_candlestick_chart(
    df: pd.DataFrame,
    symbol: str,
    height: int = 440,
    show_volume: bool = True,
    show_ema20: bool = True,
    show_ema50: bool = True,
    show_ema200: bool = False,
    price_lines: Optional[List[Dict[str, Any]]] = None,
    markers: Optional[List[Dict[str, Any]]] = None,
    benchmark_df: Optional[pd.DataFrame] = None,
    show_rsi: bool = False,
) -> None:
    """
    Renders a TradingView Lightweight Charts™ v5 candlestick chart inside Streamlit.

    Args:
        df: DataFrame with columns date, open, high, low, close, volume, and optional ema20/50/200.
        symbol: Ticker symbol shown in the interactive HUD.
        height: Canvas height in pixels.
        show_volume: Overlay bottom volume histogram.
        show_ema20/50/200: Toggle EMA line overlays.
        price_lines: Optional list of dicts {price, color, title, lineStyle} ('solid'|'dashed'|'dotted').
        markers: Optional list of v5 marker dicts {time, position, color, shape, text}.
        benchmark_df: Optional DataFrame (date, close) to plot Stock vs NIFTY Smallcap 250 % return below.
    """
    if df.empty:
        st.info(f"No historical price bars available to chart for **{symbol}**.")
        return

    t = get_theme_tokens()
    mode = get_theme_mode()
    is_dark = mode == "dark"

    bg_color = t["card_bg"]
    grid_color = t["card_border"]
    border_color = t["card_border"]
    text_color = t["text_secondary"]
    up_color = "#10B981" if is_dark else "#059669"
    down_color = "#EF4444" if is_dark else "#DC2626"

    payload = _df_to_series_payloads(df)
    payload["rsi"] = []
    if show_rsi and "rsi14" in df:
        payload["rsi"] = [
            {"time": str(row.date), "value": round(row.rsi14, 2)}
            for row in df.dropna(subset=["rsi14"]).itertuples()
        ]
        if not payload["rsi"]:
            st.caption("RSI (14) requires 15 closing prices.")
    has_benchmark = benchmark_df is not None and not benchmark_df.empty
    bench_payload: Dict[str, Any] = {"stock": [], "bench": []}
    if has_benchmark:
        merged = pd.merge(
            df[["date", "close"]].rename(columns={"close": "stk_close"}),
            benchmark_df[["date", "close"]].rename(columns={"close": "bm_close"}),
            on="date",
            how="inner",
        ).sort_values("date")
        if len(merged) >= 2:
            s0 = float(merged["stk_close"].iloc[0])
            b0 = float(merged["bm_close"].iloc[0])
            if s0 > 0 and b0 > 0:
                for _, mr in merged.iterrows():
                    bench_payload["stock"].append({
                        "time": str(mr["date"]),
                        "value": round((float(mr["stk_close"]) / s0 - 1.0) * 100.0, 2),
                    })
                    bench_payload["bench"].append({
                        "time": str(mr["date"]),
                        "value": round((float(mr["bm_close"]) / b0 - 1.0) * 100.0, 2),
                    })
        if not bench_payload["stock"]:
            has_benchmark = False

    script_tag = _load_lwc_script_tag()
    comp_height = height + (235 if has_benchmark else 82)
    chart_config = {
        "symbol": symbol,
        "isDark": is_dark,
        "bgColor": bg_color,
        "gridColor": grid_color,
        "borderColor": border_color,
        "textColor": text_color,
        "upColor": up_color,
        "downColor": down_color,
        "height": height,
        "showVolume": bool(show_volume),
        "showEma20": bool(show_ema20),
        "showEma50": bool(show_ema50),
        "showEma200": bool(show_ema200),
        "priceLines": price_lines or [],
        "markers": markers or [],
        "hasBenchmark": has_benchmark,
        "benchPayload": bench_payload,
        "payload": payload,
    }
    config_json = json.dumps(chart_config)

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: transparent;
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
    color: {text_color};
    overflow: hidden;
  }}
  .nf-chart-shell {{
    background: {bg_color};
    border: 1px solid {border_color};
    border-radius: 8px;
    overflow: hidden;
  }}
  .nf-hud-bar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 12px;
    border-bottom: 1px solid {border_color};
    font-size: 12px;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .nf-hud-left {{
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  .nf-sym {{ font-weight: 800; color: {t['text_primary']}; font-size: 13px; }}
  .nf-ohlc {{ display: flex; gap: 8px; flex-wrap: wrap; font-size: 11.5px; }}
  .nf-btn-fit {{
    background: {t['secondary_bg']};
    color: {t['text_secondary']};
    border: 1px solid {border_color};
    border-radius: 4px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
  }}
  .nf-btn-fit:hover {{ border-color: {t['accent']}; color: {t['accent']}; }}
  .nf-hud-left {{ flex: 1; min-width: 0; gap: 5px; }}
  .nf-ohlc {{ gap: 3px 8px; }}
  .nf-ohlc span {{ white-space: nowrap; }}
  .nf-hud-bar {{ flex-wrap: nowrap; padding: 5px 8px; }}
  #tv-main-container {{ width: 100%; height: {height}px; position: relative; }}
  #tv-bench-header {{
    padding: 5px 12px;
    border-top: 1px solid {border_color};
    font-size: 11px;
    font-weight: 700;
    display: flex;
    justify-content: space-between;
    align-items: center;
    color: {t['text_muted']};
  }}
  #tv-bench-container {{ width: 100%; height: 130px; }}
  .nf-tv-attr {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 4px 12px;
    border-top: 1px solid {border_color};
    font-size: 10.5px;
    color: {t['text_dim']};
  }}
  .nf-tv-attr a {{ color: {t['accent']}; text-decoration: none; font-weight: 600; }}
  .nf-tv-attr a:hover {{ text-decoration: underline; }}
</style>
{script_tag}
</head>
<body>
<div class="nf-chart-shell">
  <div class="nf-hud-bar">
    <div class="nf-hud-left">
      <span class="nf-sym">{symbol}</span>
      <span id="nf-hud-ohlc" class="nf-ohlc"></span>
    </div>
    <button id="nf-fit-btn" class="nf-btn-fit" title="Reset Zoom / Fit All">Fit Chart</button>
  </div>
  <div id="tv-main-container"></div>
  <div id="tv-bench-wrap" style="display:none;">
    <div id="tv-bench-header">
      <span>RELATIVE PERFORMANCE (%): <span style="color:{t['accent']};">{symbol}</span> vs <span style="color:#F59E0B;">NIFTY SMALLCAP 250</span></span>
      <span id="nf-bench-readout"></span>
    </div>
    <div id="tv-bench-container"></div>
  </div>
  <div class="nf-tv-attr">
    <span>Chart powered by <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView Lightweight Charts™</a> · Copyright (c) 2025 TradingView, Inc.</span>
    <span>Scroll to zoom · Drag to pan</span>
  </div>
</div>

<script>
(function() {{
  const cfg = {config_json};
  const LWC = window.LightweightCharts;
  const mainEl = document.getElementById('tv-main-container');
  const hudEl = document.getElementById('nf-hud-ohlc');

  if (!LWC || !mainEl) {{
    hudEl.textContent = 'Chart engine failed to initialize.';
    return;
  }}

  const chartOptions = {{
    layout: {{
      background: {{ type: 'solid', color: cfg.bgColor }},
      textColor: cfg.textColor,
      fontSize: 11,
      attributionLogo: false,
    }},
    grid: {{
      vertLines: {{ color: cfg.gridColor }},
      horzLines: {{ color: cfg.gridColor }},
    }},
    crosshair: {{
      mode: LWC.CrosshairMode.Normal,
    }},
    rightPriceScale: {{
      borderColor: cfg.borderColor,
      scaleMargins: {{
        top: 0.08,
        bottom: cfg.showVolume ? 0.24 : 0.08,
      }},
    }},
    timeScale: {{
      borderColor: cfg.borderColor,
      timeVisible: false,
      rightOffset: 5,
    }},
    width: mainEl.clientWidth || 700,
    height: cfg.height,
  }};

  const chart = LWC.createChart(mainEl, chartOptions);

  const candleSeries = chart.addSeries(LWC.CandlestickSeries, {{
    upColor: cfg.upColor,
    downColor: cfg.downColor,
    borderVisible: false,
    wickUpColor: cfg.upColor,
    wickDownColor: cfg.downColor,
  }});
  candleSeries.setData(cfg.payload.candles);

  if (cfg.showVolume && cfg.payload.volumes.length > 0) {{
    const volSeries = chart.addSeries(LWC.HistogramSeries, {{
      priceFormat: {{ type: 'volume' }},
      priceScaleId: 'vol',
    }});
    chart.priceScale('vol').applyOptions({{
      scaleMargins: {{ top: 0.80, bottom: 0.0 }},
    }});
    volSeries.setData(cfg.payload.volumes);
  }}

  if (cfg.payload.rsi.length) {{
    const rsi = chart.addSeries(LWC.LineSeries, {{
      title: 'RSI (14)', color: '#A78BFA', lineWidth: 2, priceLineVisible: false,
    }}, 1);
    rsi.setData(cfg.payload.rsi);
    chart.panes()[1].setHeight(115);
    for (const price of [30, 70]) {{
      rsi.createPriceLine({{price, color: '#64748B', lineWidth: 1, lineStyle: 2}});
    }}
  }}
  if (cfg.showEma20 && cfg.payload.ema20.length > 0) {{
    const s20 = chart.addSeries(LWC.LineSeries, {{
      color: '#38BDF8',
      lineWidth: 1.5,
      priceLineVisible: false,
      lastValueVisible: false,
    }});
    s20.setData(cfg.payload.ema20);
  }}
  if (cfg.showEma50 && cfg.payload.ema50.length > 0) {{
    const s50 = chart.addSeries(LWC.LineSeries, {{
      color: '#F59E0B',
      lineWidth: 1.5,
      priceLineVisible: false,
      lastValueVisible: false,
    }});
    s50.setData(cfg.payload.ema50);
  }}
  if (cfg.showEma200 && cfg.payload.ema200.length > 0) {{
    const s200 = chart.addSeries(LWC.LineSeries, {{
      color: '#A855F7',
      lineWidth: 1.5,
      priceLineVisible: false,
      lastValueVisible: false,
    }});
    s200.setData(cfg.payload.ema200);
  }}

  // Setup price lines (Buy Zone / SL / Target 1 / Target 2)
  const styleMap = {{
    solid: LWC.LineStyle.Solid,
    dashed: LWC.LineStyle.Dashed,
    dotted: LWC.LineStyle.Dotted,
  }};
  (cfg.priceLines || []).forEach((pl) => {{
    if (pl && typeof pl.price === 'number' && !Number.isNaN(pl.price)) {{
      candleSeries.createPriceLine({{
        price: pl.price,
        color: pl.color || '#38BDF8',
        lineWidth: pl.lineWidth || 1,
        lineStyle: styleMap[pl.lineStyle || 'dashed'] ?? LWC.LineStyle.Dashed,
        axisLabelVisible: true,
        title: pl.title || '',
      }});
    }}
  }});

  // Entry / event markers using v5 createSeriesMarkers plugin
  if (cfg.markers && cfg.markers.length > 0 && typeof LWC.createSeriesMarkers === 'function') {{
    LWC.createSeriesMarkers(candleSeries, cfg.markers);
  }}

  chart.timeScale().fitContent();

  // Format HUD helper
  function fmtVol(v) {{
    if (v >= 1e7) return (v / 1e7).toFixed(2) + 'Cr';
    if (v >= 1e5) return (v / 1e5).toFixed(2) + 'L';
    if (v >= 1e3) return (v / 1e3).toFixed(1) + 'K';
    return String(v);
  }}

  const allCandles = cfg.payload.candles;
  NorthFlowFocus.attach(mainEl,cfg.symbol,[{{symbol:cfg.symbol}}],()=>allCandles.map((b,i)=>({{...b,volume:cfg.payload.volumes?.[i]?.value}})),{{fixed:'As displayed'}});
  const lastDate = allCandles.length ? allCandles[allCandles.length - 1].time : null;

  function updateHud(dateStr) {{
    const m = cfg.payload.meta[dateStr];
    if (!m) return;
    const chgCol = m.chg >= 0 ? cfg.upColor : cfg.downColor;
    const sign = m.chg >= 0 ? '+' : '';
    let html = `<span>${{dateStr}}</span>`
      + `<span>O <b>₹${{m.o.toFixed(2)}}</b></span>`
      + `<span>H <b>₹${{m.h.toFixed(2)}}</b></span>`
      + `<span>L <b>₹${{m.l.toFixed(2)}}</b></span>`
      + `<span>C <b style="color:${{chgCol}}">₹${{m.c.toFixed(2)}} (${{sign}}${{m.chg.toFixed(2)}}%)</b></span>`
      + `<span>Vol <b>${{fmtVol(m.v)}}</b></span>`;
    if (m.deliv !== null && m.deliv !== undefined) {{
      html += `<span>Deliv <b>${{m.deliv.toFixed(1)}}%</b></span>`;
    }}
    if (cfg.showEma20 && m.ema20) html += `<span style="color:#38BDF8">E20 <b>${{m.ema20.toFixed(1)}}</b></span>`;
    if (cfg.showEma50 && m.ema50) html += `<span style="color:#F59E0B">E50 <b>${{m.ema50.toFixed(1)}}</b></span>`;
    if (cfg.showEma200 && m.ema200) html += `<span style="color:#A855F7">E200 <b>${{m.ema200.toFixed(1)}}</b></span>`;
    hudEl.innerHTML = html;
  }}

  if (lastDate) updateHud(lastDate);

  chart.subscribeCrosshairMove((param) => {{
    if (!param || !param.time) {{
      if (lastDate) updateHud(lastDate);
      return;
    }}
    updateHud(String(param.time));
  }});

  document.getElementById('nf-fit-btn').addEventListener('click', () => {{
    chart.timeScale().fitContent();
  }});

  // Optional synchronized Benchmark Comparison chart
  let benchChart = null;
  if (cfg.hasBenchmark && cfg.benchPayload.stock.length > 1) {{
    document.getElementById('tv-bench-wrap').style.display = 'block';
    const benchEl = document.getElementById('tv-bench-container');
    const readoutEl = document.getElementById('nf-bench-readout');

    benchChart = LWC.createChart(benchEl, {{
      layout: {{
        background: {{ type: 'solid', color: cfg.bgColor }},
        textColor: cfg.textColor,
        fontSize: 10.5,
        attributionLogo: false,
      }},
      grid: {{
        vertLines: {{ color: cfg.gridColor }},
        horzLines: {{ color: cfg.gridColor }},
      }},
      rightPriceScale: {{ borderColor: cfg.borderColor }},
      timeScale: {{ borderColor: cfg.borderColor, visible: true }},
      width: benchEl.clientWidth || 700,
      height: 130,
    }});

    const stkLine = benchChart.addSeries(LWC.LineSeries, {{
      color: '#38BDF8',
      lineWidth: 2,
      priceFormat: {{ type: 'custom', formatter: (p) => (p >= 0 ? '+' : '') + p.toFixed(1) + '%' }},
    }});
    stkLine.setData(cfg.benchPayload.stock);

    const bmLine = benchChart.addSeries(LWC.LineSeries, {{
      color: '#F59E0B',
      lineWidth: 1.5,
      lineStyle: LWC.LineStyle.Dashed,
      priceFormat: {{ type: 'custom', formatter: (p) => (p >= 0 ? '+' : '') + p.toFixed(1) + '%' }},
    }});
    bmLine.setData(cfg.benchPayload.bench);

    benchChart.timeScale().fitContent();

    const sLast = cfg.benchPayload.stock[cfg.benchPayload.stock.length - 1];
    const bLast = cfg.benchPayload.bench[cfg.benchPayload.bench.length - 1];
    const alpha = (sLast.value - bLast.value).toFixed(2);
    readoutEl.textContent = `${{cfg.symbol}}: ${{sLast.value >= 0 ? '+' : ''}}${{sLast.value}}% | SML250: ${{bLast.value >= 0 ? '+' : ''}}${{bLast.value}}% | Alpha: ${{alpha >= 0 ? '+' : ''}}${{alpha}}%`;

    // Sync time scale zooming/panning
    chart.timeScale().subscribeVisibleLogicalRangeChange((range) => {{
      if (range && benchChart) benchChart.timeScale().setVisibleLogicalRange(range);
    }});
  }}

  if (typeof ResizeObserver !== 'undefined') {{
    const ro = new ResizeObserver((entries) => {{
      for (const entry of entries) {{
        const w = Math.floor(entry.contentRect.width);
        if (w > 100) {{
          chart.applyOptions({{ width: w }});
          if (benchChart) benchChart.applyOptions({{ width: w }});
        }}
      }}
    }});
    ro.observe(mainEl);
    const header = document.querySelector(".nf-hud-bar");
    const sizeChart = () => {{
      const height = Math.max(130, cfg.height + 76 - header.offsetHeight);
      mainEl.style.height = height + "px";
      chart.applyOptions({{height}});
    }};
    new ResizeObserver(sizeChart).observe(header);
    sizeChart();
  }}
}})();
</script>
</body>
</html>"""
    if hasattr(st, "iframe"):
        st.iframe(html, width="stretch", height=comp_height)
    else:
        components.html(html, height=comp_height, scrolling=False)


def render_tv_stock_inspector(
    db: Database,
    symbol: str,
    selected_date: str,
    trade_levels: Optional[Dict[str, Any]] = None,
    key_prefix: str = "tv",
    default_timeframe: str = "6M",
    chart_height: int = 430,
    show_rsi: bool = False,
    default_ema200: bool = False,
) -> None:
    """
    Drop-in interactive TradingView stock chart inspector with metadata header,
    timeframe & indicator controls, and optional trade Setup/Tracking levels.
    """
    t = get_theme_tokens()

    with db.get_connection() as conn:
        info = conn.execute(
            """
            SELECT s.symbol, s.company_name, s.macro_sector, s.industry,
                   m.close, m.return_1d, m.return_5d, m.return_20d, m.rs_20d,
                   m.volume_ratio, m.leadership_score, m.above_20ema, m.above_50ema, m.above_200ema
            FROM stocks s
            LEFT JOIN stock_metrics m ON s.symbol = m.symbol AND m.date = ?
            WHERE s.symbol = ?
            """,
            [selected_date, symbol],
        ).fetchone()

    if info:
        comp_name = info["company_name"]
        sector = info["macro_sector"] or "-"
        industry = info["industry"] or "-"
        cmp_val = info["close"]
        r1 = info["return_1d"] or 0.0
        r5 = info["return_5d"] or 0.0
        r20 = info["return_20d"] or 0.0
        rs20 = info["rs_20d"] or 0.0
        v_ratio = info["volume_ratio"] or 1.0
        lead_score = info["leadership_score"] or 0.0
    else:
        comp_name, sector, industry = symbol, "-", "-"
        cmp_val, r1, r5, r20, rs20, v_ratio, lead_score = None, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0

    detail = st.expander("Technical studies · EMA, RSI & MACD", on_change="rerun")
    if detail.open:
        from dashboard.components.technical_history import technical_detail
        with detail:
            technical_detail(symbol, selected_date, key_prefix)

    # Compact stock summary header card
    cmp_disp = f"₹{cmp_val:,.2f}" if cmp_val is not None else "N/A"
    r1_col = t["positive"] if r1 >= 0 else t["negative"]
    rs_col = t["positive"] if rs20 >= 0 else t["negative"]

    hdr_html = f"""
    <div style="background:{t['card_bg']}; border:1px solid {t['card_border']}; border-radius:8px; padding:10px 16px; margin-bottom:10px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
      <div>
        <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
          <span style="font-size:1.15rem; font-weight:800; color:{t['text_primary']}; font-family:'JetBrains Mono', monospace;">{symbol}</span>
          <span style="font-size:0.86rem; font-weight:600; color:{t['text_secondary']};">{comp_name}</span>
        </div>
        <div style="font-size:0.73rem; color:{t['text_muted']}; margin-top:2px;">
          Sector: <b style="color:{t['text_primary']};">{sector}</b> · Industry: <b style="color:{t['accent']};">{industry}</b>
        </div>
      </div>
      <div style="display:flex; gap:14px; align-items:center; flex-wrap:wrap; font-family:'JetBrains Mono', monospace;">
        <div style="text-align:right;">
          <div style="font-size:0.60rem; color:{t['text_dim']}; font-weight:700;">CLOSE</div>
          <div style="font-size:0.95rem; font-weight:800; color:{t['text_primary']};">{cmp_disp} <span style="font-size:0.74rem; color:{r1_col};">({r1:+.2f}%)</span></div>
        </div>
        <div style="text-align:right;">
          <div style="font-size:0.60rem; color:{t['text_dim']}; font-weight:700;">5D / 20D</div>
          <div style="font-size:0.82rem; font-weight:700; color:{t['text_secondary']};">{r5:+.1f}% / {r20:+.1f}%</div>
        </div>
        <div style="text-align:right;">
          <div style="font-size:0.60rem; color:{t['text_dim']}; font-weight:700;">20D RS</div>
          <div style="font-size:0.82rem; font-weight:800; color:{rs_col};">{rs20:+.1f}%</div>
        </div>
        <div style="text-align:right;">
          <div style="font-size:0.60rem; color:{t['text_dim']}; font-weight:700;">VOL / SCORE</div>
          <div style="font-size:0.82rem; font-weight:700; color:{t['accent']};">{v_ratio:.2f}x · {lead_score:.0f}/100</div>
        </div>
      </div>
    </div>
    """
    st.markdown(textwrap.dedent(hdr_html).strip(), unsafe_allow_html=True)

    # Controls bar
    tf_options = ["Local DB (~35D)", "3M", "6M", "1Y", "2Y"]
    tf_idx = tf_options.index(default_timeframe) if default_timeframe in tf_options else 2
    c1, c2, c3, c4, c5, c6 = st.columns([1.4, 0.8, 0.8, 0.85, 0.9, 1.5])
    with c1:
        tf = st.selectbox("Lookback", tf_options, index=tf_idx, key=f"{key_prefix}_tf", label_visibility="collapsed")
    with c2:
        ema20_on = st.checkbox("EMA 20", value=True, key=f"{key_prefix}_e20")
    with c3:
        ema50_on = st.checkbox("EMA 50", value=True, key=f"{key_prefix}_e50")
    with c4:
        ema200_on = st.checkbox("EMA 200", value=default_ema200, key=f"{key_prefix}_e200")
    with c5:
        vol_on = st.checkbox("Volume", value=True, key=f"{key_prefix}_vol")
    with c6:
        bm_on = st.checkbox("vs NIFTY Smallcap 250", value=False, key=f"{key_prefix}_bm")

    df_ohlcv = load_stock_chart_data(symbol, end_date=selected_date, timeframe=tf)
    if df_ohlcv.empty:
        st.warning(f"No historical OHLCV bars found for {symbol} up to {selected_date}.")
        return

    df_bm = None
    if bm_on:
        df_bm = load_benchmark_series(str(df_ohlcv["date"].iloc[0]), str(df_ohlcv["date"].iloc[-1]))

    price_lines: List[Dict[str, Any]] = []
    markers: List[Dict[str, Any]] = []
    if trade_levels:
        if trade_levels.get("entry_price"):
            price_lines.append({
                "price": float(trade_levels["entry_price"]),
                "color": "#38BDF8",
                "lineWidth": 2,
                "lineStyle": "solid",
                "title": "ENTRY",
            })
        elif trade_levels.get("buy_zone_min") and trade_levels.get("buy_zone_max"):
            price_lines.append({
                "price": float(trade_levels["buy_zone_min"]),
                "color": "#38BDF8",
                "lineWidth": 1,
                "lineStyle": "dashed",
                "title": "BUY LOW",
            })
            price_lines.append({
                "price": float(trade_levels["buy_zone_max"]),
                "color": "#38BDF8",
                "lineWidth": 1,
                "lineStyle": "dashed",
                "title": "BUY HIGH",
            })
        if trade_levels.get("stop_loss_price"):
            price_lines.append({
                "price": float(trade_levels["stop_loss_price"]),
                "color": "#EF4444",
                "lineWidth": 2,
                "lineStyle": "dashed",
                "title": "STOP LOSS",
            })
        if trade_levels.get("target_1_price"):
            price_lines.append({
                "price": float(trade_levels["target_1_price"]),
                "color": "#10B981",
                "lineWidth": 2,
                "lineStyle": "dashed",
                "title": "TARGET 1",
            })
        if trade_levels.get("target_2_price"):
            price_lines.append({
                "price": float(trade_levels["target_2_price"]),
                "color": "#22C55E",
                "lineWidth": 1,
                "lineStyle": "dotted",
                "title": "TARGET 2",
            })
        if trade_levels.get("entry_date") and str(trade_levels["entry_date"]) in set(df_ohlcv["date"].astype(str)):
            markers.append({
                "time": str(trade_levels["entry_date"]),
                "position": "belowBar",
                "color": "#38BDF8",
                "shape": "arrowUp",
                "text": f"ENTRY ₹{float(trade_levels.get('entry_price', 0)):.1f}",
            })

    render_tv_candlestick_chart(
        df=df_ohlcv,
        symbol=symbol,
        height=chart_height,
        show_volume=vol_on,
        show_ema20=ema20_on,
        show_ema50=ema50_on,
        show_ema200=ema200_on,
        show_rsi=show_rsi,
        price_lines=price_lines,
        markers=markers,
        benchmark_df=df_bm,
    )
