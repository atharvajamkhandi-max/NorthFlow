import { useRef, useState } from "react";
import "./cap.css";

export type Bounds = [number, number | null] | null;
const fmt = (x:number) => x.toLocaleString("en-IN");
const scale = [0,500,1000,5000,10000,25000,50000,100000,250000,500000,1000000,2500000];
const end = scale.length * 100;
function position(x:number) {
  const i = scale.findIndex(v => v >= x);
  if (i < 0) return Math.min(end-1,1100+Math.round((x-2500000)/25000));
  if (!i) return 0;
  return Math.round(100*(i-1+(x-scale[i-1])/(scale[i]-scale[i-1])));
}
function amount(p:number) {
  if (p === end) return "";
  const i = Math.floor(p/100), a = scale[i];
  return String(Math.round(a+((scale[i+1] ?? 5000000)-a)*(p%100)/100));
}

export function CapRange({value,onChange}:{value:Bounds,onChange:(v:Bounds)=>void}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [lo,L] = useState("0"), [hi,H] = useState("");
  const a = position(+lo), b = hi ? position(+hi) : end;
  const label = !value ? "All market caps" : (value[1] == null ? "≥ ₹"+fmt(value[0]) : "₹"+fmt(value[0])+"–"+fmt(value[1]))+" Cr";
  function save(v:Bounds) { ref.current?.close(); onChange(v); }
  return <>
    <button type="button" aria-label={"Market cap · "+label} aria-haspopup="dialog" onClick={()=>{
      L(String(value?.[0] ?? 0)); H(String(value?.[1] ?? "")); ref.current?.showModal();
    }}>{label} ▾</button>
    <dialog ref={ref} className="capBox" aria-label="Market cap range">
      <form onSubmit={e=>{e.preventDefault();save(hi || +lo ? [+lo,hi ? +hi : null] : null)}}>
        <strong>Market cap · ₹ crore</strong>
        <div className="capFields">
          <label>Minimum<input type="number" min="0" step="any" value={lo} onChange={e=>L(e.target.value)}/></label>
          <label>Maximum<input type="number" min={Math.max(0,+lo)} step="any" placeholder="No limit" value={hi} onChange={e=>H(e.target.value)}/></label>
        </div>
        <div className="capTrack">
          <span style={{left:a/end*100+"%",right:100-b/end*100+"%"}}/>
          <input type="range" aria-label="Lower cap" aria-valuetext={lo+" crore"} max={end} value={a} style={{zIndex:a===b && a>end/2 ? 2 : 1}} onChange={e=>L(String(Math.min(hi ? +hi : Infinity,+amount(Math.min(end-1,+e.target.value)))))}/>
          <input type="range" aria-label="Upper cap" aria-valuetext={hi ? hi+" crore":"Unlimited"} max={end} value={b} onChange={e=>H(+e.target.value===end ? "" : String(Math.max(+lo,+amount(+e.target.value))))}/>
        </div>
        <small>Inclusive range · Leave maximum blank for no limit</small>
        <div className="capPresets">{[500,1000,5000,10000,50000,100000].map(n=><button key={n} type="button" onClick={()=>{L(String(n));H("")}}>{fmt(n)}+</button>)}</div>
        <div className="capActions"><button type="button" onClick={()=>save(null)}>Clear</button><button type="button" onClick={()=>ref.current?.close()}>Cancel</button><button type="submit">Apply</button></div>
      </form>
    </dialog>
  </>;
}
