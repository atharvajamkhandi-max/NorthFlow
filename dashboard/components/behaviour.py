import json
import pandas as pd
import streamlit as st
from analytics.behaviour import OUT


def show(day,horizon):
    if not OUT.exists():
        return st.info("Study unavailable.")
    d=json.loads(OUT.read_text(encoding='utf8'))
    if d['day']!=day:
        return st.info("Select the matching study session "+d['day'])
    st.write(f"{day} · {d['market']} · {d['breadth']}% at or above SMA20 · 10D directionality {d['efficiency']}")
    recent=st.radio("Study window",["Last 63 sessions","Full history"],horizontal=True)=="Last 63 sessions"
    a=d["recent" if recent else "history"]
    st.caption(f"Market-wide · {a['count']} mature breakouts · {a['squat']}% below level next close · {a['failure']}% failed by day 3 · {a['reclaim']}% of failures reclaimed by day 10 · {a['follow']}% above breakout close on day 5")
    kinds={"All conditions":"","Market":"/market","Sector strength":"/state","Market × sector strength":"/both","Named sector":"/sector"}
    kind=kinds[st.selectbox("Compare conditions",list(kinds))]
    scope=("Recent" if recent else "History")+kind
    rows=[r for r in d["rows"] if r[0]==scope]
    key=st.selectbox("Condition",sorted({r[1] for r in rows})) if kind else "All"
    if kind=="/sector":
        count,rate=d["sectors"][key][int(recent)]
        st.caption(f"{key} · {count} mature breakouts · {rate}% failed by day 3" if count else "No mature breakouts")
    i=d["days"].index(horizon)
    table=pd.DataFrame([[r[2],*[v[i] for v in r[3:]]] for r in rows if r[1]==key],
                       columns=["Setup","Dates","Net %","Positive %","Paired dates","vs Priority (pp)"])
    table["Limited"]=table["Paired dates"]<20
    st.dataframe(table.sort_values(["Limited","vs Priority (pp)"],ascending=[True,False]),hide_index=True)
    st.caption("Market-wide, independent of desk filters. Equal date weights, next open to horizon close less 0.30%. Comparison uses original Priority top ten on matched dates. Fewer than 20 pairs marked limited. Current classifications and overlapping returns limit inference.")
    names=sorted(table.Setup)
    if names:
        name=st.selectbox("Today's matches",names,index=names.index("Second Strike") if "Second Strike" in names else 0)
        symbols=[sym for sym,s,t,x in d["current"] if x==name and
                 {"":"All","/market":d["market"],"/sector":s,"/state":t,"/both":d["market"]+" / "+t}[kind]==key]
        st.write(", ".join(symbols) or "No matches")
    st.caption("First breakout clears a 20-session high with 1.5× volume. Second Strike requires a failure within three sessions with cooling volume and RSI, support within 7% and a firm first reclaim on renewed volume by day ten.")
