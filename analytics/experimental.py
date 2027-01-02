"""North Flow frozen forward experiment. Independent from the live production ranking."""
from pathlib import Path
import json, datetime as dt
import pandas as pd,numpy as np
from analytics.v48 import DATA,history
BOOK=DATA/'experimental'
DAYS=[1,3,5,10,15,20,30,40,60,120]
MODELS=['V4.8','V5.3','Warning','Timing','Exposure','V5.5']
def load(day):
 p=BOOK/'latest.json'
 if p.exists():
  data=json.loads(p.read_text(encoding='utf8'))
  if data['day']==str(day)[:10]:
   feed=DATA/'experts/latest.json'
   if feed.exists():
    experts=json.loads(feed.read_text(encoding='utf8'))
    if experts['day']==data['day']:data['experts']=experts
   return data

def inputs(df):
 from analytics.v48_engine import score,features
 dates=pd.DatetimeIndex(sorted(df.date.unique()))
 raw=df[df.date.isin(dates[-170:])].copy()
 g=score(raw).sort_values('symbol').reset_index(drop=True)
 universe=features(raw)
 a=universe[universe.date==dates[-1]].copy()
 cls=pd.read_csv(DATA/'classification_v3.csv').drop_duplicates('symbol').set_index('symbol')
 a['industry']=a.symbol.map(cls.industry)
 for col,prefix,n in [('sector','s',5),('industry','i',3)]:
  for name,v in [('mom5',a.mom5),('up',a.mom5.gt(0).astype(float)),('busy',a.rvol.gt(1).astype(float))]:
   group=v.groupby(a[col])
   count=group.transform('count')-1
   g[prefix+name]=g.symbol.map(pd.Series(((group.transform('sum')-v)/count.where(count>=n)).values,index=a.symbol))
 listings=pd.read_csv(DATA/'nse_listings.csv').drop_duplicates('symbol').set_index('symbol')
 g['age53']=(dates[-1]-pd.to_datetime(g.symbol.map(listings.listed),errors='coerce')).dt.days
 def get(k):return raw.pivot(index='symbol',columns='date',values=k).reindex(index=g.symbol,columns=dates[-81:]).to_numpy(float)
 ix=0
 f=1
 c=get('close')*f
 c[(ix<0)|(get('breaks')!=0)]=np.nan
 l=get('low')*f;h=get('high')*f
 delta=np.diff(c,axis=1)
 gain=np.zeros(len(g));loss=gain.copy();cnt=gain.copy();r=np.full(c.shape,np.nan)
 for i,v in enumerate(delta.T,1):
  ok=np.isfinite(v)
  cnt=np.where(ok,cnt+1,0)
  def update(prev,inc):return np.where(ok,prev+(inc-prev)/np.clip(cnt,1,14),0)
  gain=update(gain,v.clip(0));loss=update(loss,(-v).clip(0))
  r[:,i]=np.where(cnt>=14,100*gain/np.maximum(gain+loss,1e-12),np.nan)
 def piv(m):
  a=m[:,-45:]
  return (a[:,2:-2]<np.minimum(a[:,:-4],a[:,1:-3]))&(a[:,2:-2]<=np.minimum(a[:,3:-1],a[:,4:]))
 hidden=[];touch=[]
 for j,(a,b) in enumerate(zip(piv(c),piv(l))):
  u=np.flatnonzero(a)+38;w=np.flatnonzero(b)+38
  hidden.append(len(u)>=2 and u[-1]>=73 and u[-1]-u[-2]>=4 and c[j,u[-1]]>c[j,u[-2]] and r[j,u[-1]]<r[j,u[-2]] and c[j,-1]>c[j,u[-1]])
  good=False
  if len(w)>=3 and w[-1]>=73 and np.isfinite(c[j,-45:]).all():
   k=w[-1]
   for i in w[w<=k-10]:
    slope=(l[j,k]-l[j,i])/(k-i)
    mid=w[(w>=i+5)&(w<=k-5)]
    line=l[j,i]+slope*np.arange(81-i)
    if slope>0 and (l[j,i:]>=line*.98).all() and (abs(l[j,mid]/line[mid-i]-1)<.015).any() and c[j,-1]>=line[-1]:
     good=True;break
  touch.append(good)
 def width(a,b):return h[:,a:b].max(1)/l[:,a:b].min(1)-1
 z=g.copy()
 z['Pivot']=hidden;z['Touch']=touch
 z['Contract']=(width(-31,-16)>width(-16,-6))&(width(-16,-6)>width(-6,-1))&(get('volume')[:,-6:-1].mean(1)<get('volume')[:,-21:-6].mean(1))&np.isfinite(c[:,-31:]).all()
 z['Tappa']=(r[:,-20:-5].max(1)>=79)&(r[:,-5:].min(1)>=55)&(r[:,-5:].min(1)<=63)&(r[:,-1]>r[:,-2])
 z['r14']=r[:,-1]

 x=z
 o=get('open')
 x['openGap']=o[:,-1]/c[:,-2]-1
 x['body']=c[:,-1]/o[:,-1]-1
 x['wick']=(h[:,-1]-np.maximum(o[:,-1],c[:,-1]))/np.maximum(.00001,h[:,-1]-l[:,-1])
 x['pivot']=h[:,-6:-1].max(1);x['high']=h[:,-1]
 x['dist']=x.close/x["pivot"]-1
 pivot=np.full(len(g),np.nan)
 for j in range(70,79):
  p=h[:,j-5:j].max(1)
  use=(c[:,j]>p)&(c[:,j+1:80].min(1)<p)&np.isfinite(c[:,j-5:]).all(1)
  pivot[use]=p[use]
 x['recover']=(c[:,-2]<pivot)&(c[:,-1]>pivot)
 x['stalled']=(c[:,-2]<pivot)&(c[:,-1]<=pivot)
 x['exhaust']=(x.openGap>=.02)&((x.body<0)|(x.wick>.45))
 x['breakout']=x.gap>0
 flags=dict(VCP=x.Contract|x['VCP release'].eq(1),Trendline=x.Touch,Divergence=x.Pivot,Tappa=x.Tappa,EMA=x[['EMA 9 bounce','EMA 21 bounce','EMA 50 bounce']].max(axis=1).eq(1),IPO=x.age53.between(25,365)&x.date.ge('2012-09-01')&(x.coil<1)&(x.dry<1)&(x.dist>-.1),Strike=x.recover|x['Second Strike'].eq(1),Sympathy=(x.sup>.55)&(x.smom5>x.mom5)&(x.smom5>0)&(x.mom20>-.05),Stage2=x['Stage two transition'].eq(1)|((x.trend>0)&(x.mom20>0)&(x.coil<.8)&(x.dry<1)))
 f=pd.DataFrame(flags).add_prefix('tag_')
 x['phase']=np.select([x.exhaust,x.stalled,x.recover,x.mom5.gt(.1),x.breakout,(x.dist>=-.03)&(x.firm>.6)&(x.rvol>=.8),x.dist>=-.06],['Exhausted','Failed','Recovering','Extended','Triggered','Ready','Approaching entry'],'Developing')
 x=pd.concat([x,f],axis=1)
 x['lag53']=x.smom5-x.mom5;x['bread53']=x.sup*x.firm
 for name in ['Choppy','Correction','Mixed','Recovery','Uptrend']:x[name]=x.market.eq(name)
 for name in ['Approaching entry','Developing','Exhausted','Extended','Failed','Ready','Recovering','Triggered']:x[name]=x.phase.eq(name)
 x['tags']=[[k for k,v in zip(flags,row) if v] or ['Other'] for row in f.values]
 br=universe.groupby('date').fast.mean()
 return x,bool(br.iloc[-1]<.4 and br.iloc[-1]<br.iloc[-6])

