"""Experimental daily overlay. Preserve the original priority membership and order."""
import numpy as np
import pandas as pd


def score(x, c, h, l, v, qty, liquid):
    # Fixed, causal 21-session context for parity with offline watch replay.
    c,h,l,v,q = [a.iloc[-21:].to_numpy(dtype=float) for a in (c,h,l,v,qty)]
    with np.errstate(invalid='ignore', divide='ignore'):
        r = c[1:]/c[:-1]-1
        delta = np.diff(c,axis=0)
        gain = np.maximum(delta,0)
        up, total = gain[:14].mean(0), abs(delta[:14]).mean(0)
        for i in range(14,20):
            up,total = (13*up+gain[i])/14,(13*total+abs(delta[i]))/14
        rsi = 100*up/total
        width = (h-l)/c
        recent = width[-5:].mean(0)
        coil = (recent < width[-10:-5].mean(0)) & (width[-10:-5].mean(0)<width[-20:-10].mean(0))
        dry = v[-5:].mean(0) < .85*v[-20:-5].mean(0)
        sell = np.where(r<0,v[1:],0)
        easing = sell[-5:].mean(0)<sell[:-5].mean(0)
        higher = c[-5:].min(0)>c[-10:-5].min(0)
        smooth = (abs(r).max(0)<.07)&(width[-5:].max(0)<.07)
        ema = c[0].copy()
        for bar in c[1:]:
            ema = .8*ema+.2*bar
        base = c[-20:].mean(0)
        aligned = (c[-1]>=base)&(abs(ema/base-1)<.03)
        rising = c[-1]/c[-6]>c[-6]/c[-11]
        baseline=q[-10:-3]
        count=np.isfinite(baseline).sum(0)
        held = ((count>=6) & (q[-3:].mean(0)>1.2*np.nansum(baseline,axis=0)/count)
                & ((q[-3:]/v[-3:]).mean(0)>np.nansum(baseline/v[-10:-3],axis=0)/count))
        failed = (h[-1]>h[:-1].max(0)) & (c[-1]<h[:-1].max(0)) & ~x.firm
        wild = (abs(r).max(0)>.10)|(width[-1]>.10)
        extended = (c[-1]/base>1.10)|(x.move>8)
    x['coil'],x['dry'],x['higher'],x['held']=coil,dry,higher,held
    x['reset']=pd.Series(rsi,index=x.index).between(50,65)
    x['failed']=failed
    x['accelerating']=rising & (x.move>x.move[liquid].median())
    x['quiet']=liquid & held & aligned & x.tight & x.firm & x.move.abs().le(3)
    x['catchup']=x.lag & aligned & x.firm & (rising | held)
    x['early']=liquid & aligned & smooth & higher & x.gap.between(0,10) & x.move.between(-3,5) & (coil | (dry & x.tight))
    x['stage']=np.select([failed,extended,x.gap.lt(0),x.near & (coil|dry|x.qualified),x.tight],
                         ['Failed','Extended','Triggered','Ready','Tightening'],'Developing')
    x['change1']=100*r[-1]
    x['was_tight']=width[-6:-1].mean(0)<width[-21:-6].mean(0)
    x['floor5']=l[-5:].min(0)
    x['quality']=np.clip(10*smooth+10*higher+5*x.firm+10*coil+5*aligned+5*x.qualified+
                         8*x.breadth.ge(60)+7*x.peer.ge(2)+8*dry+7*easing+10*x.reset+
                         5*held+5*x.surge+5*x.accelerating-20*wild-20*failed-15*extended,0,100)
    x['prime']=liquid & x.quality.ge(65) & x.firm & smooth & aligned & (x.priority|x.early|x.quiet|x.catchup) & ~extended & ~failed
    x['regime']='Unknown'
    if liquid.any():
        b = (c[-1]>=base)[liquid.to_numpy(dtype=bool)].mean()
        x['regime']=('Broad' if b>=.6 else 'Weak' if b<.4 else 'Mixed')+f' ({b:.0%} above or at SMA20)'
    return x
