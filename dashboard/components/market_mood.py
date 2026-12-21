"""Market participation for the selected closing session."""
import json
from io import BytesIO
from html import escape
import pandas as pd
import streamlit as st
from dashboard.components.signal_desk import (ASSETS, get_current_universe_context,
    get_canonical_stock_quant_score, get_theme_mode, index_strip)
from dashboard.components.navigation import set_page


@st.cache_data(max_entries=3, ttl=900, show_spinner=False)
def snapshot(day, symbols):
    from config.settings import DATA_DIR
    from database.db import Database
    from contextlib import closing
    start = pd.Timestamp(day)-pd.Timedelta(days=485)
    frames = [pd.read_parquet(p,columns=["date","symbol","high","low","close"],
        filters=[("date",">=",start),("date","<=",pd.Timestamp(day))])
        for p in (DATA_DIR/"chart_history").glob("*.parquet") if p.stem>=str(start.year)]
    with closing(Database().get_connection()) as db:
        frames.append(pd.read_sql("SELECT date,symbol,high,low,close FROM daily_prices WHERE date<=?",db,params=[day],parse_dates=["date"]))
    d = pd.concat(frames).drop_duplicates(["symbol","date"],keep="last")
    d = d[d.date.le(day) & d.symbol.isin(symbols)]
    if d.empty:
        return None
    dates = sorted(d.date.unique())[-300:]
    d = d[d.date.isin(dates)]
    close = d.pivot(index="date", columns="symbol", values="close").sort_index()
    r = get_canonical_stock_quant_score(day).set_index("symbol")
    r = r.reindex(close.iloc[-1].dropna().index).dropna(subset=["stock_strength_score"])
    if r.empty or close.index[-1] != pd.Timestamp(day):
        return None
    c = close[r.index]
    ema = c.ewm(span=50, adjust=False, min_periods=50).mean()
    trend = (c > ema).where(c.notna() & ema.notna()).mean(axis=1).dropna().tail(126)*100
    r["sector"] = r.macro_sector.fillna("Other").str.title()
    r["group"] = r.industry.fillna("Other").str.title()
    for n in (1, 5, 21, 63):
        r[str(n)] = (c.iloc[-1]/c.iloc[-1-n]-1)*100 if len(c)>n else None
    for field, func in (("high","max"),("low","min")):
        bars = d[d.date.isin(dates[-252:])].pivot(index="date",columns="symbol",values=field).reindex(columns=r.index)
        r[field] = bars.iloc[-1].eq(bars.agg(func)) & bars.count().eq(252)
    r["rebound"] = bars.iloc[-1].le(c.ewm(span=20,adjust=False).mean().iloc[-1]) & r.above_20ema.eq(1)
    series = c.tail(13).pct_change(fill_method=None).T.groupby(r.sector).mean().T
    return r, trend, (1+series.fillna(0)).cumprod()


def report(day, sectors, metrics):
    from reportlab.pdfgen.canvas import Canvas
    buf = BytesIO()
    pdf = Canvas(buf)
    pdf.setTitle("North Flow | Market Mood")
    for i, (name, row) in enumerate(sectors.iterrows()):
        if i % 32 == 0:
            if i:
                pdf.showPage()
            pdf.setFont("Helvetica-Bold", 16)
            pdf.drawString(38, 800, "North Flow   /   Market Mood     " + day)
            pdf.setFont("Helvetica", 10)
            pdf.drawString(38, 772, metrics)
            pdf.drawString(38, 740, "Sector")
            pdf.drawString(350, 740, "1D             5D             EMA 50 breadth")
        y = 715-20*(i%32)
        pdf.drawString(38, y, str(name)[:48])
        for x, k in [(380,"1"),(445,"5"),(540,"above_50ema")]:
            pdf.drawRightString(x,y,f"{row[k]*(100 if x==540 else 1):.1f}%" if pd.notna(row[k]) else "-")
    pdf.save()
    return buf.getvalue()


