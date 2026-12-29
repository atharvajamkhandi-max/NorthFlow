"""Freeze pre-session watchlists and grade once at each observed horizon."""
import json
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from analytics.next_session import prepare

ROOT = Path(__file__).resolve().parents[1] / "data"
DAYS = (1, 3, 5, 10, 20)
COST = .30
GROUPS = {"Priority":"priority", "Prime":"prime", "Early development":"early", "Quiet accumulation":"quiet", "Sector catch-up":"catchup", "Quality top 10":"quality_top", "Near breakout":"near", "Peers ahead":"lag", "Delivery":"surge",
          "Tight priority":"tight_priority", "Priority + delivery":"del_priority",
          "Priority + peers":"peer_priority", "Priority + setup":"setup_priority",
          "Priority top 10":"top", "Trial top 10":"trial"}
FACTORS = ['near','lag','surge','qualified','tight']


def annotate(frame):
    x = frame.copy()
    for name,field in zip(['tight','del','peer','setup'],['tight','surge','lag','qualified']):
        x[name+'_priority'] = x.priority & x[field]
    x['top'] = x.priority & x.groupby('day').priority.cumsum().le(10)
    return x


def trial_weights(history):
    # Only matured, earlier lists. Estimate differences within each date, shrink
    # toward zero and cap each change at half a point. Production stays frozen.
    if history.empty:
        return {}
    past = history.loc[history.priority & history.net5.notna()].copy()
    weights = {}
    for key in FACTORS:
        pairs = past.groupby(['day',key]).net5.mean().unstack().reindex(columns=[False,True]).dropna()
        if len(pairs)>=40:
            delta=(pairs[True]-pairs[False]).clip(-5,5).mean()
            weights[key]=round(float(np.clip(delta*len(pairs)/(len(pairs)+60),-.5,.5)),4)
    return weights


def freeze(board, universe, day, weights):
    x=annotate(board.assign(day=day))
    x['pattern']=x.symbol.map(universe.set_index('symbol').pattern).where(x.qualified,'').fillna('')
    x['rank']=np.arange(1,len(x)+1)
    if 'quality' in x:
        x['quality_top']=x.priority & x.quality.where(x.priority).rank(method='first',ascending=False).le(10)
    x['trial_score']=x.points.astype(float)
    for k,w in weights.items():
        x['trial_score']+=w*x[k].astype(float)
    order=x[x.priority].sort_values(['trial_score','rank'],ascending=[False,True])
    x['trial']=x.index.isin(order.head(10).index)
    return x


def grade(bars, symbols):
    # Do not shift the entry or exit forward across suspensions or missing bars.
    entry=bars[0].reindex(symbols)
    exit_bar=bars[-1].reindex(symbols)
    ok=entry.open.gt(0)&entry.high.gt(entry.low)&exit_bar.close.gt(0)
    for b in bars:
        t=b.reindex(symbols)
        ok &= t.volume.gt(0)&t.close.gt(0)
    out=100*(exit_bar.close/entry.open-1)-COST
    return out.where(ok)


def metrics(series):
    s=series.dropna()
    if s.empty:
        return None
    return dict(n=int(len(s)),dates=int(s.index.nunique()),net=round(float(s.groupby(level=0).mean().mean()),3),
                win=round(float(100*s.gt(0).groupby(level=0).mean().mean()),2),
                median=round(float(s.median()),3),loss=round(float(100*s.lt(-5).mean()),2))


def summary(x):
    groups={label:x[key] for label,key in GROUPS.items() if key in x}
    for pattern in sorted(set(x.pattern.str.split(" + ",regex=False).explode().dropna())-{""}):
        groups["Priority / "+pattern]=x.priority & x.pattern.str.split(" + ",regex=False).map(lambda a:pattern in a)
    result=[]
    for name,mask in groups.items():
        g=x.loc[mask.eq(True)].set_index('day')
        if g.empty:
            continue
        result.append(dict(name=name,total=len(g),results={str(h):metrics(g[f'net{h}']) for h in DAYS}))
    return result


def write_json(path,obj):
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(obj,allow_nan=False,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    temp.replace(path)


def update(db, universe, folder, now):
    folder.mkdir(parents=True,exist_ok=True)
    days=[r[0] for r in db.execute("select distinct date from daily_prices order by date")]
    day=days[-1]
    if set(universe._day)!={day}:
        raise ValueError("Watchlist date differs from quality scan")
    raw=pd.read_sql_query("select date,symbol,open,high,low,close,volume from daily_prices",db)
    bars={d:b.set_index('symbol') for d,b in raw.groupby('date')}
    frames=[]
    saved=[]
    for file in sorted(folder.glob('????-??-??.json')):
        record=json.loads(file.read_text(encoding='utf8'))
        signal=record['day']
        if signal>day:
            raise ValueError("Refusing to roll back watchlist")
        saved.append(signal)
        x=pd.DataFrame(record['rows'])
        if x.empty:
            continue
        final=folder/(signal+'.outcomes.json')
        scores=json.loads(final.read_text()) if final.exists() else {}
        if signal in days:
            future=days[days.index(signal)+1:]
            for h in DAYS:
                if len(future)<h or str(h) in scores:
                    continue
                window=future[:h]
                net=grade([bars[k] for k in window],x.symbol)
                opening=datetime.fromisoformat(window[0]+'T09:15:00+05:30')
                timely=datetime.fromisoformat(record['saved'])<opening
                scores[str(h)]=dict(entry=window[0],exit=window[-1],timely=timely,
                    returns=json.loads(net.round(5).to_json()))
                write_json(final,scores)
        for h in DAYS:
            item=scores.get(str(h),{})
            x[f'net{h}']=x.symbol.map(item.get('returns',{}) if item.get('timely') else {}).astype(float)
        frames.append(x)
    history=pd.concat(frames,ignore_index=True) if frames else pd.DataFrame()
    weights=trial_weights(history)
    if day not in saved:
        board=prepare(db,day,universe)
        if board is None:
            raise ValueError("Insufficient watchlist history")
        x=freeze(board,universe,day,weights)
        write_json(folder/(day+'.json'),dict(day=day,saved=now.isoformat(),version='watch-v1',
                    cost_pct=COST,weights=weights,rows=json.loads(x.to_json(orient='records'))))
        for h in DAYS:
            x[f'net{h}']=np.nan
        frames.append(x)
        saved.append(day)
    all_rows=pd.concat(frames,ignore_index=True) if frames else pd.DataFrame()
    recent=[]
    for f in frames[-21:][::-1]:
        if f.empty:
            continue
        rows=f.loc[f.priority,['symbol','pattern','rank','trial',*[f'net{n}' for n in DAYS]]]
        recent.append(dict(day=f.day.iloc[0],picks=json.loads(rows.to_json(orient='records',double_precision=3))))
    report=dict(recent=recent,day=day,start=saved[0],sessions=len(saved),weights=weights,
                groups=summary(all_rows) if len(all_rows) else [])
    write_json(folder/'live.json',report)
    return report


if __name__=='__main__':
    with sqlite3.connect((ROOT/'market_flow.db').as_uri()+'?mode=ro',uri=True) as db:
        result=update(db,pd.read_parquet(ROOT/'quality_scan.parquet'),ROOT/'watch_history',
                      datetime.now(timezone.utc))
        print(result['day'],result['sessions'],len(result['groups']))
