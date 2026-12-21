"""Close-stamped suggestions. Historical reconstruction is always identified separately."""
from pathlib import Path
import sqlite3
from contextlib import closing
import pandas as pd
import numpy as np
from config.model_v3_2_frozen import FROZEN_INDUSTRY_FACTOR_WEIGHTS as W

DATA = Path("data")
STORE = DATA/"suggestions.parquet"


def signals(db, previous, replay):
    m = pd.read_sql("""SELECT m.*,s.macro_sector AS theme,p.low FROM stock_metrics m
        JOIN stocks s USING(symbol) JOIN daily_prices p USING(symbol,date)
        WHERE s.active=1 AND m.close>0 AND m.volume>0 ORDER BY m.date,m.symbol""", db)
    m = m.drop_duplicates(["date","symbol"])
    m = m[m.date > previous].copy()
    if m.empty:
        return pd.DataFrame()
    fast, slow = m.above_20ema, m.above_50ema
    vol = m.volume_ratio.fillna(1)
    rs = m.rs_20d.fillna(0)
    m["v3.2"] = (100*W["breadth_50"]*slow + W["relative_strength_20d"]*((rs+15)/30*100).clip(0,100)
        + 100*W["breadth_20"]*fast + W["volume_strength"]*(vol/2*100).clip(0,100)).round(1)
    m["Technical"] = 40*m.is_breakout_20d + 20*fast + 20*slow + 20*(vol>=2)
    m["50/50"] = (m["v3.2"]+m.Technical)/2
    cols = ["date","symbol","theme","close","v3.2","Technical","50/50"]
    parts = []
    def add(frame, name):
        parts.append(frame[cols].assign(screen=name))
    for arm in ["v3.2","Technical","50/50"]:
        add(m.sort_values([arm,"symbol"],ascending=[False,True]).groupby("date").head(20),arm)
    reclaims = m[(m.low<=m.ema20)&(m.close>m.ema20)]
    add(reclaims.sort_values(["v3.2","symbol"],ascending=[False,True]).groupby("date").head(20),
        "Reclaim ranked by v3.2 · top 20")
    for name, condition in {
        "Model ≥50":m["v3.2"]>=50, "Model ≥80":m["v3.2"]>=80,
        "20D breakout":m.is_breakout_20d.eq(1), "RS >70%":rs>70, "RS >20%":rs>20,
        "Volume >2×":vol>2, "Above EMA 20 & 50":fast.eq(1)&slow.eq(1),
        "EMA 20 reclaim":(m.low<=m.ema20)&(m.close>m.ema20),
        "Model ≥80 + breakout":(m["v3.2"]>=80)&m.is_breakout_20d.eq(1)
    }.items():
        add(m[condition],name)
    radar = pd.read_parquet(DATA/"radar_v1.parquet")
    radar["date"] = radar.date.dt.strftime("%Y-%m-%d")
    radar = m[cols].merge(radar[radar.Liquid],on=["symbol","date"])
    for key in ["Delivery accumulation","Hidden accumulation","Impulse","Quiet","Ignition","Market divergence","Breakout"]:
        add(radar[radar[key].eq(True)],"Radar · "+key)
    for key in ["Stage","Setup"]:
        groups = radar.assign(label=radar[key].str.split(" | ",regex=False)).explode("label")
        for label, group in groups.groupby("label"):
            if label and label!="Inactive":
                add(group,key+" · "+label)
    quality = pd.read_parquet(DATA/"quality_scan.parquet")
    quality = quality[quality.eligible & quality.pattern.notna()].rename(columns={"_day":"date"})
    for pattern, group in m[cols].merge(quality[["symbol","date","pattern"]],on=["symbol","date"]).groupby("pattern"):
        add(group,"Quality · "+pattern)
    result = pd.concat(parts,ignore_index=True).drop_duplicates(["date","symbol","screen"])
    result["source"] = np.where((result.date==m.date.max()) & (not replay),"Recorded","Replay")
    result["version"] = "mood-1"
    return result


def outcomes(ledger, high):
    """Shift by exchange sessions, never by individual symbol observations."""
    out = ledger.copy()
    positions = pd.MultiIndex.from_frame(out[["date","symbol"]])
    for horizon in (15,20):
        forward = high.iloc[::-1].shift(1).rolling(horizon,min_periods=horizon).max().iloc[::-1]
        lookup = forward.stack()
        peak = lookup.reindex(positions).to_numpy()
        out[f"peak{horizon}"] = (peak/out.close-1)*100
        mature = out.date.isin(high.index[:-horizon])
        out[f"status{horizon}"] = np.select([~mature,pd.isna(peak)],["Pending","Incomplete"],default="Complete")
    return out


def evaluate(through, root=DATA):
    ledger = pd.read_parquet(root/STORE.name,filters=[("date","<=",through)])
    frames = [pd.read_parquet(path,columns=["date","symbol","high"],filters=[
        ("date",">=",pd.Timestamp(ledger.date.min())),("date","<=",pd.Timestamp(through))])
        for path in sorted((root/"chart_history").glob("*.parquet"))] if not ledger.empty else []
    with closing(sqlite3.connect(f"file:{root/'market_flow.db'}?mode=ro",uri=True)) as db:
        frames.append(pd.read_sql("SELECT date,symbol,high FROM daily_prices WHERE date<=?",db,params=[through],parse_dates=["date"]))
    bars = pd.concat(frames).drop_duplicates(["date","symbol"],keep="last")
    bars["date"] = bars.date.dt.strftime("%Y-%m-%d")
    return outcomes(ledger,bars.pivot(index="date",columns="symbol",values="high").sort_index())


def scorecard(rows,horizon):
    group = rows.groupby("screen")
    peak = f"peak{horizon}"
    complete = rows[rows[peak].notna()].copy()
    complete["hit5"] = complete[peak]>=5-1e-9
    complete["hit7"] = complete[peak]>=7-1e-9
    result = complete.groupby("screen").agg(priced=(peak,"size"),hit5=("hit5","mean"),
        hit7=("hit7","mean"),median=(peak,"median"))
    result[["hit5","hit7"]] *= 100
    return group.size().rename("signals").to_frame().join(result).round(2)


if __name__ == "__main__":
    import sys
    if "--record" in sys.argv:
        old = pd.read_parquet(STORE) if STORE.exists() else pd.DataFrame()
        with closing(sqlite3.connect("file:data/market_flow.db?mode=ro",uri=True)) as db:
            fresh = signals(db,old.date.max() if len(old) else "", "--replay" in sys.argv)
        if len(fresh):
            pd.concat([old,fresh],ignore_index=True).to_parquet(STORE,index=False)
    else:
        rows = evaluate("2100-01-01")
        rows.to_csv(sys.stdout,index=False)
