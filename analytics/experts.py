"""V4.6 expert portfolios. Point-in-time decisions and delayed, immutable settlements."""
import datetime as dt
import json
from pathlib import Path
import numpy as np
import pandas as pd
from analytics.v48 import DATA,history
from analytics.v48_engine import features,hybrid
from analytics.expert_rules import rules,eligible,mine

BOOK=DATA/'experts'
HS=(5,10,15,20)
NAMES=['Original Hybrid','Adaptive Switch','Sector Experts','Adaptive Experts','Sector only']
EX=['Core','Trend','Safety','Bounce']
ROOT=Path(__file__).parent
GROUPS={
'Banking':'BANKING','Financials':'FINANCE|FINANCE & NBFC|CAPITAL MARKETS|FINTECH & PAYMENTS|INSURANCE',
'Industrials':'CAPITAL GOODS & MACHINERY|SHIPBUILDING & PORTS|DEFENCE & AEROSPACE|ELECTRICAL EQUIPMENT|RAILWAYS|EMS & ELECTRONICS',
'Technology':'IT|IT SERVICES|IT & SOFTWARE|INFORMATION TECHNOLOGY|DATA CENTERS & CLOUD|SOFTWARE',
'Transport equipment':'AUTOMOBILE|AUTO ANCILLARIES|TYRES & RUBBER|EV & BATTERY',
'Health':'HEALTHCARE SERVICES|HEALTHCARE|PHARMA|PHARMACEUTICALS|HOSPITALS|HEALTHCARE & PHARMA',
'Materials':'METALS & FABRICATION|MINING & MINERALS|STEEL|CEMENT|ALUMINIUM & COPPER|METALS & MINING|BUILDING MATERIALS|PAPER & PACKAGING|PLASTICS & POLYMERS',
'Transport':'TRANSPORT & LOGISTICS|LOGISTICS & SUPPLY CHAIN|LOGISTICS|AVIATION',
'Consumer discretionary':'CONSUMER DURABLES|MEDIA & ENTERTAINMENT|CONSUMER ELECTRONICS|CONSUMER ELECTRICALS|RETAIL|TEXTILES|FOOTWEAR|JEWELLERY|HOTELS & HOSPITALITY|HOTELS & TOURISM|PAINTS & COATINGS|E-COMMERCE & QUICK COMMERCE',
'Consumer staples':'FMCG & PERSONAL CARE|FOOD PROCESSING|FMCG|BEVERAGES & DISTILLERIES|EDIBLE OILS|RICE|SUGAR & BIO-ETHANOL|DAIRY & MILK PRODUCTS|TEA & COFFEE|FOOD & BEVERAGES',
'Chemicals':'CHEMICALS|FERTILIZERS|CHEMICALS & PETROCHEMICALS|AGRICULTURE & AGROCHEMICALS',
'Energy':'OIL & GAS|OIL, GAS & FUELS','Power':'POWER|RENEWABLE ENERGY|POWER & ENERGY',
'Real estate':'REAL ESTATE|REALTY','Telecom':'TELECOM','Construction':'CONSTRUCTION & INFRASTRUCTURE'}
CROSS={a:b for b,v in GROUPS.items() for a in v.split('|')}

def seed(name):
 return pd.read_csv(ROOT/f'expert_{name}.csv.gz',parse_dates=['date'])

def choose(state,h):
 # h+3-session lag at the decision date, as in V4.3 and V4.5.
 past=state.iloc[:-(h+2)]
 lead=(past[f'Hybrid{h}']-past[f'Timed Hybrid{h}']).tail(252)
 full=bool(lead.count()<126 or lead.mean()>=0)
 mode=pd.Series(np.select([state.points>=4,state.points<=1],['Broad','Weak'],'Mixed'),index=state.index)
 source={'Broad':'Hybrid','Mixed':'Switch','Weak':'V4.4'}[mode.iloc[-1]]
 labels=['Hybrid','Switch','V4.4']
 net=past[[k+str(h) for k in labels]].tail(756)
 u=net-.25*net.clip(upper=0).abs()
 u=u.sub(u.mean(axis=1),axis=0)
 # Research aligns the delayed outcome to the market state at observation time.
 subset=u.loc[mode.iloc[-len(u):].values==mode.iloc[-1]] if len(u) else u
 if len(subset.dropna())>=60 and len(u.dropna())>=126:
  source=labels[int(np.argmax(((subset.sum()+60*u.mean())/(len(subset)+60)).values))]
 return full,source

