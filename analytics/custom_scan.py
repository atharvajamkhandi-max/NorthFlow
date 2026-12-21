"""Closed-bar, symbol-aligned screening. All comparisons use unrounded values."""
import numpy as np
import pandas as pd

FRAMES = ["Daily", "Weekly", "Monthly"]
FIELDS = ["Close","Open","High","Low","Volume","EMA","SMA","Volume SMA","RSI","MACD","Signal","Histogram","Return %","Highest high","Lowest low","Relative volume"]
META = ["Delivery %","Model score","20D RS %","Market cap Cr","Listing age (days)"]
OPS = [">",">=","<","<=","Crosses above","Crosses below"]


def pack(data, day, tf):
    data = data.loc[data.date <= pd.Timestamp(day)].sort_values(["symbol","date"])
    if tf != "Daily":
        period = data.date.dt.to_period({"Weekly":"W-FRI","Monthly":"M"}[tf])
        data = data.loc[period.dt.end_time.dt.normalize() <= pd.Timestamp(day)]
        data = data.groupby(["symbol",period.loc[data.index].rename("period")],sort=False,observed=True).agg(
            date=("date","last"),open=("open","first"),high=("high","max"),
            low=("low","min"),close=("close","last"),volume=("volume","sum")).reset_index()
    if data.empty:
        return {}
    codes,symbols=pd.factorize(data.symbol,sort=False)
    size=np.bincount(codes)
    depth=size.max()
    pos=np.arange(len(codes))-np.cumsum(size)[codes]
    result={}
    for k in ["date","open","high","low","close","volume"]:
        matrix=np.full((depth,len(size)),np.datetime64("NaT","ns") if k=="date" else np.nan,order="F")
        matrix[pos,codes]=data[k].to_numpy()
        result[k]=pd.DataFrame(matrix,columns=symbols,copy=False)
    return result


def ema(x,n,alpha=None):
    return x.ewm(alpha=alpha or 2/(n+1),min_periods=n,adjust=False).mean()


def indicator(b, field, n, slow, signal):
    c = b["close"]
    if field in FIELDS[:5]:
        return b[field.lower()]
    if field == "EMA":
        return ema(c,n)
    if field == "SMA":
        return c.rolling(n).mean()
    if field == "Volume SMA":
        return b["volume"].rolling(n).mean()
    if field == "Relative volume":
        return b["volume"]/b["volume"].shift().rolling(n).mean().replace(0,np.nan)
    if field == "Return %":
        return (c/c.shift(n)-1)*100
    if field == "Highest high":
        return b["high"].rolling(n).max()
    if field == "Lowest low":
        return b["low"].rolling(n).min()
    if field == "RSI":
        delta = c.diff()
        def wilder(x):
            counts=x.notna().cumsum()
            seed=x.rolling(n).mean()
            return x.where(counts>n,seed).ewm(alpha=1/n,adjust=False).mean()
        up,down=wilder(delta.clip(lower=0)),wilder((-delta).clip(lower=0))
        return 100*up/(up+down).replace(0,np.nan)
    if field not in ["MACD","Signal","Histogram"] or n>=slow:
        raise ValueError("MACD fast period must be shorter than slow.")
    line=ema(c,n)-ema(c,slow)
    avg=ema(line,signal)
    return {"MACD":line,"Signal":avg,"Histogram":line-avg}[field]


def evaluate(spec, meta, load):
    if spec["join"] not in ["ALL","ANY"] or not 1<=len(spec["groups"])<=8:
        raise ValueError("Use 1–8 groups.")
    if not 1<=sum(len(g["rules"]) for g in spec["groups"])<=24:
        raise ValueError("Use 1–24 conditions.")
    output=meta.copy()
    plots={}
    def operand(a):
        field=a["field"]
        if field=="Number":
            number=float(a["value"])
            if not np.isfinite(number):
                raise ValueError("Enter a finite number.")
            return number,None
        if field in META:
            return meta[field],None
        tf=a["tf"]
        n,slow,sig,lag=[int(a[k]) for k in ("n","slow","signal","lag")]
        if tf not in FRAMES or field not in FIELDS or not (1<=n<=500 and 1<=slow<=500 and 1<=sig<=500 and 0<=lag<=250):
            raise ValueError("Check timeframe, period (1–500) and offset (0–250).")
        key=(tf,field,n,slow,sig)
        label=f"{tf} {field}"
        if field in FIELDS[5:]:
            label+=f" {n},{slow},{sig}" if field in FIELDS[9:12] else f" {n}"
        if key not in plots:
            b=load(tf)
            if not b:
                raise ValueError(f"No completed {tf.lower()} bars.")
            plots[key]=(label,indicator(b,field,n,slow,sig).tail(252).copy())
        x=plots[key][1]
        def at(offset):
            return x.iloc[-1-offset].reindex(meta.index) if len(x)>offset else pd.Series(np.nan,index=meta.index)
        value=at(lag)
        output[label+(f" −{lag}" if lag else "")]=value
        return value,at(lag+1)
    def combine(items,mode):
        if not items or mode not in ("ALL","ANY"):
            raise ValueError("Each group needs at least one rule.")
        return pd.concat(items,axis=1).agg("all" if mode=="ALL" else "any",axis=1)
    groups=[]
    for group in spec["groups"]:
        checks=[]
        for r in group["rules"]:
            left,previous=operand(r["a"])
            right,old=operand(r["b"])
            m=float(r["factor"])
            if not np.isfinite(m) or r["op"] not in OPS or previous is None and r["a"]["field"]=="Number":
                raise ValueError("Invalid comparison.")
            diff=left-right*m
            op=r["op"]
            if op in OPS[4:]:
                if previous is None or (old is None and r["b"]["field"]!="Number") or (old is not None and r["a"]["tf"]!=r["b"]["tf"]):
                    raise ValueError("Crosses require one timeframe and historical fields or a number.")
                prior=previous-(right if old is None else old)*m
                checks.append((diff.gt(0)&prior.le(0)) if op==OPS[4] else (diff.lt(0)&prior.ge(0)))
            else:
                checks.append([diff.gt,diff.ge,diff.lt,diff.le][OPS.index(op)](0))
        groups.append(combine(checks,group["mode"]))
    mask=combine(groups,spec["join"])
    if spec["sector"]:
        mask &= meta.Sector.eq(spec["sector"])
    return output.loc[mask],plots


