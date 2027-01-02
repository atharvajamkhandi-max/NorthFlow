"""Stock desk forward comparison, served from the shared dated snapshot."""
import pandas as pd
import streamlit as st
from analytics.experimental_feed import load

def render(day):
    data=load(day)
    if not data:
        st.info("No experimental snapshot for this session.")
        return
    rows=data['rows']
    status="Frozen" if data['forward'] else "Launch / retrospective"
    st.caption(f"{data['day']} · {status} · {data['market']} · {data['sessions']} forward sessions · V5.5 basket size {data['exposure']:.0%} · History {data['history']}/63")
    tags=sorted({tag for row in rows for tag in row['tags']}|{r['setup'] for r in data['stats']} - {'All'})
    left,right=st.columns(2)
    mode=left.radio('View',['Shortlist','V4.6 experts','Performance'],horizontal=True,key='expMode')
    if mode=='V4.6 experts':
        if data.get('experts'):
            from dashboard.components.experts import render as experts
            experts(data['experts'])
        else:
            st.info('No expert snapshot for this session.')
        return
    tag=right.selectbox('Setup',['All',*tags],key='expTag')
    left,right=st.columns(2)
    if mode=='Shortlist':
        rank=left.selectbox('Rank by',['V5.3','V4.8'],key='expRank')
        n=right.selectbox('Show',[5,10,15,20,30,60],index=2,key='expCount')
        picks=[dict(Symbol=r['symbol'],Setup=r['reason'] if r['tags']==['Other'] else ' · '.join(r['tags']),Stage=r['phase'],Sector=r['sector'],
            **{'V5.3':r['V5.3'],'V4.8':r['V4.8'],'RSI 14':r['r14'],'V5.4 risk':'Review' if r['warning'] else '—','V5.5 entry':r['entry']})
            for r in sorted(rows,key=lambda v:v[rank]) if tag=='All' or tag in r['tags']][:n]
        st.dataframe(pd.DataFrame(picks).round(2),hide_index=True,use_container_width=True)
    else:
        market=left.selectbox('Market',['All',*sorted({r['market'] for r in data['stats']}-{'All'})],key='expMarket')
        h=right.selectbox('Sessions',data['days'],index=3,key='expDays')
        stats=[r for r in data['stats'] if r['h']==h and r['market']==market and r['setup']==tag]
        if stats:
            st.dataframe(pd.DataFrame(stats)[['model','slots','filled','used','win','net']].rename(columns={'used':'Used %','win':'Win %','net':'Net %'}),hide_index=True,use_container_width=True)
        else:
            st.info('No mature forward results for this selection.')
    st.caption("V5.3 ranks the original pool. Other shows the original reason. Review flags the bottom quarter of V5.4 scores. Open uses the next open. Pullback, Reclaim and Strike wait up to three closes for confirmation then enter next open.")
    st.caption("Top 15 before filters. Warning halves flagged slots. Timing tests entries alone. Exposure sizes immediate entries. V5.5 combines timing and size. Weak falling breadth and negative 63-basket history each cut 25 points. Net per selected slot after 0.60% cost, unfilled cash at zero. Win uses priced fills. Overlapping dates and setups. Frozen research uses current classifications, listing dates and unadjusted prices. Publication time and fills require verification.")

