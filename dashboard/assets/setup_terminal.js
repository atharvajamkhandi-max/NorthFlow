const $=id=>document.getElementById(id),data=JSON.parse($("payload").textContent);
const esc=s=>String(s??"—").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
const fmt=n=>Number.isFinite(n)?n.toFixed(2):"—",color=k=>getComputedStyle(document.body).getPropertyValue("--"+k).trim();
const patterns=r=>r.pattern.split(" + "),all=[...new Set(data.rows.flatMap(patterns))];
let active="",rows=[],pos=0,chart;
const counts=k=>data.rows.filter(r=>patterns(r).includes(k)).length;
all.sort((a,b)=>counts(b)-counts(a));
function button(text,fn,cls=""){
 const b=document.createElement("button");b.textContent=text;b.onclick=fn;b.className=cls;return b;
}
const patternIcons={
 "":"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
 "Hidden Spring":"M2 10l5 5 4-4 4 8 7-15 M15 4h7v7 M2 19h7",
 "Third-Touch Launch":"M2 17l4-8 4 6 4-8 4 6 4-10 M2 21l18-8",
 "Tight flag":"M5 22V3l15 4-15 5",
 "Base-to-Boost":"M2 18h10L22 5 M14 5h8v8 M3 14h6",
 "EMA 21 pullback":"M2 19Q9 18 12 11T22 4 M3 6l7 7 4-4 3 3 5-6",
 "RSI cooldown":"M2 12h5l3-8 4 16 3-8h5",
 "Tappa Continuation":"M2 19l7-9 4 5 9-11 M15 4h7v7",
 "Coil Release":"M2 5l13 6-13 7 M2 12h19 M17 8l4 4-4 4",
 "North Reset":"M4 10a8 8 0 1 1 1 7 M4 4v6h6 M12 16V8l-3 3 M12 8l3 3"
};
function patternChip(name){
 const chip=button("",()=>filter(name===active?"":name));
 chip.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+(patternIcons[name]||patternIcons["Tappa Continuation"])+'"/></svg>';
 chip.append(name||"Total setups");
 const badge=document.createElement("span");
 badge.textContent=name?counts(name):data.rows.length;
 chip.append(badge);
 chip.dataset.pattern=name;
 return chip;
}
$("chips").replaceChildren(...["",...all].map(patternChip));
function filter(k=active){
 active=k;const sort=$("sort").value;
 rows=data.rows.filter(r=>(!k||patterns(r).includes(k))&&(!$("state").value||r.state===$("state").value)&&r.rank_score>=+$("score").value&&(!$("multi").checked||patterns(r).length>1));
 rows.sort((a,b)=>sort==="symbol"?a.symbol.localeCompare(b.symbol):b[sort]-a[sort]);
 if(!k)rows.sort((a,b)=>all.indexOf(patterns(a)[0])-all.indexOf(patterns(b)[0]));
 for(const chip of $("chips").children){
   const pressed=chip.dataset.pattern===k;
   chip.classList.toggle("on",pressed);
   chip.setAttribute("aria-pressed",String(pressed));
 }
 $("summary").textContent=data.rows.length+" total setups · "+data.rows.filter(r=>r.state==="Reclaim").length+" reclaiming · "+data.rows.filter(r=>r.state==="Forming").length+" forming";
 $("heading").textContent="Pattern Radar Grid ("+rows.length+" setups) · ↑ ↓ to navigate";
 select(0,false)
}
function spark(r){
 const v=(data.bars[r.symbol]||[]).slice(-24).map(b=>b[4]),min=Math.min(...v),spread=Math.max(...v)-min||1;
 return `<svg viewBox="0 0 70 30"><polyline stroke="${color(v.at(-1)>=v[0]?"up":"gold")}" stroke-width="1.6" fill="none" points="${v.map((n,i)=>i*3+","+(28-25*(n-min)/spread)).join(" ")}"/></svg>`
}
function select(i,focus=true){
 const list=$("list"),pages=$("pages"),right=$("identity").parentElement;
 list.replaceChildren();pages.replaceChildren();right.hidden=!rows.length;right.style.display=rows.length?"flex":"none";
 if(!rows.length){list.textContent="No matches. Adjust the conditions above.";return}
 pos=Math.min(rows.length-1,Math.max(0,i));
 let start=pos-pos%6,last="",current;
 rows.slice(start,start+6).forEach((r,j)=>{
   const key=active||patterns(r)[0];
   if(last!==key){
     const h=button(key,()=>filter(key),"group");
     h.innerHTML+=`<small>${rows.filter(x=>patterns(x).includes(key)).length} setups</small>`;
     list.append(h);last=key
   }
   const b=button("",()=>select(start+j),"pick"+(pos===start+j?" on":""));
   b.title=r.company_name+" · "+r.pattern;
   b.innerHTML=`<small>#${start+j+1}</small><span><b>${esc(r.symbol)}</b><small>${esc(r.company_name)}</small></span><span>${fmt(r.rank_score)}<i><u style="width:${r.rank_score}%"></u></i></span><span class="tag" style="color:var(--${r.state==="Reclaim"?"up":"gold"})">${esc(r.state)}</span><span><small>RSI</small>${fmt(r.rsi14)}</span><span><small>Vol</small>${fmt(r.volume_ratio)}×</span>${spark(r)}`;
   b.setAttribute("aria-pressed",pos===start+j);if(pos===start+j)current=b;
   list.append(b)
 });
 const page=start/6+1,total=Math.ceil(rows.length/6);
 pages.append("Showing "+(start+1)+"–"+Math.min(start+6,rows.length)+" of "+rows.length,button("‹",()=>select(start-6)),page+" / "+total,button("›",()=>select(start+6)));
 pages.firstElementChild.disabled=page===1;pages.lastElementChild.disabled=page===total;
 if(focus)current.focus({preventScroll:true});
 if(current.offsetTop+current.offsetHeight>list.offsetTop+list.clientHeight||current.offsetTop<list.offsetTop)list.scrollTop=current.offsetTop-list.offsetTop-40;
 const r=rows[pos],bars=data.bars[r.symbol]||[],prev=bars.at(-2)?.[4],change=prev?100*(r.current_price/prev-1):null;
 $("inspecting").textContent="Inspecting Setup: "+r.symbol+" (Rank #"+(pos+1)+")";
 $("identity").innerHTML=`<div style="flex:1"><b>${esc(r.symbol)} · ${esc(r.company_name)}</b><br><button id="industry">${esc(r.industry)} ↗</button></div><div style="text-align:right"><strong>₹${fmt(r.current_price)}</strong><small class="${change>=0?"up":"down"}">${change>0?"+":""}${fmt(change)}% · ${data.day}</small></div>`;
 $("identity").prepend(companyMark(r.symbol));$("industry").onclick=()=>peers(false);
 $("stats").innerHTML=["Setup score","RSI 14","Volume ×","Leadership"].map((title,n)=>`<div><small>${title}</small><strong>${fmt([r.rank_score,r.rsi14,r.volume_ratio,r.leadership_score][n])}</strong></div>`).join("");
 $("note").textContent=r.pattern;draw()
}
function show(title,html){
 $("detail").innerHTML="<h3>"+esc(title)+"</h3>"+html;
 if(!$("modal").open)$("modal").showModal()
}
function peers(sector){
 const r=rows[pos],key=sector?"macro_sector":"industry",members=data.peers.filter(x=>x[key]===r[key]);
 show(r[key]+" · "+members.length+" stocks",`<button id="scope">${esc(sector?r.industry:r.macro_sector)} ↗</button><p>Constituents in selected universe</p>`+members.map(x=>`<p><b>${esc(x.symbol)}</b> · ${esc(x.company_name)}<small>${esc(x.industry)} · ${esc(x.reason)}</small></p>`).join(""));
 $("scope").onclick=()=>peers(!sector)
}
function save(direction="",level=null){
 try{
 const lists=readLists(),list=lists.find(x=>x.name==="My watchlist")||lists[0],symbol=rows[pos].symbol;
 const old=list.items.find(x=>x.symbol===symbol);
 if(!old)list.items.push({symbol,direction,level});else if(direction)Object.assign(old,{direction,level});
 writeLists(lists);$("note").textContent=symbol+" saved · "+list.name
 }catch{$("note").textContent="Browser storage unavailable"}
}
$("save").onclick=$("watch").onclick=()=>save();
$("alertBtn").onclick=()=>{
 show("Closing price alert · "+rows[pos].symbol,'<form><select id="side"><option value="above">At or above</option><option value="below">At or below</option></select> <input type="number" id="level" min=".01" step=".01" required> <button>Save alert</button></form><p>Checked when Watchlists & alerts opens.</p>');
 $("level").value=fmt(rows[pos].current_price);$("level").form.onsubmit=e=>{e.preventDefault();save($("side").value,$("level").valueAsNumber);$("modal").close()}
};
$("compare").onclick=()=>show("Compare filtered setups · score / RSI / volume",[rows[pos],...rows.filter((_,i)=>i!==pos)].map(r=>`<p>${esc(r.symbol)}　${fmt(r.rank_score)} / ${fmt(r.rsi14)} / ${fmt(r.volume_ratio)}×</p>`).join(""));
$("exportBtn").onclick=()=>{
 const link=document.createElement("a"),fields=Object.keys(rows[0]);
 link.href=URL.createObjectURL(new Blob([[fields,...rows.map(r=>fields.map(k=>r[k]))].map(a=>a.map(v=>'"'+String(v??"").replaceAll('"','""')+'"').join(",")).join("\n")],{type:"text/csv"}));
 link.download="setups-"+data.day+".csv";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)
};
document.addEventListener("keydown",e=>{
 if($("modal").open||e.target.matches("select,input")||!rows.length||!["ArrowDown","ArrowUp"].includes(e.key))return;
 e.preventDefault();select(pos+(e.key==="ArrowDown"?1:-1))
});
$("filters").onchange=()=>filter();
function draw(){
 if(chart){chart.remove();chart=null}
 const b=data.bars[rows[pos].symbol]||[],el=$("chart");el.replaceChildren();
 if(!b.length){el.textContent="No chart history";return}
 const lw=LightweightCharts,up=color("up"),down=color("down"),on=id=>$(id).checked;
 chart=lw.createChart(el,{autoSize:true,layout:{background:{type:"solid",color:color("bg")},textColor:color("soft"),fontSize:10,attributionLogo:false},grid:{vertLines:{color:color("line")},horzLines:{color:color("line")}}});
 NorthFlowFocus.attach(el,rows[pos].symbol,rows,item=>data.bars[item.symbol]);
 chart.addSeries(lw.CandlestickSeries,{upColor:up,downColor:down,wickUpColor:up,wickDownColor:down,borderVisible:false}).setData(b.map(([time,open,high,low,close])=>({time,open,high,low,close})));
 const close=b.map(x=>x[4]),ema=(a,n)=>{let z=a[0];return a.map(v=>z+=(v-z)*2/(n+1))};
 function line(values,c,pane=0){
 chart.addSeries(lw.LineSeries,{color:c,lineWidth:1,lastValueVisible:false,priceLineVisible:false},pane).setData(values.map((value,i)=>({time:b[i][0],value})).filter(x=>Number.isFinite(x.value)))
 }
 for(const [n,c] of [[21,"#479aff"],[50,"#eca643"],[9,"#bf78ec"]])if(on("EMA"+n))line(ema(close,n),c);
 let pane=0;
 if(on("Volume"))chart.addSeries(lw.HistogramSeries,{priceFormat:{type:"volume"},priceLineVisible:false},++pane).setData(b.map(([time,o,h,l,c,value])=>({time,value,color:(c>=o?up:down)+"88"})));
 if(on("Delivery"))line(b.map(x=>x[6]),"#3eb5de",++pane);
 if(on("RSI")){
 let gain=0,loss=0;
 line(close.map((v,i)=>{if(!i)return null;const diff=v-close[i-1];gain=gain*(i<=14?1:13/14)+Math.max(diff,0);loss=loss*(i<=14?1:13/14)+Math.max(-diff,0);return i<14?null:100*gain/(gain+loss||1)}),"#a586ff",++pane)
 }
 if(on("MACD")){const slow=ema(close,26),macd=ema(close,12).map((v,i)=>v-slow[i]);line(macd,up,++pane);line(ema(macd,9),"#edac46",pane)}
 chart.panes().slice(1).forEach(p=>p.setHeight(45));
 chart.timeScale().setVisibleLogicalRange({from:Math.max(0,b.length-70),to:b.length+3})
}
$("indicators").innerHTML=["EMA21","EMA50","EMA9","Delivery","RSI","MACD","Volume"].map(k=>`<label><input type="checkbox" id="${k}" ${["EMA21","EMA50","Volume","RSI"].includes(k)?"checked":""}>${k}</label>`).join("");
$("indicators").onchange=draw;
filter();
