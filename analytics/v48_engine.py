# Frozen daily V4.8 inference. See docs/v48.md.
import json,gzip
from pathlib import Path
import pandas as pd
import numpy as np
from analytics.behaviour import strikes

weights=json.loads(gzip.decompress(Path(__file__).with_name('v48.json.gz').read_bytes()))

def features(df):
 d=df.set_index(['date','symbol']).sort_index()
 dates=pd.DatetimeIndex(sorted(d.index.get_level_values(0).unique()))
 names=pd.DataFrame(index=sorted(d.index.get_level_values(1).unique()))
 def mat(k):return d[k].unstack().reindex(columns=names.index,index=dates).astype('float32')
 c,o,h,l,v=map(mat,['close','open','high','low','volume'])
 factor=mat('factor').fillna(1).cumprod()
 cashflows=(mat('cash').fillna(0)*factor).cumsum()
 raw=c
 c,o,h,l,v=c*factor,o*factor,h*factor,l*factor,v/factor
 r=mat('r')
 turn=mat('turnover')
 bad=mat('breaks').fillna(1).eq(1)
 cash=turn.rolling(7).mean()/1e7
 ok=(bad.rolling(60).sum()==0)&(raw>=10)&(mat('eq')==1)&(turn.rolling(20).mean()>=1e7)&(v.rolling(7).mean()*factor>=40000)&(cash>1)&(h>l)
 ii,jj=np.where(ok & (dates>=dates[-70])[:,None])
 a=pd.DataFrame(dict(date=dates[ii],symbol=names.index[jj],t=ii))
 def add(k,x):a[k]=x.to_numpy()[ii,jj].astype('float32')
 def ret(n):return c/c.shift(n)-1
 a['sector']=d.sector.reindex(pd.MultiIndex.from_frame(a[['date','symbol']])).values
 add('sfvol',r.rolling(20).std());add('eff10',c.diff(10).abs()/c.diff().abs().rolling(10).sum())
 add('tight',(h.rolling(3).max()-l.rolling(3).min())/c)
 add('higher',l.rolling(3).min()/l.shift(3).rolling(5).min()-1)
 add('liquid',np.log(turn.rolling(20).mean()))
 add('fast',c>c.rolling(20).mean());add('day',r);add('tom',r.shift(-1).where(~bad.shift(-1,fill_value=True)))
 add('value',turn);add('low',l);add('ema21',c.ewm(span=21,adjust=False).mean())
 add('floorPrev',l.shift().rolling(5).min())
 add('turn',cash);add('close',c)
 e=c.ewm(span=20,adjust=False).mean();e50=c.ewm(span=50,adjust=False).mean()
 vol=v/v.shift().rolling(20).mean()
 add('V32',(30*(c>=e50)+25*((ret(20)+.15)/.3).clip(0,1)+25*(c>=e)+10*vol.clip(0,2)).round(1))
 for n in [1,3,5,10,15,20]:add('mom'+str(n),ret(n))
 add('trend',c/e-1);add('slow',c/e50-1)
 add('eff',(c-c.shift(20))/c.diff().abs().rolling(20).sum())
 add('risk',r.rolling(20).std())
 add('coil',r.rolling(5).std()/r.rolling(20).std())
 add('rvol',vol);add('dry',v.rolling(5).mean()/v.rolling(20).mean())
 prev=h.shift().rolling(20).max()
 add('firm',(c-l)/(h-l));add('gap',c/prev-1)
 add('squat',(c.shift()>prev.shift())&(c<prev.shift()))
 add('reclaim',(l<=e)&(c>e)&(c>c.shift()))
 add('reversal',(ret(5).shift()<-.04)&(c>h.shift()))
 add('advance',c>e)
 add('impulse',ret(20).shift(3));add('pull',c/h.rolling(23).max()-1)
 add('prior',h.shift());add('ceiling',prev);add('floor5',l.shift().rolling(5).min())
 delta=c.diff()
 gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
 loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
 rsi=100*gain/(gain+loss)
 add('RSI',rsi)
 liquid=ok
 ma=c.rolling(20).mean()
 breadth=(c>=ma).where(ok).mean(axis=1)
 adv=r.where(ok).median(axis=1).fillna(0)
 efficiency=adv.rolling(10).sum()/adv.abs().rolling(10).sum()
 market=np.select([(breadth>=.6)&(efficiency>.25),(breadth<.4)&(efficiency<-.25),(breadth.shift(5)<.4)&(breadth>=.45),efficiency.abs()<.25],['Uptrend','Correction','Recovery','Choppy'],'Mixed')
 a['market']=market[ii];a['state']='Sparse'
 hot=sb=(c<0);move=ret(5);strength=move
 top=h.shift().rolling(20).max()
 floor=l.shift().rolling(20).min()
 rv=v/v.shift().rolling(20).mean()
 first=liquid&(c>top)&(c.shift()<=top.shift())&(rv>=1.5)
 reclaim,strike=strikes(c,h,l,v,rsi,first,top)
 bounce=(c>c.shift())&(c>=o)&(c>=(h+l)/2)
 support=(l<=floor*1.025)&(c>=floor)&bounce
 setups={'First breakout':first,'Second Strike':strike,'Any reclaim':reclaim,
         'Support reversal':support,'Failed breakdown':support&(l<floor),
         'Channel bounce':support&(top/floor<1.18)&(ma/ma.shift(10)-1).abs().lt(.025),
         'Sector leader':hot&(move>strength)&(c>ma),
         'Sector catch-up':hot&(move<strength-.02)&(move>=-.03)&bounce,
         'Resilient base':(c>ma)&(move>move.where(liquid).median(axis=1).to_numpy()[:,None]+.02)&(top/floor<1.15),
         'Stage two transition':(c>c.rolling(50).mean())&(ma>ma.shift(5))&(ma.shift()<=c.rolling(50).mean().shift())&(ma>c.rolling(50).mean()),
         'RSI range shift':(rsi>=60)&(rsi.shift()<60)&(rsi.shift().rolling(10).min()>=40)&(c>ma)}
 for span in [9,21,50]:
     e=c.ewm(span=span,adjust=False,min_periods=span).mean()
     setups[f'EMA {span} bounce']=(c.shift()>e.shift())&(l<=e)&(c>=e)&bounce
 for k,x in setups.items():add(k,x)
 a['delivery']=a['industryFlow']=a['sectorFlow']=np.nan
 a['deliverySurge']=a['leaderLag']=False
 for k in ['Hidden bullish','Three touches','IPO Launchpad']:a[k]=False
 ema=c.ewm(span=21,adjust=False).mean()
 trend=(c>ema)&(ema>ema.shift(3))
 span=h.shift().rolling(5).max()-l.shift().rolling(5).min()
 add('VCP release',(span<span.shift(5)*.85)&(span.shift(5)<span.shift(10)*.85)&(v.shift().rolling(5).mean()<v.shift(6).rolling(10).mean())&trend&(c>=h.shift().rolling(5).max()))
 add('Base-to-Boost',(prev/l.shift().rolling(20).min()<=1.15)&(c.shift(20)>1.1*c.shift(60))&(c>e50)&(c>=l.shift().rolling(20).min()))
 add('RSI Tappa',(rsi.shift().rolling(12).max()>=78)&(rsi.shift().rolling(4).min()>=55)&(rsi.shift().rolling(4).min()<=65)&trend&(rsi>=55)&(rsi<=80)&(l<=ema*1.02))
 a['cooldown']=a.RSI.between(40,48)&(a.mom20>0)
 a['RSI reset']=a.cooldown
 a['silent']=a.gap.between(-.06,0)&(a.dry<.85)&(a.coil<.85)&(a.trend>0)&(a.mom5.abs()<.035)
 for n in [5]:
  valid=(h.shift(-1)>l.shift(-1))&(c.rolling(n).count().shift(-n)==n)&(bad.rolling(n).sum().shift(-n)==0)
  add('y'+str(n),(((c.shift(-n)+cashflows.shift(-n)-cashflows.shift(-1))/o.shift(-1)-1)*100).where(valid))
 a['breadth']=a.groupby('date').advance.transform('mean')
 a['strength']=a.groupby('date').mom20.rank(pct=True)
 a['improve']=a.strength-a.set_index(['t','symbol']).strength.reindex(pd.MultiIndex.from_arrays([a.t-5,a.symbol])).values
 a['breakout']=a.gap>0
 keys=['date','sector']
 def other(x):
  g=x.groupby([a.date,a.sector])
  return ((g.transform('sum')-x)/(g.transform('count')-1)).where(g.transform('count')>=6)
 a['sectorFlow']=other(a.mom5)
 sb=other(a.fast)
 a['state']=np.select([(sb>=.6)&(a.sectorFlow>=.02),(sb<.4)&(a.sectorFlow<0),sb.isna()],['Strong','Weak','Sparse'],'Neutral')
 a['Sector leader']=(a.state=='Strong')&(a.mom5>a.sectorFlow)&(a.fast==1)
 a['leaderLag']=(a.sectorFlow>.025)&a.mom5.between(-.03,.01)&a.gap.between(-.10,0)
 a['Sector catch-up']=a.leaderLag&(a.state=='Strong')&(a.firm>.5)
 return a

