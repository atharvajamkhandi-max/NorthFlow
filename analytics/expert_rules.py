"""Frozen transformations from V4.1, SF03 and V4.6 research."""
import numpy as np,pandas as pd
def rank(x):
    return (x.rank(axis=1) - 1).div(x.count(axis=1).sub(1).replace(0, np.nan), axis=0)


def kalman(x):
    # Local linear trend with fixed, untuned state variance.
    F = np.array([[1.0, 1.0], [0.0, 1.0]])
    state = np.zeros((2, x.shape[1]))
    V = np.eye(2)
    slopes = []
    for row in x.ffill().fillna(0).to_numpy():
        V = F @ V @ F.T + np.diag([0.01, 0.001])
        K = V[:, 0] / (V[0, 0] + 1)
        state = F @ state
        state += np.outer(K, row - state[0])
        V -= np.outer(K, V[0])
        slopes.append(state[1].copy())
    return pd.DataFrame(slopes, index=x.index, columns=x.columns).where(x.notna())


def momentum(r, n):
    return np.expm1(np.log1p(r).rolling(n).sum())


def avg(*xs):
    return sum(xs) / len(xs)


def mine(r, breadth=None, turn=None, hhi=None, prior=None):
    # Relative measures against equal-weight sectors, neutral missing components.
    r = r.sort_index()
    m = r.mean(axis=1)
    logrel = np.log1p(r).sub(np.log1p(m), axis=0)
    s20 = momentum(r, 20)
    score = rank(s20)
    out = {
        "momentum": score,
        "short": rank(momentum(r, 5)),
        "m20": s20,
        "m5": momentum(r, 5),
        "dayret": r,
    }
    out["consistency"] = (
        sum(
            (momentum(r, n).gt(momentum(m, n), axis=0)).astype(float)
            for n in [2, 3, 5, 10, 20]
        )
        / 5
    )
    out["velocity"] = avg(*[rank(score.diff(n)) for n in [2, 3, 4, 5]])
    out["acceleration"] = avg(
        rank(logrel.rolling(3).sum().diff(3)), rank(score.diff(3).diff(3))
    )
    if prior is None:
        beta = r.rolling(45).cov(m).div(m.rolling(45).var(), axis=0)
        alpha = r.rolling(45).mean() - beta.mul(m.rolling(45).mean(), axis=0)
        residual = r - alpha.shift() - beta.shift().mul(m, axis=0)
        out["residual"] = rank(residual.rolling(5).sum())
        out["resilience"] = rank(
            r.sub(m, axis=0).where(m.lt(0), axis=0).rolling(40, min_periods=5).mean()
        )
        out["kalman"] = rank(kalman(logrel.fillna(0).cumsum()).diff(3))
        drift = (logrel / logrel.shift().rolling(30).std() - 0.25).fillna(0).cumsum()
        out["change"] = rank(drift - drift.cummin())
    else:
        for field, k in [
            ("residual", "residual"),
            ("resilience", "resilience"),
            ("kalman", "kalman"),
            ("change", "cusum"),
        ]:
            out[field] = prior.pivot(
                index="date", columns="sector", values=k
            ).reindex_like(r)
    parts = {
        "speed": avg(out["velocity"], out["acceleration"]),
        "residual_change": rank(out["residual"].diff(3)),
        "defense": out["resilience"],
        "turning": avg(out["kalman"], out["change"]),
    }
    out["price_only"] = avg(*[v.fillna(0.5) for v in parts.values()])
    if breadth is not None:
        out["breadth"] = breadth
        out["broadening"] = rank(breadth.diff(3).diff(3))
        parts["participation"] = out["broadening"]
        if hhi is not None:
            out["diffusion"] = avg(rank(-hhi.diff(3)), rank(breadth.diff(3)))
            parts["participation"] = avg(out["broadening"], out["diffusion"])
        if turn is not None:
            share = turn.div(turn.sum(axis=1), axis=0)
            out["share"] = share
            parts["activity"] = rank(share.diff(3).diff(3))
    out.update(parts)
    neutral = {k: v.fillna(0.5) for k, v in parts.items()}
    out["emerging"] = avg(*neutral.values())
    for k in parts:
        out["without_" + k] = avg(*[v for a, v in neutral.items() if a != k])
    out["durable"] = avg(
        score,
        out["consistency"],
        out["resilience"].fillna(0.5),
        out.get("breadth", score).fillna(0.5),
    )
    out["transition"] = avg(out["emerging"], out["durable"])
    return out["transition"].where(score.notna() & r.notna())

