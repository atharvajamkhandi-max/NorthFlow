import type { Sector } from "./SectorViews";
import { useEffect, useState, useRef } from "react";
import { asset } from "./snapshot";
type Row = { symbol: string; sector: string; group: string };
export function Mood({
  alerts,
  sectors,
  inspect,
}: {
  alerts: () => void;
  sectors: Sector[];
  inspect: (name: string) => void;
}) {
  const [data, set] = useState<any>(),
    [query, search] = useState("");
  useEffect(() => {
    fetch(asset("mood.json"))
      .then((r) => r.json())
      .then(set)
      .catch(() => set(null));
  }, []);
  const frame = useRef<HTMLIFrameElement>(null);
  const [expanded, expand] = useState(false);
  const surface = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const change = () => expand(document.fullscreenElement === surface.current && !!surface.current);
    const esc = (e:KeyboardEvent) => { if(e.key==="Escape") expand(false) };
    document.addEventListener("fullscreenchange",change);
    document.addEventListener("keydown",esc);
    return () => {
      document.removeEventListener("fullscreenchange",change);
      document.removeEventListener("keydown",esc);
    };
  },[]);
  const [height, resize] = useState(680);
  const leaders = sectors.filter((s) => s.rank != null).slice(0, 4);
  useEffect(() => {
    function receive(e: MessageEvent) {
      if (e.source !== frame.current?.contentWindow) return;
      if (e.data?.type === "moodHeight" && Number.isFinite(e.data.height))
        resize(Math.max(300, Math.min(4000, e.data.height)));
      if (e.data?.type === "openSector" && Number.isInteger(e.data.index)) {
        const s = leaders[e.data.index];
        if (s) inspect(s.name);
      }
    }
    window.addEventListener("message", receive);
    return () => window.removeEventListener("message", receive);
  }, [sectors, inspect]);
  if (data === undefined) return <p>Loading market participation…</p>;
  if (!data) return <p>Market mood unavailable for this session.</p>;
  const { lookup, ...payload } = data;
  payload.leaders = leaders.map((s) => [
    s.name,
    s.change,
    s.score,
    s.points.map((p) => p.score).filter((n) => n != null),
  ]);
  if (query.trim()) {
    const matches = new Set(
      lookup
        .filter((r: Row) =>
          [r.symbol, r.sector, r.group]
            .join(" ")
            .toLowerCase()
            .includes(query.trim().toLowerCase()),
        )
        .map((r: Row) => JSON.stringify([r.sector, r.group])),
    );
    payload.tiles = payload.tiles.filter((r: Row) =>
      matches.has(JSON.stringify([r.sector, r.group])),
    );
  }
  const html =
    '<!doctype html><meta charset="utf-8"><style>\n*{box-sizing:border-box}html,body{background:#000;color-scheme:dark;scrollbar-color:#293431 #000}body{margin:0;--bg:#000000;--alt:#000000;--line:#303030;--ink:#f3f7fb;--soft:#abbccc;--g:#2ac594;--r:#ed6666;--a:#efb647;color:var(--ink);font:12px/1.35 "Segoe UI",sans-serif;font-variant-numeric:tabular-nums}\n.light{--bg:white;--alt:#f3f6fa;--line:#d9e1ea;--ink:#101c2e;--soft:#52637b;--g:#088366;--r:#c53e4b;--a:#a76800}\nmain,section,.grid{display:grid;gap:12px}section{grid-template-columns:repeat(4,minmax(0,1fr))}section:last-child{grid-template-columns:repeat(3,minmax(0,1fr))}\narticle{border:1px solid var(--line);background:linear-gradient(120deg,var(--bg),color-mix(in srgb,var(--alt) 48%,var(--bg)));padding:12px;border-radius:9px;min-width:0}\nh3{font-size:11px;margin:0 0 10px;text-transform:uppercase}small{display:block;color:var(--soft);font-size:11px}\n.flex,nav{display:flex;align-items:center;justify-content:space-between;gap:6px}.grid{grid-template-columns:1fr 1fr;gap:6px}\nstrong{font-size:18px;color:var(--g)}.red{color:var(--r)}.gold{color:var(--a)}\nnav{justify-content:start;flex-wrap:wrap;margin-bottom:10px}\nbutton,select,label{font:inherit;font-size:11px;background:var(--bg);border:1px solid var(--line);border-radius:5px;padding:4px 8px;color:var(--soft);cursor:pointer}\nbutton:hover,.on,label{background:color-mix(in srgb,var(--g) 14%,var(--bg));border-color:var(--g);color:var(--ink)}\nlabel{display:inline-block;color:var(--g);font-weight:bold}\n#map{display:flex;gap:5px;height:175px;overflow:auto;scrollbar-width:thin}\n.group{flex:1;min-width:96px;display:flex;flex-direction:column;background:var(--alt);padding:3px;border-radius:5px}\n.group b,.name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n.group b{font-size:10px;text-transform:uppercase;margin-bottom:3px}\n.tree{position:relative;flex:1}.tile{position:absolute;border-radius:4px;padding:5px;color:white;font:600 10px/1.25 "Segoe UI",sans-serif;overflow:hidden;cursor:default}\n.tile{container-type:size}.tile span{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;overflow-wrap:anywhere}.tile em{font-style:normal}@container (height < 39px){.tile span{-webkit-line-clamp:1}}@container (height < 26px){.tile span{display:none}}@container (width < 38px) or (height < 13px){.tile em,.tile span{display:none}}.tile:hover{outline:1px solid white;z-index:1;filter:brightness(1.16)}\n.track{height:6px;background:var(--line);border-radius:5px;overflow:hidden;margin:4px 0 12px;display:flex}i{background:var(--g);display:block}\n#matrix div{border-radius:6px;padding:7px;font-size:11px;overflow:hidden}#matrix div:nth-child(even){text-align:right}\n@media(prefers-reduced-motion:no-preference){i,.tile,svg{animation:enter .42s ease-out}path{animation:draw .65s ease-out}@keyframes enter{from{opacity:.2;transform:translateY(3px)}}@keyframes draw{from{stroke-dasharray:0 1000}}}\n@media(max-width:900px){section,section:last-child{grid-template-columns:repeat(2,minmax(0,1fr))}}\n@media(max-width:540px){section,section:last-child{grid-template-columns:1fr}}\nmain{grid-template-columns:minmax(0,1fr)}section,main>article,.flex>*,.grid>*{min-width:0}article{border-color:color-mix(in srgb,var(--ink) 14%,var(--bg));border-radius:14px;padding:16px}h3{font-size:12px;letter-spacing:.025em;color:var(--soft);margin-bottom:15px}#mood svg{max-width:100%}#map{height:235px}nav button{padding:7px 10px;border-radius:7px}@media(max-width:1200px){section{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:610px){section,section:last-child{grid-template-columns:minmax(0,1fr)}article{padding:13px}}</style><body class="THEME"><main>\n<section><article><h3>Market Mood Index</h3><div id="mood"></div></article><article><h3>Market Breadth & Participation</h3><div id="breadth"></div></article><article><h3>Market Condition Summary</h3><div id="brief"></div></article><article><h3>Leading sectors · v3.2</h3><div id="leaders"></div></article></section>\n<article><h3>Sector & Industry Heatmap \u2014 Indian Equity Universe</h3><nav id="controls"></nav><div id="map"></div></article>\n<section><article><h3>Sector Rotation Matrix (Flow States)</h3><div id="matrix" class="grid"></div></article><article><h3>Historical Breadth Trend (% of stocks &gt; 50 EMA)</h3><div id="trend"></div></article><article><h3>Market Setup & Breakout Intensity</h3><div id="setup"></div></article></section>\n</main><script>\nconst d=PAYLOAD,$=id=>document.getElementById(id),esc=s=>String(s).replaceAll(\'&\',\'&amp;\').replaceAll(\'<\',\'&lt;\'),pct=x=>x==null?\'\u2014\':x.toFixed(1)+\'%\',signed=x=>x==null?\'\u2014\':(x>0?\'+\':\'\')+x.toFixed(2)+\'%\',num=x=>x.toLocaleString(\'en-IN\');\nconst [br,vol,bounce,hi,lo]=d.counts,adv=100*d.up/(d.up+d.down||1),score=Math.round((adv+d.fast+d.slow)/3),state=score>=60?\'Bullish\':score<40?\'Bearish\':\'Mixed\',tone=score>=60?\'var(--g)\':score<40?\'var(--r)\':\'var(--a)\';\n$(\'mood\').innerHTML=`<div class="flex"><svg width="49%" viewBox="0 0 130 96"><path d="M9 72 A56 56 0 0 1 121 72" fill="none" stroke="var(--line)" stroke-width="10"/><path d="M9 72 A56 56 0 0 1 121 72" fill="none" stroke="${tone}" stroke-width="10" pathLength="100" stroke-dasharray="${score} 100" style="filter:drop-shadow(0 0 6px ${tone})"/><g fill="${tone}" text-anchor="middle" font-weight="bold"><text x="65" y="66" font-size="24">${score}%</text><text x="65" y="87" font-size="11">${state.toUpperCase()} MOOD</text></g></svg><div><strong>${pct(d.slow)}</strong><small>Above EMA 50</small><strong class="gold">${pct(d.fast)}</strong><small>Above EMA 20</small></div></div><small>\u25cf ${state} trend bias \u00b7 ${num(d.n)} stocks<br>\u25cf ${pct(adv)} advancing among movers</small>`;\n$(\'breadth\').innerHTML=`<div style="height:30px;display:flex;gap:2px;align-items:end">${d.bins.map((n,j)=>`<i title="${10-j}% bucket \u00b7 ${n}" style="flex:1;height:${100*n/Math.max(...d.bins,1)}%;background:${j<10?\'var(--g)\':j>10?\'var(--r)\':\'var(--soft)\'}"></i>`).join(\'\')}</div><div class="track" style="background:var(--r)"><i style="width:${adv}%"></i></div><div class="grid"><div><strong>${pct(d.slow)}</strong><small>Above EMA 50</small></div><div><strong>${num(d.up)}</strong> Rising<small>vs ${num(d.down)} falling</small></div><div><strong class="gold">${br}</strong><small>20D breakouts</small></div><div><strong>${hi}</strong> New highs<small>vs ${lo} 52W lows</small></div></div>`;\n$(\'brief\').innerHTML=`<label style="color:${tone};border-color:${tone}">${state.toUpperCase()} PARTICIPATION</label><small style="line-height:2;margin-top:6px">\u25cf ${pct(d.slow)} above the 50-day EMA<br>\u25cf ${vol} stocks above 2\u00d7 volume<br>\u25cf ${hi-lo} net 52-week highs<br>\u25cf ${bounce} EMA 20 rebounds</small>`;\nfunction graph(a,w,h,color,axis=false){\n if(a.length<2)return \'History pending\';\n const min=Math.min(...a)-.01,max=Math.max(...a)+.01,x=i=>i*(w-5)/(a.length-1),y=v=>h-4-(h-8)*(v-min)/(max-min),line=a.map((v,i)=>x(i)+\',\'+y(v)).join(\' \');\n return `<svg width="${w===52?52:\'100%\'}" viewBox="0 0 ${w} ${h}">${axis?[0,.5,1].map(t=>`<path d="M0 ${4+t*(h-8)}h${w}" stroke="var(--line)" stroke-dasharray="3 3"/><text x="2" y="${12+t*(h-16)}" fill="var(--soft)" font-size="10">${pct(max-(max-min)*t)}</text>`).join(\'\'):\'\'}<polygon points="0,${h} ${line} ${w-5},${h}" fill="${color}" opacity=".12"/><polyline points="${line}" stroke="${color}" fill="none" stroke-width="1.6"/><circle cx="${w-5}" cy="${y(a.at(-1))}" r="${axis?4:2}" fill="${color}"/></svg>`\n}\n$("leaders").innerHTML=d.leaders.map(([name,v,s,a],i)=>`<button class="flex" style="width:100%;text-align:left;margin-bottom:3px;border:none" onclick="parent.postMessage({type:&quot;openSector&quot;,index:${i}},&quot;*&quot;)"><div class="name" style="flex:1;white-space:normal;font-size:10px">${i+1}. ${esc(name)}<small>Strength ${s.toFixed(1)}/100</small></div><span style="color:var(--${v<0?"r":"g"})">${signed(v)}</span>${graph(a,52,24,"var(--g)")}</button>`).join("")||"Sector scores unavailable for this session";\n$(\'trend\').innerHTML=graph(d.trend,330,112,\'var(--g)\',true)+`<small class="flex">${d.dates.filter((_,i)=>i===d.dates.length-1||i%25===0&&i<d.dates.length-10).map(v=>\'<span>\'+v+\'</span>\').join(\'\')}</small>`;\n$(\'setup\').innerHTML=[\'20D breakouts\',\'Volume spikes (>2\u00d7)\',\'EMA 20 rebounds\'].map((s,i)=>`<div class="flex">${s}<b>${d.counts[i]} stocks</b></div><div class="track"><i style="width:${100*d.counts[i]/Math.max(br,vol,bounce,1)}%"></i></div>`).join(\'\')+`52W highs: ${hi}\u3000 Lows: ${lo}\u3000 Net: ${hi-lo}<div class="track" style="background:var(--r)"><i style="width:${100*hi/(hi+lo||1)}%"></i></div>`;\nlet period=\'1\',mode=0;\nconst phase=t=>t[5]>=0?(t[1]>=0?1:0):(t[1]>=0?3:2),names=[\'Accumulating\',\'Leading\',\'Lagging\',\'Improving\'],colors=[\'#169c99\',\'#16ab78\',\'#bf5058\',\'#c78d37\'];\n$(\'matrix\').innerHTML=names.map((n,i)=>`<div style="background:${colors[i]}26"><b style="color:${colors[i]}">${n.toUpperCase()}</b>${d.tiles.filter(t=>t[1]!=null&&t[5]!=null&&phase(t)===i).sort((a,b)=>b.count-a.count).slice(0,3).map(t=>\'<small class="name">\'+esc(t.group)+\'</small>\').join(\'\')}</div>`).join(\'\');\nfunction tree(a,x,y,w,h){\n if(a.length>1){\n const sum=b=>b.reduce((v,t)=>v+t.count,0);let k=1;\n while(k<a.length-1&&sum(a.slice(0,k))<sum(a)*.42)k++;\n const l=a.slice(0,k),r=a.slice(k),f=sum(l)/sum(a);\n return w>h*.85?tree(l,x,y,w*f,h)+tree(r,x+w*f,y,w*(1-f),h):tree(l,x,y,w,h*f)+tree(r,x,y+h*f,w,h*(1-f))\n }\n const t=a[0],v=mode===1?t.above_50ema*100:t[period],z=mode===1?(v-50)/10:v,txt=mode===2?(t[1]==null||t[5]==null?\'\u2014\':names[phase(t)]):mode===1?pct(v):signed(v);\n const bg=mode===2?colors[phase(t)]:`color-mix(in srgb,${z<0?\'#bf3946\':\'#0abe79\'} ${v==null?0:Math.min(95,Math.abs(z)*(period==="1"?36:14))}%,#304555)`;\n return `<div class="tile" style="left:${x}%;top:${y}%;width:calc(${w}% - 2px);height:calc(${h}% - 2px);background:${bg}" title="${esc(t.group).replaceAll(\'"\',\'&quot;\')} \u00b7 ${txt} \u00b7 ${t.count} stocks"><span>${esc(t.group)}</span><em>${txt}</em></div>`\n}\nfunction draw(){\n const previous=$(\'sector\')?.value||\'\';\n const groups=new Map();\n for(const t of d.tiles){if(!groups.has(t.sector))groups.set(t.sector,[]);groups.get(t.sector).push(t)}\n const size=a=>a.reduce((s,t)=>s+t.count,0);\n const list=[...groups].sort((a,b)=>size(b[1])-size(a[1]));\n $(\'controls\').innerHTML=[\'Heatmap Treemap\',\'Sector Breadth (>50 EMA)\',\'Sector Rotation Grid\'].map((n,i)=>`<button class="${mode===i?\'on\':\'\'}" onclick="mode=${i};draw()">${n}</button>`).join(\'\')+\'<span style="flex:1"></span>\'+[[\'1\',\'1D\'],[\'5\',\'5D\'],[\'21\',\'1M\'],[\'63\',\'3M\']].map(([v,n])=>`<button class="${period===v&&mode===0?\'on\':\'\'}" onclick="period=\'${v}\';mode=0;draw()">${n}</button>`).join(\'\')+`<select id="sector"><option value="">Universe \u00b7 ${num(size(d.tiles))} equities</option>${list.map(([n],i)=>`<option value="${i}">${esc(n)}</option>`).join(\'\')}</select>`;\n const show=()=>{$(\'map\').innerHTML=list.filter((_,i)=>!$(\'sector\').value||i===+$(\'sector\').value).map(([n,a])=>`<div class="group" style="flex:${Math.sqrt(size(a))} 0 150px"><b>${esc(n)}</b><div class="tree">${tree(a.sort((a,b)=>b.count-a.count),0,0,100,100)}</div></div>`).join(\'\')||\'No matches\'};\n $(\'sector\').value=previous;$(\'sector\').onchange=show;show()\n}\ndraw()\nnew ResizeObserver(()=>parent.postMessage({type:"moodHeight",height:Math.ceil(document.querySelector("main").getBoundingClientRect().height)+2},"*")).observe(document.querySelector("main"))\n</script>\n'
      .replaceAll("THEME", "dark")
      .replace("PAYLOAD", () =>
        JSON.stringify(payload).replaceAll("<", "\\u003c"),
      );
  return (
    <div ref={surface} className="moodSurface" style={expanded?{position:"fixed",inset:0,zIndex:9999,background:"#000",overflow:"auto",height:"100dvh"}:undefined}>
      <div className="tools">
        <input
          placeholder="Sector, industry or symbol"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        <button onClick={alerts}>Alerts</button>
        <a href={asset("market.pdf")} target="_blank" rel="noopener">
          Market report PDF
        </a>
        <button onClick={async()=>{
          if(expanded){
            if(document.fullscreenElement===surface.current && surface.current) await document.exitFullscreen();
            expand(false);
          } else {
            expand(true);
            try {await surface.current?.requestFullscreen()} catch { /* use viewport mode */ }
          }
        }}>
          {expanded?"Restore":"Full screen"}
        </button>
      </div>
      <iframe
        ref={frame}
        title="Market mood"
        sandbox="allow-scripts"
        style={{
          display: "block",
          width: "100%",
          height,
          border: 0,
          background: "#000",
        }}
        srcDoc={html}
      />
      <small>
        Search narrows the industry map. Overall breadth uses all scored stocks.
      </small>
    </div>
  );
}
