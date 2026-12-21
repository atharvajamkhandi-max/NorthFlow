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

@st.cache_data(ttl=900, max_entries=2, show_spinner=False)
def shadow_rows(day):
    from analytics.screen_shadow import evaluate
    from config.settings import DATA_DIR
    return evaluate(day, DATA_DIR)


def shadow_panel(day):
    from analytics.screen_shadow import scorecard
    from config.settings import DATA_DIR
    if day >= "2026-12-18":
        st.download_button("Two-year filter comparison · to 18 Dec 2026",
            (DATA_DIR/"filter_replay.csv").read_bytes(),"filter-replay.csv","text/csv")
    rows = shadow_rows(day)
    if rows.empty:
        st.info("No suggestions archived through this date.")
        return
    horizon = st.radio("Sessions after suggestion", [15,20],index=1,horizontal=True)
    source = st.selectbox("Origin",sorted(rows.source.unique()))
    rows = rows[rows.source==source]
    sector = st.selectbox("Theme",["All sectors"]+sorted(rows.theme.dropna().unique()))
    if sector!="All sectors":
        rows = rows[rows.theme==sector]
    st.caption("Top 20 for v3.2, Technical and 50/50. Other screens count all matches. Each signal is measured from its closing price to the highest subsequent high.")
    st.caption("Replay uses current membership, neutral defaults for missing RS and volume, alphabetical ties and raw prices. Repeated picks overlap. Only complete windows count.")
    status = rows[f"status{horizon}"].value_counts()
    st.write(f"{status.get('Pending',0):,} pending · {status.get('Incomplete',0):,} incomplete")
    card = scorecard(rows,horizon).rename(columns={"signals":"Signals","priced":"Complete","hit5":"≥5% hit rate (%)","hit7":"≥7% hit rate (%)","median":"Median peak (%)"})
    st.dataframe(card,height=330)
    choice = st.selectbox("Review signals",card.index.tolist())
    sample = rows[rows.screen==choice].sort_values("date",ascending=False)
    st.dataframe(sample[["date","symbol","close",f"peak{horizon}",f"status{horizon}"]],hide_index=True)
    st.download_button("Download scorecard",card.to_csv(),"scorecard.csv","text/csv")
    st.download_button("Download signals",sample.to_csv(index=False),"signals.csv","text/csv")
