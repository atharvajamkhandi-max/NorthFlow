import pandas as pd
import streamlit as st

def render(data):
    left,right=st.columns(2)
    mode=left.selectbox('Ranking',data['names'],index=3,key='expertsMode')
    h=right.selectbox('Sessions',list(data['slots']),index=1,key='expertsDays')
    p=data['slots'][h]
    adaptive=mode=='Adaptive Experts'
    expert=adaptive or mode=='Sector Experts'
    order=data['adaptive' if expert else 'sector' if mode=='Sector only' else 'top']
    limit=p['limit'] if mode=='Adaptive Switch' or (adaptive and p['source']=='Switch') else 5
    weight=p['scale']*20 if adaptive and p['source']=='V4.4' else 20
    status='Frozen' if data['forward'] else 'Retrospective snapshot'
    st.caption(f"{status} · {data['sessions']} forward sessions · {limit if weight else 0}/5 active · {100-limit*weight:g}% cash"+(f" · Exposure from {p['source']}" if adaptive else ""))
    rows={r['symbol']:r for r in data['rows']}
    table=[]
    for i,s in enumerate(order,1):
        r=rows[s]
        table.append({'Rank':i,'Symbol':s,'Weight':f'{weight:g}%' if i<=limit and weight else 'Cash','Sector':r['display'],'Peer group':r['group'],'Expert':r['expert'] if expert else '—','Stock rule':r['route'] if expert else 'Sector tilt' if mode=='Sector only' else 'Hybrid'})
    st.dataframe(pd.DataFrame(table),hide_index=True)
    st.caption('Switch sizes the Hybrid list. Adaptive Experts sizes the Sector Experts list. Zero-weight names stay visible for comparison.')
    st.markdown('**Forward performance · five slots**')
    market=st.selectbox('Market at signal',['All',*sorted({v['market'] for v in data['stats']}-{'All'})],key='expertsMarket')
    stats=[r for r in data['stats'] if r['market']==market and r['h']==int(h)]
    if stats:
        st.dataframe(pd.DataFrame(stats)[['model','days','filled','used','win','net']].rename(columns={'used':'Used %','win':'Win %','net':'Net %'}),hide_index=True)
    else:
        st.info('No mature forward baskets for this selection.')
    st.caption('Net per basket after 0.60% cost on filled capital. Cash earns zero. Overlapping starts. Current sector mapping and raw daily bars differ from the research archive.')

