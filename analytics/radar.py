"""Daily research observations. Every feature uses only completed bars through its date."""
import numpy as np
import pandas as pd
from analytics.setup_patterns import evaluate, FAMILIES

STORE = "radar_v1.parquet"
EXTRA = ["Failed breakdown", "EMA compression", "Tight flag", "EMA 21 pullback", "RSI cooldown"]
FEATURES = {"Day %": 3, "5d %": 6, "20d %": 12, "RSI": 12, "Volume x": 1,
            "EMA gap %": 4, "Range %": 6, "Body %": 3, "Sector breadth %": 25}


def delivery_signal(delivery, v, c):
    jump = delivery.rolling(3).mean()-delivery.shift(3).rolling(7,min_periods=6).mean()
    delivered = v*delivery/100
    accumulation = (jump>=5) & (delivered.rolling(3).mean()>delivered.shift(3).rolling(7,min_periods=6).mean()) & (c>=c.shift(3))
    return jump, accumulation, delivery.shift(3).rolling(7,min_periods=1).count()


def observe(b, listed, study=None):
    s = study if study is not None else evaluate(b, 14, listing_date=listed, levels=False)
    c, h, l, v = b.close, b.high, b.low, b.volume
    r, e, x = s.RSI, s["EMA 21"], s["Relative volume"]
    prior = h.shift().rolling(20).max()
    floor = l.shift().rolling(10).min()
    spread = h.rolling(5).max()/l.rolling(5).min()-1
    quiet = v.rolling(5).median() < .85*v.shift(5).rolling(15).median()
    trend = (c > e) & (e > e.shift(5))
    s["Failed breakdown"] = (l < floor) & (c > floor) & (c > b.open) & (x >= 1.2)
    s["EMA compression"] = ((s["EMA 9"]/e-1).abs() < .015) & ((e/s["EMA 50"]-1).abs() < .025) & (spread < .06) & quiet
    s["Tight flag"] = trend & quiet & (spread < .05) & (c.shift(5)>1.08*c.shift(25)) & r.between(50,70)
    s["EMA 21 pullback"] = trend & (l <= e*1.015) & (c > h.shift()) & (r > r.shift()) & quiet.shift(fill_value=False)
    s["RSI cooldown"] = s["Buying context"] & r.between(38,48)
    s["Base-to-Boost"] &= quiet | (x >= 1.2)
    breakout = c > prior
    failed = (breakout.shift(fill_value=False) & (c < prior.shift())) | ((h > prior) & (c < prior))
    risks = {"Lost breakout": failed, "Thin breakout": breakout & (x < 1.2),
             "Upper rejection": ((h-np.maximum(c,b.open)) > .5*(h-l)) & (x>1.5),
             "High volume stall": (x>2) & (c.pct_change().abs()<.005),
             "Bearish divergence": s["Hidden Bearish"], "Extended": c>1.15*e,
             "Gap": (b.open/c.shift()-1).abs()>.06}
    def labels(flags):
        out = pd.Series("", index=c.index)
        for name, mask in flags.items():
            out.loc[mask] += name + " | "
        return out.str.rstrip(" |")
    setup = labels({k:s[k] for k in FAMILIES+EXTRA})
    active = setup.ne("")
    support = l.shift().rolling(5).min().where(active).ffill(limit=5)
    recent = active.shift().rolling(5,min_periods=1).max().eq(1)
    near = (c/e-1).abs() < .02
    stage = np.select([failed | (recent & (c<support)) | s["Hidden Bearish"],
        risks["Extended"], (active|recent) & s["Price confirmed"] & (x>=1.2),
        recent & trend & (c>c.shift(3)*1.03), active, near & s["Buying context"],
        recent | (trend & quiet)], ["Invalidated","Extended","Confirmed","Expanding",
        "Setup ready","Approaching EMA 21","Developing"], default="Inactive")
    delivery = b.delivery_percentage.where(b.delivery_percentage.between(0,100))
    jump, accumulation, coverage = delivery_signal(delivery, v, c)
    hidden = (spread<.07) & (spread<spread.shift(5)) & (v.rolling(5).mean()>v.shift(5).rolling(10).mean()) & (c>=c.shift(5)) & (c>e)
    liquid = (b.turnover.rolling(7).mean()>1e7) & (v.rolling(7).mean()>=40000)
    return pd.DataFrame({"Close":c,"Day %":100*c.pct_change(),"5d %":100*c.pct_change(5),
        "20d %":100*c.pct_change(20),"RSI":r,"Volume x":x,"Range %":spread*100,
        "Body %":100*(c/b.open-1),"EMA gap %":100*(c/e-1),"Delivery change pp":jump,"Baseline days":coverage,
        "Delivery accumulation":accumulation,"Hidden accumulation":hidden,
        "Setup":setup,"Stage":stage,"Risk":labels(risks),"Liquid":liquid,
        "Impulse":(c>1.02*c.shift()) & (x>=1.5), "Quiet":quiet,
        "Breakout":breakout, "Prior setup":setup.astype("string").where(setup.ne("")).ffill(limit=5).fillna("")})


