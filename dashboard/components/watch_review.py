"""Personal annotations are isolated to one user's session."""
import streamlit as st
import pandas as pd


@st.cache_data(max_entries=64,ttl=600,show_spinner=False)
def profile(sym,day):
    from analytics.watch_detail import enrich
    row=enrich(pd.DataFrame({"symbol":[sym]}),day).iloc[0]
    return row.get("context")


def review(picks, group, day):
    st.caption("Liquid breadth · "+picks.iloc[0].regime+
               " · Experimental quality, not probability. Delivery is a participation proxy.")
    a,b=st.columns(2)
    stage=a.selectbox("Setup stage",["All stages",*sorted(picks.stage.unique())])
    order=b.selectbox("Watchlist order",["Default","Quality","Personal"])
    if stage!="All stages":
        picks=picks[picks.stage==stage].copy()
    choices=["No rating","Good setup","Favourite","Reject · messy price","Reject · weak sector",
             "Reject · liquidity","Reject · extended","Reject · pattern"]
    scores={"No rating":0,"Good setup":1,"Favourite":2}
    votes=st.session_state.setdefault("nf_watch_votes",{})
    flags=st.session_state.setdefault("nf_watch_traits",{})
    def traits(row):
        return {k for k in ("coil","held","higher","early","catchup","quiet","dry","reset","near","lag","surge") if row[k]}
    def personal(row):
        current=traits(row)
        others=[scores.get(votes[name],-1) for name in flags if name!=row.symbol and len(current & flags[name])>=3]
        return 200*scores.get(votes.get(row.symbol,"No rating"),-1)+row.quality+5*sum(others)/(len(others)+4)
    if order!="Default" or group in ["prime","early","quiet","catchup"]:
        picks=picks.sort_values("quality",ascending=False,kind="stable")
    if order=="Personal" and not picks.empty:
        picks=picks.assign(preference=picks.apply(personal,axis=1)).sort_values("preference",ascending=False,kind="stable")
        st.caption("Personal order prioritises ratings and adjusts for three shared traits.")
    if picks.empty:
        return picks
    with st.expander("Review a setup · annotated closes and personal feedback"):
        sym=st.selectbox("Review stock",picks.symbol.tolist())
        x=picks[picks.symbol==sym].iloc[0]
        change="" if x.tight==x.was_tight else (" · Newly tightening" if x.tight else " · Contraction ended")
        st.write(f"{x.stage} · {x.quality}/100 · {x.change1:+.2f}% today{change} · Reassess below the five-session low ₹{x.floor5:.2f}")
        st.caption(" · ".join(name for k,name in [("coil","Progressive contraction"),("dry","Volume dry-up"),
            ("higher","Rising closing lows"),("reset","RSI 50–65"),("held","Delivery quantity and share rising"),
            ("accelerating","5D acceleration above median")] if x[k]) or "Limited supporting evidence")
        def save():
            votes[sym]=st.session_state["assessment_"+sym]
            flags[sym]=traits(x) if votes[sym]!=choices[0] else set()
        st.selectbox("My assessment · personal sort for this session",choices,
                     index=choices.index(votes.get(sym,choices[0])),key="assessment_"+sym,on_change=save)
        st.download_button("Save my ratings",pd.Series(votes,dtype=str).to_json(),"ratings.json")
        ctx=profile(sym,day)
        if isinstance(ctx,dict) and ctx.get("path"):
            import plotly.graph_objects as go
            fig=go.Figure(go.Scatter(x=ctx["dates"],y=ctx["path"],mode="lines",line_color="#20b895",hoverinfo="x"))
            for i in ctx.get("zones",[]):
                fig.add_vrect(x0=i-.5,x1=i+.5,fillcolor="#20b895",opacity=.12,line_width=0)
            line=ctx.get("line",[])
            if line:
                fig.add_scatter(x=[ctx["dates"][i] for i,y in line],y=[y for i,y in line],
                                mode="lines",line=dict(color="#dfa33c",dash="dash"),hoverinfo="skip")
            marks=ctx["marks"]
            fig.add_scatter(x=[t for i,t,n in marks],y=[ctx["path"][i] for i,t,n in marks],
                            text=[n for i,t,n in marks],mode="markers",marker_color="#dfa33c",hoverinfo="x+text")
            fig.update_layout(height=220,margin=dict(l=5,r=5,t=8,b=20),showlegend=False,
                              yaxis=dict(visible=False,autorange="reversed"),xaxis_type="category")
            st.plotly_chart(fig,use_container_width=True)
            for _,date,name in reversed(marks[-5:]):
                st.caption(date+" · "+name)
            for line in ctx["profile"]:
                st.caption(line)
    return picks
