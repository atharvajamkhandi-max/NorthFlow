import json
from contextlib import closing
from functools import lru_cache

import pandas as pd
import streamlit as st
from analytics.custom_scan import FIELDS, META, FRAMES, OPS, evaluate, pack
from dashboard.components.signal_desk import ASSETS, get_theme_mode, _load_lwc_script_tag
from database.db import Database


def asset(name):
    return (ASSETS/name).read_text(encoding="utf8")


builder=st.components.v2.component("northflow_scan_builder",html='<div id="builder"></div>',
    css=asset("scan_builder.css"),js=asset("scan_builder.js"))


def defaults():
    def side(field,n):
        return dict(field=field,n=n,tf="Daily",slow=26,signal=9,lag=0,value=50)
    rules=[dict(a=side("Close",20),op=">=",b=side("SMA",n),factor=1) for n in (30,50,200)]
    rules.append(dict(a=side("Volume",20),op=">",b=side("Volume SMA",20),factor=1.5))
    return dict(version=1,name="Swing breakout",sector="",join="ALL",groups=[dict(mode="ALL",rules=rules)])


@st.cache_resource(max_entries=3,ttl=1800,show_spinner=False)
def packed(day,tf):
    from config.settings import DATA_DIR
    fields=["date","symbol","open","high","low","close","volume"]
    with closing(Database().get_connection()) as db:
        recent=pd.read_sql_query("SELECT date,symbol,open,high,low,close,volume FROM daily_prices WHERE date<=?",db,params=[day],parse_dates=["date"])
    chunks=[pd.read_parquet(path,columns=fields,filters=[("date","<=",pd.Timestamp(day))])
            for path in sorted((DATA_DIR/"chart_history").glob("*.parquet")) if path.stem<=day[:4]]
    data=pd.concat([*chunks,recent],ignore_index=True)
    del chunks,recent
    data["symbol"]=data.symbol.astype("category")
    data=data.drop_duplicates(["symbol","date"],keep="last")
    data=data.loc[~data.date.isin(pd.to_datetime(["2024-11-20","2024-12-25"])) &
                  data.low.gt(0) & data.high.ge(data.close) & data.low.le(data.close),
                  ["date","symbol","open","high","low","close","volume"]].reset_index(drop=True)
    return pack(data,day,tf)


@st.cache_data(max_entries=3,ttl=600,show_spinner=False)
def metadata(day):
    from analytics.canonical_v3_2_service import get_canonical_stock_quant_score
    from dashboard.components.delivery import with_reported_delivery
    with closing(Database().get_connection()) as db:
        rows=pd.read_sql_query("""SELECT symbol,series,date,volume,delivery_percentage,
            close,previous_close FROM daily_prices WHERE date=?""",db,params=[day])
        names=pd.read_sql_query("SELECT symbol,company_name AS Company,macro_sector AS Sector,active AS Active FROM stocks",db)
        rs=pd.read_sql_query("SELECT symbol,rs_20d AS rs FROM stock_metrics WHERE date=?",db,params=[day])
        rows=rows.merge(names.drop_duplicates("symbol"),how="left",on="symbol").merge(rs.drop_duplicates("symbol"),how="left",on="symbol")
    rows=with_reported_delivery(rows).rename(columns={"close":"Close"}).drop_duplicates("symbol").set_index("symbol")
    rows["1D %"]=(rows.Close/rows.previous_close.replace(0,float("nan"))-1)*100
    rows["Delivery %"]=rows.delivery_percentage
    rows["20D RS %"]=rows.rs
    model=get_canonical_stock_quant_score(day).drop_duplicates("symbol").set_index("symbol")
    rows["Model score"]=model.stock_strength_score
    return rows[["Active","Company","Sector","Close","1D %","Delivery %","20D RS %","Model score"]]


def charts(batch,plots,load,tf,cols):
    b=load(tf)
    if not b:
        st.info("No complete bars.")
        return
    data=[]
    for symbol,row in batch.iterrows():
        if symbol not in b["date"]:
            continue
        series=pd.DataFrame({k:v[symbol].tail(100) for k,v in b.items()}).dropna(subset=["date"])
        lines=[]
        for (frame,field,*_), (name,values) in plots.items():
            if frame!=tf or field in FIELDS[:5]:
                continue
            key="line"+str(len(lines))
            series[key]=values[symbol]
            pane="Price" if field in ["EMA","SMA","Highest high","Lowest low"] else "Volume" if field=="Volume SMA" else "MACD" if field in FIELDS[9:12] else field
            lines.append([key,name,pane])
        series["date"]=series.date.dt.strftime("%Y-%m-%d")
        data.append(dict(symbol=symbol,company=str(row.Company or "") if pd.notna(row.Company) else "",
            bars=json.loads(series.to_json(orient="records")),lines=lines,
            metrics=json.loads(row.drop(["Company","Sector"]).to_json())))
    if not data:
        st.info("No charts for this timeframe.")
        return
    payload=json.dumps(dict(items=data,tf=tf,cols=cols),allow_nan=False).replace("<","\\u003c")
    html=asset("scan_grid.html").replace("THEME",get_theme_mode()).replace("<!--engine-->",_load_lwc_script_tag())
    st.iframe(html.replace("/*watch*/",asset("watch_store.js")).replace("/*data*/",payload),height=670)