def enrich(frame, benchmark):
    liquid = frame.Liquid
    keys = [frame.date,frame.industry]
    frame["Peers"] = liquid.groupby(keys).transform("sum")
    frame["Surges"] = (liquid & frame.Impulse).groupby(keys).transform("sum")
    frame["Sector breadth %"] = 100*((frame["Day %"]>0)&liquid).groupby(keys).transform("sum")/frame.Peers.replace(0,np.nan)
    frame["Ignition"] = (frame.Surges>=3) & (frame.Surges>=.2*frame.Peers) & (frame["Sector breadth %"]>=60)
    frame["Index 5d %"] = frame.date.map(100*benchmark.sort_index().pct_change(5))
    frame["Market divergence"] = (frame["Index 5d %"]<0) & (frame["5d %"]>0) & (frame["EMA gap %"]>=0)
    weak = frame.Breakout & (frame["Sector breadth %"]<40)
    frame.loc[weak,"Risk"] = (frame.loc[weak,"Risk"]+" | Weak peers").str.strip(" |")
    return frame


def build():
    from dashboard.components.setup_groups import history, listing_dates
    from config.settings import DATA_DIR
    from database.db import Database
    with Database().get_connection() as conn:
        d = pd.read_sql("SELECT symbol,date,turnover,delivery_percentage FROM daily_prices",conn,parse_dates=["date"])
        industries = pd.read_sql("SELECT symbol,industry FROM stocks WHERE active=1",conn).set_index("symbol").industry
    days = pd.DatetimeIndex(sorted(d.date.unique()))
    data = history()
    calendar = pd.DatetimeIndex(sorted(data.date.unique()))
    calendar = calendar[calendar<=days[-1]][-215:]
    data = data.loc[data.date.isin(calendar) & data.symbol.isin(industries.index),
                    ["date","symbol","open","high","low","close","volume"]].merge(d,how="left",on=["symbol","date"])
    listings = listing_dates()
    parts = []
    for sym, g in data.groupby("symbol"):
        b = g.set_index("date").sort_index()
        if len(b)<30 or b.turnover.max()<=1e7 or b.volume.max()<40000:
            continue
        for _, chunk in b.groupby(b.index.to_series().diff().dt.days.gt(10).cumsum()):
            if len(chunk)<30 or chunk.index[-1]<days[0]:
                continue
            try:
                rows = observe(chunk,listings.get(sym))
            except ValueError:
                continue
            rows["Liquid"] &= rows.index.to_series().map(pd.Series(range(len(days)),index=days)).diff(6).eq(6)
            rows = rows.loc[rows.index.isin(days)].copy()
            rows["symbol"], rows["industry"] = sym, industries[sym]
            parts.append(rows)
    idx = pd.read_csv(DATA_DIR/"overview_indices.csv",parse_dates=["date"])
    f = enrich(pd.concat(parts).reset_index(),idx[idx.index_name=="NIFTY 500"].set_index("date").close)
    path = DATA_DIR/STORE
    if path.exists():
        old = pd.read_parquet(path)
        if old.date.max() > days[-1]:
            raise ValueError("Refusing to replace newer research")
        f = pd.concat([old[old.date<days[-1]], f[(f.date>old.date.max()) | (f.date==days[-1])]],ignore_index=True)
    # Bound the deployed file and Streamlit memory while keeping 60-session outcomes.
    f = f[f.date.isin(sorted(f.date.unique())[-210:])]
    temp = path.with_suffix(".tmp")
    f.to_parquet(temp,index=False)
    temp.replace(path)
    print(len(f),f.date.max(),f.Liquid.sum())


