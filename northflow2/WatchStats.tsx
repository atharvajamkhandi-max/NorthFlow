import {Behaviour,type BehaviourData} from "./Behaviour";
import {useState} from "react";
type Metric={n:number;dates:number;net:number;win:number;median:number;loss:number};
type Group={name:string;total:number;results:Record<string,Metric|null>};
type PickRow={symbol:string;pattern:string;rank:number;trial:boolean}&Partial<Record<`net${number}`,number|null>>;
type Report={start:string;day:string;sessions:number;groups:Group[];recent?:{day:string;picks:PickRow[]}[];weights?:Record<string,number>};
export type Tracking={behaviour?:BehaviourData;early?:Report;live?:Report;replay?:Report};
const percent=(x:number|null|undefined)=>x==null?"—":x.toFixed(2)+"%";

export function WatchStats({tracking,day}:{tracking?:Tracking;day:string}){
 const [mode,select]=useState<"behaviour"|"early"|"live"|"replay">("live");
 const [n,horizon]=useState(5);
 const [date,change]=useState("");
 const report=mode==="behaviour"?undefined:tracking?.[mode];
 const batch=report?.recent?.find(x=>x.day===date)??report?.recent?.[0];
 const m=report?.groups.find(g=>g.name==="Priority")?.results[n];
 return <section className="watchStats">
 <div className="tools">
 {(["live","replay","early","behaviour"] as const).map(k=><button key={k} className={k===mode?"on":""} onClick={()=>select(k)}>{k==="behaviour"?"Market behaviour":k==="live"?"Saved lists":k==="early"?"Early setup replay":"Historical replay"}</button>)}
 <select value={n} aria-label="Holding sessions" onChange={e=>horizon(Number(e.target.value))}>{[1,3,5,10,20].map(k=><option value={k} key={k}>{k} session{k===1?"":"s"}</option>)}</select>
 </div>
 {mode==="behaviour"&&tracking?.behaviour?.day===day?<Behaviour data={tracking.behaviour} n={n}/>:!report?<p>Performance unavailable for this snapshot.</p>:<>
 <small>Full watchlist · {report.start} to {report.day} · {report.sessions} lists · Desk filters do not apply</small>
 {mode!=="live"?<p>Reconstructed with current classifications and turnover estimates where missing. Delivery history is partial. These lists were not published at the time.</p>:<>
 {report.day<day&&<p>Tracking last updated {report.day}.</p>}
 <p>{Object.keys(report.weights??{}).length?"Trial ranking uses earlier five-session results.":"Trial uses original points until a factor has 40 completed comparison dates."} Priority stays unchanged.</p></>}
 <strong>{m?`Priority · ${percent(m.net)} average net · ${m.win.toFixed(1)}% positive · ${m.dates} dates`:"Waiting for completed, tradable outcomes"}</strong>
 <div className="watchTable"><table><thead><tr>{["Group","Graded / listed","Dates","Avg net","Positive","Median"].map(t=><th key={t}>{t}</th>)}</tr></thead>
 <tbody>{report.groups.map(g=>{const z=g.results[n];return <tr key={g.name}><td>{g.name}</td><td>{z?.n??0} / {g.total}</td><td>{z?.dates??0}</td><td>{percent(z?.net)}</td><td>{percent(z?.win)}</td><td>{percent(z?.median)}</td></tr>})}</tbody></table></div>
 <small>Next open to session {n} close, less 0.30% assumed costs. Avg net and positive rate weight dates equally. Median uses all graded rows. Groups overlap. Pending, late and unavailable returns are excluded.</small>
 {batch&&<>
 <div className="tools">Priority by list date<select aria-label="List date" value={batch.day} onChange={e=>change(e.target.value)}>{report.recent?.map(x=><option key={x.day}>{x.day}</option>)}</select></div>
 <div className="watchTable"><table><thead><tr><th>Rank</th><th>Stock</th><th>Setup</th><th>Trial top 10</th><th>Net</th></tr></thead>
 <tbody>{batch.picks.map(x=><tr key={x.symbol}><td>{x.rank}</td><td>{x.symbol}</td><td>{x.pattern||"Watchlist only"}</td><td>{x.trial?"Yes":"—"}</td><td>{percent(x[`net${n}`])}</td></tr>)}</tbody></table></div></>}
 </>}
 </section>
}
