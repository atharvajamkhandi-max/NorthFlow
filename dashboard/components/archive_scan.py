"""Historical EMA screening with a date-specific price universe."""
import pandas as pd
import streamlit as st

from dashboard.components.technical_history import PERIODS, ema_snapshot, prices, technical_detail


def universe_scan(end, universe):
    sessions = prices().index
    dates = sessions[sessions <= pd.Timestamp(end)].strftime("%Y-%m-%d").tolist()
    if not dates:
        st.info("No repository price sessions are available through this date.")
        return
    day, length, position = st.columns([2, 1, 1])
    date = day.selectbox("Price session", dates[::-1], key="archive_date")
    period = length.selectbox("EMA period", sorted(set(PERIODS+(11,))), index=1, key="archive_period")
    side = position.radio("Close relative to EMA", ["Above", "Below"], horizontal=True)
    rows = ema_snapshot(date, period)
    if universe["is_filtered"]:
        rows = rows.loc[rows.index.isin(universe["eligible_symbols"])]
        st.caption(f"Universe membership uses the sidebar session, {end}. Prices and indicators use {date}.")
    else:
        st.caption("Universe includes the symbols present in the price archive on the chosen session.")
    covered = len(rows)
    rows = rows[rows["Distance %"] > 0] if side == "Above" else rows[rows["Distance %"] < 0]
    rows = rows.sort_values("Distance %", ascending=side == "Below")
    st.caption(f"{len(rows):,} matches · {covered:,} stocks with {period} or more observations")
    if rows.empty:
        st.info("No matches. Choose another period or an earlier archived session.")
        return
    table = rows.rename_axis("Symbol").reset_index()
    from dashboard.components.scan_widgets import matrix
    matrix(table,date,f"EMA {period} · {side}","ema_universe")
    if not st.toggle("Inspect historical indicators"):
        return
    event = st.dataframe(table, hide_index=True, on_select="rerun", selection_mode="single-row",
                         key=f"historical_scan_{date}_{period}_{side}",
                         column_config={c: st.column_config.NumberColumn(format="%.2f") for c in rows.columns})
    indices = event.selection.rows
    if indices and indices[0] < len(table):
        symbol = table.iloc[indices[0]].Symbol
        st.subheader(symbol)
        technical_detail(symbol, date, "archive_inspect")
    else:
        st.caption("Select a row to inspect its historical EMAs, RSI and MACD.")

def render_archive_scan(end,universe):
    mode=st.segmented_control("Historical view",["Support comparison","Universe scan"],default="Support comparison",label_visibility="collapsed")
    if mode=="Universe scan":
        return universe_scan(end,universe)
    from dashboard.components.signal_desk import chart_bars
    from dashboard.components.scan_widgets import cards,matrix
    from analytics.ema_support import support
    import plotly.graph_objects as go
    symbols=sorted(universe["eligible_symbols"])
    if not symbols:
        st.info("No stocks in this universe.")
        return
    a,b,c,d=st.columns([2,1,1,1])
    symbol=a.selectbox("Stock",symbols,index=symbols.index("RELIANCE") if "RELIANCE" in symbols else 0)
    tf=b.selectbox("Timeframe",["Daily","Weekly"])
    look=c.selectbox("Lookback · bars",[30,60,126,252,504],index=3)
    custom=d.number_input("Extra EMA",2,400,11)
    bars=chart_bars((symbol,),end).get(symbol,[])
    if not bars:
        st.info("No dated prices for this stock.")
        return
    data=pd.DataFrame([x[:5] for x in bars],columns=["date","open","high","low","close"])
    data.index=pd.to_datetime(data.pop("date"))
    data=data[~data.index.isin(pd.to_datetime(["2024-11-20","2024-12-25"]))]
    if tf=="Weekly":
        data=data.resample("W-FRI").agg({"open":"first","high":"max","low":"min","close":"last"}).dropna()
        data=data.loc[:pd.Timestamp(end)]
    with st.expander("Bounce conditions"):
        a,b,c=st.columns(3)
        tolerance=a.number_input("Touch tolerance (%)",0.,5.,.5,.1)
        target=b.number_input("Rise from touch close (%)",.5,25.,3.,.5)
        window=c.number_input("Following bars",1,30,5)
    st.caption(f"Strong trend requires EMA 20 above a rising EMA 50, price above both the tested rising EMA and EMA 50 on the prior bar. A new touch within ±{tolerance:g}% must close above support and rise {target:g}% within {window} following bars. Overlapping tests are skipped.")
    table,events=support(data,sorted(set([9,11,20,21,50,100,200,custom])),look,target,window,tolerance)
    if table.empty:
        st.info("Insufficient history for the selected periods.")
        return
    table=table.sort_values(["Score","Bounces"],ascending=False)
    best=table.iloc[0]
    ranked=pd.notna(best.Score)
    cards([("Strongest support",f"EMA {int(best.EMA)}" if ranked else "Unranked","Minimum 3 completed tests"),
        ("Confirmed bounces",int(best.Bounces) if ranked else "—","At the highest ranked EMA"),
        ("Bounce rate",f"{best.Rate:.1f}%" if ranked else "—","Completed tests only"),
        ("Available history",f"{min(look,len(data))} bars",f"Through {data.index[-1]:%d %b %Y}")])
    st.caption("Score is the 95% Wilson lower bound in percent. It discounts small samples. Above counts closes above each EMA. Slope measures the 20-bar change. Longer EMAs require more warm-up bars.")
    matrix(table.rename(columns={"Rate":"Rate %","Distance":"Distance %","Slope":"Slope %"}),end,symbol+" · Support history","support")
    n=st.selectbox("Inspect EMA",table.EMA.tolist())
    view=data.tail(look)
    fig=go.Figure(go.Candlestick(x=view.index,open=view.open,high=view.high,low=view.low,close=view.close,name=symbol))
    fig.add_scatter(x=view.index,y=data.close.ewm(span=n,adjust=False,min_periods=n).mean().tail(look),name=f"EMA {n}",line_color="#df9f41")
    if not events.empty:
        for status,part in events[events.EMA==n].groupby("Status"):
            fig.add_scatter(x=part.Date,y=part.Support,mode="markers",name=status,marker=dict(size=10,color={"Bounce":"#18ba88","Failed":"#ee646c","Pending":"#9d9d9d"}[status]))
        st.download_button("Download dated tests",events.to_csv(index=False),f"{symbol}-ema-history.csv")
    fig.update_layout(height=350,xaxis_rangeslider_visible=False,margin=dict(l=5,r=5,t=10,b=5),legend_orientation="h",plot_bgcolor="rgba(0,0,0,0)",paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig)
