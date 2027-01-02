import {Experts,type Books} from "./Experts"
import {useState} from "react"
import type {Stock} from "./main"

type Row={symbol:string;sector:string|null;close:number;r14:number|null;tags:string[];phase:string;entry:string;warning:boolean;reason:string;"V4.8":number;"V5.3":number}
type Stat={h:number;model:string;setup:string;market:string;slots:number;filled:number;net:number;used:number;win:number|null}
export type Experiment={experts?:Books;day:string;rows:Row[];sessions:number;market:string;exposure:number;history:number;days:number[];stats:Stat[];forward:boolean}
export function Experimental({data:d,day,stocks,open}:{data?:Experiment|null;day:string;stocks:Stock[];open:(s:Stock,list:Stock[])=>void}){
 const [view,V]=useState("Shortlist"),[rank,R]=useState("V5.3"),[tag,T]=useState("All"),[count,N]=useState("15"),[market,M]=useState("All"),[h,H]=useState("10")
 const rows=d?.rows||[], stats=d?.stats||[]
 const picks=rows.filter(r=>tag==="All"||r.tags.includes(tag)).sort((a,b)=>rank==="V5.3"?a["V5.3"]-b["V5.3"]:a["V4.8"]-b["V4.8"]).slice(0,+count)
 const list=picks.flatMap(r=>stocks.filter(s=>s.symbol===r.symbol))
 const results=stats.filter(r=>r.h===+h&&r.setup===tag&&r.market===market)
 function filter(name:string,val:string,opts:string[],change:(s:string)=>void){return <label>{name} <select value={val} onChange={e=>change(e.target.value)}>{[...new Set(opts)].map(o=><option key={o}>{o}</option>)}</select></label>}
 return <details style={{border:"1px solid var(--edge)",borderRadius:10,padding:14,margin:"12px 0",background:"#000",color:"#eee"}}>
 <summary style={{cursor:"pointer",fontWeight:650}}>North Flow Experimental · {d?.day===day?d.market:"Research"}</summary>
 {!d||d.day!==day?<p>No experimental snapshot for this date.</p>:<>
 <p>{day} · {d.forward?"Frozen":"Launch / retrospective"} · {d.sessions} forward sessions · V5.5 basket size {d.exposure*100}% · History {d.history}/63</p>
 <div style={{display:"flex",gap:12,flexWrap:"wrap"}}>
 {filter("View",view,["Shortlist","V4.6 experts","Performance"],V)}
 </div>
 {view==="V4.6 experts"?(d.experts?<Experts data={d.experts} stocks={stocks} open={open}/>:<p>No expert snapshot for this session.</p>):<>
 <div style={{display:"flex",gap:12,flexWrap:"wrap",marginTop:10}}>
 {filter("Setup",tag,["All",...rows.flatMap(r=>r.tags),...stats.map(s=>s.setup)],T)}
 {view==="Shortlist"?<>{filter("Rank by",rank,["V5.3","V4.8"],R)}{filter("Show",count,["5","10","15","20","30","60"],N)}</>:<>{filter("Market",market,["All",...stats.map(r=>r.market)],M)}{filter("Sessions",h,d.days.map(String),H)}</>}
 </div>
 <div style={{overflow:"auto",maxHeight:490}}>
 {view==="Shortlist"?<table><thead><tr>{["Symbol","V5.3","V4.8","Setup","Stage","RSI 14","V5.4 risk","V5.5 entry","Sector"].map(t=><th key={t}>{t}</th>)}</tr></thead><tbody>
 {picks.map(r=>{const s=list.find(a=>a.symbol===r.symbol);return <tr key={r.symbol}><td>{s?<button onClick={()=>open(s,list)}>{r.symbol}</button>:r.symbol}</td><td>{r["V5.3"]}</td><td>{r["V4.8"]}</td><td>{r.tags[0]==="Other"?r.reason:r.tags.join(" · ")}</td><td>{r.phase}</td><td>{r.r14?.toFixed(1)??"—"}</td><td style={{color:r.warning?"#ffc359":undefined}}>{r.warning?"Review":"—"}</td><td>{r.entry}</td><td>{r.sector}</td></tr>})}</tbody></table>:
 results.length?<table><thead><tr>{["Model","Slots","Filled","Used %","Win %","Net %"].map(t=><th key={t}>{t}</th>)}</tr></thead><tbody>{results.map(r=><tr key={r.model}><td>{r.model}</td><td>{r.slots}</td><td>{r.filled}</td><td>{r.used}</td><td>{r.win??"—"}</td><td>{r.net}</td></tr>)}</tbody></table>:<p>No mature forward results for this selection.</p>}
 </div>
 <details><summary>How to read this experiment</summary>
 <p>V5.3 ranks the original pool. V4.8 is the momentum comparison. Other uses the original reason. Review flags the bottom quarter of V5.4 scores. V5.5 waits up to three closes for a green pullback near signal close, reclaim above signal high or a failed and recovered five-day pivot (Strike). Enter next open after confirmation. Open uses the first open.</p>
 <p>Fixed top 15 per ranking before filters. Warning halves flagged slots. Timing tests entries alone. Exposure sizes immediate entries. V5.5 combines timing and size. Weak falling breadth and negative 63-basket history each cut 25 points. Net per selected slot after 0.60% cost, unfilled cash at zero. Win uses priced fills. Overlapping starts and setups. Frozen research uses current classifications, listing dates and unadjusted bars. Publication timing and actual fills require verification.</p></details></>}</>}
 </details>
}
