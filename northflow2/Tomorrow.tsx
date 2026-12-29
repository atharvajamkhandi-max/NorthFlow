import {Evidence, readVotes, personal} from "./Evidence";
import { WatchStats, type Tracking } from "./WatchStats";
import {useState, type ReactNode} from "react";

export type Candidate = {
  context?:{profile:string[];path:number[];line?:number[][];zones?:number[];dates:string[];marks:[number,string,string][]};
  quality:number;prime:boolean;early:boolean;quiet:boolean;catchup:boolean;stage:string;regime:string;
  change1:number;floor5:number;coil:boolean;higher:boolean;dry:boolean;held:boolean;reset:boolean;accelerating:boolean;was_tight:boolean;
  symbol:string; priority:boolean; near:boolean; lag:boolean; surge:boolean;
  qualified:boolean; tight:boolean; firm:boolean; gap:number; move:number;
  peer:number|null; breadth:number|null; peers:number|null; leaders:string;
  qty:number|null; typical:number|null; multiple:number|null; observations:number;
  delivery_pct:number|null; points:number;
};
const labels={priority:"Priority",prime:"Prime",early:"Early development",quiet:"Quiet accumulation",catchup:"Sector catch-up",near:"Near breakout",lag:"Peers ahead",surge:"Delivery"};
const qty=(n:number)=>n.toLocaleString("en-IN",{maximumFractionDigits:1});
const pct=(n:number)=>(n>0?"+":"")+n.toFixed(1)+"%";
export function Tomorrow<T extends {symbol:string;industry:string;close:number|null}>(
 {tracking,data,rows,day,open,pin}:{tracking?:Tracking;data?:Candidate[]|null;rows:T[];day:string;open:(s:T)=>void;pin:(s:T)=>ReactNode}){
 const [votes,update]=useState(readVotes);
 const [sort,order]=useState("Default");
 const [stage,filter]=useState("All stages");
 const [stats,showStats]=useState(false);
 const [group,set]=useState<keyof typeof labels>("priority");
 const [limit,show]=useState(6);
 const bySymbol=new Map(rows.map(s=>[s.symbol,s]));
 const visible=data?.filter(x=>bySymbol.has(x.symbol))??[];
 const list=visible.filter(x=>x[group]&&(stage==="All stages"||x.stage===stage));
 if(group==="surge") list.sort((a,b)=>b.multiple!-a.multiple!);
 if(sort!=="Default"||["prime","early","quiet","catchup"].includes(group)) list.sort((a,b)=>
   (sort==="Personal"?personal(b,votes)-personal(a,votes):0)||b.quality-a.quality);
 return <details className="tomorrow">
 <summary>Tomorrow’s watchlist <small>{data ? visible.filter(x=>x.priority).length+" priority · "+visible.filter(x=>x.surge).length+" delivery": "Unavailable for this session"}</small></summary>
 {data ? <>
 <small>Next trading session · Based on {day} close · Current filters apply</small>
 <div className="tools">{(Object.keys(labels) as (keyof typeof labels)[]).map(k=>
 <button key={k} aria-pressed={!stats && group===k} className={!stats && group===k?"on":""} onClick={()=>{showStats(false);set(k);show(6)}}>{labels[k]} · {visible.filter(x=>x[k]).length}</button>)}<button aria-pressed={stats} className={stats?"on":""} onClick={()=>showStats(true)}>Performance</button></div>
 {stats ? <WatchStats tracking={tracking} day={day}/> : <>
 <div className="tools">
 <select aria-label="Setup stage" value={stage} onChange={e=>filter(e.target.value)}>{["All stages","Developing","Tightening","Ready","Triggered","Extended","Failed"].map(v=><option key={v}>{v}</option>)}</select>
 <select aria-label="Watchlist order" value={sort} onChange={e=>order(e.target.value)}>{["Default","Quality","Personal"].map(v=><option key={v}>{v}</option>)}</select>
 <small>{list.length} shown by filters · Liquid breadth {visible[0]?.regime||"unavailable"}</small></div>
 <small>Experimental quality, not probability · Delivery is a participation proxy, buying intent unknown.</small>
 <small>{group==="surge"?"Delivered shares ≥1.5× the prior median. Higher delivery can accompany selling.":group==="lag"?"Five-session moves versus other liquid stocks in the same industry. Lagging stocks can stay weak.":"Review for follow-through at the next open. A watch flag is not a trade signal."}</small>
 {!list.length&&<p>No matches for this view and session.</p>}
 {list.slice(0,limit).map(x=>{
 const s=bySymbol.get(x.symbol)!;
 return <article key={x.symbol}>
 <div><button onClick={e=>{e.currentTarget.closest("details")?.removeAttribute("open");open(s)}}>{s.symbol}</button> ₹{qty(s.close!)} {pin(s)} <small>{s.industry}</small></div>
 <div><b>{x.gap<0?(-x.gap).toFixed(2)+"% above":x.gap.toFixed(2)+"% below"} prior 20D high</b>
 {x.qualified?" · Setup qualified":""}{x.tight?" · Range tightening":""}{!x.firm?" · Weak close":""}
 <small>5D {pct(x.move)}{x.peer!=null?" · "+x.peers+" peers "+pct(x.peer)+" · "+Math.round(x.breadth!)+"% rising":" · Too few peers"}{x.lag?" · "+x.leaders:""}</small></div>
 <div>{x.qty==null?"Delivery unavailable":<><b className={x.surge?"green":""}>{x.multiple==null?"No baseline":x.multiple.toFixed(2)+"×"}</b> · {qty(x.qty)} delivered
 <small>{x.delivery_pct?.toFixed(1)}% of volume · {x.typical!=null?"Median "+qty(x.typical):"Insufficient history"} ({x.observations}/20)</small></>}</div>
 {x.quality!=null&&<Evidence x={x} votes={votes} update={update}/>}
 </article>})}
 {limit<list.length&&<button onClick={()=>show(limit+12)}>Show more</button>}
 <details><summary>How stocks qualify</summary>
 <p>Prime requires 65+ quality, a firm close and orderly price structure. Early development tracks rising closing lows with compression. Quiet accumulation checks three sessions of delivered quantity and share against at least six of the previous seven. Sector catch-up adds a firm close and acceleration or delivery support to peer lag.</p>
 <p>Quality points · structure 25, pattern 20, peers 15, volume 15, short-history RSI 10, delivery 10 and acceleration 5. Erratic moves and failed or extended moves lose points. Original Priority stays independent.</p>
 <p>Seven-session averages above ₹1 Cr and at least 40,000 shares. Near breakout requires a close within 4% of the prior high, above or at the 20-day average and in the upper half of the daily range. Peers ahead requires 3+ peers, 60% rising, average gain ≥2% and a lead of ≥2 points. Peer returns are capped at ±10% for the average.</p>
 <p>Priority combines price readiness with an existing setup, tighter ranges, peer strength or delivery. Rank weights are 3 each for proximity and peer lag, 2 each for a qualified setup and high delivery, 1 each for tightening and a firm close. Delivery uses at least 12 of 20 prior sessions. No ownership or buying intent is inferred.</p></details></> }
 </>:<p>This snapshot has no next-session results. Try the latest close.</p>}
 </details>
}
