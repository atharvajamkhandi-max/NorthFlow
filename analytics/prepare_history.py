"""Read official index and delivery files, keyed by dated instrument and volume."""
from analytics.two_year import ROOT, CACHE, pd
import csv

def prepare():
    root=CACHE/"nse"
    if not root.exists():
        raise FileNotFoundError("Place dated NSE archives in NORTHFLOW_REPLAY_DIR/nse first")
    bench=[]
    for f in root.glob("i*.csv"):
        with f.open(encoding="latin1") as inp:
            for row in csv.reader(inp):
                if row[0].strip().lower() in ["nifty smallcap 250","nifty 500"]:
                    bench.append([pd.to_datetime(row[1],dayfirst=True),row[0].strip().lower(),float(row[5])])
    idx=pd.DataFrame(bench,columns=["date","index","close"]).pivot(index="date",columns="index",values="close")
    d=pd.read_parquet(ROOT/"chart_history")
    days=pd.DatetimeIndex(sorted(d.date.unique()))
    days=days[days>="2024-11-01"]
    idx=idx.reindex(days)
    print(idx.count(),idx[idx.isna().any(axis=1)].index,flush=True)
    idx.to_parquet(CACHE/"benchmark.parquet")
    parts=[]
    for f in root.glob("b*.csv"):
        b=pd.read_csv(f,encoding="latin1",skipinitialspace=True,usecols=[0,2,8,10,11,14])
        b.columns=["symbol","date","close","volume","turnover","delivery"]
        b.date=pd.to_datetime(b.date.str.strip(),format="%d-%b-%Y")
        b.delivery=pd.to_numeric(b.delivery,errors="coerce")
        b.turnover*=100000
        parts.append(b)
    a=pd.concat(parts).drop_duplicates(["date","symbol","volume","close"])
    print(len(parts),days.difference(a.date.unique()),flush=True)
    a.rename(columns={"delivery":"delivery_percentage"}).to_parquet(CACHE/"trades.parquet",index=False)

if __name__=="__main__": prepare()