if __name__ == "__main__":
    build()


def outcomes(history, horizon):
    """Complete session paths only, measured from the observed close."""
    prices = history.pivot(index="date", columns="symbol", values="Close").sort_index()
    if "sessions" in history.attrs:
        prices = prices.reindex(history.attrs["sessions"])
    if len(prices)<=horizon:
        return history.assign(**{k:np.nan for k in ["Forward %","Best close %","Worst close %"]})
    paths = [prices.shift(-i)/prices-1 for i in range(1,horizon+1)]
    high, low = np.maximum.reduce(paths), np.minimum.reduce(paths)
    keys = pd.MultiIndex.from_frame(history[["date","symbol"]])
    result = history.copy()
    for label, values in [("Forward %",np.where(np.isfinite(high),paths[-1],np.nan)),
                          ("Best close %",high),("Worst close %",low)]:
        table = pd.DataFrame(values*100,index=prices.index,columns=prices.columns)
        result[label] = table.stack().reindex(keys).to_numpy()
    return result


def similar(history, symbol, horizon):
    sample = outcomes(history,horizon)
    now = sample.date.max()
    target = sample[(sample.date==now)&(sample.symbol==symbol)].iloc[0]
    # Only use analogues whose outcome ended before the query session.
    dates = sorted(sample.date.unique())
    if len(dates)<=horizon+1:
        return sample.iloc[:0]
    pool = sample[sample.Liquid & sample.date.lt(dates[-1-horizon]) & sample["Forward %"].notna()].copy()
    scale = pd.Series(FEATURES)
    delta = (pool[scale.index]-target[scale.index].astype(float))/scale
    pool["Distance"] = np.sqrt(delta.pow(2).mean(axis=1,skipna=False))
    return pool[pool.Distance<=1].sort_values("Distance").drop_duplicates("symbol").head(30)


def review(history, horizon, group):
    sample = outcomes(history,horizon).sort_values(["symbol","date"])
    sample = sample[sample.Liquid & sample.Setup.ne("")].copy()
    sample["Pattern"] = sample.Setup.str.split(" | ",regex=False)
    sample = sample.explode("Pattern")
    sample["Warnings"] = np.where(sample.Risk.eq(""),"Clear","Flagged")
    sample["Peers active"] = np.where(sample.Ignition,"Yes","No")
    sample["Regime"] = np.select([sample["Index 5d %"]>0,sample["Index 5d %"]<=0],
                                 ["Rising","Flat or falling"],default="Unknown")
    dates = history.attrs.get("sessions",sorted(history.date.unique()))
    sample["Window"] = np.where(sample.date>=dates[len(dates)*2//3],"Recent","Earlier")
    # Count the first day of a run once per pattern.
    positions = pd.Series(range(len(dates)),index=dates)
    sample["position"] = sample.date.map(positions)
    sample = sample[sample.groupby(["symbol","Pattern"]).position.diff().ne(1)]
    sample["Positive %"] = 100*(sample["Forward %"]>0).where(sample["Forward %"].notna()).astype(float)
    if group=="Window":
        # Keep outcome windows on their own side of the chronological split.
        sample = sample[(sample.Window=="Recent") | (sample.position+horizon<len(dates)*2//3)]
    stats = sample.groupby(list(dict.fromkeys(["Pattern",group]))).agg(
        Signals=("symbol","size"),Evaluated=("Forward %","count"),
        Positive=("Positive %","mean"),Median=("Forward %","median"),
        Best=("Best close %","median"),Worst=("Worst close %","median"))
    return stats.reset_index().sort_values("Evaluated",ascending=False)