def render(day):
    u = get_current_universe_context(day)
    data = snapshot(day, tuple(sorted(u["eligible_symbols"])))
    if data is None:
        st.info("No dated equities for this universe.")
        return
    r, trend, history = data
    st.html("""<style>
    .st-key-mood_actions {gap:6px!important}
    .stApp .st-key-mood_actions button{min-height:29px!important;padding:4px 6px!important;gap:3px!important}
    .stApp .st-key-mood_actions button p{font-size:11px!important;white-space:nowrap}
    .stApp .st-key-mood_actions button span{font-size:15px!important}
    .stMainBlockContainer.block-container:has(.st-key-mood_actions){padding-top:3.25rem!important}
    </style>""")
    title, search, actions = st.columns([1.35,1.05,1.75],vertical_alignment="center")
    title.html(f'<div class="nf-heading">Market Mood<small>Indian Markets Overview · Broad Market Sentiment &amp; Sector Breadth · {pd.Timestamp(day):%d %b %Y}</small></div>')
    q = search.text_input("Find industry", placeholder="Search sectors, industries or symbols…", icon=":material/search:",label_visibility="collapsed").strip()
    sectors = r.groupby("sector")[["1","5","above_50ema","stock_strength_score"]].mean().sort_values("1",ascending=False)
    up, down = int(r["1"].gt(0).sum()), int(r["1"].lt(0).sum())
    with actions.container(horizontal=True,gap="small",key="mood_actions"):
        st.button("Alert Manager",icon=":material/notifications:",on_click=set_page,args=("Watchlists",))
        st.download_button("Market Report PDF",report(day,sectors,f"{len(r)} equities   |   {up} rising   |   {down} falling   |   {r.above_50ema.mean():.1%} above EMA 50"),"market-"+day+".pdf","application/pdf",icon=":material/picture_as_pdf:",on_click="ignore")
        if st.button("Exit" if st.session_state.get("mood_focus") else "Full Screen",icon=":material/fullscreen:"):
            st.session_state.mood_focus = not st.session_state.get("mood_focus")
            st.rerun()
    if st.session_state.get("mood_focus"):
        st.html("<style>[data-testid=stSidebar],[data-testid=stHeader]{display:none!important}</style>")
    st.html('<div class="nf-tape">'+index_strip(day)+'</div>')
    subset = r[(r.sector+" "+r.group+" "+r.index.astype(str)).str.contains(q,case=False,regex=False)]
    groups = subset.groupby(["sector","group"])
    tiles = groups[["1","5","21","63","above_50ema"]].mean()
    tiles["count"] = groups.size()
    leaders = sectors.dropna(subset=["1"]).head(4)
    payload = dict(n=len(r),up=up,down=down,fast=r.above_20ema.mean()*100,slow=r.above_50ema.mean()*100,
        counts=[int(x) for x in [r.is_breakout_20d.sum(),r.volume_ratio.gt(2).sum(),r.rebound.sum(),r.high.sum(),r.low.sum()]],
        leaders=[(k,v["1"],v.stock_strength_score,history[k].tolist()) for k,v in leaders.iterrows()],
        tiles=json.loads(tiles.reset_index().to_json(orient="records")),
        trend=trend.tolist(),dates=trend.index.strftime("%d %b").tolist(),
        bins=r["1"].clip(-10,10).round(0).value_counts().reindex(range(10,-11,-1),fill_value=0).tolist())
    html = (ASSETS/"mood.html").read_text(encoding="utf8")
    st.iframe(html.replace("THEME",get_theme_mode()).replace("PAYLOAD",json.dumps(payload,allow_nan=False).replace("<","\\u003c")),height=640)
    st.caption("NSE close · Mood averages 20/50 EMA breadth and advancing share. Rotation compares 1D and 5D direction. 52-week extremes require 252 observations. Search filters the map.")