def infer(x):
 with np.load(Path(__file__).with_suffix('.npz')) as w:
  def design(n):
   v=x[list(w[n+'features'])].astype(float).values
   if n=='54':a=np.clip(np.nan_to_num(v,nan=0,posinf=0,neginf=0),-10,10)
   else:a=np.nan_to_num(np.clip((v-w[n+'mu'])/w[n+'sd'],-4,4))
   return np.column_stack([np.ones(len(v)),a])
  A=design('53')
  def utility(k):return (A@w['53'+k])@np.array([.45,.25,.12,.18,1,-2,2])
  mix=utility('2');den=np.ones(len(x))
  for tag,count in zip(w['names'],w['counts']):
   if count<150:continue
   weight=x['tag_'+tag].to_numpy(float)*count/(count+800)
   mix+=weight*utility(tag);den+=weight
  rank=.55*(-x['V4.8']).rank(pct=True)+.45*pd.Series(mix/den).rank(pct=True)
  x['V5.3']=rank.rank(ascending=False,method='first').astype(int)
  x['Original']=1
  for k in ['drive','reclaim','reset','turn']:x[k]=0
  x['strength']=x.mom1*x.firm;x['spark']=x.rvol.clip(0,4)*x.firm
  x['sympathy']=x.lag53;x['anchor']=(30-x['V5.3'])/60
  x['compression']=x.coil*x.dry
  x['prediction']=design('54')@w['54']
  tags=x[['tag_'+k for k in w['names']]+['Original']].to_numpy(float)
  x['tilt']=tags@w['tilt']/tags.sum(1)
  x['fragile']=x.prediction+.65*x.tilt
  x['warning']=x.fragile.rank(pct=True)<=.25
  x['exhaustion']=x.exhaust;x['pull']=x.mom1*x.firm
  x['support']=x.firm*x.rvol.clip(0,4);x['pressure']=x.bread*x.mom5
  p=design('55')@w['55']
  x['entry']=np.where(p.max(1)<.15,'Open',np.array(['Open','Pullback','Reclaim','Strike'])[p.argmax(1)])
 return x



