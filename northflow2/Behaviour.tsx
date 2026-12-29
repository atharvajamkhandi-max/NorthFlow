import {useState} from "react";
type Stats={count:number;squat:number|null;failure:number|null;reclaim:number|null;follow:number|null};
type Values=(number|null)[];
export type BehaviourData={day:string;market:string;breadth:number;efficiency:number;days:number[];start:string;sessions:number;
 recent:Stats;history:Stats;sectors:Record<string,[number,number|null][]>;
 rows:[string,string,string,Values,Values,Values,Values,Values][];current:[string,string,string,string][]};
const pct=(x:number|null)=>x==null?"—":x.toFixed(2)+"%";
export function Behaviour({data:d,n}:{data:BehaviourData;n:number}){
 const [window,w]=useState("Recent"),[kind,k]=useState(""),[label,l]=useState("All"),[name,pick]=useState("Second Strike");
 const a=window==="Recent"?d.recent:d.history;
 const scope=window+kind;
 const options=Array.from(new Set(d.rows.filter(r=>r[0]===scope).map(r=>r[1]))).sort();
 const key=options.includes(label)?label:options[0];
 const i=d.days.indexOf(n);
 const rows=d.rows.filter(r=>r[0]===scope&&r[1]===key).sort((a,b)=>Number(b[6][i]!>=20)-Number(a[6][i]!>=20)||(b[7][i]??-999)-(a[7][i]??-999));
 const sector=kind==="/sector"?d.sectors[key]?.[window==="Recent"?1:0]:undefined;
 const stocks=d.current.filter(([,s,t,x])=>x===name&&(!kind||({"/market":d.market,"/state":t,"/both":d.market+" / "+t,"/sector":s} as Record<string,string>)[kind]===key));
 return <>
 <strong>{d.day} · {d.market} · {d.breadth}% at or above SMA20 · 10D directionality {d.efficiency}</strong>
 <div className="tools">
 <select aria-label="Study window" value={window} onChange={e=>w(e.target.value)}><option value="Recent">Last 63 sessions</option><option value="History">Full history</option></select>
 <select aria-label="Compare conditions" value={kind} onChange={e=>{k(e.target.value);l("")}}><option value="">All conditions</option><option value="/market">Market</option><option value="/state">Sector strength</option><option value="/both">Market × sector strength</option><option value="/sector">Named sector</option></select>
 {kind&&<select aria-label="Condition" value={key} onChange={e=>l(e.target.value)}>{options.map(v=><option key={v}>{v}</option>)}</select>}</div>
 <p>Market-wide · {a.count} mature breakouts · {pct(a.squat)} below level next close · {pct(a.failure)} failed by day 3 · {pct(a.reclaim)} of failures reclaimed by day 10 · {pct(a.follow)} above breakout close on day 5</p>
 {sector&&<p>{key} · {sector[0]} mature breakouts · {pct(sector[1])} failed by day 3</p>}
 <small>Next open to session {n} close, less 0.30%. Difference vs original Priority top ten on matching dates. Fewer than 20 pairs appear last. Select a setup to review today’s matches.</small>
 <div className="watchTable"><table><thead><tr>{["Setup","Dates","Net","Positive","Paired dates","vs Priority (pp)"].map(s=><th key={s}>{s}</th>)}</tr></thead>
 <tbody>{rows.map(([, ,s,count,net,win,pairs,delta])=><tr key={s}><td><button className={s===name?"on":""} onClick={()=>pick(s)}>{s}</button></td><td>{count[i]}</td><td>{pct(net[i])}</td><td>{pct(win[i])}</td><td>{pairs[i]}</td><td>{delta[i]?.toFixed(2)??"—"}</td></tr>)}</tbody></table></div>
 <p>{name} · today ({stocks.length}) · {stocks.map(r=>r[0]).join(", ")||"No matches"}</p>
 <details><summary>Study method · {d.sessions} sessions from {d.start}</summary>
 <p>First close above the prior 20-day high with ≥1.5× average volume. Second Strike requires failure within three sessions on lower volume and cooling RSI, a pullback within 7% of the level and a firm first reclaim on renewed volume by day ten.</p>
 <p>Market-wide research ignores desk filters. Each date has equal weight. Current sector mappings, turnover estimates and overlapping observations limit inference. No minimum sample guarantees reliability. Breakout diagnostics require ten completed sessions.</p></details></>
}
