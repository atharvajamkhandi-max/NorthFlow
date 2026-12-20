"""Causal research setup rules. Completed OHLCV bars only; no trained probabilities."""
import numpy as np
import pandas as pd

VERSION = "setup-research-v1"
FAMILIES = ["North Reset", "Hidden Spring", "Third-Touch Launch", "Base-to-Boost",
            "IPO Launchpad", "Tappa Continuation", "Coil Release"]
REVIEW_FAMILIES = ["Hidden Bearish"]
ALL_FAMILIES = FAMILIES + REVIEW_FAMILIES


def rsi(close, period):
    delta = close.diff()
    up, down = delta.clip(lower=0), -delta.clip(upper=0)
    if len(close) <= period:
        return pd.Series(np.nan, index=close.index)
    def smooth(x):
        seed = x.iloc[period:].copy()
        seed.iloc[0] = x.iloc[1:period+1].mean()
        return seed.ewm(alpha=1/period, adjust=False).mean().reindex(close.index)
    gain, loss = smooth(up), smooth(down)
    result = 100*gain/(gain+loss)
    return result.mask((gain == 0) & (loss == 0), 50)


def evaluate(bars, period=14, zone=(38., 48.), listing_date=None, latest_only=False, levels=True):
    """One result per supplied completed bar. Prefix invariant, including confirmed pivots.
    listing_date must be independently verified; earliest observed data is NOT listing date.
    """
    b = bars.copy().sort_index()
    if not b.index.is_unique:
        raise ValueError("Duplicate bar timestamps")
    required = ["open", "high", "low", "close"]
    if not set(required).issubset(b):
        raise ValueError("OHLC bars required for structural setups")
    if b[required].isna().any().any() or not b[required].gt(0).all().all():
        raise ValueError("Finite positive OHLC bars required")
    if not np.isfinite(b[required].to_numpy()).all():
        raise ValueError("Finite positive OHLC bars required")
    if ((b.high < b[["open","close","low"]].max(axis=1)) |
        (b.low > b[["open","close","high"]].min(axis=1))).any():
        raise ValueError("Inconsistent OHLC bars")
    c, h, low = b.close, b.high, b.low
    strength = rsi(c, period)
    e9 = c.ewm(span=9, adjust=False, min_periods=9).mean()
    e21 = c.ewm(span=21, adjust=False, min_periods=21).mean()
    e50 = c.ewm(span=50, adjust=False, min_periods=50).mean()
    tr = pd.concat([h-low, (h-c.shift()).abs(), (low-c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    prior = strength.shift()
    buying = (prior.rolling(20).max().ge(70) &
              prior.ge(40).rolling(20).mean().ge(.6) &
              c.shift().rolling(20).max().gt(c.shift(20)*1.03))
    trend = c.gt(e21) & e21.gt(e21.shift(3))
    trigger = h.shift().rolling(2).max()
    floor = low.shift().rolling(5).min()
    support = pd.concat([floor, e21], axis=1).max(axis=1)
    near = (low <= support + .5*atr) & (c >= support - .25*atr)
    reclaim = c.gt(trigger) & strength.gt(prior)
    vol = b.get("volume", pd.Series(np.nan, index=b.index))
    relative_volume = vol / vol.shift().rolling(20).mean().replace(0, np.nan)
    baseline = (c*vol).shift().rolling(20).median()
    impulse = c.shift(20).gt(c.shift(60)*1.1)
    top = h.shift().rolling(20).max()
    bottom = low.shift().rolling(20).min()
    base = (top/bottom-1).le(.15) & impulse & c.gt(e50)
    reset_zone = strength.between(*zone)
    reset_recent = strength.shift().rolling(5).min().between(*zone)
    result = pd.DataFrame(index=b.index)
    result["North Reset"] = buying & near & (reset_zone | (reset_recent & reclaim))
    result["Base-to-Boost"] = base & (c.between(bottom,top) | c.gt(top))
    tappa = (prior.rolling(12).max().ge(78) &
             prior.rolling(4).min().between(55,65) &
             prior.rolling(4).min().ge(50) & trend)
    result["Tappa Continuation"] = tappa & strength.between(55,80) & near
    # Three non-overlapping 5-bar ranges, strictly through the prior bar.
    ranges = h.shift().rolling(5).max() - low.shift().rolling(5).min()
    contraction = ranges.lt(ranges.shift(5)*.85) & ranges.shift(5).lt(ranges.shift(10)*.85)
    drying = vol.shift().rolling(5).mean().lt(vol.shift(6).rolling(10).mean())
    result["Coil Release"] = contraction & drying & trend & c.ge(h.shift().rolling(5).max())
    result["IPO Launchpad"] = False
    if listing_date is not None and not pd.isna(listing_date):
        age = (b.index.normalize() - pd.Timestamp(listing_date).normalize()).days
        ipo_top = h.shift().rolling(10).max()
        ipo_bottom = low.shift().rolling(10).min()
        result["IPO Launchpad"] = ((age >= 14) & (age <= 365) &
            (ipo_top/ipo_bottom-1).le(.15) & c.gt(ipo_top) & strength.ge(50))
    result["Hidden Spring"] = False
    result["Hidden Bearish"] = False
    result["Third-Touch Launch"] = False
    result["Structure support"] = floor
    cv, hv, lv, rv = c.to_numpy(), h.to_numpy(), low.to_numpy(), strength.to_numpy()
    av, ev = atr.to_numpy(), e21.to_numpy()
    bv, tv = buying.to_numpy(), trend.to_numpy()
    spring, bear, third = np.zeros(len(b),bool), np.zeros(len(b),bool), np.zeros(len(b),bool)
    supports = floor.to_numpy().copy()
    troughs, peaks, price_lows = [], [], []
    for i in range(max(4,len(b)-80) if latest_only else 4,len(b)):
        p=i-2
        if rv[p]<np.min(rv[p-2:p]) and rv[p]<np.min(rv[p+1:i+1]):
            troughs.append(p)
        if rv[p]>np.max(rv[p-2:p]) and rv[p]>np.max(rv[p+1:i+1]):
            peaks.append(p)
        if len(price_lows)>=2:
            a,z=price_lows[-2:]
            if z-a>=3 and i-z>=3 and i-a<=60 and lv[z]>lv[a]:
                slope=(lv[z]-lv[a])/(z-a)
                line=lv[z]+slope*(i-z)
                js=np.arange(z+1,i)
                held=np.all(cv[js]>=lv[z]+slope*(js-z)-.5*av[js])
                if held and lv[i]<=line+.35*av[i] and cv[i]>=line and cv[i]>cv[i-1]:
                    third[i]=True
                    supports[i]=min(lv[i],line)
        if lv[p]<np.min(lv[p-2:p]) and lv[p]<np.min(lv[p+1:i+1]):
            price_lows.append(p)
        for points,flags,bull in [(troughs,spring,True),(peaks,bear,False)]:
            if len(points)<2:
                continue
            a,z=points[-2:]
            if z-a<3 or z-a>35 or i-z>7:
                continue
            match=(cv[z]>cv[a] and rv[z]<rv[a]) if bull else (cv[z]<cv[a] and rv[z]>rv[a])
            if match and ((bv[i] or tv[i]) if bull else cv[i]<ev[i]):
                flags[i]=True
                if bull:
                    supports[i]=np.min(lv[z:i+1])
    result["Hidden Spring"]=spring
    result["Hidden Bearish"]=bear
    result["Third-Touch Launch"]=third
    result["Structure support"]=supports
    result["RSI"] = strength
    result["Prior peak RSI"] = prior.rolling(20).max()
    result["RSI zone"] = np.select([reset_zone & prior.gt(zone[1]),reset_zone,
        strength.gt(zone[1]) & prior.between(*zone)],
        ["Arriving","Holding","Recovering"],default="Outside zone")
    result["Buying context"] = buying
    result["Close"] = c
    if levels:
        result["Trigger"] = trigger
        result["Stop reference"] = result["Structure support"] - .25*atr
        result["Resistance reference"] = top
    result["Relative volume"] = relative_volume
    result["Median traded value"] = baseline
    result["EMA 9"] = e9
    result["EMA 21"] = e21
    result["EMA 50"] = e50
    result["ATR"] = atr
    result["Price confirmed"] = reclaim
    result["Volume confirmed"] = relative_volume.ge(1.2)
    result["Entry state"] = np.where(reclaim & relative_volume.ge(1.2),
                                      "Price + volume confirmed","Watch support")
    bearish_only = result["Hidden Bearish"] & ~result[FAMILIES].any(axis=1)
    result.loc[bearish_only,"Entry state"] = "Bearish review"
    return result
