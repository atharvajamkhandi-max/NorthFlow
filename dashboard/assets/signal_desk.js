(() => {
  const data = JSON.parse(document.getElementById("desk-data").textContent);
  document.documentElement.classList.toggle("light", data.mode === "light");
  const el = id => document.getElementById(id);
  const css = name => getComputedStyle(document.documentElement).getPropertyValue("--" + name).trim();
  const fmt = n => Number.isFinite(n) ? n.toLocaleString("en-IN", {maximumFractionDigits:2,minimumFractionDigits:2}) : "—";
  const signed = n => Number.isFinite(n) ? (n >= 0 ? "+" : "") + n.toFixed(2) + "%" : "—";
  const text = (tag, value, cls) => {
    const node = document.createElement(tag);
    node.textContent = value;
    if (cls) node.className = cls;
    return node;
  };
  const periods = [9,20,21,50,100,200];
  const colors = ["#efbb57","#38BDF8","#af94fa","#F59E0B","#6dc6bb","#a9aa75"];
  let list = Object.keys(data.lists)[0], symbol = "", interval = "Daily", range = "3M";
  let chart, observer;
  const enabled = new Set(["EMA 20","EMA 50","Volume"]);
  const watch = document.createElement("button");
  watch.className = "study-btn";
  watch.textContent = "＋ Watch";
  watch.title = "Save this symbol to My watchlist";
  document.querySelector(".tools").append(watch);
  watch.onclick = () => {
    try {
      const lists = readLists(), list = lists.find(item=>item.name==="My watchlist") || lists[0];
      if (!list.items.some(item=>item.symbol===symbol)) list.items.push({symbol,direction:"",level:null});
      writeLists(lists);
      watch.textContent = "✓ Saved";
    } catch {watch.textContent = "Storage unavailable";}
  };
  const railButton = el("railSwitch");
  function toggleRail(open) {
    document.querySelector(".workspace").classList.toggle("rail-open", open);
    railButton.setAttribute("aria-expanded", String(open));
    railButton.textContent = open ? "Close stocks ×" : "Stocks ☰";
    if (!open && railButton.offsetWidth) railButton.focus();
  }
  railButton.onclick = () => toggleRail(railButton.getAttribute("aria-expanded") !== "true");
  document.addEventListener("keydown",event=>{
    if(event.key==="Escape" && railButton.getAttribute("aria-expanded")==="true") toggleRail(false);
  });
  function controls(id, options, current, update) {
    const container = el(id);
    container.replaceChildren();
    for (const value of options) {
      const button = text("button",value);
      button.setAttribute("aria-pressed",String(value === current));
      button.onclick = () => update(value);
      container.append(button);
    }
  }
  function intervalBars(rows) {
    const result = [];
    let previousKey;
    for (const [time,open,high,low,close,volume,delivery] of rows) {
      const day = new Date(time + "T00:00:00Z");
      let key = time;
      if (interval === "Weekly") {
        day.setUTCDate(day.getUTCDate() - (day.getUTCDay()+6)%7);
        key = day.toISOString().slice(0,10);
      } else if (interval === "Monthly") key = time.slice(0,7);
      if (key !== previousKey) result.push({time,open,high,low,close,delivery:interval==="Daily"?delivery:null,volume:volume || 0});
      else {
        const bar = result[result.length-1];
        bar.high = Math.max(bar.high,high);
        bar.low = Math.min(bar.low,low);
        bar.close = close;
        bar.volume += volume || 0;
        bar.time = time;
      }
      previousKey = key;
    }
    return result;
  }
  function ema(values,n) {
    let average, count = 0;
    return values.map(v => {
      if (!Number.isFinite(v)) return null;
      average = count ? average + 2/(n+1)*(v-average) : v;
      return ++count >= n ? average : null;
    });
  }
  function rsi(values) {
    let gain=0,loss=0;
    return values.map((v,i) => {
      if (!i) return null;
      const change=v-values[i-1], g=Math.max(change,0), l=Math.max(-change,0);
      if (i<=14) {gain+=g/14;loss+=l/14;}
      else {gain=(gain*13+g)/14;loss=(loss*13+l)/14;}
      return i<14 ? null : gain+loss ? 100*gain/(gain+loss) : 50;
    });
  }
  function dailyMove(bars) {
    const last=bars.at(-1), prev=bars.at(-2);
    return prev && prev[4] > 0 ? (last[4]/prev[4]-1)*100 : null;
  }
  function spark(canvas, bars, color) {
    const values = bars.slice(-20).map(x=>x[4]);
    if (!values.length) return;
    const ctx = canvas.getContext("2d"), low=Math.min(...values), span=Math.max(...values)-low || 1;
    ctx.strokeStyle=color;ctx.lineWidth=2.2;ctx.beginPath();
    values.forEach((v,i) => {
      const x=2+i*66/Math.max(1,values.length-1), y=39-(v-low)*35/span;
      if (i) ctx.lineTo(x,y); else ctx.moveTo(x,y);
    });
    ctx.stroke();
  }
  function renderList() {
    controls("filters",Object.keys(data.lists),list,value=>{
      list=value;symbol=data.lists[list][0] || "";renderList();renderStock();
    });
    const items=data.lists[list], target=el("stocklist");
    target.replaceChildren();el("count").textContent=items.length+" stocks";
    for(const ticker of items) {
      const meta=data.names[ticker], bars=data.bars[ticker] || [], change=dailyMove(bars);
      const button=document.createElement("button"), name=text("span","","name");
      button.className="stock";button.setAttribute("aria-label","Inspect "+ticker);
      button.setAttribute("aria-pressed",String(symbol===ticker));
      name.append(text("strong", ticker), text("small", "₹" + fmt(bars.at(-1)?.[4])));
      button.title = meta.company_name || ticker;
      const canvas=document.createElement("canvas");canvas.width=70;canvas.height=42;canvas.setAttribute("aria-hidden","true");
      button.append(companyMark(ticker),name,canvas,text("span",signed(change),"move "+(change<0?"down":"up")));
      spark(canvas,bars,css(change<0?"down":"up"));
      button.onclick=()=>{
        symbol=ticker;
        if (railButton.getAttribute("aria-expanded")==="true") toggleRail(false);
        target.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b===button)));
        renderStock();
      };
      button.onkeydown=event=>{
        if (event.key!=="ArrowDown" && event.key!=="ArrowUp") return;
        const next=event.key==="ArrowDown"?button.nextElementSibling:button.previousElementSibling;
        if(next){event.preventDefault();next.focus();next.click();}
      };
      target.append(button);
    }
  }
  function showOhlc(bar) {
    const node=el("ohlc"); node.replaceChildren();
    if (!bar) return;
    node.append(text("strong",symbol),text("span",bar.time));
    function field(label,value,color) {
      const cell=text("span",label+" ");
      cell.append(text("b",value));
      if(color) cell.style.color=color;
      node.append(cell);
    }
    field("O","\u20b9"+fmt(bar.open));
    field("H","\u20b9"+fmt(bar.high));
    field("L","\u20b9"+fmt(bar.low));
    field("C","\u20b9"+fmt(bar.close)+" ("+signed(bar.change)+")",bar.change>=0?upColor():downColor());
    field("Vol",new Intl.NumberFormat("en-US",{notation:"compact",maximumFractionDigits:1}).format(bar.volume));
    if(Number.isFinite(bar.delivery)) field("Deliv",bar.delivery.toFixed(1)+"%");
    periods.forEach((n,i)=>{
      if(Number.isFinite(bar["ema"+n])) field("E"+n,bar["ema"+n].toFixed(1),colors[i]);
    });
  }
  const upColor=()=>data.mode==="light"?"#059669":"#10B981";
  const downColor=()=>data.mode==="light"?"#DC2626":"#EF4444";
  function destroyChart(){
    if(observer) observer.disconnect();
    if(chart) {chart.remove();chart=null;}
    el("plot").replaceChildren();
  }
  function renderPlot() {
    destroyChart();
    const bars=intervalBars(data.bars[symbol] || []);
    const box=el("plot"), last=bars.at(-1);
    showOhlc(null);
    if(!last){box.append(text("p","No price bars through this session.","empty"));return;}
    const lw=LightweightCharts;
    chart=lw.createChart(box,{width:box.clientWidth,height:box.clientHeight,
      layout:{background:{type:"solid",color:css("panel")},textColor:css("soft"),attributionLogo:false,fontSize:10},
      grid:{vertLines:{color:css("rule")},horzLines:{color:css("rule")}},
      crosshair:{mode:lw.CrosshairMode.Normal},rightPriceScale:{borderColor:css("rule")},
      timeScale:{borderColor:css("rule"),rightOffset:3,minBarSpacing:.3}});
    NorthFlowFocus.attach(box,symbol,data.lists[list].map(symbol=>({symbol})),item=>data.bars[item.symbol],{tf:interval});
    const close=bars.map(b=>b.close);
    const up=upColor(),down=downColor();
    const candles=el("style").value==="Candles";
    const main=chart.addSeries(candles?lw.CandlestickSeries:lw.LineSeries,candles?
      {upColor:up,downColor:down,wickUpColor:up,wickDownColor:down,borderVisible:false}:
      {color:css("accent"),lineWidth:2});
    main.setData(candles?bars:bars.map(b=>({time:b.time,value:b.close})));
    function line(values,color,pane=0,title="") {
      const points=bars.flatMap((b,i)=>Number.isFinite(values[i])?[{time:b.time,value:values[i]}]:[]);
      if(!points.length) return false;
      chart.addSeries(lw.LineSeries,{color,title,lineWidth:1,priceLineVisible:false,lastValueVisible:!!title},pane).setData(points);
      return true;
    }
    const unavailable=[];
    bars.forEach((b,i)=>{b.change=(b.close/(i?close[i-1]:b.open)-1)*100;});
    periods.forEach((n,i)=>{
      if(!enabled.has("EMA "+n)) return;
      const values=ema(close,n);
      if(!line(values,colors[i])) unavailable.push("EMA "+n);
      bars.forEach((bar,j)=>{bar["ema"+n]=values[j];});
    });
    showOhlc(last);
    el("fitChart").onclick=()=>{range="All";renderPlot();chart.timeScale().fitContent();};
    if(enabled.has("Volume")) {
      const volume=chart.addSeries(lw.HistogramSeries,{priceScaleId:"vol",priceFormat:{type:"volume"},lastValueVisible:false,priceLineVisible:false});
      volume.setData(bars.map(b=>({time:b.time,value:b.volume,color:b.close>=b.open?up+"55":down+"55"})));
      chart.priceScale("vol").applyOptions({scaleMargins:{top:.83,bottom:0}});
    }
    let pane=1;
    if(enabled.has("RSI 14")){
      if(line(rsi(close),"#b79bfa",pane,"RSI 14")) chart.panes()[pane++].setHeight(75);
      else unavailable.push("RSI 14");
    }
    if(enabled.has("MACD")){
      const fast=ema(close,12),slow=ema(close,26);
      const macd=slow.map((v,i)=>v===null?null:fast[i]-v);
      if(line(macd,"#69baff",pane,"MACD")) {line(ema(macd,9),"#ffae73",pane,"Signal");chart.panes()[pane].setHeight(75);}
      else unavailable.push("MACD");
    }
    const m=data.names[symbol];
    if (m.is_breakout_20d && interval === "Daily" && last.time === data.date && lw.createSeriesMarkers) {
      lw.createSeriesMarkers(main, [{time:last.time, position:"aboveBar", shape:"arrowUp", color:up, text:"20D breakout"}]);
    }
    if(m.buy_zone_min) for(const [key,label,color] of [["buy_zone_min","Entry low",up],["buy_zone_max","Entry high",up],["stop_loss_price","Stop",down],["target_1_price","T1",css("accent")],["target_2_price","T2",css("accent")]]) {
      if(Number.isFinite(m[key]))main.createPriceLine({price:m[key],title:label,color,lineWidth:1,lineStyle:2});
    }
    const rangeDays={"1M":31,"3M":92,"6M":183,"1Y":365};
    const cutoff=new Date(last.time+"T00:00:00Z");
    cutoff.setUTCDate(cutoff.getUTCDate()-(rangeDays[range] || 0));
    const first=range==="All"?0:bars.findIndex(b=>b.time>=cutoff.toISOString().slice(0,10));
    chart.timeScale().setVisibleLogicalRange({from:Math.max(0,first)-.6,to:bars.length+1});
    const byTime=new Map(bars.map(b=>[b.time,b]));
    chart.subscribeCrosshairMove(event=>showOhlc(byTime.get(event.time) || last));
    observer=new ResizeObserver(()=>{if(chart)chart.resize(box.clientWidth,box.clientHeight);});observer.observe(box);
    el("studybtn").title=unavailable.length?"Insufficient bars for "+unavailable.join(", "):"Chart indicators";
    el("studyStatus").textContent=unavailable.length?"Insufficient "+interval.toLowerCase()+" bars for "+unavailable.join(", "):"";
    controls("intervals",["Daily","Weekly","Monthly"],interval,value=>{interval=value;renderPlot();});
    controls("ranges",["1M","3M","6M","1Y","All"],range,value=>{range=value;renderPlot();});
  }
  function renderStock(){
    try {watch.textContent=readLists()[0].items.some(item=>item.symbol===symbol)?"✓ Saved":"＋ Watch";}
    catch {watch.textContent="＋ Watch";}
    const m=data.names[symbol];el("detail").hidden=!m;el("empty").hidden=!!m;
    if(!m){destroyChart();el("empty").textContent="No qualifying stocks for this list on "+data.date+".";el("group").textContent="";return;}
    el("symbol").replaceChildren(companyMark(symbol),document.createTextNode(symbol));el("company").textContent=m.company_name || symbol;
    const bars=data.bars[symbol] || [], move=dailyMove(bars), last=bars.at(-1);
    el("price").textContent="₹"+fmt(last?.[4]);
    el("change").textContent=signed(move)+" · "+(last?.[0] || data.date);
    el("change").className=move<0?"down":"up";
    el("group").textContent=[m.macro_sector,m.industry].filter(Boolean).join("  /  ");
    const metrics=el("metrics");metrics.replaceChildren();
    const add=(label,value)=>{const cell=text("div","");cell.append(text("small",label),text("b",value));metrics.append(cell);};
    if (Number.isFinite(m.stock_strength_score)) {
      add("Model score",m.stock_strength_score.toFixed(1)+" / 100");
      const gauge = text("span", "", "gauge");
      gauge.style.setProperty("--score", Math.max(0, Math.min(100, m.stock_strength_score)) + "%");
      metrics.firstChild.prepend(gauge);
    }
    if(m.rs_20d!=null)add("20D relative strength",signed(m.rs_20d));
    if(m.volume_ratio!=null)add("Relative volume",m.volume_ratio.toFixed(2)+"×");
    if(m.final_action)add("Model rating",m.final_action);
    const reason=el("reason");reason.replaceChildren();
    if(m.pattern) reason.append(text("strong",m.pattern));
    else if(m.above_20ema!=null && m.above_50ema!=null) reason.textContent="The session close is "+(m.above_20ema?"above":"at or below")+" EMA 20 and "+(m.above_50ema?"above":"at or below")+" EMA 50.";
    if (m.is_breakout_20d != null) {
      reason.replaceChildren();
      if (m.pattern) reason.append(text("strong",m.pattern));
      const checks = [
        ["Above EMA 20/50", m.above_20ema && m.above_50ema],
        ["Positive 20D RS", m.rs_20d > 0],
        ["Volume > 2×", m.volume_ratio > 2],
        ["20D breakout", m.is_breakout_20d]
      ];
      for (const [label,met] of checks) reason.append(text("span", (met ? "✓ " : "○ ") + label, met ? "up" : ""));
    }
    reason.hidden=!reason.textContent;
    renderPlot();
  }
  function buildStudies(){
    const node=el("studies");
    for(const label of [...periods.map(n=>"EMA "+n),"Volume","RSI 14","MACD"]){
      const option=text("label",""), input=document.createElement("input");
      input.type="checkbox";input.checked=enabled.has(label);
      input.onchange=()=>{if(input.checked)enabled.add(label);else enabled.delete(label);renderPlot();};
      option.append(input,document.createTextNode(label));node.append(option);
    }
    const status=text("p","");status.id="studyStatus";node.append(status);
    const toggle=(open)=>{node.hidden=!open;el("studybtn").setAttribute("aria-expanded",String(open));};
    el("studybtn").onclick=()=>toggle(node.hidden);
    document.addEventListener("click",event=>{if(!event.target.closest(".studybox"))toggle(false);});
    document.addEventListener("keydown",event=>{if(event.key==="Escape")toggle(false);});
  }
  el("title").textContent=data.title;
  document.querySelector("header").hidden = data.inlineHeading === false;
  el("date").textContent=new Intl.DateTimeFormat("en-GB",{day:"2-digit",month:"short",year:"numeric",timeZone:"UTC"}).format(new Date(data.date+"T00:00:00Z"));
  symbol=data.lists[list][0] || "";el("style").onchange=renderPlot;
  buildStudies();renderList();renderStock();
})();