def trigger(row,b):
 if row['entry']=='Open':return 0
 prior=[row['close']]
 for i,bar in enumerate(b.iloc[:3].itertuples(),1):
  if row['entry']=='Pullback' and bar.low<=row['close'] and bar.close>=.99*row['close'] and bar.close>bar.open:return i
  if row['entry']=='Reclaim' and bar.close>row['high']:return i
  if row['entry']=='Strike' and min(prior)<row['pivot']<max(prior) and bar.close>row['pivot']:return i
  prior.append(bar.close)
 return None

def mark(snapshot,prices,dates):
 out=[]
 for row in snapshot['rows']:
  b=prices.loc[row['symbol']].reindex(dates) if row['symbol'] in prices.index.levels[0] else None
  if b is None or b.close.isna().any() or b.breaks.any():
   out.append([None,None]);continue
  def price(j):
   if j is None or j>=len(b):return None
   bar=b.iloc[j]
   if not bar.open>0 or bar.high<=bar.low:return None
   return round(100*(b.close.iloc[-1]/bar.open-1)-.6,5)
  out.append([price(0),price(trigger(row,b))])
 return out

def aggregate(books,ledger):
 totals={}
 for key,returns in ledger.items():
  stamp,h=key.split('/')
  snap=books[stamp]
  if not snap['forward']:continue
  for row,(immediate,timed) in zip(snap['rows'],returns,strict=True):
   for model in MODELS:
    rank=row['V4.8' if model=='V4.8' else 'V5.3']
    if rank>15:continue
    v=timed if model in ('Timing','V5.5') else immediate
    size=snap['exposure'] if model in ('Exposure','V5.5') else .5 if model=='Warning' and row['warning'] else 1
    for tag in ['All',*row['tags']]:
     for market in ['All',snap['market']]:
      cell=totals.setdefault((int(h),model,tag,market),[0,0,0.,0.,0])
      cell[0]+=1
      if v is not None:
       cell[1]+=1;cell[2]+=size*v;cell[3]+=size;cell[4]+=int(v>0)
 return [dict(h=h,model=m,setup=s,market=g,slots=n,filled=f,net=round(v/n,4),used=round(100*a/n,2),win=round(100*w/f,2) if f else None) for (h,m,s,g),(n,f,v,a,w) in sorted(totals.items())]

def run():
 day,df=history()
 BOOK.mkdir(exist_ok=True)
 dates=pd.DatetimeIndex(sorted(df.date.unique()))
 books={p.stem:json.loads(p.read_text()) for p in BOOK.glob('20??-??-??.json')}
 ledger=json.loads((BOOK/'results.json').read_text()) if (BOOK/'results.json').exists() else {}
 prices=df.set_index(['symbol','date']).sort_index()
 for stamp,snap in books.items():
  if not snap['forward'] or pd.Timestamp(stamp) not in dates:continue
  future=dates[dates>stamp]
  for h in DAYS:
   key=stamp+'/'+str(h)
   if key not in ledger and len(future)>=h:ledger[key]=mark(snap,prices,future[:h])
 if day not in books:
  x,weak=inputs(df)
  x=infer(x)
  assert x.symbol.is_unique and len(x)>0
  # Use only mature, originally published baskets. The cold-start window is disclosed.
  trail=[]
  for key,rets in sorted(ledger.items()):
   stamp,h=key.split('/')
   if h=='10' and (dates>stamp).sum()>10:
    trail.append(sum((r[0] or 0) for a,r in zip(books[stamp]['rows'],rets) if a['V5.3']<=15)/15)
  cold=len(trail)>=63 and np.mean(trail[-63:])<0
  exposure=1-.25*weak-.25*cold
  fields=['symbol','sector','close','high','pivot','V4.8','V5.3','r14','tags','phase','entry','warning','reason']
  now=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30)))
  date=dt.date.fromisoformat(day)
  nextday=date+dt.timedelta(days=1)
  while nextday.weekday()>4:nextday+=dt.timedelta(days=1)
  forward=bool(books) and now<dt.datetime.combine(nextday,dt.time(9,15),tzinfo=now.tzinfo)
  books[day]=dict(day=day,created=now.isoformat(),forward=forward,market=x.market.iloc[0],exposure=exposure,weak=weak,cold=bool(cold),history=min(63,len(trail)),rows=json.loads(x.sort_values('V5.3')[fields].to_json(orient='records')))
  with (BOOK/(day+'.json')).open('x') as file:json.dump(books[day],file,allow_nan=False)
 payload=dict(**books[day],days=DAYS,stats=aggregate(books,ledger),sessions=sum(b['forward'] for b in books.values()),models=MODELS)
 for file,data in [('results',ledger),('latest',payload)]:
  temp=BOOK/(file+'.tmp')
  temp.write_text(json.dumps(data,allow_nan=False,separators=(',',':')))
  temp.replace(BOOK/(file+'.json'))
 print(day,len(payload['rows']),payload['sessions'],len(ledger))

if __name__=='__main__':run()

