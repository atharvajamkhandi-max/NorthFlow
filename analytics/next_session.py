"""Independent next-session research list. No changes to canonical scores."""
import numpy as np
import pandas as pd


def prepare(db, day, universe):
    prices = pd.read_sql_query("""
        SELECT date, symbol, close, high, low, volume, delivery_quantity
        FROM daily_prices WHERE date IN
        (SELECT DISTINCT date FROM daily_prices WHERE date <= ? ORDER BY date DESC LIMIT 21)
    """, db, params=[day])
    if prices.empty or prices.date.max() != day or prices.date.nunique() < 21:
        return None
    return shortlist(prices, universe)


def shortlist(prices, universe):
    u = universe.set_index('symbol')
    def panel(field):
        return prices.pivot(index='date', columns='symbol', values=field).sort_index().reindex(columns=u.index)
    c, h, l, v, qty = map(panel, ['close','high','low','volume','delivery_quantity'])
    qty = qty.where(qty.ge(0) & qty.le(v) & v.gt(0))
    previous = qty.iloc[-21:-1]
    count = previous.count()
    median = previous.median().where(count.ge(12))
    today = qty.iloc[-1]
    ratio = today / median.where(median.gt(0))
    last = c.iloc[-1]
    ceiling = h.iloc[-21:-1].max()
    gap = (1-last/ceiling)*100
    move = (last/c.iloc[-6]-1)*100
    month = (last/c.iloc[-21]-1)*100
    clean = ((c.gt(0) & c.le(h) & c.ge(l) & v.gt(0)).iloc[-21:].all()
             & c.pct_change(fill_method=None).iloc[-20:].abs().le(.25).all()
             & h.iloc[-1].gt(l.iloc[-1]))
    liquid = u.eligible.eq(True) & u.avg_cr.gt(1) & u.shares.ge(40000) & clean
    industry = u.industry.fillna('').str.strip()
    grouped = industry.where(~industry.str.lower().isin(['','unknown','other','others','unclassified','nan','-']))
    def outside(values):
        x = values.where(liquid,0)
        return x.groupby(grouped).transform('sum') - x
    peers = outside(liquid.astype(int))
    denom = peers.where(peers.ge(3))
    breadth = outside(move.gt(0).astype(int))/denom
    peer_move = outside(move.clip(-10,10))/denom
    trend = last.ge(c.iloc[-20:].mean()) & month.between(-5,12)
    firm = last.ge((h.iloc[-1]+l.iloc[-1])/2)
    tight = (h.iloc[-5:]/l.iloc[-5:]-1).mean() < (h.iloc[-20:-5]/l.iloc[-20:-5]-1).mean()
    ready = liquid & trend & firm & gap.between(0,4) & move.between(-3,5)
    lag = (liquid & month.between(-8,12) & gap.between(0,10) & move.between(-3,2)
           & breadth.ge(.6) & peer_move.ge(2) & (peer_move-move).ge(2))
    surge = liquid & ratio.ge(1.5) & today.gt(0)
    supported = surge & trend & firm & gap.between(0,10) & move.between(-3,5)
    qualified = u.reason.eq('Qualified')
    priority = ((ready & (tight | qualified | surge | lag)) | (lag & trend & firm & (surge | qualified | tight))
                | (supported & tight & qualified))
    keep = ready | lag | surge
    result = pd.DataFrame(dict(priority=priority, near=ready, lag=lag, surge=surge,
        tight=tight, qualified=qualified, firm=firm, gap=gap, move=move, peer=peer_move,
        breadth=breadth*100, peers=peers, qty=today, typical=median, observations=count,
        multiple=ratio, delivery_pct=100*today/v.iloc[-1]))
    result['points'] = (3*ready.astype(int)+3*lag.astype(int)+2*surge.astype(int)
                        +2*qualified.astype(int)+tight.astype(int)+firm.astype(int))
    from analytics.early import score
    result = score(result,c,h,l,v,qty,liquid)
    keep |= result.early | result.quiet | result.catchup
    result['leaders'] = ''
    for _, members in move[liquid & grouped.notna()].groupby(grouped):
        if len(members) < 4:
            continue
        leaders = members[members.gt(0)].nlargest(3)
        for sym in members.index.intersection(lag[lag].index):
            result.at[sym,'leaders'] = ', '.join(
                f'{k} {v:+.1f}%' for k,v in leaders.drop(sym, errors='ignore').head(2).items())
    return result.loc[keep].reset_index().sort_values(
        ['priority','points','gap','symbol'],ascending=[False,False,True,True])