def winners(hist,dates):
 window=dates[:-8][-504:]
 scores=hist[hist.date.isin(window)].groupby('sector')[EX].agg(['mean','count'])
 av=scores.xs('mean',axis=1,level=1).where(scores.xs('count',axis=1,level=1)>=60).dropna()
 return av.idxmax(axis=1).to_dict() if len(av) else {}

def portfolios(x,E,win):
 experts,known,val,route,risk,cont,bounce,sector=rules(x,E)
 x['route']=route
 x['expert']=x.sector.map(win).where(known).fillna('Core')
 x['sectorScore']=sector
 x['score']=val+np.select([x.expert=='Trend',x.expert=='Safety',x.expert=='Bounce'],[2.*cont,3*(.5-risk),3.*bounce],0.)
 ids=experts[known].groupby(x.sector[known]).idxmax()
 picks={k:x.symbol.loc[v.values].tolist() for k,v in ids.iterrows()}
 return picks

def plus(a,x):
 # V4.4 defensive portfolio supplies the learned exposure router's third comparator.
 agg=a.groupby(['date','sector'])
 ret=agg.tom.agg(['count','mean'])
 sr=ret['mean'].where(ret['count']>=5).unstack().shift()
 gain=a.day.clip(lower=0)
 keys=[a.date,a.sector]
 hhi=gain.pow(2).groupby(keys).sum()/gain.groupby(keys).sum().replace(0,np.nan).pow(2)
 tr=mine(sr,agg.fast.mean().unstack(),agg.value.sum().unstack(),hhi.unstack()).iloc[-1]
 early=x.mom5.le(.08)&x.gap.le(.035)&x.mom1.le(.05)&x.trend.lt(.1)
 near=(x.close/x.ema21-1).abs().le(.025)&(x.low<=1.01*x.ema21)&(x.close>=x.ema21)
 floor=(x.low<=x.floorPrev*1.015)&(x.close>=x.floorPrev)
 hit=a['EMA 21 bounce'].eq(1)|a['EMA 9 bounce'].eq(1)
 prev=hit.groupby(a.symbol).transform(lambda v:v.shift().rolling(10).max())
 first=hit.loc[x.index]&prev.loc[x.index].eq(0)&(x.mom20>.04)&early
 tags=[(near|floor)&(x.firm>=.5)&early&(x.rvol>=1),first,(x.coil<.75)&early&(x.mom20>0),(x.dry<.8)&early&(x.mom20>0),x.gap.between(-.045,0)&x.firm.ge(.6)&x.mom5.abs().le(.04),x.cooldown.eq(1)&early,x['Failed breakdown'].eq(1)]
 votes=sum(v.astype(int) for v in tags).clip(upper=3)
 flow=(x.sector.map(tr)-.5).fillna(0)*2+(x.sectorFlow/.05).clip(-1,1).fillna(0)*.5
 cont=(x.impulse>=.05)&x.pull.between(-.15,0)
 order=-x.rHybrid+flow+votes+cont+2*(.5-x.sfvol.rank(pct=True).fillna(.5))
 y=x.loc[order.nlargest(5).index]
 r=1/y.sfvol.clip(.01,.08).fillna(.04)
 return dict(zip(y.symbol,(r/r.sum()*len(y)/5).clip(upper=.4)))

