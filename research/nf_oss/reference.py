"""Optional isolated TA-Lib check of actual NorthFlow TypeScript. Never a runtime import."""
import json
import subprocess
import sys
import numpy as np
from .paths import OUT, REPORT, SF, read


def validate():
    sys.path.insert(0,str(OUT/'reference'))
    import talib
    raw=read(SF/'raw2025.parquet',['date','symbol','close','breaks','factor'])
    keep=raw.groupby('symbol').agg(count=('close','size'),broken=('breaks','sum'),actions=('factor','prod'))
    names=keep.query('count >= 220 and broken == 0 and actions == 1').index
    sample=names[np.linspace(0,len(names)-1,16,dtype=int)]
    data=[v.sort_values('date').close.tolist() for _,v in raw[raw.symbol.isin(sample)].groupby('symbol')]
    data.append([99.]*240)
    script="""const fs=require('fs'),s=require(process.argv[1]);
    console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(x=>{
      const b=x.map(y=>['',0,0,0,y,0]);
      return ['EMA','SMA','RSI'].map(k=>s.series(b,s.term(k,k==='RSI'?14:20)));
    })))"""
    result=json.loads(subprocess.check_output(['node','-e',script,str(OUT/'indicators.cjs')],
                                        input=json.dumps(data),text=True))
    rows=[]
    for values,measurements in zip(data,result):
        a=np.array(values,dtype=float)
        ema,sma,rsi=np.array(measurements,dtype=float)
        diff=np.abs(ema-talib.EMA(a,20))
        rows.append([float(np.nanmax(diff)),float(np.nanmax(diff[199:])),
                    float(np.nanmax(abs(sma-talib.SMA(a,20)))),
                    float(np.nanmax(abs(rsi-talib.RSI(a,14))))])
    maxima=np.max(rows[:-1],axis=0)
    assert maxima[1]<.001 and maxima[2]<1e-7 and maxima[3]<1e-7
    out=dict(version=talib.__version__,symbols=list(sample),maxEMA20=maxima[0],
             maxEMA20After200=maxima[1],maxSMA20=maxima[2],maxRSI14=maxima[3],
             flatRsiNorthFlow=rsi[-1],flatRsiTalib=talib.RSI(a,14)[-1])
    (REPORT/'reference.json').write_text(json.dumps(out,indent=2))
    print(out)


if __name__=='__main__':
    validate()
