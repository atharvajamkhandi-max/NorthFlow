"""Next-session research watch conditions; no daily-to-intraday interpolation."""
import numpy as np
import pandas as pd
from analytics.setup_patterns import rsi


def watch(bars, zone=(38.,48.), include_recovering=True):
    if len(bars)<44 or not bars.index.is_unique:
        return None
    c=pd.to_numeric(bars.close,errors="coerce")
    if not np.isfinite(c).all() or not c.gt(0).all():
        return None
    strength=rsi(c,9)
    prior=strength.iloc[-21:-1]
    buying=(prior.max()>=70 and prior.ge(40).mean()>=.6 and
            c.iloc[-21:-1].max()>c.iloc[-21]*1.03)
    if not buying:
        return None
    value=strength.iloc[-1]
    in_zone=zone[0]<=value<=zone[1]
    recovery=(include_recovering and strength.iloc[-3:-1].between(*zone).any()
              and zone[1]<value<=min(60,zone[1]+10) and value>strength.iloc[-2])
    if not (in_zone or recovery):
        return None
    status="Recovering" if recovery else ("Arriving" if strength.iloc[-2]>zone[1] else "Holding")
    low=pd.to_numeric(bars.get("low",c),errors="coerce").iloc[-5:].min()
    trigger=pd.to_numeric(bars.get("high",c),errors="coerce").iloc[-3:-1].max()
    return {"Bar end":bars.index[-1],"Close":c.iloc[-1],"RSI 9":value,
            "Previous RSI":strength.iloc[-2],"Prior peak RSI":prior.max(),
            "Status":status,"Support reference":low,"Trigger reference":trigger,
            "Level source":"OHLC" if {"high","low"}.issubset(bars) else "Close-only",
            "Price confirmed":bool(c.iloc[-1]>trigger)}
