"""Reconcile label coverage and track the last matured month and trailing year."""
import json
from pathlib import Path
import pandas as pd
from .paths import ROOT, SF, KEY, MODELS, REPORT, HERE, read, digest
from .evaluate import panel, RUN, summary, emit
# Avoid invoking quant_lab's unrelated eager training imports.
import runpy
ExperimentRegistry=runpy.run_path(str(HERE.parents[1]/'quant_lab/experiments/registry.py'))['ExperimentRegistry']


def reconcile():
    x=panel('continuation')
    old=read(SF/'forecasts_continuation/matured.pq',KEY+['mfe'])
    sel=read(RUN/'continuation_ranks.parquet')
    a=x.merge(old.rename(columns={'mfe':'legacy'}),on=KEY,validate='one_to_one')
    pd.testing.assert_frame_equal(sel[KEY],x[KEY])
    extra=a[a.legacy.isna() & a.mfe.notna() & sel.baseline.notna()]
    bars=pd.concat([read(SF/f'raw{y}.parquet',KEY+['high','low']) for y in extra.entry.dt.year.unique()])
    b=extra.merge(bars,left_on=['entry','symbol'],right_on=KEY,validate='one_to_one')
    assert len(b)==len(extra) and (b.high==b.low).all()
    return len(b)


def monitoring():
    records=[]
    for k in ('continuation','shadow'):
        x=panel(k)
        sel=read(RUN/(k+'_ranks.parquet'))
        pd.testing.assert_frame_equal(sel[KEY],x[KEY])
        for m in MODELS:
            p=x.loc[sel[m].notna()]
            for month,v in p.groupby(p.maturity.dt.to_period('M')):
                records.append(dict(pool=k,model=m,matured=str(month),**summary(v)))
    emit('monthly',records)
    table=pd.DataFrame(records)
    out=[]
    for (k,m),t in table.groupby(['pool','model']):
        t=t.tail(12)
        valid=t[t.complete>0]
        out.append(dict(pool=k,model=m,start=t.matured.min(),last=t.matured.max(),
                    months=len(valid),coverage=t.complete.sum()/t.n.sum(),
                    medianMonthHit7=valid.hit7.median(),weakestMonthHit7=valid.hit7.min(),
                    strongestMonthHit7=valid.hit7.max()))
    emit('recent',out)


def checkpoint():
    f=HERE/'registry.csv'
    existing=set(pd.read_csv(f).id) if f.exists() else set()
    log=ExperimentRegistry(str(f))
    for phase,item in enumerate(['diagnosis.json','results/clock.csv','results/continuation_paired.csv',
                                  'results/continuation_episodes.csv','results/reference.json','results/evidence.json'],2):
        row=dict(id=f'NF-OSS-{phase:02}',base='7c0e047',forecasts='b7f24b6',protocol='6b28b7a',
                 status='research',artifact=item,sha256=digest(HERE/item))
        if row['id'] not in existing:
            log.log_experiment(row)
        else:
            assert pd.read_csv(f).set_index('id').loc[row['id'],'sha256']==row['sha256']
    results=[HERE/'diagnosis.json',HERE/'registry.csv',*sorted(REPORT.glob('*.*'))]
    report={p.relative_to(HERE).as_posix():digest(p) for p in results}
    inputs={k:json.loads((RUN/(k+'.json')).read_text()) for k in ('continuation','shadow','sector')}
    for v in inputs.values():
        v.pop('cpu',None)
    (HERE/'checkpoint.json').write_text(json.dumps(dict(inputs=inputs,outputs=report),indent=2)+'\n')


if __name__=='__main__':
    print('New momentum labels on flat first bars',reconcile())
    monitoring()
    checkpoint()
