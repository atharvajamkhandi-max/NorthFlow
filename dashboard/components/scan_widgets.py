"""Common scan widgets and compact paged results."""
from html import escape
import pandas as pd
import streamlit as st


def cards(items):
    html=""
    for title,value,caption in items:
        html+=f"<div><small>{escape(title)}</small><b>{escape(str(value))}</b><small>{escape(str(caption))}</small></div>"
    st.html(f'<div class="scan-cards">{html}</div>')


def spark(values):
    a=pd.Series(values,dtype=float).dropna()
    if len(a)<2:
        return "—"
    y=22-20*(a-a.min())/(a.max()-a.min() or 1)
    points=" ".join(f"{76*i/(len(y)-1):.1f},{v:.1f}" for i,v in enumerate(y))
    tone="positive" if a.iloc[-1]>=a.iloc[0] else "negative"
    return f'<svg class="{tone}" width="76" height="24" viewBox="0 0 76 24"><polygon points="0,24 {points} 76,24" fill="currentColor" opacity=".10"/><polyline points="{points}" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>'


def matrix(frame,day,title,key,sector=None):
    if frame.empty:
        st.info("No candidates meet these conditions.")
        return
    pages=(len(frame)+9)//10
    state="matrix_"+key
    if st.session_state.get(state,1)>pages:
        st.session_state[state]=1
    page=st.session_state.get(state,1)
    start=(page-1)*10
    batch=frame.iloc[start:start+10]
    lines={}
    if "Symbol" in frame:
        from dashboard.components.signal_desk import chart_bars
        bars=chart_bars(tuple(batch.Symbol),day)
        lines={s:[b[4] for b in a[-22:]] for s,a in bars.items()}
    heads="".join(f"<th>{escape(str(k))}</th>" for k in frame.columns)
    body=""
    for row in batch.to_dict('records'):
        cells=""
        for k,v in row.items():
            raw="—" if pd.isna(v) or str(v)=="" else str(v)
            text=escape(raw)
            if raw!="—" and isinstance(v,(int,float)):
                text=f"{v:,.2f}" if isinstance(v,float) else str(v)
                if k.endswith("%"):
                    text+= "%"
                if k in ["1D %","5D %","20D RS %","Distance %","Slope %"]:
                    text=f'<span class="{"positive" if v>=0 else "negative"}">{text}</span>'
                if k in ["Score","Rate %","RS rank","Rel vol","Participation %"]:
                    width=min(100,max(0,v*(25 if k=="Rel vol" else 1)))
                    text+=f'<i style="--w:{width}%"></i>'
            if k in ["State","Status","Heat"]:
                tone="good" if any(q in raw.lower() for q in ["confirm","hot","reclaim","bounce","leading","strong"]) else "wait"
                text=f'<span class="scan-tag {tone}">{text}</span>'
            cells+=f'<td title="{escape(raw,quote=True)}">{text}</td>'
        if "Symbol" in frame:
            cells+="<td>"+spark(lines.get(row['Symbol'],[]))+"</td>"
        body+="<tr>"+cells+"</tr>"
    if "Symbol" in frame:
        heads+="<th>Trend · 22D</th>"
    rail=""
    if sector and sector in frame:
        groups=frame[sector].value_counts().head(7)
        rail="<aside><b>Participation by "+escape(sector.lower())+"</b>"
        for name,n in groups.items():
            rail+=f'<div>{escape(str(name))}<small>{n} matches · {n/len(frame):.1%}</small><i style="--w:{100*n/groups.max()}%"></i></div>'
        rail+="</aside>"
    st.html(f'<div class="scan-board">{rail}<section><b>{escape(title)} · {len(frame):,}</b><div><table><thead><tr>{heads}</tr></thead><tbody>{body}</tbody></table></div></section></div>')
    with st.container(horizontal=True,vertical_alignment="center"):
        st.caption(f"Showing {start+1}–{start+len(batch)} of {len(frame):,} · Page {page} of {pages}")
        if pages>1:
            st.number_input("Results page",1,pages,key=state,width=135,label_visibility="collapsed")
        st.download_button("Export results",frame.to_csv(index=False).encode("utf-8-sig"),f"{key}-{day}.csv","text/csv",icon=":material/download:",key="csv_"+key,on_click="ignore")
