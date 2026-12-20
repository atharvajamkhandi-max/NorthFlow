const byId = id => document.getElementById(id);
const screenData = JSON.parse(byId("payload").textContent);
const root = document.documentElement;
root.classList.toggle("light",screenData.theme === "light");
const main = document.querySelector("main");
const colour = name => getComputedStyle(root).getPropertyValue("--"+name).trim();
const fmt = (n,d=2) => Number.isFinite(n) ? n.toFixed(d) : "—";
const pct = n => Number.isFinite(n) ? (n>0?"+":"")+fmt(n)+"%" : "—";
const tone = n => n>0?"up":n<0?"down":"";
function tag(type,label,cls=""){
  const node=document.createElement(type);
  node.textContent=label;
  node.className=cls;
  return node;
}
let selected, chart;
function draw(row){
  if(chart) chart.remove();
  chart=null;
  const plot=byId("plot");
  plot.replaceChildren();
  const bars=(screenData.bars[row.symbol]||[]).map(([time,open,high,low,close,volume])=>({time,open,high,low,close,volume}));
  if(!bars.length){plot.textContent="No dated price history";return;}
  const lw=LightweightCharts;
  chart=lw.createChart(plot,{autoSize:true,layout:{background:{type:"solid",color:colour("bg")},textColor:colour("muted"),fontSize:10,attributionLogo:false},
    grid:{vertLines:{color:colour("line")},horzLines:{color:colour("line")}},
    rightPriceScale:{scaleMargins:{top:.18,bottom:.22}},timeScale:{rightOffset:3}});
  const up=colour("up"),down=colour("down");
  const price=chart.addSeries(lw.CandlestickSeries,{upColor:up,downColor:down,wickUpColor:up,wickDownColor:down,borderVisible:false});
  price.setData(bars);
  const vol=chart.addSeries(lw.HistogramSeries,{priceScaleId:"vol",lastValueVisible:false,priceLineVisible:false});
  vol.setData(bars.map(b=>({time:b.time,value:b.volume,color:(b.close>=b.open?up:down)+"66"})));
  chart.priceScale("vol").applyOptions({scaleMargins:{top:.83,bottom:0}});
  const averages=[];
  for(const [period,color] of [[20,"#398bea"],[50,"#df922e"]]){
    let value=bars[0].close;
    const points=bars.map(b=>{
      value+=2*(b.close-value)/(period+1);
      return {time:b.time,value};
    }).slice(period-1);
    averages.push(points.at(-1)?.value);
    chart.addSeries(lw.LineSeries,{color,lineWidth:1,lastValueVisible:false,priceLineVisible:false}).setData(points);
  }
  if(row.is_breakout_20d && bars.at(-1).time===screenData.day){
    lw.createSeriesMarkers(price,[{time:screenData.day,position:"aboveBar",shape:"arrowUp",color:up,text:"20D breakout"}]);
  }
  chart.timeScale().setVisibleLogicalRange({from:Math.max(0,bars.length-60),to:bars.length+10});
  return averages;
}
function select(row,button){
  selected=row;
  main.classList.remove("closed");
  for(const b of byId("rows").children){
    b.classList.toggle("chosen",b===button);
    b.setAttribute("aria-pressed",String(b===button));
  }
  byId("message").textContent="";
  byId("selected").textContent="SELECTED STOCK · "+row.symbol;
  const name=tag("div","");
  name.append(tag("small",row.company_name+" · NSE"+(Number.isFinite(row.cap)?" · ₹"+fmt(row.cap,0)+" Cr":"")),tag("strong","₹"+fmt(row.close)),tag("span"," "+pct(row.return_1d),tone(row.return_1d)));
  const verdict=tag("div",row.final_action||"—",row.final_action?.includes("BUY")?"up":"");
  verdict.append(tag("small",fmt(row.stock_strength_score,1)+" / 100"));
  byId("intro").replaceChildren(name,verdict);
  const [fast,slow]=draw(row)||[];
  byId("stats").replaceChildren();
  for(const [label,value] of [["20D RS",pct(row.rs_20d)],["Rel vol",fmt(row.volume_ratio)+"×"],["Delivery",fmt(row.delivery_percentage,1)+"%"],["EMA 20",fmt(fast)],["EMA 50",fmt(slow)]]){
    const cell=tag("div","");
    cell.append(tag("small",label),tag("b",value));
    byId("stats").append(cell);
  }
  byId("checks").replaceChildren();
  for(const [label,ok] of [["Close above EMA 20 & 50",row.close>fast && row.close>slow],["Relative volume > 3×",row.volume_ratio>3],["20D relative strength > 20%",row.rs_20d>20]]){
    byId("checks").append(tag("div",(ok?"✓ ":"○ ")+label,ok?"up":""));
  }
}
function save(direction="",level=null){
  try{
    const lists=readLists();
    const list=lists.find(l=>l.name==="My watchlist")||lists[0];
    const existing=list.items.find(i=>i.symbol===selected.symbol);
    if(!existing) list.items.push({symbol:selected.symbol,direction,level});
    else if(direction) Object.assign(existing,{direction,level});
    writeLists(lists);
    byId("message").textContent=(direction?"Alert saved · ":"Saved · ")+list.name;
  }catch{byId("message").textContent="Browser storage unavailable";}
}
byId("watch").onclick=()=>save();
const dialog=document.querySelector("dialog");
byId("alert").onclick=()=>{byId("level").value=fmt(selected.close);dialog.showModal();};
byId("cancel").onclick=()=>dialog.close();
dialog.querySelector("form").onsubmit=e=>{
  e.preventDefault();save(byId("side").value,Number(byId("level").value));dialog.close();
};
byId("expand").onclick=()=>{
  byId("expand").textContent=main.classList.toggle("wide")?"Back to results":"Full chart";
};
byId("hide").onclick=()=>{
  main.classList.remove("wide");main.classList.add("closed");byId("expand").textContent="Full chart";
};
for(const view of ["Table","Grid","Heatmap"]){
  const button=tag("button",view);
  button.onclick=()=>{
    byId("list").className=view==="Table"?"":view==="Grid"?"grid":"heat";
    for(const child of byId("views").children) child.classList.toggle("chosen",child===button);
  };
  byId("views").append(button);
}
byId("views").firstChild.click();
byId("total").textContent="MATCHED EQUITIES · "+screenData.total.toLocaleString("en-IN");
byId("range").textContent="Showing "+(screenData.start+1)+"–"+(screenData.start+screenData.rows.length)+" of "+screenData.total+" · "+screenData.day;
for(const row of screenData.rows){
  const button=tag("button","","row");
  button.style.setProperty("--move",colour(row.return_1d>=0?"up":"down"));
  button.style.setProperty("--weight",Math.min(60,Math.abs(row.return_1d)*7)+"%");
  const company=tag("span","");
  company.append(companyMark(row.symbol),tag("strong",row.symbol),tag("small",row.company_name||row.symbol));
  button.title=[row.company_name,row.macro_sector,Number.isFinite(row.cap)?"₹"+fmt(row.cap,0)+" Cr":"",row.setup].join(" · ");
  const price=tag("span","₹"+fmt(row.close));
  price.append(tag("small",pct(row.return_1d),tone(row.return_1d)));
  const score=tag("span",fmt(row.stock_strength_score,0)+"/100");
  const bar=tag("span","","bar"),fill=tag("i","");
  fill.style.width=row.stock_strength_score+"%";bar.append(fill);score.append(bar);
  button.append(company,price,score,tag("span",pct(row.rs_20d),tone(row.rs_20d)),
    tag("span",fmt(row.volume_ratio)+"×"),tag("span",fmt(row.delivery_percentage,1)+"%"),
    tag("span",row.setup,row.setup==="—"?"":"badge"),tag("span","View","view"));
  button.onclick=()=>select(row,button);
  button.onkeydown=e=>{
    if(!["ArrowUp","ArrowDown"].includes(e.key))return;
    e.preventDefault();
    const next=e.key==="ArrowDown"?button.nextElementSibling:button.previousElementSibling;
    if(next){next.focus();next.click();}
  };
  byId("rows").append(button);
}
byId("rows").firstChild?.click();
