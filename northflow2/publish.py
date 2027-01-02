"""Export the latest published session without writing to the original database."""
from pathlib import Path
import json, sqlite3, sys
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analytics.experimental import load as load_experimental
from analytics.v48 import load as load_v48
from analytics.session_caps import session_caps

DATA = ROOT / 'data'
OUT = ROOT / 'northflow2/public/data'
OUT.mkdir(exist_ok=True, parents=True)
db = sqlite3.connect((DATA/'market_flow.db').as_uri()+'?mode=ro&immutable=1',uri=True)
day = db.execute('select max(date) from daily_prices').fetchone()[0]
q = pd.read_parquet(DATA/'quality_scan.parquet')
assert set(q._day)=={day} and q.symbol.is_unique
r = pd.read_sql_query("""select p.symbol,p.close,p.volume,p.turnover/10000000.0 as traded_cr,p.delivery_percentage as delivery,
coalesce(m.return_1d,100.0*(p.close/nullif(p.previous_close,0)-1)) as change,m.return_5d as week,m.return_20d as month,m.ema20,m.ema50,m.is_breakout_20d as breakout
from daily_prices p left join stock_metrics m using(symbol,date) where p.date=?""",db,params=[day])
for horizon,field,weight in [('Daily','rs_5d',.25),('Weekly','rs_20d',.2),('Monthly','quarter_return',.3),('Long term','quarter_return',.4)]:
    q[horizon]=q.rank_score*(1-weight)+100*weight*q[field].rank(pct=True).fillna(0)
# Inclusion is independent of model eligibility and history length.
listings=pd.read_csv(DATA/'nse_listings.csv',keep_default_na=False).set_index('symbol')
q=q.drop(columns=['_day','_source','current_price']).merge(r,on='symbol',how='outer',validate='1:1')
q['company_name']=q.company_name.fillna(q.symbol.map(listings.company)).fillna(q.symbol)
q['eligible']=q.eligible.eq(True)
q['reason']=q.reason.fillna('Unranked · outside model coverage')
q['macro_sector']=q.macro_sector.fillna('Unclassified')
q['industry']=q.industry.fillna('Unclassified')
from analytics.canonical_v3_2_service import get_canonical_stock_quant_score
canonical=get_canonical_stock_quant_score(day)
fields=["symbol","stock_strength_score","basic_industry","above_20ema","above_50ema","final_action","buy_zone_min","buy_zone_max","stop_loss_price","target_1_price","target_2_price"]
q=q.merge(canonical.reindex(columns=fields),on="symbol",how="left",validate="1:1")
caps=session_caps(day)
q['cap']=q.symbol.map(caps)
q['listed']=q.symbol.map(listings.listed)
indices=pd.read_csv(DATA/'overview_indices.csv').sort_values('date')
indices=indices[indices.date<=day].copy()
indices['change']=indices.groupby('index_name').close.pct_change()*100
indices=indices.groupby('index_name').tail(1)
frames=[pd.read_parquet(p,columns=['date','symbol','open','high','low','close','volume']) for p in sorted((DATA/'chart_history').glob('*.parquet'))]
frames.append(pd.read_sql_query("select date,symbol,open,high,low,close,volume,delivery_percentage from daily_prices",db,parse_dates=['date']))
bars=pd.concat(frames,ignore_index=True).drop_duplicates(['symbol','date'],keep='last')
bars=bars[bars.symbol.isin(q.symbol)&(bars.date<=day)&(bars.low>0)&(bars.high>=bars[['open','close','low']].max(axis=1))&(bars.low<=bars[['open','close']].min(axis=1))].dropna(subset=['open','high','close']).sort_values('date')
bars['date']=bars.date.dt.strftime('%Y-%m-%d')
# Drop pre-listing ticker history for newly listed names with reused symbols.
dates=bars.symbol.map(listings.listed)
bars=bars[bars.date.ge(dates.fillna(""))].copy()
q['sessions']=q.symbol.map(bars.groupby('symbol').size()).fillna(0).astype(int)
# Four compressed blocks for on-demand rule scans, not downloaded on startup.
import gzip
buckets=[{} for _ in range(4)]
# Listing-range checks use only the available post-listing sessions.
from insights import sector_history, ipo_base, display_rows
ipo={}
ipo_bases={}
technical={}
ids={}
for stale in OUT.glob('*.json'):
    if stale.stem.isdecimal():
        stale.unlink()
for i,(name,data) in enumerate(bars.groupby('symbol')):
    listed=listings.listed.get(name)
    if listed and listed<=day and (pd.Timestamp(day)-pd.Timestamp(listed)).days<=365 and data.date.iloc[-1]==day:
        ipo_bases[name]=ipo_base(data,day,listed)
        if data.date.iloc[0]==listed:
            ipo[name]=("Listing session" if len(data)==1 else
                       "Above prior listing high" if data.close.iloc[-1]>data.high.iloc[:-1].max() else
                       "Above first close" if data.close.iloc[-1]>data.close.iloc[0] else "At or below first close")
    if data.date.iloc[-1]==day:
        c=data.close.to_numpy(dtype=float)
        stats={}
        if len(c)>14:
            moves=np.diff(c)
            gain=np.maximum(moves,0)
            loss=np.maximum(-moves,0)
            # Wilder recursion with initial 14-session arithmetic means.
            weights=(13/14)**np.arange(len(moves)-15,-1,-1)/14
            def smooth(x):
                return x[:14].mean()*(13/14)**(len(moves)-14)+weights@x[14:]
            u,d=smooth(gain),smooth(loss)
            stats["rsi14"]=100*u/(u+d) if u+d else 50
        for length,col in [(1,"change"),(5,"week"),(20,"month")]:
            if len(c)>length:
                stats[col]=(c[-1]/c[-1-length]-1)*100
        if len(c)>20:
            average=data.volume.iloc[-21:-1].mean()
            if average>0:
                stats["volume_ratio"]=data.volume.iloc[-1]/average
            stats["breakout"]=int(c[-1]>data.high.iloc[-21:-1].max())
        for length in (20,50):
            if len(c)>=length:
                stats["ema"+str(length)]=data.close.ewm(span=length,adjust=False).mean().iloc[-1]
        technical[name]=stats
    ids[name]=str(i)+"-"+day
    buckets[i%4][name]=data[['date','open','high','low','close','volume']].to_json(orient='values')
    data.drop(columns='symbol').to_json(OUT/f'{ids[name]}.json',orient='values')