def hybrid(a):
 pats=["First breakout", "Second Strike", "Any reclaim", "Support reversal", "Failed breakdown", "Channel bounce", "Sector leader", "Sector catch-up", "Resilient base", "Stage two transition", "RSI range shift", "EMA 9 bounce", "EMA 21 bounce", "EMA 50 bounce", "Hidden bullish", "RSI Tappa", "VCP release", "Three touches", "Base-to-Boost", "RSI reset"]
 cols='V32 mom1 mom3 mom5 mom10 mom20 trend slow eff risk coil rvol dry delivery firm gap turn sectorFlow industryFlow improve RSI'.split()
 parts=['silent','squat','reversal','leaderLag','cooldown','deliverySurge','IPO Launchpad']+pats
 Z={}
 for k in cols:
  x=a[k].replace([np.inf,-np.inf],np.nan)
  Z[k]=(x.groupby(a.t).rank(pct=True)-.5).fillna(0).astype('float32')
 for k in parts:Z[k]=a[k].eq(True).astype('float32')
 for k in ['mom5','mom20','risk','trend','coil','rvol','sectorFlow','improve','firm','gap','First breakout','Support reversal','silent','Second Strike']:
  Z[k+'_breadth']=Z[k]*(a.breadth-.5)*2
 for k in ['mom5','trend','gap','rvol','coil','risk','RSI']:
  Z[k+'_curve']=Z[k]**2
 Z['quietFlow']=Z['dry']*Z['sectorFlow']
 Z['volConfirm']=Z['rvol']*Z['firm']
 Z['sectorLag']=Z['mom5']*Z['sectorFlow']
 X=pd.DataFrame(Z).to_numpy(dtype=np.float32)

 a['V4'],a['Upside']=(X@np.array(weights['hybrid'])).T
 a['rHybrid']=(a.groupby('date').V4.rank(ascending=False,method='first')+a.groupby('date').Upside.rank(ascending=False,method='first')).groupby(a.date).rank(method='first')
 return a

