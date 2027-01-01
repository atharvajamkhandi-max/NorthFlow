"""Write once per session, then mark completed holdings from actual daily bars."""
from pathlib import Path
import json
import sqlite3
import pandas as pd

DATA=Path(__file__).resolve().parents[1]/'data'
BOOK=DATA/'v48'
MODELS={'Balanced':'V4.8','Pulse':'Pulse','Sustain':'Sustain','Quality':'Quality','Hybrid':'Hybrid60','V4.7':'Legacy47'}
DAYS=[1,3,5,10,15,20,30,40]

def load(day):
    file=BOOK/'latest.json'
    if file.exists():
        obj=json.loads(file.read_text(encoding='utf8'))
        if obj['day']==str(day)[:10]:
            return obj
    return None

def history():
    with sqlite3.connect((DATA/'market_flow.db').as_uri()+'?mode=ro&immutable=1',uri=True) as db:
        px=pd.read_sql('select date,symbol,turnover,previous_close from daily_prices',db)
    day=px.date.max()
    df=pd.concat([pd.read_parquet(f) for f in sorted((DATA/'chart_history').glob('*.parquet'))],ignore_index=True)
    df.date=pd.to_datetime(df.date)
    df=df[df.date<=day].sort_values('date').drop_duplicates(['symbol','date'],keep='last')
    if str(df.date.max().date())!=day:raise ValueError('Price archive behind published session')
    px.date=pd.to_datetime(px.date)
    df=df.merge(px,on=['date','symbol'],how='left',validate='1:1')
    df['turnover']=df.turnover.fillna(df.close*df.volume)
    df['r']=df.groupby('symbol').close.pct_change(fill_method=None)
    prior=df.groupby('symbol').close.shift()
    df['breaks']=df.r.abs().gt(.25)|(df.previous_close/prior-1).abs().gt(.02)|df.volume.le(0)|df.low.le(0)
    df['factor']=1.
    df['cash']=0.
    df['eq']=df.symbol.isin(pd.read_csv(DATA/'nse_listings.csv').symbol)
    sec=pd.read_csv(DATA/'classification_v3.csv').drop_duplicates('symbol').set_index('symbol').sector
    df['sector']=df.symbol.map(sec)
    return day,df

def mark(rows,future,prices,h):
    if len(future)<h:return []
    dates=future[:h]
    out=[]
    for row in rows:
        symbol=row['symbol']
        if symbol not in prices:continue
        b=prices[symbol].reindex(dates)
        if b.close.isna().any() or b.breaks.any() or b.high.iloc[0]<=b.low.iloc[0]:continue
        entry=b.open.iloc[0]
        if not entry>0:continue
        out.append([symbol,round(100*(b.close.iloc[-1]/entry-1)-.6,4),round(100*(b.high.max()/entry-1),4)])
    return out

def run():
    from analytics.v48_engine import score
    day,df=history()
    BOOK.mkdir(exist_ok=True)
    file=BOOK/(day+'.json')
    dates=pd.DatetimeIndex(df.date.unique()).sort_values()
    if not file.exists():
        a=score(df[df.date.isin(dates[-170:])].copy())
        assert a.date.eq(pd.Timestamp(day)).all() and a.symbol.is_unique and len(a)>0
        a=a.rename(columns={v:k for k,v in MODELS.items()})
        rows=json.loads(a[['symbol','sector','reason','close','RSI','expert',*MODELS]].sort_values('Balanced').to_json(orient='records'))
        with file.open('x',encoding='utf8') as stream:
            json.dump(rows,stream,allow_nan=False)
    ledger=json.loads((BOOK/'results.json').read_text()) if (BOOK/'results.json').exists() else {}
    prices={}
    for lock in sorted(BOOK.glob('20??-??-??.json')):
        if lock.stem <= '2026-12-31':continue  # retrospective launch seed
        future=dates[dates>lock.stem]
        frozen=json.loads(lock.read_text())
        for h in DAYS:
            key=lock.stem+'/'+str(h)
            if key in ledger or len(future)<h:continue
            if not prices:
                prices={sym:g.set_index('date') for sym,g in df[df.symbol.isin({r['symbol'] for f in BOOK.glob('20??-??-??.json') for r in json.loads(f.read_text())})].groupby('symbol')}
            ledger[key]=mark(frozen,future,prices,h)
    (BOOK/'results.json').write_text(json.dumps(ledger,separators=(',',':')))
    # Per-rank aggregates let each visitor compare the same cutoff across models.
    stats={}
    for key,returns in ledger.items():
        stamp,h=key.split('/')
        frozen=json.loads((BOOK/(stamp+'.json')).read_text())
        outcomes={s:(r,u) for s,r,u in returns}
        for model in MODELS:
            rec=stats.setdefault(h,{}).setdefault(model,dict(days=0,ranks={}))
            rec['days']+=1
            for row in frozen:
                slot=rec['ranks'].setdefault(str(row[model]),[0]*11)
                slot[0]+=1
                if row['symbol'] not in outcomes:continue
                net,up=outcomes[row['symbol']]
                for j,value in enumerate([1,net,int(net>0),*[int(up>=t) for t in [3,5,10,15,20,30,40]]],1):slot[j]+=value
    payload=dict(day=day,rows=json.loads(file.read_text()),stats=stats,models=list(MODELS),days=DAYS,sessions=len(list(BOOK.glob('20??-??-??.json'))))
    (BOOK/'latest.json').write_text(json.dumps(payload,allow_nan=False,separators=(',',':')))
    print(day,len(payload['rows']),len(ledger))

if __name__=='__main__':run()

