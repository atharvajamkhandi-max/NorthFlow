"""Session-scoped stock screening with a bounded local chart preview."""
import json
from contextlib import closing
from html import escape

import pandas as pd
import streamlit as st

from analytics.session_caps import session_caps
from dashboard.components.delivery import with_reported_delivery
from dashboard.components.signal_desk import ASSETS, chart_bars
from dashboard.components.theme import get_theme_mode
from dashboard.components.tv_chart import _load_lwc_script_tag
from database.db import Database


@st.cache_data(ttl=300, max_entries=5, show_spinner=False)
def observations(day):
    with closing(Database().get_connection()) as db:
        rows = pd.read_sql_query("""
            SELECT p.date,p.symbol,p.series,p.volume,p.close,p.delivery_percentage,
                   m.ema20,m.ema50,p.low
            FROM daily_prices p JOIN stock_metrics m ON m.symbol=p.symbol AND m.date=p.date
            WHERE p.date=?
        """, db, params=[day])
    rows = with_reported_delivery(rows).drop_duplicates("symbol")
    rows["cap"] = rows.symbol.map(session_caps(day))
    return rows


def summary(frame, total):
    n = len(frame)
    if n == 0:
        st.caption(f"0 / {total:,} equities matched")
        return
    sectors = frame.macro_sector.value_counts()
    best = f"{escape(str(sectors.index[0]).title())} ({sectors.iloc[0]})" if len(sectors) else "—"
    st.html(f"""<div class="pulse">
        <div><b>{n:,} / {total:,}</b> equities matched ({n/total:.1%})</div>
        <div><b>{(frame.above_50ema == 1).mean():.0%}</b> above EMA 50</div>
        <div>Avg. 5D return <b>{frame.return_5d.mean():+.2f}%</b></div>
        <div>Top sector <b>{best}</b></div>
        <div>Volume &gt; 2× <b>{frame.volume_ratio.gt(2).sum()}</b></div></div>""")


def render_split(frame, day):
    pages = (len(frame)+7)//8
    if st.session_state.get("split_page", 1) > pages:
        st.session_state.split_page = 1
    body = st.container()
    page = st.number_input("Results page", 1, pages, key="split_page", width=140)
    start = (page-1)*8
    batch = frame.iloc[start:start+8]
    bars = chart_bars(tuple(batch.symbol), day)
    data = dict(rows=json.loads(batch.to_json(orient="records")), total=len(frame), start=start,
                theme=get_theme_mode(), day=day, bars={k:v[-240:] for k,v in bars.items()})
    page_html = (ASSETS / "split.html").read_text(encoding="utf8")
    scripts = "\n".join((ASSETS / name).read_text(encoding="utf8") for name in
                        ("company_mark.js", "watch_store.js", "split.js"))
    page_html = page_html.replace("<!--engine-->", _load_lwc_script_tag()).replace("/*scripts*/",scripts)
    with body:
        st.iframe(page_html.replace("/*payload*/",json.dumps(data,allow_nan=False).replace("<","\\u003c")), height=550)

@st.cache_data(ttl=900, max_entries=4, show_spinner=False)
def shadow_rows(day):
    from analytics.screen_shadow import evaluate
    with closing(Database().get_connection()) as db:
        return pd.DataFrame(evaluate(db, day))


def shadow_panel(day):
    st.caption("Research only · All active stocks with complete inputs, independent of your filters.")
    rows = shadow_rows(day)
    if rows.empty:
        st.info("Insufficient history for this session.")
        return
    st.markdown("**Top 20 at close** · " + rows.day.max())
    for item in rows[rows.day == rows.day.max()].itertuples():
        st.caption(f"{item.arm} · {item.symbols}")
    done = rows[rows.mature]
    if not done.empty:
        st.markdown("**Five-session results** · next open to fifth close")
        for arm, group in done.groupby("arm"):
            value = group.gross.mean()
            result = f"{value:+.2f}%" if pd.notna(value) else "—"
            st.write(f"{arm} · {result} gross · {group.filled.sum()} / {20*len(group)} priced")
        st.caption(f"{done.day.nunique()} overlapping cohorts. Equal cohort weights. Missing prices excluded. Current membership, raw prices, no costs or corporate action adjustment.")
    st.caption("v3.2 uses RS, EMA breadth and volume. Technical awards 40 for a breakout and 20 each for closing above EMA 20, above EMA 50 and ≥2× volume. Ties alphabetical. No automatic promotion.")
    st.download_button("Download comparison", rows.to_csv(index=False), "shadow.csv", "text/csv")