for i,bucket in enumerate(buckets):
    raw='{'+','.join(json.dumps(k)+':'+v for k,v in bucket.items())+'}'
    (OUT/f'candles-{i}.bin').write_bytes(gzip.compress(raw.encode(),compresslevel=4,mtime=0))
del buckets,raw
for field,values in pd.DataFrame.from_dict(technical,orient="index").items():
    q[field]=q[field].fillna(q.symbol.map(values))
q['ipo']=q.symbol.map(ipo)
q['ipoBase']=q.symbol.map(ipo_bases)
q['file']=q.symbol.map(ids)
assert q.close.notna().sum()>0 and not q[q.close.notna()].file.isna().any()
def records(frame): return json.loads(frame.to_json(orient='records',double_precision=6))
from dashboard.components.swing_momentum import scan, SETUPS
from dashboard.components.technical_history import ema_snapshot, PERIODS
for period in PERIODS:
    q[f"distance{period}"]=q.symbol.map(ema_snapshot(day,period)["Distance %"])
signals={}
for timeframe in ("Daily","Weekly"):
    hits=scan(day,timeframe)
    print(timeframe,len(hits))
    for row in hits.to_dict("records"):
        signals.setdefault(row["symbol"],[]).extend(f"{timeframe} / {name}" for name in SETUPS if row[name])
q["swing"]=q.symbol.map(signals)
from analytics.next_session import prepare
from analytics.watch_detail import enrich as watch_details
tomorrow=watch_details(prepare(db,day,q),day)
tracking={}
for mode, path in [('live',DATA/'watch_history/live.json'),('replay',DATA/'watch_replay.json'),('early',DATA/'early_summary.json'),('behaviour',DATA/'behaviour.json')]:
    if path.exists():
        item=json.loads(path.read_text(encoding='utf8'))
        if item['day']<=day:
            tracking[mode]=item
meta=dict(schema=10,day=day,stocks=len(q),charts=len(ids),caps=int(q.cap.count()))
(OUT/'status.json').write_text(json.dumps(meta))
(OUT/'market.json').write_text(json.dumps(dict(**meta,experimental=load_experimental(day),v48=load_v48(day),tracking=tracking,sectorHistory=sector_history(db,day),tomorrow=None if tomorrow is None else records(tomorrow),indices=records(indices),rows=display_rows(db,records(q))),separators=(',',':')))
print(meta)

assets=ROOT/'dashboard/assets'
page=(assets/'watchlists.html').read_text(encoding='utf8')
store='\n'.join((assets/f).read_text(encoding='utf8') for f in ['company_mark.js','watch_store.js'])
quotes=q[['symbol','company_name','close','change','delivery','volume_ratio']].rename(columns={'change':'return_1d','delivery':'delivery_percentage'}).set_index('symbol').to_json(orient='index')
page=page.replace('/*STORE*/',store).replace('/*QUOTES*/',quotes.replace('<',r'\u003c')).replace('/*MODE*/','"dark"')
(OUT/'lists.html').write_text(page,encoding='utf8')

from research import publish_research
publish_research(day,db,OUT,q,DATA)

def publish_mood():
    from dashboard.components.market_mood import snapshot,report
    r, trend, history=snapshot(day,tuple(sorted(q.symbol)))
    qtext=""
    sectors = r.groupby("sector")[["1","5","above_50ema","stock_strength_score"]].mean().sort_values("1",ascending=False)
    up, down = int(r["1"].gt(0).sum()), int(r["1"].lt(0).sum())
    subset = r[(r.sector+" "+r.group+" "+r.index.astype(str)).str.contains(qtext,case=False,regex=False)]
    groups = subset.groupby(["sector","group"])
    tiles = groups[["1","5","21","63","above_50ema"]].mean()
    tiles["count"] = groups.size()
    leaders = sectors.dropna(subset=["1"]).head(4)
    payload = dict(n=len(r),up=up,down=down,fast=r.above_20ema.mean()*100,slow=r.above_50ema.mean()*100,
        counts=[int(x) for x in [r.is_breakout_20d.sum(),r.volume_ratio.gt(2).sum(),r.rebound.sum(),r.high.sum(),r.low.sum()]],
        leaders=[(k,v["1"],v.stock_strength_score,history[k].tolist()) for k,v in leaders.iterrows()],
        tiles=json.loads(tiles.reset_index().to_json(orient="records")),
        trend=trend.tolist(),dates=trend.index.strftime("%d %b").tolist(),
        bins=r["1"].clip(-10,10).round(0).value_counts().reindex(range(10,-11,-1),fill_value=0).tolist())

    payload["lookup"]=records(r.reset_index()[["symbol","sector","group","1","5","21","63","above_50ema"]])
    (OUT/"mood.json").write_text(json.dumps(payload,allow_nan=False))
    (OUT/"market.pdf").write_bytes(report(day,sectors,f"{len(r)} equities   |   {up} rising   |   {down} falling   |   {r.above_50ema.mean():.1%} above EMA 50"))
publish_mood()
