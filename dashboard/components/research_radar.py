"""On-demand views of precomputed daily research."""
import pandas as pd
import streamlit as st
from config.settings import DATA_DIR
from analytics.radar import STORE, FAMILIES, EXTRA, similar, review

FLOW = ["Ignition","Market divergence","Hidden accumulation","Delivery accumulation"]
VIEWS = ["Flow radar","Historical similarity","Personal setups","Lifecycle",
         "Tomorrow's radar","Breakout risks","Performance"]
COLUMNS = ["symbol","industry","Stage","Setup","Risk","Day %","5d %","RSI","Volume x",
           "Delivery change pp","Sector breadth %","Surges","Ignition","EMA gap %","Close"]


@st.cache_data(max_entries=2,show_spinner=False)
def load(version):
    return pd.read_parquet(DATA_DIR/STORE)


def session(day, ctx):
    path = DATA_DIR/STORE
    if not path.exists():
        st.info("Daily radar has not been published yet.")
        return None,None
    data = load(path.stat().st_mtime_ns)
    end = pd.Timestamp(day)
    history = data[data.date.le(end) & data.symbol.isin(ctx["eligible_symbols"])]
    history.attrs["sessions"] = sorted(data.loc[data.date.le(end),"date"].unique())
    today = history[history.date.eq(end) & history.Liquid].copy()
    if today.empty:
        st.info("No eligible observations for this session and universe. Seven sessions of turnover are required.")
        return None,None
    return history,today.sort_values(["Ignition","Sector breadth %","Volume x"],ascending=False)


def ignition(day):
    from dashboard.components.universe_service import get_current_universe_context
    with st.expander("Sector ignition"):
        _, rows = session(day,get_current_universe_context(day))
        if rows is None:
            return
        st.caption("At least three liquid industry peers and 20% of the group each gained over 2% on 1.5x prior 20-session volume. At least 60% advanced. Counts use the full liquid group. Symbols follow your filters.")
        hits = rows[rows.Ignition & rows.Impulse]
        if hits.empty:
            st.info("No simultaneous buying clusters in this selection.")
        else:
            st.dataframe(hits.groupby(["industry","Surges","Peers","Sector breadth %"]).symbol.agg(", ".join).reset_index().sort_values("Surges",ascending=False).round(1),hide_index=True)