def eligible(a):
 def anyof(keys):return a[keys.split('|')].eq(True).any(axis=1)
 rev=anyof('Failed breakdown|Support reversal|Channel bounce|Hidden bullish|reclaim|reversal')
 br=anyof('First breakout|Second Strike|VCP release|breakout')
 cont=anyof('RSI Tappa|Base-to-Boost|RSI reset|Three touches|EMA 21 bounce|EMA 9 bounce|cooldown|silent|leaderLag')
 a['type']=np.select([br,rev,cont],['Breakout','Reversal','Continuation'],'Other')
 a['early']=a.mom5.le(.08)&a.gap.le(.035)&a.mom1.le(.05)&a.trend.lt(.10)
 N=a.groupby('t').t.transform('size')
 quality=1-(a.rV4-1)/N
 up=1-(a.rUpside-1)/N
 defensive=a.market.isin(['Correction','Choppy'])
 weight=np.where(defensive,.65,.53)
 a['blend']=quality*weight+up*(1-weight)
 a['match']=np.select([defensive, a.market.isin(['Uptrend','Recovery'])],[a.type.eq('Reversal'),a.type.isin(['Continuation','Breakout'])],default=a.type.eq('Continuation'))
 a['score']=a.blend+.035*a.match+.02*a.state.eq('Strong')+.015*a.firm.ge(.55)-.10*(~a.early)-.05*a.type.eq('Other')
 
 possible=a.early & a.type.ne('Other') & (quality>=.60)&(up>=.50)&(a.firm>=.40)&(a.blend>=.76)&(a.match|a.state.eq('Strong'))&(~br|a.rvol.ge(1.2))
 return possible

def rules(x,E):
 t=x.date
 peers=x.groupby(['date','sector'])
 count=peers.fast.transform('size')-1
 breadth=((peers.fast.transform('sum')-x.fast)/count.where(count>=5))
 rel=((peers.mom5.transform('sum')-x.mom5)/(peers.mom5.transform('count')-1).where(lambda v:v>=5))-x.groupby(t).mom5.transform('mean')
 known=breadth.notna()&rel.notna()
 hot=known&(breadth>=.55)&(rel>0)
 cold=known&(breadth<.4)&(rel<0)
 x['group']=np.select([hot,cold,known],['Leading','Lagging','Neutral'],'Unknown')
 weak=t.map(E.breadth)<.45
 rising=t.map(E.delta)>0
 failing=t.map(E.success)<.45
 x['context']=np.select([weak&rising,weak,failing],['Recovery','Weakening','Failures'],'Normal')
 cont=(x.impulse>=.05)&x.pull.between(-.15,0)
 strike=x['Second Strike'].eq(1)
 rev=(x['Failed breakdown'].eq(1)|x['Support reversal'].eq(1))&x.firm.ge(.55)&x.rvol.ge(1)
 fresh=x['First breakout'].eq(1)
 risk=x.sfvol.groupby(t).rank(pct=True).fillna(.5)
 # scores in rank positions
 base=-x.rHybrid
 sec=np.select([hot,cold],[2.,-2.],0.)
 def score(useSector,stock,second=True):
  lead=hot if useSector else False
  protect=(weak&~rising)|(cold if useSector else False)
  route=np.select([strike&second,rev&(weak|failing),cont&(~protect|lead),protect],['Second Strike','Reversal','Continuation','Defensive'],'Hybrid') if stock else np.full(len(x),'Hybrid')
  shift=np.select([route=='Second Strike',route=='Reversal',route=='Continuation',route=='Defensive'],[5.,3.,2.,4*(.5-risk)],0.)
  if stock:shift-=4*(failing&fresh&~strike).astype(float)+3*x.squat.astype(float)
  return base+shift+(sec if useSector else 0),route
 experts=pd.DataFrame({'Core':base,'Trend':base+4*cont,'Safety':base+6*(.5-risk),'Bounce':base+5*(rev|strike)})
 val,route=score(True,True)
 return experts,known,val,route,risk,cont,rev|strike,base+sec
