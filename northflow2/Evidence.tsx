import {useState} from "react";
import type {Candidate} from "./Tomorrow";

type Rating={rating:string;traits:string[]};
export type Votes=Record<string,Rating>;
const traits=(x:Candidate)=>["coil","held","higher","early","catchup","quiet","dry","reset","near","lag","surge"].filter(k=>x[k as keyof Candidate]);
export function personal(x:Candidate,votes:Votes){
 const own=preference(votes[x.symbol]?.rating);
 const flags=traits(x);
 const related=Object.entries(votes).filter(([name,v])=>name!==x.symbol && v?.traits?.filter(k=>flags.includes(k)).length>=3);
 const adjustment=related.reduce((sum,[,v])=>sum+preference(v.rating),0)/(related.length+4);
 return own*200+x.quality+5*adjustment;
}
const choices=["No rating","Good setup","Favourite","Reject · messy price","Reject · weak sector","Reject · liquidity","Reject · extended","Reject · pattern"];
const key="nf:setup-feedback:2";
export function readVotes():Votes{
 try{return JSON.parse(localStorage.getItem(key)||"{}")||{}}catch{return {}}
}
export function preference(v:string|undefined){
 return v==="Favourite"?2:v==="Good setup"?1:v?.startsWith("Reject")?-1:0;
}
export function Evidence({x,votes,update}:{x:Candidate;votes:Votes;update:(v:Votes)=>void}){
 const [error,set]=useState(false);
 const ctx=x.context;
 const why=[x.coil&&"Progressive contraction",x.higher&&"Rising closing lows",x.dry&&"Volume dry-up",x.held&&"Delivery quantity and share rising",x.reset&&"RSI 50–65",x.accelerating&&"5D acceleration above median"].filter(Boolean).join(" · ");
 return <details style={{gridColumn:"1 / -1",margin:0}}>
 <summary>{x.stage} · Quality {x.quality}/100 · {x.change1.toFixed(2)}% today {x.tight!==x.was_tight?(x.tight?" · Newly tightening":" · Contraction ended"):""} · Review</summary>
 <p>{why||"Limited supporting evidence"} · Reassess below the 5D low ₹{x.floor5.toFixed(2)}.</p>
 <label>My assessment <select value={votes[x.symbol]?.rating||choices[0]} onChange={e=>{
   const next={...votes,[x.symbol]:{rating:e.target.value,traits:traits(x)}};
   if(e.target.value===choices[0]) delete next[x.symbol];
   update(next);try{localStorage.setItem(key,JSON.stringify(next));set(false)}catch{set(true)}
 }}>{choices.map(v=><option key={v}>{v}</option>)}</select></label>
 <small>{error?"Temporary only":"Saved on this browser"} · Personal sort favours rated stocks and gives a smaller adjustment for three shared traits.</small>
 {ctx?.path&&<>
 <p>Daily closes · {ctx.dates[0]} to {ctx.dates.at(-1)} · shaded tight sessions · dashed rising support where present</p>
 <svg style={{width:"100%",maxWidth:640,display:"block"}} viewBox="0 0 460 110" role="img" aria-label="Annotated daily closing prices">
 {ctx.zones?.map(i=><rect key={i} x={5+i*10} y={5} width={10} height={95} fill="var(--mint)" opacity={.12}/>)}
 {ctx.line?.length===2&&<polyline points={ctx.line.map(([i,y])=>[10+i*10,y].join(",")).join(" ")} stroke="#daa53e" strokeDasharray="4 3" fill="none"/>}
 <polyline points={ctx.path.map((y,i)=>[10+i*10,y].join(",")).join(" ")} fill="none" stroke="var(--mint)" strokeWidth="2"/>
 {ctx.marks.map(([i,t,n])=><circle key={t} cx={10+i*10} cy={ctx.path[i]} r="4" fill={n.includes("Failed")||n.includes("Bearish")?"#ef6060":"#e4ae38"}><title>{t} · {n}</title></circle>)}
 </svg>
 {ctx.marks.slice(-5).reverse().map(([,t,n])=><small key={t}>{t} · {n}</small>)}
 {ctx.profile.map(line=><p key={line}>{line}</p>)}
 </>}
 </details>
}
