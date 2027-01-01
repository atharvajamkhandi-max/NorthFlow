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


def listing_matches(conn, day, listings, query, universe, band):
    """Session prices determine search coverage independently of model history."""
    from dashboard.components.universe_service import cap_mask
    names = listings.loc[listings.listed.le(day) & listings.listed.ne("")].copy()
    hit = names.symbol.str.contains(query, case=False, regex=False) | names.company.str.contains(query, case=False, regex=False)
    names = names[hit].drop_duplicates("symbol")
    if names.empty:
        return pd.DataFrame(columns=["symbol"])
    traded = pd.read_sql_query("""
        SELECT p.symbol,p.series,s.macro_sector,s.industry,s.basic_industry,
               s.sme_status,m.avg_turnover_20d
        FROM daily_prices p LEFT JOIN stocks s ON p.symbol=s.symbol
        LEFT JOIN stock_metrics m ON p.symbol=m.symbol AND p.date=m.date
        WHERE p.date=? AND p.close>0 AND p.volume>0
    """,conn,params=[day])
    hits = traded.merge(names,on="symbol").rename(columns={"company":"company_name"})
    if not universe["include_sme"]:
        hits = hits[~(hits.series.isin(["SM","ST","SZ"]) | hits.sme_status.eq("SME") |
                      hits.sme.astype(str).str.lower().eq("true"))]
    for column, values in universe["classifications"]:
        hits = hits[hits[column].isin(values)]
    if universe["min_turnover_lakhs"]>0:
        hits = hits[hits.avg_turnover_20d.ge(universe["min_turnover_lakhs"]*100000)]
    minimum=universe["min_mcap_cr"]
    if band!="All market caps" or minimum>0:
        from analytics.session_caps import session_caps
        caps=hits.symbol.map(session_caps(day))
        hits=hits[cap_mask(caps,band) & caps.ge(minimum)]
    return hits.assign(pattern="Listed "+hits.listed+" · Not ranked")


def render_signal_desk(end):

    universe = get_current_universe_context(end)
    ranked = get_canonical_stock_quant_score(end)
    with closing(Database().get_connection()) as conn:
        observed = {r[0] for r in conn.execute("SELECT DISTINCT symbol FROM stock_metrics WHERE date=?", (end,))}
    ranked = ranked[ranked.symbol.isin(observed)]
    if universe["is_filtered"]:
        ranked = ranked[ranked.symbol.isin(universe["eligible_symbols"])]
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
    active_scan = st.session_state.get("desk_scan")
    summary = "Market snapshot & quick scans"
    if active_scan in presets:
        summary += " · " + active_scan
    with st.expander(summary, expanded=False):
        context, shortcuts = st.columns([2,1],gap="small",vertical_alignment="center")
        with context:
            render_context(ranked, end, rising, falling)
        shortcuts = shortcuts.container(border=True, gap=None, key="shortcut_panel")
        shortcuts.html('<small class="scan-title">Custom screener shortcuts</small>')
        choice = shortcuts.segmented_control("Quick scans", list(presets),
            format_func=lambda label: f"{label} ({int(presets[label].sum())})",
            label_visibility="collapsed", key="desk_scan")
    with st.expander("V4.8 · Setup shortlist & forward performance"):
        from dashboard.components.v48 import render as render_v48
        render_v48(end)
    if st.toggle("Tomorrow’s watchlist", key="desk_next"):
        show_next_session(ranked, end, query, presets.get(choice))
        return
    if query or choice:
        matches = ranked[presets[choice]] if choice else ranked
        if query:
            fields = matches[["symbol", "company_name", "industry", "macro_sector"]].fillna("")
            found = fields.apply(lambda col: col.str.contains(query, case=False, regex=False)).any(axis=1)
            matches = matches[found]
            listings = DATA_DIR / "nse_listings.csv"
            if not choice and listings.exists():
                from dashboard.components.universe_service import selected_cap
                with closing(Database().get_connection()) as conn:
                    extra=listing_matches(conn,str(end)[:10],pd.read_csv(listings,keep_default_na=False),
                                          query,universe,selected_cap("global_market_cap"))
                extra=extra[~extra.symbol.isin(matches.symbol)]
                if not extra.empty:
                    matches=pd.concat([matches,extra],ignore_index=True)
            if matches.empty and (choice or universe["is_filtered"]):
                st.caption("A quick scan or universe filter is active. Clear filters to search all listings.")
            matches=matches.sort_values("symbol",key=lambda col: col.str.upper().ne(query.upper()),kind="stable")
        inline_results(matches, end, "filtered_desk")
        return
    if ranked.empty:
        st.info("No scored stocks here. Search by company or ticker to include new listings.")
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


@st.cache_data(max_entries=3, ttl=300, show_spinner=False)
def next_rows(day, version):
    from analytics.next_session import prepare
    universe = pd.read_parquet(DATA_DIR / "quality_scan.parquet")
    if set(universe._day) != {day}:
        return None
    with closing(Database().get_connection()) as conn:
        return prepare(conn, day, universe)


