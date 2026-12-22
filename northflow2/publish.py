"""Export the latest published session without writing to the original database."""
from pathlib import Path
import json, sqlite3, sys
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analytics.session_caps import session_caps

DATA = ROOT / 'data'
OUT = ROOT / 'northflow2/public/data'
OUT.mkdir(exist_ok=True, parents=True)
db = sqlite3.connect((DATA/'market_flow.db').as_uri()+'?mode=ro&immutable=1',uri=True)
day = db.execute('select max(date) from daily_prices').fetchone()[0]
q = pd.read_parquet(DATA/'quality_scan.parquet')
assert set(q._day)=={day} and q.symbol.is_unique
r = pd.read_sql_query("""select p.symbol,p.close,p.volume,p.delivery_percentage as delivery,
m.return_1d as change,m.return_5d as week,m.return_20d as month,m.ema20,m.ema50,m.is_breakout_20d as breakout
from daily_prices p join stock_metrics m using(symbol,date) where p.date=?""",db,params=[day])
q=q[['symbol','company_name','industry','macro_sector','rs_20d','reason','avg_cr','eligible','rsi14','volume_ratio','pattern','rank_score','state']].merge(r,on='symbol',how='left',validate='1:1')
caps=session_caps(day)
q['cap']=q.symbol.map(caps)
q['listed']=q.symbol.map(pd.read_csv(DATA/'nse_listings.csv').set_index('symbol').listed)
indices=pd.read_csv(DATA/'overview_indices.csv').sort_values('date')
indices=indices[indices.date<=day].copy()
indices['change']=indices.groupby('index_name').close.pct_change()*100
indices=indices.groupby('index_name').tail(1)
frames=[pd.read_parquet(p,columns=['date','symbol','open','high','low','close','volume']) for p in sorted((DATA/'chart_history').glob('*.parquet'))]
frames.append(pd.read_sql_query("select date,symbol,open,high,low,close,volume from daily_prices",db,parse_dates=['date']))
bars=pd.concat(frames,ignore_index=True).drop_duplicates(['symbol','date'],keep='last')
bars=bars[bars.symbol.isin(q.symbol)&(bars.date<=day)&(bars.low>0)&(bars.high>=bars[['open','close','low']].max(axis=1))&(bars.low<=bars[['open','close']].min(axis=1))].dropna(subset=['open','high','close']).sort_values('date')
bars['date']=bars.date.dt.strftime('%Y-%m-%d')
ids={}
for stale in OUT.glob('*.json'):
    if stale.stem.isdecimal():
        stale.unlink()
for i,(name,data) in enumerate(bars.groupby('symbol')):
    ids[name]=str(i)+"-"+day
    data.drop(columns='symbol').to_json(OUT/f'{ids[name]}.json',orient='values')
q['file']=q.symbol.map(ids)
assert q.close.notna().sum()>0 and not q[q.close.notna()].file.isna().any()
def records(frame): return json.loads(frame.to_json(orient='records',double_precision=6))
meta=dict(day=day,stocks=len(q),charts=len(ids),caps=int(q.cap.count()))
(OUT/'status.json').write_text(json.dumps(meta))
(OUT/'market.json').write_text(json.dumps(dict(**meta,indices=records(indices),rows=records(q)),separators=(',',':')))
print(meta)

assets=ROOT/'dashboard/assets'
page=(assets/'watchlists.html').read_text(encoding='utf8')
store='\n'.join((assets/f).read_text(encoding='utf8') for f in ['company_mark.js','watch_store.js'])
quotes=q[['symbol','company_name','close','change','delivery','volume_ratio']].rename(columns={'change':'return_1d','delivery':'delivery_percentage'}).set_index('symbol').to_json(orient='index')
page=page.replace('/*STORE*/',store).replace('/*QUOTES*/',quotes.replace('<',r'\u003c')).replace('/*MODE*/','"dark"')
(OUT/'lists.html').write_text(page,encoding='utf8')

from research import publish_research
publish_research(day,db,OUT,q,DATA)
