"""Independent tests of rising EMA support on completed bars."""
import pandas as pd
import numpy as np


def support(bars, periods, lookback, target, window, tolerance):
    c=bars.close
    e20=c.ewm(span=20,adjust=False,min_periods=20).mean()
    e50=c.ewm(span=50,adjust=False,min_periods=50).mean()
    strong=(e20>e50)&(e50>e50.shift(5))&(c>e50)
    output=[]
    events=[]
    for n in periods:
        ema=c.ewm(span=n,adjust=False,min_periods=n).mean()
        if len(c)<n or pd.isna(ema.iloc[-1]):
            continue
        zone=(bars.low<=ema*(1+tolerance/100))&(bars.high>=ema*(1-tolerance/100))
        prior=(strong & (c>ema) & (ema>ema.shift(5))).shift(fill_value=False)
        eligible=prior & zone & ~zone.shift(fill_value=False)
        last=-window-1
        for i in np.flatnonzero(eligible):
            if i<=last+window:
                continue
            last=i
            if i<len(c)-lookback:
                continue
            status="Pending"
            peak=None
            if i+window<len(c):
                peak=100*(bars.high.iloc[i+1:i+1+window].max()/c.iloc[i]-1)
                status="Bounce" if c.iloc[i]>ema.iloc[i] and peak>=target-1e-9 else "Failed"
            events.append(dict(EMA=n,Date=c.index[i],Close=c.iloc[i],Support=ema.iloc[i],Peak=peak,Status=status))
        tests=[e for e in events if e["EMA"]==n]
        resolved=[e for e in tests if e["Status"]!="Pending"]
        hits=sum(e["Status"]=="Bounce" for e in resolved)
        count=len(resolved)
        rate=hits/count if count else 0
        # Lower Wilson bound discounts thin samples when ordering support levels.
        z=1.96
        lower=(rate+z*z/(2*count)-z*np.sqrt((rate*(1-rate)+z*z/(4*count))/count))/(1+z*z/count) if count else 0
        output.append(dict(EMA=n,Touches=len(tests),Bounces=hits,Failed=count-hits,Pending=len(tests)-count,
            Rate=100*rate if count else None,Score=100*lower if count>=3 else None,
            Distance=100*(c.iloc[-1]/ema.iloc[-1]-1),Above=int((c>ema).tail(lookback).sum()),
            Slope=100*(ema.iloc[-1]/ema.iloc[-21]-1) if len(c)>=21 else None,Level=ema.iloc[-1]))
    return pd.DataFrame(output),pd.DataFrame(events)
