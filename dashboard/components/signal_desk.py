"""Inline stock research terminal backed by the canonical ranks and dated NSE bars."""
from contextlib import closing
import json
from html import escape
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


@st.cache_data(ttl=300, max_entries=4, show_spinner=False)
def chart_bars(symbols, end):
    if not symbols:
        return {}
    frames = []
    for path in sorted((DATA_DIR / "chart_history").glob("*.parquet")):
        if path.stem <= end[:4]:
            frames.append(pd.read_parquet(path, columns=FIELDS, use_threads=False,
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


@st.cache_resource(show_spinner=False)
def template(asset_versions):
    """Invalidate the cached document when a deployed chart asset changes."""
    return (ASSETS / "signal_desk.html").read_text(encoding="utf-8").replace(
        "<!-- CHART_ENGINE -->", _load_lwc_script_tag()).replace(
        "/* DESK_SCRIPT */", (ASSETS / "company_mark.js").read_text(encoding="utf-8") + "\n" + (ASSETS / "watch_store.js").read_text(encoding="utf-8") + "\n" +
        (ASSETS / "signal_desk.js").read_text(encoding="utf-8"))


def draw_desk(rows, lists, end, title, inline_heading=True):
    symbols = tuple(dict.fromkeys(sym for items in lists.values() for sym in items))
    history = chart_bars(symbols, end)
    metadata = rows.drop_duplicates("symbol").set_index("symbol").reindex(symbols)
    fields = ["company_name","industry","macro_sector","basic_industry","stock_strength_score",
              "is_breakout_20d","rs_20d","volume_ratio","above_50ema","above_20ema","final_action","pattern",
              "buy_zone_min","buy_zone_max","stop_loss_price","target_1_price","target_2_price"]
    records = json.loads(metadata.reindex(columns=fields).to_json(orient="index"))
    payload = {"names": records, "lists": lists, "bars": history, "date": end, "inlineHeading": inline_heading,
               "title": title, "mode": get_theme_mode()}
    assets = ("signal_desk.html", "signal_desk.js", "company_mark.js", "watch_store.js")
    versions = tuple((ASSETS / name).stat().st_mtime_ns for name in assets)
    content = template(versions).replace("/* DESK_DATA */", json.dumps(payload, allow_nan=False).replace("<", "\\u003c"))
    with st.container(key="stock_workspace"):
        st.iframe(content, height=808)


def inline_results(rows, end, key):
    rows = rows.drop_duplicates("symbol")
    if rows.empty:
        st.info("No stocks match these filters.")
        return
    pages = (len(rows) + DESK_SIZE - 1) // DESK_SIZE
    page_key = f"{key}_desk_page"
    if st.session_state.get(page_key, 1) > pages:
        st.session_state[page_key] = 1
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
    if ranked.empty:
        st.toggle("Full screen", key="desk_full_screen")
        st.info("No scored stocks in this session and universe.")
        return
    change = ranked["return_1d"]
    rising, falling = int(change.gt(0).sum()), int(change.lt(0).sum())
    advancing = rising / max(1, rising + falling)
    breaks = int(ranked.is_breakout_20d.eq(1).sum())
    title, search, counters = st.columns([.9,1.4,2.45],vertical_alignment="center")
    title.html(f"""<div class="nf-heading">Stock Desk<small>{pd.Timestamp(end):%d %b %Y} · NSE close</small></div>""")
    query = search.text_input("Search the desk", placeholder="Search stock, company or sector…",
                              label_visibility="collapsed", key="desk_find").strip()
    with counters:
        st.html(f"""<div class="breadth" aria-label="Filtered universe breadth">
            <div><b>{len(ranked):,}</b> screened</div>
            <div class="advance"><span>↑ {rising:,} rising</span> &nbsp; <em>↓ {falling:,} falling</em>
            <div class="split"><i style="width:{advancing:.2%}"></i></div></div>
            <div><b>{breaks:,}</b> 20D breakouts</div></div>""", width="content")
    ticker, screen = st.columns([8,1])
    ticker.html(f'<div class="nf-tape">{index_strip(end)}</div>')
    screen.toggle("Full screen", key="desk_full_screen")
    ranked = ranked.sort_values(["stock_strength_score","rs_20d","symbol"], ascending=[False,False,True])
    presets = {
        "20D breakout": ranked.is_breakout_20d.eq(1),
        "RS > 70%": ranked.rs_20d.gt(70),
        "Volume > 2×": ranked.volume_ratio.gt(2),
        "Above EMA 20 & 50": ranked.above_20ema.eq(1) & ranked.above_50ema.eq(1),
    }
    context, shortcuts = st.columns([2,1],gap="small",vertical_alignment="center")
    with context:
        render_context(ranked, end, rising, falling)
    shortcuts = shortcuts.container(border=True, gap=None, key="shortcut_panel")
    shortcuts.html('<small class="scan-title">Custom screener shortcuts</small>')
    choice = shortcuts.segmented_control("Quick scans", list(presets),
        format_func=lambda label: f"{label} ({int(presets[label].sum())})",
        label_visibility="collapsed", key="desk_scan")
    if query or choice:
        matches = ranked[presets[choice]] if choice else ranked
        if query:
            fields = matches[["symbol", "company_name", "industry", "macro_sector"]].fillna("")
            found = fields.apply(lambda col: col.str.contains(query, case=False, regex=False)).any(axis=1)
            matches = matches[found].sort_values("symbol", key=lambda col: col.str.upper().ne(query.upper()), kind="stable")
        inline_results(matches, end, "filtered_desk")
        return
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


@st.cache_data(max_entries=4, ttl=300, show_spinner=False)
def index_strip(end):
    path = DATA_DIR / "overview_indices.csv"
    if not path.exists():
        return ""
    prices = pd.read_csv(path)
    labels = []
    for name, series in prices[prices.date <= end].sort_values("date").groupby("index_name"):
        if name not in {"NIFTY 50","NIFTY 500","INDIA VIX","NIFTY BANK","NIFTY MIDCAP 150"}:
            continue
        recent = series.drop_duplicates("date").tail(2)
        if len(recent) < 2 or recent.close.iloc[0] <= 0:
            continue
        move = 100 * (recent.close.iloc[1] / recent.close.iloc[0] - 1)
        tone = "up" if move >= 0 else "down"
        labels.append(f'<span>{escape(name)} <b>{recent.close.iloc[1]:,.2f}</b> '
                      f'<em class="{tone}">{move:+.2f}%</em> {recent.date.iloc[1] if recent.date.iloc[1] != end else ""}</span>')
    return "".join(labels)


def render_context(ranked, end, rising, falling):
    health = ranked.above_50ema.eq(1).mean() * 100
    ratio = f"{rising / falling:.2f}×" if falling else "—"
    groups = ranked.groupby("industry").return_1d.agg(["size", "mean"])
    top = groups[groups["size"] >= 5].nlargest(3, "mean")
    leaders = "".join(
        f'<span>{escape(str(name))} <b class="{"up" if value >= 0 else "down"}">{value:+.2f}%</b></span>'
        for name, value in top["mean"].items()
    )
    st.html(f"""
        <div class="desk-widgets">
          <div><strong class="health-ring" style="--share:{health:.2f}%">{health:.0f}%</strong>
            <span>Above EMA 50<br><small>Advance / decline {ratio}</small></span></div>
          <div><small>Leading industries · 1D</small>{leaders or 'No eligible industries'}</div>
        </div>""")