def show_next_session(ranked, end, query, preset):
    path = DATA_DIR / "quality_scan.parquet"
    board = next_rows(str(end)[:10], path.stat().st_mtime_ns) if path.exists() else None
    if board is None:
        st.info("Next-session research needs a matching daily scan and 21 sessions of history.")
        return
    if preset is not None:
        ranked = ranked[preset]
    if query:
        cols = ranked[["symbol","company_name","industry","macro_sector"]].fillna("")
        ranked = ranked[cols.apply(lambda s: s.str.contains(query,case=False,regex=False)).any(axis=1)]
    board = board[board.symbol.isin(ranked.symbol)]
    groups = {"Priority":"priority", "Prime":"prime", "Early development":"early", "Quiet accumulation":"quiet", "Sector catch-up":"catchup", "Near breakout":"near", "Peers ahead":"lag", "Delivery":"surge"}
    key = st.radio("Next trading session", [*groups, "Performance"], horizontal=True,
                   format_func=lambda name: f"{name} ({int(board[groups[name]].sum())})" if name in groups else name)
    if key == "Performance":
        show_watch_performance(str(end)[:10])
        return
    picks = board[board[groups[key]]].copy()
    if key == "Delivery":
        picks = picks.sort_values("multiple", ascending=False)
    st.caption("Delivery compares shares with the prior 20 sessions, requiring 12 valid observations. "
               "Higher delivery can also accompany selling. Peer returns exclude the stock itself.")
    if picks.empty:
        st.info("No matches in this group for the selected filters.")
        return
    from dashboard.components.watch_review import review
    picks=review(picks,groups[key],str(end)[:10])
    if picks.empty:
        st.info("No matches at this stage.")
        return
    picks["Evidence"] = picks.apply(lambda row: " · ".join(label for field,label in
        [("near","Near high"),("lag","Peers ahead"),("surge","Delivery surge"),
         ("tight","Tighter ranges"),("qualified","Qualified setup")] if row[field])
         + ("" if row.firm else " · Weak close"), axis=1)
    picks["Industry"] = picks.symbol.map(ranked.set_index("symbol").industry)
    picks["vs high %"] = -picks.gap
    table = picks[["symbol","stage","quality","change1","Evidence","multiple","qty","typical","observations","delivery_pct",
                   "vs high %","move","peer","breadth","leaders","Industry"]].rename(columns={
      "symbol":"Stock","stage":"Stage","quality":"Quality /100","change1":"Day %","multiple":"Delivery ×","qty":"Delivered","typical":"Median",
      "observations":"Days / 20","delivery_pct":"Delivery %","move":"5D %","peer":"Peers 5D %",
      "breadth":"Peers rising %","leaders":"Leading peers"}).round(2)
    st.dataframe(table, hide_index=True, height=min(325,40+36*len(table)))
    st.caption("Priority requires a firm close near the prior 20-day high plus supporting evidence. "
               "Peers ahead requires 3+ peers, 60% rising and a 2-point lead. Peer moves capped at ±10%.")
    ordered = picks[["symbol"]].merge(ranked,on="symbol",how="left")
    inline_results(ordered, end, "next_" + groups[key])


def show_watch_performance(day):
    mode=st.radio("Performance source", ["Saved lists","Historical replay","Early setup replay","Market behaviour"], horizontal=True)
    horizon=st.selectbox("Holding sessions",[1,3,5,10,20],index=2)
    if mode=="Market behaviour":
        from dashboard.components.behaviour import show
        return show(day,horizon)
    path=DATA_DIR / ("watch_history/live.json" if mode=="Saved lists" else "early_summary.json" if mode=="Early setup replay" else "watch_replay.json")
    if not path.exists():
        st.info("Performance unavailable for this snapshot.")
        return
    data=json.loads(path.read_text(encoding="utf8"))
    if data["day"]>day:
        st.info("Select the latest session to view performance.")
        return
    st.caption(f"Full watchlist · {data['start']} to {data['day']} · {data['sessions']} lists. Desk filters do not apply.")
    if mode!="Saved lists":
        st.caption("Reconstructed using current classifications, partial delivery history and estimated turnover where missing.")
    else:
        st.caption("Trial ranking learns from completed five-session outcomes after 40 comparison dates per factor. Priority remains unchanged.")
    rows=[]
    for g in data["groups"]:
        m=g["results"][str(horizon)] or {}
        rows.append({"Group":g["name"],"Graded":m.get("n",0),"Listed":g["total"],"Dates":m.get("dates",0),
                     "Avg net %":m.get("net"),"Positive %":m.get("win"),"Median %":m.get("median")})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption("Next open to selected close less 0.30% assumed costs. Average and positive rate weight dates equally. "
               "Groups overlap. Pending, late and unavailable observations are excluded.")
    batches={r["day"]:r["picks"] for r in data.get("recent",[]) if r["picks"]}
    if batches:
        date=st.selectbox("Priority by list date",list(batches))
        st.dataframe(pd.DataFrame(batches[date])[["rank","symbol","pattern","trial",f"net{horizon}"]].rename(
            columns={"trial":"Trial top 10",f"net{horizon}":"Net %"}),hide_index=True)
