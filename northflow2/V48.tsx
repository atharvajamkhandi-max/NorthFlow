import {useState} from "react";
import type {Stock} from "./main";
type Row={symbol:string;sector:string|null;reason:string;close:number;RSI:number|null;[key:string]:unknown};
export type Feed48={day:string;models:string[];days:number[];sessions:number;rows:Row[];stats:Record<string,Record<string,{days:number;ranks:Record<string,number[]>}>>};
const targets=[3,5,10,15,20,30,40];
export function V48({data,day,stocks,open}:{data?:Feed48|null;day:string;stocks:Stock[];open:(s:Stock,list:Stock[])=>void}){
 const [mode,M]=useState('Balanced'),[size,N]=useState(15),[h,H]=useState(10),[target,T]=useState(10),[sector,S]=useState(''),[reason,R]=useState('');
 const ok=data?.day===day?data:null;
 const rows=ok?.rows||[], n=Math.min(size,rows.length);
 const picks=rows.filter(x=>(!sector||sector===(x.sector||'Unclassified'))&&(!reason||x.reason===reason)).sort((x,y)=>Number(x[mode])-Number(y[mode])).slice(0,n);
 const perf=ok?.stats[h];
 function select(label:string,value:string|number,options:(string|number)[],change:(s:string)=>void){
 return <label style={{display:'grid',gap:4}}>{label}<select value={value} onChange={e=>change(e.target.value)}>{options.map(x=><option key={x} value={x}>{x||'All'}</option>)}</select></label>}
 return <details style={{border:'1px solid var(--edge)',padding:14,borderRadius:10,margin:'12px 0'}}>
 <summary style={{cursor:'pointer',fontWeight:650}}>V4.8 · Setup shortlist &amp; forward performance</summary>
 {!ok?<p>No V4.8 snapshot for this session.</p>:<>
 <p>Research preview · {day} · Independent of desk filters · {ok.sessions} session snapshots</p>
 <div style={{display:'flex',gap:12,flexWrap:'wrap'}}>
 {select('Ranking',mode,ok.models,M)}
 {select('List size',n,rows.map((_,i)=>i+1),x=>N(+x))}
 {select('Sector',sector,['',...Array.from(new Set(rows.map(x=>x.sector||'Unclassified'))).sort()],S)}
 {select('Setup',reason,['',...Array.from(new Set(rows.map(x=>x.reason))).sort()],R)}
 </div>
 <p>Balanced combines momentum and retention. Pulse favours early moves, Sustain favours moves that hold, and Quality favours return estimates. Compare with Hybrid and V4.7.</p>
 <div style={{overflow:'auto',maxHeight:430}}><table><thead><tr>{['Rank','Stock','Sector','Setup','Close','RSI'].map(x=><th key={x}>{x}</th>)}</tr></thead>
 <tbody>{picks.map(x=>{const s=stocks.find(v=>v.symbol===x.symbol);return <tr key={x.symbol}><td>{Number(x[mode])}</td><td>{s?<button onClick={()=>open(s,picks.flatMap(p=>stocks.filter(v=>v.symbol===p.symbol)))}>{x.symbol}</button>:x.symbol}</td><td>{x.sector||'Unclassified'}</td><td>{x.reason}</td><td>{x.close.toFixed(2)}</td><td>{x.RSI?.toFixed(1)??'—'}</td></tr>})}</tbody></table></div>
 {!picks.length&&<p>No matching setups.</p>}
 <h3>Forward comparison</h3><div style={{display:'flex',gap:12}}>{select('Review after sessions',h,ok.days,x=>H(+x))}{select('Upside touched (%)',target,targets,x=>T(+x))}</div>
 <p>Unfiltered top {n} per model · next open to session {h} close · 0.60% cost · gross high touches. Targets are historical checks. Changing the horizon does not rerank stocks.</p>
 {perf?<div style={{overflow:'auto'}}><table><thead><tr>{['Model','Starts','Priced','Missing','Mean net','Win','Touch'].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>
 {Object.entries(perf).map(([key,r])=>{const sums=Array.from({length:11},(_,j)=>Object.entries(r.ranks).reduce((a,[rank,v])=>a+(+rank<=n?v[j]:0),0));const [total,count,ret,wins,...hits]=sums;const pct=(v:number)=>count?(v/count).toFixed(2)+'%':'—';return <tr key={key}><td>{key}</td><td>{r.days}</td><td>{count}</td><td>{total-count}</td><td>{pct(ret)}</td><td>{pct(100*wins)}</td><td>{pct(100*hits[targets.indexOf(target)])}</td></tr>})}</tbody></table></div>:<p>Waiting for {h} completed trading sessions. No mature results yet.</p>}
 <small>Research only. Raw daily prices, current classifications and turnover estimates can differ from historical research. Missing or flagged paths are excluded. Repeated picks overlap.</small></>}
 </details>
}

