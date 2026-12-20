"""Inline stock research terminal backed by the canonical ranks and dated NSE bars."""
from contextlib import closing
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from analytics.canonical_v3_2_service import get_canonical_stock_quant_score
from config.settings import DATA_DIR
from database.db import Database
from dashboard.components.theme import get_theme_mode
from dashboard.components.tv_chart import _load_lwc_script_tag
from dashboard.components.universe_service import get_current_universe_context

ASSETS = Path(__file__).resolve().parents[1] / "assets"
FIELDS = ["date", "symbol", "open", "high", "low", "close", "volume"]
DESK_SIZE = 12


@st.cache_data(ttl=300, max_entries=32, show_spinner=False)
def chart_bars(symbols, end):
    if not symbols:
        return {}
    frames = []
    for path in sorted((DATA_DIR / "chart_history").glob("*.parquet")):
        if path.stem <= end[:4]:
            frames.append(pd.read_parquet(path, columns=FIELDS,
                filters=[("symbol", "in", list(symbols)), ("date", "<=", pd.Timestamp(end))]))
    marks = ",".join("?" for _ in symbols)
    with closing(Database().get_connection()) as conn:
        recent = pd.read_sql_query(f"SELECT {','.join(FIELDS)}, delivery_percentage FROM daily_prices WHERE symbol IN ({marks}) AND date<=?",
                                   conn, params=[*symbols, end], parse_dates=["date"])
    frames.append(recent)
    frame = pd.concat(frames, ignore_index=True).drop_duplicates(["symbol", "date"], keep="last")
    frame = frame.dropna(subset=["open","high","low","close"]).sort_values(["symbol","date"])
    frame = frame[(frame.low > 0) & (frame.high >= frame[["close","open","low"]].max(axis=1)) &
                  (frame.low <= frame[["close","open"]].min(axis=1))]
    frame["volume"] = frame.volume.fillna(0)
    frame["date"] = frame.date.dt.strftime("%Y-%m-%d")
    frame["delivery_percentage"] = frame.delivery_percentage.astype(object).where(frame.delivery_percentage.notna(), None)
    return {symbol: group[["date","open","high","low","close","volume","delivery_percentage"]].to_numpy().tolist()
            for symbol, group in frame.groupby("symbol")}


def template():
    return (ASSETS / "signal_desk.html").read_text(encoding="utf-8").replace(
        "<!-- CHART_ENGINE -->", _load_lwc_script_tag()).replace(
        "/* DESK_SCRIPT */", (ASSETS / "company_mark.js").read_text(encoding="utf-8") + "\n" + (ASSETS / "watch_store.js").read_text(encoding="utf-8") + "\n" +
        (ASSETS / "signal_desk.js").read_text(encoding="utf-8"))


def draw_desk(rows, lists, end, title, inline_heading=True):
    symbols = tuple(dict.fromkeys(sym for items in lists.values() for sym in items))
    history = chart_bars(symbols, end)
    metadata = rows.drop_duplicates("symbol").set_index("symbol").reindex(symbols)
    fields = ["company_name","industry","macro_sector","basic_industry","stock_strength_score",
              "rs_20d","volume_ratio","above_50ema","above_20ema","final_action","pattern",
              "buy_zone_min","buy_zone_max","stop_loss_price","target_1_price","target_2_price"]
    records = json.loads(metadata.reindex(columns=fields).to_json(orient="index"))
    payload = {"names": records, "lists": lists, "bars": history, "date": end, "inlineHeading": inline_heading,
               "title": title, "mode": get_theme_mode()}
    content = template().replace("/* DESK_DATA */", json.dumps(payload, allow_nan=False).replace("<", "\\u003c"))
    with st.container(key="stock_workspace"):
        st.iframe(content, height=808)


def inline_results(rows, end, key):
    rows = rows.drop_duplicates("symbol")
    if rows.empty:
        st.info("No stocks match these filters.")
        return
    pages = (len(rows) + DESK_SIZE - 1) // DESK_SIZE
    chart = st.container()
    navigation = st.container()
    page = navigation.number_input("Results page", 1, pages, key=f"{key}_desk_page", width=160) if pages > 1 else 1
    batch = rows.iloc[(page-1)*DESK_SIZE:page*DESK_SIZE]
    with chart:
        draw_desk(batch, {"Results": batch.symbol.tolist()}, end, "Screen results", inline_heading=False)


def render_signal_desk(end):
    universe = get_current_universe_context(end)
    ranked = get_canonical_stock_quant_score(end)
    with closing(Database().get_connection()) as conn:
        observed = {r[0] for r in conn.execute("SELECT DISTINCT symbol FROM stock_metrics WHERE date=?", (end,))}
    ranked = ranked[ranked.symbol.isin(observed)]
    if universe["is_filtered"]:
        ranked = ranked[ranked.symbol.isin(universe["eligible_symbols"])]
    with st.container(horizontal=True, vertical_alignment="center", key="desk_heading"):
        st.html(f'<h1>Stock desk</h1><span class="desk-date">{pd.Timestamp(end):%d %b %Y}</span>', width="content")
        if not ranked.empty:
            change = ranked["return_1d"]
            st.html(f'<div class="breadth" aria-label="Filtered universe breadth">'
                    f'<span><b>{len(ranked):,}</b> screened</span>'
                    f'<span>↑ <b>{change.gt(0).sum():,}</b> rising</span>'
                    f'<span>↓ <b>{change.lt(0).sum():,}</b> falling</span>'
                    f'<span><b>{ranked.is_breakout_20d.eq(1).sum():,}</b> 20D breakouts</span></div>', width="content")
        st.toggle("Full screen", key="desk_full_screen")
    if ranked.empty:
        st.info("No scored stocks in this session and universe.")
        return
    ranked = ranked.sort_values(["stock_strength_score","rs_20d","symbol"], ascending=[False,False,True])
    from dashboard.components.picks_tracker_service import compute_structural_quality_picks
    setups = compute_structural_quality_picks(end, eligible_symbols=ranked.symbol)
    qualifying = []
    if not setups.empty:
        setups = setups[setups.symbol.isin(ranked.symbol)].drop_duplicates("symbol")
        qualifying = setups.symbol.tolist()
        levels = ["pattern"]
        ranked = ranked.merge(setups[["symbol",*levels]], on="symbol", how="left", sort=False)
    lists = {"Leaders": ranked.head(DESK_SIZE).symbol.tolist(),
             "Breakouts": ranked[ranked.is_breakout_20d.eq(1)].head(DESK_SIZE).symbol.tolist(),
             "Volume": ranked[ranked.volume_ratio.gt(1)].nlargest(DESK_SIZE,"volume_ratio").symbol.tolist(),
             "Setups": qualifying}
    draw_desk(ranked, lists, end, "Stock desk", inline_heading=False)