def snapshot(df,books,results):
 dates=pd.DatetimeIndex(sorted(df.date.unique()))
 day=dates[-1];stamp=str(day.date())
 a=hybrid(features(df[df.date.isin(dates[-170:])].copy()))
 a['display']=a.sector
 a['sector']=a.sector.map(CROSS).fillna(a.sector)
 x=a[a.date==day].copy()
 if len(x)<5:raise ValueError('Incomplete expert pool')
 E=seed('state').set_index('date')
 gate=seed('gate')
 hist=seed('history')
 extra=[];cells=[]
 for date,book in sorted(books.items()):
  ts=pd.Timestamp(date)
  E.loc[ts,['breadth','vol','points']]=[book['breadth'],book['vol'],book['points']]
  for h in HS:
   record=results.get(date+'/'+str(h))
   if not record:continue
   for k,v in record['feedback'].items():E.loc[ts,k+str(h)]=v
   if h==5:
    for sector,values in record['experts'].items():extra.append([ts,sector,*values])
    for typ,v in record['cells'].items():cells.append([ts,book['market'],typ,v])
 if cells:gate=pd.concat([gate,pd.DataFrame(cells,columns=gate.columns)],ignore_index=True)
 if extra:hist=pd.concat([hist,pd.DataFrame(extra,columns=['date','sector',*EX])],ignore_index=True)
 E.loc[day,'breadth']=x.fast.mean()
 E['delta']=E.breadth.diff(5)
 good=a['First breakout'].eq(1)&a.y5.notna()
 success=a.y5[good].gt(.6).groupby(a.date[good]).mean().reindex(dates).shift(8).rolling(40,min_periods=12).mean().iloc[-1]
 E.loc[day,'success']=success
 peers=x.groupby('sector').fast.agg(['mean','size'])
 part=peers.loc[peers['size']>=5,'mean'].ge(.5).mean()
 vol=x.sfvol.median()
 recent=a[a.rHybrid<=5].groupby('date').y5.mean().reindex(dates).shift(8).rolling(40,min_periods=20).mean().iloc[-1]
 points=sum(map(int,[x.fast.mean()>=.5,(x.fast.mean() if pd.isna(part) else part)>=.5,vol<=1.2*E.vol.iloc[:-1].tail(126).median(),success>=.45,recent>.6]))
 E.loc[day,'points']=points
 win=winners(hist,E.index)
 experts=portfolios(x,E,win)
 x['rV4']=x.V4.rank(ascending=False,method='first')
 x['rUpside']=x.Upside.rank(ascending=False,method='first')
 possible=eligible(x)
 start=day.to_period('M').start_time
 tail=E.index[E.index<start]
 train=gate[(gate.date<=tail[-6])&gate.market.eq(x.market.iloc[0])].groupby('type').y5.agg(['size','sum'])
 allowed=train[(train['size']>=20)&(train['sum']>0)].index
 k=min(5,int((possible&x.type.isin(allowed)).sum()))
 slots={}
 for h in HS:
  full,source=choose(E,h)
  limit=5 if full else k
  scale=min(1.,points/4)**(1 if full else 2)
  slots[str(h)]=dict(limit=limit,source=source,scale=scale)
 top=x.nsmallest(5,'rHybrid').symbol.tolist()
 sector=x.nlargest(5,'sectorScore').symbol.tolist()
 adaptive=x.nlargest(5,'score').symbol.tolist()
 now=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30)))
 cutoff=(day+pd.offsets.BDay()).date()
 return dict(day=stamp,created=now.isoformat(),forward=bool(books) and now<dt.datetime.combine(cutoff,dt.time(9,15),tzinfo=now.tzinfo),
  market=x.market.iloc[0],breadth=float(x.fast.mean()),vol=float(vol),points=points,slots=slots,timed=k,experts=experts,
  cells=x[possible].groupby('type').symbol.agg(list).to_dict(),plus=plus(a,x),top=top,sector=sector,adaptive=adaptive,
  rows=json.loads(x[x.rHybrid<=60].sort_values('rHybrid')[['symbol','display','sector','expert','route','group','score','sectorScore']].to_json(orient='records')))


def weights(book,h):
 s=book['slots'][str(h)]
 base={k:.2 for k in book['top']}
 switch={k:.2 for k in book['top'][:s['limit']]}
 a=book['adaptive']
 routed=a[:s['limit']] if s['source']=='Switch' else a
 scale=s['scale'] if s['source']=='V4.4' else 1.
 return dict(zip(NAMES,[base,switch,{k:.2 for k in a},{k:.2*scale for k in routed},{k:.2 for k in book['sector']}]))

