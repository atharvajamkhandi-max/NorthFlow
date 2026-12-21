"""Diagnostic only. Scores freeze at close, entry next open, exit fifth close."""
import sqlite3
from contextlib import closing
from statistics import mean
from config.model_v3_2_frozen import FROZEN_INDUSTRY_FACTOR_WEIGHTS as W


def scores(rs, volume, fast, slow, breakout):
    quant = round(100 * (W["breadth_50"] * slow + W["breadth_20"] * fast
                         + W["relative_strength_20d"] * min(1, max(0, (rs+15)/30))
                         + W["volume_strength"] * min(1, max(0, volume/2))), 1)
    technical = 40*breakout + 20*fast + 20*slow + 20*(volume >= 2)
    return quant, technical, (quant + technical)/2


def evaluate(db, through):
    days = [r[0] for r in db.execute(
        "SELECT DISTINCT date FROM stock_metrics WHERE date<=? ORDER BY date DESC LIMIT 65",
        (through,))][::-1]
    results = []
    for i, day in enumerate(days):
        candidates = []
        for symbol, *values in db.execute("""
            SELECT m.symbol,rs_20d,volume_ratio,above_20ema,above_50ema,is_breakout_20d
            FROM stock_metrics m JOIN stocks s USING(symbol)
            WHERE date=? AND s.active=1 AND m.volume>0 ORDER BY m.symbol
        """, (day,)):
            if None not in values:
                candidates.append((symbol, scores(*values)))
        if len(candidates) < 100:
            continue
        mature = i+5 < len(days)
        outcomes = {}
        if mature:
            outcomes = dict(db.execute("""
                SELECT a.symbol,100.0*(1.0*b.close/a.open-1)
                FROM daily_prices a JOIN daily_prices b USING(symbol,series)
                WHERE a.date=? AND b.date=? AND a.open>0 AND b.close>0
                  AND a.volume>0 AND b.volume>0
            """, (days[i+1], days[i+5])))
        for j, label in enumerate(("v3.2", "Technical", "50/50")):
            # Same tie break across arms, independent of future outcomes.
            picks = sorted(candidates, key=lambda row: -row[1][j])[:20]
            returns = [outcomes[s] for s, _ in picks if s in outcomes]
            results.append(dict(day=day, arm=label, mature=mature, filled=len(returns),
                                gross=mean(returns) if returns else None,
                                symbols=", ".join(s for s, _ in picks)))
    return results


if __name__ == "__main__":
    import csv
    import sys
    with closing(sqlite3.connect("file:data/market_flow.db?mode=ro", uri=True)) as db:
        rows = evaluate(db, "9999-12-31")
    if not rows:
        raise SystemExit("No complete signals")
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)