def custom_universe(meta, listings, day, universe, caps):
    from dashboard.components.universe_service import CAP_BANDS
    age = (pd.Timestamp(day)-listings.listed).dt.days
    eligible = meta.index.isin(universe["eligible_symbols"])
    # Admit new exchange listings before the next stock-master refresh.
    extra = age.between(0,365) & ~listings.sme if not universe.get("include_sme",True) else age.between(0,365)
    if universe.get("classifications") or universe.get("min_turnover_lakhs",0)>0:
        extra[:] = False  # no verified industry or turnover history outside the master
    low,high = CAP_BANDS[universe.get("cap_band","All market caps")]
    minimum = universe.get("min_mcap_cr",0)
    if low is not None or minimum>0:
        cap = caps(day).reindex(listings.index)
        extra &= cap.ge(max(low or 0,minimum)) & cap.gt(0)
        if high is not None:
            extra &= cap.lt(high)
    add = meta.index.isin(listings.index[extra]) & meta["Active"].isna()
    result = meta.loc[eligible | add].drop(columns="Active").copy()
    result["Company"] = result.Company.fillna(listings.company)
    result["Sector"] = result.Sector.fillna("Pending classification")
    result["Listing age (days)"] = age.where(age>=0)
    return result


def render(day,universe):
    from config.settings import DATA_DIR
    from analytics.session_caps import session_caps
    listings = pd.read_csv(DATA_DIR/"nse_listings.csv",parse_dates=["listed"]).set_index("symbol")
    meta=custom_universe(metadata(day),listings,day,universe,session_caps)
    if meta.empty:
        st.info("No session data in this universe.")
        return
    initial=st.session_state.get("nf_applied",defaults())
    sectors=[""]+sorted(meta.Sector.dropna().unique().tolist())
    result=builder(data=dict(fields=FIELDS,frames=FRAMES,meta=META,ops=OPS,sectors=sectors,
         initial=initial,defaults=defaults(),theme=get_theme_mode()),key="custom_scan_v1",on_scan_change=lambda:None)
    spec=initial
    try:
        if result.scan:
            spec=json.loads(result.scan)
        # The component receives its arguments before returning the new rules.
        # Bind the submitted snapshot before drawing either the editor or results.
        if spec!=initial:
            st.session_state.nf_applied=spec
            st.session_state.nf_page=1
            st.rerun()
        if "Market cap Cr" in str(spec):
            from analytics.session_caps import session_caps
            meta["Market cap Cr"]=meta.index.map(session_caps(day))
        load=lru_cache(maxsize=3)(lambda tf:packed(day,tf))
        with st.spinner("Checking completed bars…"):
            matches,plots=evaluate(spec,meta,load)
    except (ValueError,TypeError,KeyError,OverflowError,AttributeError) as exc:
        st.warning(f"Check the scan rules. {exc}")
        return
    frames=list(dict.fromkeys(k[0] for k in plots)) or ["Daily"]
    if "Listing age (days)" in str(spec):
        matches=matches.sort_values("Listing age (days)",kind="stable")
        st.caption("Calendar days since NSE listing, including SME listings and transfers. Listing dates can differ from IPO dates. Missing model values stay blank.")
    else:
        matches=matches.sort_values("Model score",ascending=False,kind="stable")
    with st.container(horizontal=True,vertical_alignment="center"):
        st.markdown(f"**Scan results** · {len(matches):,} of {len(meta):,} qualified")
        view=st.segmented_control("Layout",["2 columns","3 columns","Table"],default="2 columns",label_visibility="collapsed") or "2 columns"
        tf=st.selectbox("Chart timeframe",frames,width=125,label_visibility="collapsed")
        st.download_button("Export CSV",matches.to_csv().encode("utf-8-sig"),f"scan-{day}.csv",icon=":material/download:",on_click="ignore")
    if matches.empty:
        st.info("No matches. Check the sector, rule periods and available history.")
        return
    if view=="Table":
        st.dataframe(matches.round(3))
        return
    cols=int(view[0])
    size=cols*2
    pages=(len(matches)+size-1)//size
    if st.session_state.get("nf_page",1)>pages:
        st.session_state.nf_page=1
    page=st.session_state.get("nf_page",1)
    start=(page-1)*size
    charts(matches.iloc[start:start+size],plots,load,tf,cols)
    if pages>1:
        st.number_input(f"Page of {pages}",1,pages,key="nf_page",width=135)