def settle(book,h,prices,dates):
 portfolios=weights(book,h)
 other={'Hybrid':portfolios['Original Hybrid'],'Switch':portfolios['Adaptive Switch'],
        'Timed Hybrid':{k:.2 for k in book['top'][:book['timed']]},
        'V4.4':{k:w*book['slots'][str(h)]['scale'] for k,w in book['plus'].items()}}
 names=set().union(*portfolios.values(),*other.values())
 if h==5:names.update(set().union(*book['experts'].values(),*book['cells'].values()))
 net={}
 for name in names:
  if name not in prices.index.levels[0]:continue
  b=prices.loc[name].reindex(dates[:h])
  if b.close.isna().any() or b.breaks.any() or not b.high.iloc[0]>b.low.iloc[0] or not b.open.iloc[0]>0:continue
  net[name]=float(100*(b.close.iloc[-1]/b.open.iloc[0]-1)-.6)
 def pnl(w):return sum(net.get(k,0)*v for k,v in w.items())
 stats={}
 for m,w in portfolios.items():
  filled=[k for k in w if k in net and w[k]>0]
  stats[m]=dict(net=pnl(w),used=sum(w[k] for k in filled),filled=len(filled),wins=sum(net[k]>0 for k in filled))
 experts={};cells={}
 if h==5:
  experts={k:[net.get(i) for i in names] for k,names in book['experts'].items()}
  for k,symbols in book['cells'].items():
   valid=[net[i] for i in symbols if i in net]
   if valid:cells[k]=float(np.mean(valid))
 return dict(stats=stats,feedback={k:pnl(v) for k,v in other.items()},experts=experts,cells=cells)

def summary(books,ledger):
 rows=[]
 for h in HS:
  for market in ['All',*sorted({b['market'] for b in books.values()})]:
   valid=[r for k,r in ledger.items() if k.endswith('/'+str(h)) and books[k[:10]]['forward'] and market in ('All',books[k[:10]]['market'])]
   if not valid:continue
   for name in NAMES:
    values=[r['stats'][name] for r in valid]
    n=sum(v['filled'] for v in values)
    rows.append(dict(h=h,market=market,model=name,days=len(values),filled=n,net=round(float(np.mean([v['net'] for v in values])),4),
                     used=round(float(np.mean([v['used'] for v in values]))*100,2),win=round(100*sum(v['wins'] for v in values)/n,2) if n else None))
 return rows

def run():
 day,df=history()
 BOOK.mkdir(exist_ok=True)
 dates=pd.DatetimeIndex(sorted(df.date.unique()))
 books={p.stem:json.loads(p.read_text()) for p in BOOK.glob('20??-??-??.json')}
 path=BOOK/'results.json'
 ledger=json.loads(path.read_text()) if path.exists() else {}
 prices=df.set_index(['symbol','date']).sort_index()
 for stamp,book in books.items():
  if pd.Timestamp(stamp) not in dates:continue
  future=dates[dates>stamp]
  for h in HS:
   key=stamp+'/'+str(h)
   if key not in ledger and len(future)>=h:ledger[key]=settle(book,h,prices,future)
 if day not in books:
  book=snapshot(df,books,ledger)
  assert book['day']==day and len(set(book['top']))==5
  text=json.dumps(book,allow_nan=False,separators=(',',':'))
  with (BOOK/(day+'.json')).open('x') as stream:stream.write(text)
  books[day]=book
 feed={k:v for k,v in books[day].items() if k in ['day','forward','market','rows','slots','points','top','adaptive','sector']}
 feed['stats']=summary(books,ledger)
 feed['sessions']=sum(b['forward'] for b in books.values())
 feed['names']=NAMES
 for file,payload in [('results',ledger),('latest',feed)]:
  temp=BOOK/(file+'.tmp')
  temp.write_text(json.dumps(payload,allow_nan=False,separators=(',',':')))
  temp.replace(BOOK/(file+'.json'))
 print(day,len(feed['rows']),len(ledger))
if __name__=='__main__':run()