def render(day,ctx):
    view = st.selectbox("Research workspace",VIEWS)
    history, rows = session(day,ctx)
    if rows is None:
        return
    st.caption(f"{day}  /  {len(rows):,} liquid observations  /  Daily RSI 14  /  Seven-session averages above INR 1 crore and at least 40,000 shares. Research only.")
    if view=="Performance":
        a,b=st.columns(2)
        n=a.selectbox("Forward sessions",[1,3,5,10,20,60],index=2)
        group=b.selectbox("Compare by",["Pattern","Window","Warnings","Peers active","Regime","industry"])
        stats=review(history,n,group)
        st.caption(f"From {history.date.min():%d %b %Y}. First signal per consecutive run. Positive and median are close-to-close percentages. Best and worst are median extremes at subsequent closes. Unfinished or incomplete paths excluded.")
        if group=="Window":
            st.caption("Earlier two thirds versus the most recent third. Outcomes crossing the split are omitted.")
            paired=stats[stats.Evaluated.ge(10)].pivot(index="Pattern",columns="Window",values="Median")
            if {"Earlier","Recent"}.issubset(paired):
                delta=(paired.Recent-paired.Earlier).dropna().sort_values()
                declining=delta[delta<0]
                if not declining.empty:
                    st.warning(f"Review {declining.index[0]} first. Median change fell by {abs(declining.iloc[0]):.2f} percentage points. Each window has at least ten observations.")
                elif delta.empty:
                    st.info("No matched windows with ten completed observations each.")
            else:
                st.info("More completed observations needed to compare windows.")
        if not stats.Evaluated.sum():
            st.info("No complete outcomes yet at this horizon.")
        st.dataframe(stats.round(2),hide_index=True)
        st.caption("Compare flagged and clear groups before changing rules. Retrospective observations use current universe filters, may overlap and exclude costs. Small samples are inconclusive. No automatic retraining.")
        return
    if view=="Historical similarity":
        a,b=st.columns([2,1])
        symbol=a.selectbox("Compare stock",sorted(rows.symbol))
        n=b.selectbox("Completed forward sessions",[1,3,5,10,20],index=2)
        hits=similar(history,symbol,n)
        st.caption("Closest historical match per symbol using scaled differences in body, range, returns, RSI, EMA gap, volume and peer breadth. Lower distance is closer. Only outcomes completed before this session are included.")
        if hits.empty:
            st.info("No sufficiently close matches with completed outcomes.")
        else:
            st.metric(f"Median {n}-session change across {len(hits)} matches",f"{hits['Forward %'].median():+.2f}%")
            st.dataframe(hits[["symbol","date","Distance","Setup","Risk","RSI","Volume x","Forward %","Best close %","Worst close %"]].round(2),hide_index=True)
        return
    if view=="Flow radar":
        signal=st.radio("Signal",FLOW,horizontal=True)
        st.caption({"Ignition":"Industry surge participants only. See Early sector radar for cluster counts.",
            "Market divergence":"Positive five-session return above EMA 21 as Nifty 500 falls over the same period.",
            "Hidden accumulation":"Five-session range below 7% and narrowing, volume rising, price holding above EMA 21. A proxy for demand.",
            "Delivery accumulation":"Three-session mean delivery up at least five percentage points versus at least six of the previous seven, delivered shares rising and price holding."}[signal])
        if signal=="Market divergence" and rows["Index 5d %"].isna().all():
            st.warning("Nifty 500 comparison unavailable for this date.")
        if signal=="Delivery accumulation":
            st.caption(f"{rows['Delivery change pp'].count()} stocks have sufficient delivery history.")
        rows=rows[rows[signal] & (rows.Impulse if signal=="Ignition" else True)]
    elif view=="Personal setups":
        chosen=st.multiselect("Setup families",FAMILIES+EXTRA,help="Any selected family. Leave empty for all.")
        rows=rows[rows.Setup.ne("")]
        if chosen:
            rows=rows[rows.Setup.map(lambda s: bool(set(s.split(" | ")) & set(chosen)))]
        a,b,c=st.columns(3)
        if a.checkbox("Igniting industries"):
            rows=rows[rows.Ignition]
        if b.checkbox("No risk flags"):
            rows=rows[rows.Risk.eq("")]
        if c.checkbox("Price and volume confirmed"):
            rows=rows[rows.Stage.eq("Confirmed")]
    elif view=="Lifecycle":
        stage=st.multiselect("Stage",sorted(set(rows.Stage)-{"Inactive"}))
        rows=rows[rows.Stage.isin(stage) if stage else rows.Stage.ne("Inactive")]
        if not rows.empty:
            ticker=st.selectbox("Inspect changes",sorted(rows.symbol))
            trail=history[history.symbol.eq(ticker)&history.Liquid].sort_values("date")
            st.dataframe(trail[trail.Stage.ne(trail.Stage.shift())][["date","Stage","Prior setup","Risk","Close","RSI"]].tail(10).round(2),hide_index=True)
    elif view=="Tomorrow's radar":
        if st.radio("Preparation",["Daily shortlist","Intraday reset"],horizontal=True)=="Intraday reset":
            from dashboard.components.intra_scan import render_intra
            render_intra(day,dict(ctx,eligible_symbols=set(rows.symbol)))
            return
        rows=rows[rows.Stage.isin(["Approaching EMA 21","Setup ready","Developing","Confirmed"]) &
                  rows.Risk.eq("") & (rows.Setup.ne("")|rows.Ignition|rows["Hidden accumulation"]|rows["Delivery accumulation"])]
        if st.toggle("Focus on confirmed setups",value=True):
            rows=rows[rows.Stage.eq("Confirmed")]
        st.caption("Unextended setups or accumulation and industry candidates without risk flags. Review again next session.")
    else:
        flags=sorted({k for s in rows.Risk if s for k in s.split(" | ")})
        selected=st.multiselect("Risk flags",flags)
        rows=rows[rows.Risk.ne("")]
        if selected:
            rows=rows[rows.Risk.map(lambda s:bool(set(selected)&set(s.split(" | "))))]
        st.caption("Lost breakout includes rejection at the prior 20-session high or a next-day close below the breakout level. Other flags are warnings.")
    if rows.empty:
        st.info("No matches for this session and selection.")
        return
    st.caption(f"{len(rows):,} matches")
    if view=="Flow radar":
        st.caption("Breadth and surge counts use the full liquid industry. Market divergence uses Nifty 500 as the benchmark.")
    extra = ["Baseline days"] if view=="Flow radar" and signal=="Delivery accumulation" else []
    from dashboard.components.scan_widgets import cards,matrix
    left,mid,right=st.columns(3)
    min_rsi=left.number_input("Minimum RSI",0,100,0)
    min_vol=mid.number_input("Minimum relative volume",0.,100.,0.,.25)
    positive=right.toggle("Above EMA 21")
    if min_rsi:
        rows=rows[rows.RSI>=min_rsi]
    if min_vol:
        rows=rows[rows["Volume x"]>=min_vol]
    if positive:
        rows=rows[rows["EMA gap %"]>0]
    if rows.empty:
        st.info("No matches. Reduce the thresholds.")
        return
    top=rows.industry.value_counts()
    cards([("Industry breadth",f"{rows['Sector breadth %'].median():.1f}%","Median across matches"),
        ("Most matches",str(top.index[0]) if len(top) else "—","Industry"),
        ("Volume leaders",int(rows["Volume x"].ge(2).sum()),"At least 2× baseline"),
        ("Matches",len(rows),view)])
    table=rows[["symbol","industry","Stage","Setup","RSI","Volume x","Day %","Close","Risk"]].rename(columns={"symbol":"Symbol","industry":"Industry","Stage":"State","Volume x":"Rel vol","Day %":"1D %"})
    matrix(table,day,"Radar candidates","research_matrix","Industry")
    if st.toggle("All research fields"):
        st.dataframe(rows[COLUMNS+extra].round(2),hide_index=True)
    st.download_button("Export matches",rows.to_csv(index=False),f"radar-{day}.csv")
    if st.checkbox("Inspect charts"):
        from dashboard.components.signal_desk import inline_results
        inline_results(rows.rename(columns={"Setup":"pattern","Volume x":"volume_ratio"}),day,"research")
