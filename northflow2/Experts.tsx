import {useState} from "react"
import type {Stock} from "./main"

type Signal={symbol:string;display:string;sector:string;expert:string;route:string;group:string}
type Result={model:string;market:string;h:number;days:number;filled:number;used:number;net:number;win:number|null}
export type Books={names:string[];day:string;forward:boolean;sessions:number;stats:Result[];rows:Signal[];top:string[];adaptive:string[];sector:string[];slots:Record<string,{source:string;limit:number;scale:number}>}
export function Experts({data,stocks,open}:{data:Books;stocks:Stock[];open:(s:Stock,list:Stock[])=>void}){
 const [mode,setMode]=useState("Adaptive Experts"),[h,setH]=useState("10"),[market,setMarket]=useState("All")
 const policy=data.slots[h]
 const adaptive=mode==="Adaptive Experts", expert=adaptive||mode==="Sector Experts"
 const symbols=expert?data.adaptive:mode==="Sector only"?data.sector:data.top
 const limited=mode==="Adaptive Switch"||(adaptive&&policy.source==="Switch")
 const size=limited?policy.limit:5
 const weight=adaptive&&policy.source==="V4.4"?policy.scale*20:20
 const list=symbols.flatMap(k=>stocks.filter(s=>s.symbol===k))
 const stats=data.stats.filter(s=>s.h===Number(h)&&s.market===market)
 return <section>
  <div style={{display:"flex",gap:14,alignItems:"center",flexWrap:"wrap",marginTop:12}}>
   <label>Ranking <select value={mode} onChange={e=>setMode(e.target.value)}>{data.names.map(k=><option key={k}>{k}</option>)}</select></label>
   <label>Sessions <select value={h} onChange={e=>setH(e.target.value)}>{Object.keys(data.slots).map(k=><option key={k}>{k}</option>)}</select></label>
   <strong>{weight>0?size:0}/5 active · {100-size*weight}% cash</strong>
  </div>
  <p>{adaptive?"Exposure from "+policy.source+" · ":""}{data.forward?"Frozen":"Retrospective snapshot"} · {data.sessions} forward sessions</p>
  <div style={{overflowX:"auto"}}><table><thead><tr>{["Rank","Symbol","Weight","Sector","Peer group","Expert","Stock rule"].map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>
   {symbols.map((k,i)=>{const r=data.rows.find(a=>a.symbol===k)!, s=list.find(a=>a.symbol===k)
   return <tr key={k}><td>{i+1}</td><td>{s?<button onClick={()=>open(s,list)}>{k}</button>:k}</td><td>{i<size&&weight?weight+"%":"Cash"}</td><td>{r.display||"Unclassified"}</td><td>{r.group}</td><td>{expert?r.expert:"—"}</td><td>{expert?r.route:mode==="Sector only"?"Sector tilt":"Hybrid"}</td></tr>})}
  </tbody></table></div>
  <p>Switch sizes the Hybrid list. Adaptive Experts sizes the Sector Experts list. Zero-weight names stay visible for comparison.</p>
  <h4>Forward performance · five slots</h4>
  <label>Market at signal <select value={market} onChange={e=>setMarket(e.target.value)}>{[...new Set(["All",...data.stats.map(r=>r.market)])].map(k=><option key={k}>{k}</option>)}</select></label>
  {stats.length?<div style={{overflowX:"auto"}}><table><thead><tr>{["Ranking","Days","Fills","Used %","Win %","Net %"].map(k=><th key={k}>{k}</th>)}</tr></thead>
   <tbody>{stats.map(r=><tr key={r.model}><td>{r.model}</td><td>{r.days}</td><td>{r.filled}</td><td>{r.used}</td><td>{r.win??"—"}</td><td>{r.net}</td></tr>)}</tbody></table></div>:<p>No mature forward baskets for this selection.</p>}
  <small>Net per basket after 0.60% cost on filled capital. Cash earns zero. Overlapping starts. Current sector mapping and raw daily bars differ from the research archive.</small>
 </section>
}