def score(x):
 x=hybrid(features(x))
 t=x.date
 ex=pd.DataFrame({'breadth':x.groupby(t).fast.mean()})
 good=x['First breakout'].eq(1)&x.y5.notna()
 ex['success']=x.y5[good].gt(.6).groupby(t[good]).mean().reindex(ex.index).shift(8).rolling(40,min_periods=12).mean()
 ex["delta"]=ex.breadth.diff(5)
 E=ex
 peers=x.groupby(['date','sector'])
 count=peers.fast.transform('size')-1
 breadth=((peers.fast.transform('sum')-x.fast)/count.where(count>=5))
 rel=((peers.mom5.transform('sum')-x.mom5)/(peers.mom5.transform('count')-1).where(lambda v:v>=5))-x.groupby(t).mom5.transform('mean')
 known=breadth.notna()&rel.notna()
 hot=known&(breadth>=.55)&(rel>0)
 cold=known&(breadth<.4)&(rel<0)
 x['group']=np.select([hot,cold,known],['Leading','Lagging','Neutral'],'Unknown')
 weak=t.map(E.breadth)<.45
 rising=t.map(E.delta)>0
 failing=t.map(E.success)<.45
 x['context']=np.select([weak&rising,weak,failing],['Recovery','Weakening','Failures'],'Normal')
 cont=(x.impulse>=.05)&x.pull.between(-.15,0)
 strike=x['Second Strike'].eq(1)
 rev=(x['Failed breakdown'].eq(1)|x['Support reversal'].eq(1))&x.firm.ge(.55)&x.rvol.ge(1)
 fresh=x['First breakout'].eq(1)
 risk=x.sfvol.groupby(t).rank(pct=True).fillna(.5)
 # scores in rank positions
 base=-x.rHybrid
 sec=np.select([hot,cold],[2.,-2.],0.)
 def score(useSector,stock,second=True):
  lead=hot if useSector else False
  protect=(weak&~rising)|(cold if useSector else False)
  route=np.select([strike&second,rev&(weak|failing),cont&(~protect|lead),protect],['Second Strike','Reversal','Continuation','Defensive'],'Hybrid') if stock else np.full(len(x),'Hybrid')
  shift=np.select([route=='Second Strike',route=='Reversal',route=='Continuation',route=='Defensive'],[5.,3.,2.,4*(.5-risk)],0.)
  if stock:shift-=4*(failing&fresh&~strike).astype(float)+3*x.squat.astype(float)
  return base+shift+(sec if useSector else 0),route

 val,_=score(True,True)
 x['expert']=val.groupby(t).rank(ascending=False,method='first')<=5
 x=x.sort_values(['symbol','date'])
 pivot=x.ceiling.where(x.squat.eq(1)).groupby(x.symbol).transform(lambda v:v.shift().rolling(8,min_periods=1).max())
 second=x['Second Strike'].eq(1)|((x.close>pivot)&(x.close.groupby(x.symbol).shift()<=pivot)&(x.firm>=.6)&(x.rvol>=1))
 x['second']=second
 x=x[x.rHybrid<=60].copy()
 x['bounce']=x['Failed breakdown'].eq(1)|x['Support reversal'].eq(1)
 x['cont']=(x.impulse>=.05)&x.pull.between(-.15,0)
 x['early']=x.gap.between(-.05,0)&x.coil.lt(.8)&x.dry.lt(.9)
 x['setup']=np.select([x.second,x.bounce,x.early,x.cont,x['First breakout'].eq(1)],['Re-entry','Reversal','Pre-breakout','Continuation','Breakout'],'Other')
 x['bread']=x.date.map(ex.breadth)
 x['failure']=x.date.map(ex.success)<.45
 x['weak']=x.bread<.45
 x['heating']=x.date.map(ex.breadth.diff(5))>0
 x['sectorRel']=x.sectorFlow-x.groupby('date').mom5.transform('mean')
 x.loc[x.sector.isna(),'sectorRel']=np.nan

 a=x[x.date==x.date.max()].copy()
 def infer(key,X):
  coef,offset,history=weights[key]
  return X.to_numpy()@np.array(coef)+offset+(a.symbol+'|'+a.setup).map(history).fillna(0)
 cols='mom1 mom3 mom5 mom10 mom20 firm eff10 tight higher sfvol RSI coil dry rvol gap sectorRel liquid second bounce early cont squat cooldown'.split()+['First breakout','EMA 9 bounce','EMA 21 bounce']
 X=a[cols].astype(float)
 for c in cols:X[c]=X[c].clip(-1e5,1e5).groupby(a.date).rank(pct=True).sub(.5).fillna(0)
 for c in ['weak','failure','heating']:
  for j in ['mom5','bounce','cont','First breakout','sectorRel','firm']:X[c+j]=X[j]*a[c]
 a['meanRank']=0.
 pred=[]

 for key in ['edge5','edge10']:
  a[key]=infer(key,X)
  a['meanRank']+=a[key].rank(ascending=False)/2
 a['recovery']=a.heating&a.weak
 X['expert']=a.expert.astype(float)
 for j in ['firm','mom3','bounce','mom20','rvol','sectorRel','sfvol','second']:
  X['rec'+j]=X[j]*a.recovery

 for key in ['hit3','hit5','hit10','hold','long','survival']:
  a[key]=infer(key,X).clip(0,1)
 def rank(k):return a[k].groupby(a.date).rank(ascending=False).fillna(30)
 burst=.5*rank('hit3')+.3*rank('hit5')+.2*rank('hit10')
 hold=.6*rank('hold')+.4*rank('long')
 base=.45*a.rHybrid+.35*a.meanRank-3*a.expert.astype(float)-2*(a.recovery&a.bounce).astype(float)
 base+=a['First breakout'].eq(1)*(rank('survival')-30)*.08
 out=[]
 for label,val in {'Pulse':.4*a.rHybrid+.6*burst,'Sustain':.4*a.rHybrid+.6*hold,'V4.8':base+.08*burst+.12*hold,'Quality':base+.2*a.meanRank,'Hybrid60':a.rHybrid,'Legacy47':.65*a.rHybrid+.35*a.meanRank}.items():

  a[label]=val.rank(method='first').astype(int)
 a['reason']=np.select([a.setup!='Other',a.expert,a.cooldown.eq(1),a['EMA 9 bounce'].eq(1),a['EMA 21 bounce'].eq(1)], [a.setup,'Sector & stock rank','RSI reset','EMA 9 bounce','EMA 21 bounce'],'Hybrid rank')
 return a

