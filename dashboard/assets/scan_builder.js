export default function({parentElement,data,setStateValue}) {
 const root=parentElement.querySelector('#builder')
 const {fields,frames,meta,ops,sectors,initial,theme}=data
 const store='northflow.scans.v1'
 const saved=()=>JSON.parse(localStorage.getItem(store)||'{}')
 const copy=x=>JSON.parse(JSON.stringify(x))
 let s=copy(initial)
 const side=(field,n=20,value=50)=>({field,n,tf:'Daily',lag:0,slow:26,signal:9,value})
 const rule=(a='Close',b='EMA',n=21)=>({a:side(a),op:'>',b:side(b,n),factor:1})
 const group=()=>({mode:'ALL',rules:[rule()]})
 const make=(p,tag,text='',cls='')=>{
   const e=document.createElement(tag);e.textContent=text;e.className=cls;p.append(e);return e
 }
 const row=(p,cls='')=>make(p,'div','','row '+cls)
 function btn(p,text,click,cls='',title=text){
   const b=make(p,'button',text,cls);b.type='button';b.title=title;b.onclick=click;return b
 }
 function control(p,obj,k,choices,title,redraw=false){
   let e=make(p,choices?'select':'input')
   if(choices)for(let v of choices)e.add(new Option(v||'All sectors',v))
   else {e.type=k==='name'?'text':'number';e.step='any';e.required=true}
   if(!choices&&['n','slow','signal','lag'].includes(k)){
     e.step=1;e.min=k==='lag'?0:1;e.max=k==='lag'?250:500
   }
   e.value=obj[k];e.title=title;e.setAttribute('aria-label',title)
   e.oninput=()=>{obj[k]=choices||k==='name'?e.value:e.valueAsNumber;dirty()}
   if(redraw)e.onchange=()=>draw(true)
   return e
 }
 function operand(p,a,right){
   if(!meta.includes(a.field)&&a.field!=='Number')control(p,a,'tf',frames,'Timeframe')
   control(p,a,'field',[...fields,...meta,...(right?['Number']:[])],'Measure',true)
   if(a.field==='Number')return control(p,a,'value',null,'Threshold')
   if(meta.includes(a.field))return
   if(fields.indexOf(a.field)>=5){
     control(p,a,'n',null,'Period / MACD fast')
     if(['MACD','Signal','Histogram'].includes(a.field)){
       control(p,a,'slow',null,'Slow period');control(p,a,'signal',null,'Signal period')
     }
   }
   if(a.lag||s.offsets){make(p,'small','ago');control(p,a,'lag',null,'Bars ago')}
 }
 let note
 function dirty(){note.textContent='Edited · run to update results'}
 const change=fn=>()=>{fn();draw(true)}
 function load(x){
   const old=s
   try{
     if(!x||x.version!==1||!Array.isArray(x.groups)||!x.groups.length||x.groups.length>8||
        !sectors.includes(x.sector)||typeof x.name!=='string'||!['ALL','ANY'].includes(x.join)||
        x.groups.reduce((v,g)=>v+g.rules.length,0)>24)throw Error()
     for(const g of x.groups){
       if(!g.rules.length||!['ALL','ANY'].includes(g.mode))throw Error()
       for(const r of g.rules){
         if(!ops.includes(r.op)||!Number.isFinite(r.factor))throw Error()
         for(const a of [r.a,r.b])if(![...fields,...meta,'Number'].includes(a.field)||!frames.includes(a.tf)||
           !['n','slow','signal','lag','value'].every(k=>Number.isFinite(a[k])))throw Error()
       }
     }
     s=x;draw(true)
   }catch{ s=old;draw(true);note.textContent='Invalid scan or unavailable sector' }
 }
 function draw(edited=false){
   root.replaceChildren();root.className=theme
   const head=row(root,'top')
   make(head,'b','◈  CUSTOM SCAN')
   control(head,s,'name',null,'Scan name').className='name'
   const picker=make(head,'select');picker.add(new Option('Saved scans',''))
   try{for(const k of Object.keys(saved()))picker.add(new Option(k,k))}catch{}
   picker.onchange=()=>{if(picker.value)load(saved()[picker.value])}
   const upload=make(head,'input');upload.type='file';upload.accept='.json';upload.hidden=true
   upload.onchange=async()=>{try{const f=upload.files[0];if(f.size>50000)throw Error();load(JSON.parse(await f.text()))}catch{note.textContent='Invalid scan file'}}
   btn(head,'⇧ Import',()=>upload.click())
   btn(head,'⇩ Share',()=>{
     const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(s)],{type:'application/json'}))
     a.download='NorthFlow-scan.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
   },'','Download rules to share with a friend')
   const examples=row(root)
   make(examples,'small','QUICK RULES')
   for(const [name,r] of [['Close > SMA 200',rule('Close','SMA',200)],['RSI 14 > 50',{...rule('RSI','Number'),a:side('RSI',14)}],['Volume > 1.5× average',{...rule('Volume','Volume SMA',20),factor:1.5}],['Weekly EMA 21 > 50',{...rule(),a:{...side('EMA',21),tf:'Weekly'},b:{...side('EMA',50),tf:'Weekly'}}]])
     btn(examples,name+' ＋',change(()=>s.groups.at(-1).rules.push(r)))
   btn(examples,'Recent IPOs',()=>{
     s={...copy(data.defaults),name:'Recent IPOs',sector:s.sector,
        groups:[{mode:'ALL',rules:[{a:side('Listing age (days)'),op:'<=',b:side('Number',20,365),factor:1}]}]}
     draw(false)
     setStateValue('scan',JSON.stringify({...s,run:Date.now()}))
   },'run','Run a new scan for NSE listings in the last 365 days. Replaces editor rules, keeps saved scans.')
   const line=row(root,'divider')
   make(line,'b','Stock passes');control(line,s,'join',['ALL','ANY'],'Combine groups')
   make(line,'span','of the groups in');control(line,s,'sector',sectors,'Sector')
   btn(line,'◷ Bars ago',change(()=>s.offsets=!s.offsets),s.offsets?'active':'')
   s.groups.forEach((g,i)=>{
     const box=make(root,'section')
     const title=row(box)
     make(title,'small','GROUP '+(i+1));control(title,g,'mode',['ALL','ANY'],'Combine rules')
     make(title,'small','conditions')
     if(s.groups.length>1)btn(title,'Remove group',change(()=>s.groups.splice(i,1)))
     g.rules.forEach((r,j)=>{
       const p=row(box,'condition')
       operand(p,r.a,false);control(p,r,'op',ops,'Comparison');operand(p,r.b,true)
       make(p,'small','×');control(p,r,'factor',null,'Right side multiplier')
       btn(p,'⧉',change(()=>g.rules.splice(j+1,0,copy(r))),'push','Duplicate rule')
       btn(p,'×',change(()=>g.rules.splice(j,1)),'','Delete rule')
     })
     btn(box,'＋ Add condition',change(()=>g.rules.push(rule())))
   })
   const actions=row(root,'divider')
   btn(actions,'▶  Run scan',()=>{
     if(![...root.querySelectorAll('input')].every(x=>x.reportValidity()))return
     note.textContent='Rules submitted';setStateValue('scan',JSON.stringify({...s,run:Date.now()}))
   },'run')
   btn(actions,'▣  Save scan',()=>{
     try{const name=s.name.trim();if(!name)throw Error()
       localStorage.setItem(store,JSON.stringify({...saved(),[name]:s}));draw(true);note.textContent='Saved in this browser · run to apply'
     }catch{note.textContent='Check scan name and browser storage'}
   })
   btn(actions,'＋ Add group',change(()=>s.groups.push(group())))
   btn(actions,'Reset',change(()=>{s=copy(data.defaults)}))
   note=make(actions,'small',edited?'Edited · run to update results':'')
 }
 draw()
}
