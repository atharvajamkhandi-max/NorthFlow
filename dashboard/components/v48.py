"""Read the same immutable ranked feed as North Flow 2."""
import pandas as pd
import streamlit as st
from analytics.v48 import load

def render(day):
    data=load(day)
    if not data:
        st.info("V4.8 has no matching snapshot for this session.")
        return
    st.caption(f"Research preview · {data['day']} · Independent of desk filters · {data['sessions']} session snapshots")
    frame=pd.DataFrame(data['rows']).fillna({'sector':'Unclassified'})
    a,b,c=st.columns(3)
    model=a.selectbox('Ranking',data['models'],key='v48_model')
    n=b.number_input('List size',1,len(frame),min(15,len(frame)),key='v48_n')
    h=c.selectbox('Review after sessions',data['days'],index=3,key='v48_h')
    st.caption("Balanced combines momentum and retention. Pulse favours early moves, Sustain favours moves that hold, and Quality favours return estimates. Hybrid and V4.7 are comparison ranks.")
    a,b=st.columns(2)
    sector=a.multiselect('Sectors',sorted(frame.sector.unique()),key='v48_sec')
    reasons=b.multiselect('Setups',sorted(frame.reason.unique()),key='v48_reason')
    if sector:frame=frame[frame.sector.isin(sector)]
    if reasons:frame=frame[frame.reason.isin(reasons)]
    view=frame.nsmallest(n,model)[[model,'symbol','sector','reason','close','RSI']].round(2)
    st.dataframe(view,hide_index=True,use_container_width=True)
    if not view.empty and st.toggle("Review shortlist charts",key="v48_charts"):
        from dashboard.components.signal_desk import inline_results
        inline_results(view,end=day,key="v48_review")
    st.download_button('Download shortlist',view.to_csv(index=False),'northflow-v48.csv',key='v48_csv')
    st.subheader('Forward comparison')
    target=st.selectbox('Upside touched (%)',[3,5,10,15,20,30,40],index=2,key='v48_target')
    st.caption(f"Unfiltered top {n} per model · next open to session {h} close · 0.60% cost · touches use gross highs. Targets are historical checks. Changing the horizon does not rerank stocks.")
    results=[]
    for name,rec in data['stats'].get(str(h),{}).items():
        slots=[v for k,v in rec['ranks'].items() if int(k)<=n]
        if not slots:continue
        a,b,c,d,*hits=map(sum,zip(*slots))
        results.append(dict(Model=name,Starts=rec['days'],Priced=b,Missing=a-b,
                            **{'Mean net %':c/b if b else None,'Win %':100*d/b if b else None,
                               'Touch %':100*hits[[3,5,10,15,20,30,40].index(target)]/b if b else None}))
    if results:st.dataframe(pd.DataFrame(results).round(2),hide_index=True,use_container_width=True)
    else:st.info(f"Waiting for {h} completed trading sessions. No mature results yet.")
    st.caption('Research only. Raw daily prices, current classifications and turnover estimates can differ from research history. Missing or flagged paths are excluded. Repeated picks overlap.')

