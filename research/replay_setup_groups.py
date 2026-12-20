"""Reproducible causal replay of setup research rules. Run python -m research.replay_setup_groups."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from analytics.setup_patterns import evaluate,FAMILIES,VERSION
from analytics.intraday_watch import watch
from dashboard.components.setup_groups import history,timeframe_bars,listing_dates


def outcome(b,s,i,horizon):
    entry=float(b.open.iloc[i+1])
    stop=float(s["Stop reference"])
    if not np.isfinite(stop) or not 0<stop<entry or (entry-stop)/entry>.15:
        return None
    risk=entry-stop
    target=entry+2*risk
    final=min(i+1+horizon,len(b)-1)
    if final<i+1+horizon:
        return None
    trail=stop
    for j in range(i+1,final+1):
        o,lo,hi=float(b.open.iloc[j]),float(b.low.iloc[j]),float(b.high.iloc[j])
        if o<=trail:
            return j,o/entry-1,"Gap stop"
        if o>=target:
            return j,target/entry-1,"Target"
        if lo<=trail:  # conservative when intrabar target and stop are both touched
            return j,trail/entry-1,"Stop"
        if hi>=target:
            return j,target/entry-1,"Target"
    return final,float(b.close.iloc[final])/entry-1,"Time exit"


def main():
    data=history()
    end=data.date.max()
    start=end-pd.DateOffset(months=3)
    listings=listing_dates()
    events=[]
    coverage={}
    for tf,horizon in [("Daily",10),("Weekly",3)]:
        tested=0
        for symbol,g in data.groupby("symbol"):
            b=timeframe_bars(g,end,tf)
            if len(b)<65:
                continue
            # Use the same available-history Wilder warmup as the live scanner.
            indexes=[i for i in range(64,len(b)-horizon-1) if b.index[i]>=start]
            if not indexes:
                continue
            # Evaluate full history for speed; signals use rolling definitions and Wilder
            # warmup. Live UI also uses full available history.
            signals=evaluate(b,14,listing_date=listings.get(symbol))
            blocked={k:-1 for k in FAMILIES}
            tested+=1
            for i in indexes:
                s=signals.iloc[i]
                if not (s["Price confirmed"] and s["Volume confirmed"]):
                    continue
                # Liquidity in daily rupees, known before the signal date.
                daily=g[g.date<b.index[i]].tail(20)
                if len(daily)<20 or (daily.close*daily.volume).median()<1e7:
                    continue
                for family in FAMILIES:
                    if not s[family] or i<=blocked[family]:
                        continue
                    trade=outcome(b,s,i,horizon)
                    if trade is None:
                        continue
                    exit_i,ret,reason=trade
                    blocked[family]=exit_i
                    events.append({"date":str(b.index[i]),"symbol":symbol,"timeframe":tf,
                        "setup":family,"gross":ret,"net":ret-.002,"exit":reason})
        coverage[tf]=tested
        print(tf,tested,"symbols;",len(events),"trades",flush=True)
    frame=pd.DataFrame(events)
    rows=["# Setup research validation",f"Rule version: {VERSION}",
          f"Evaluation: {start.date()} through {end.date()}. Coverage: {coverage}.",
          "",
          "Daily/weekly: OHLCV research replay, price + volume confirmed signals only; previous 20 daily bars median close×volume >= ₹1 crore. Next-bar open entries, structural low minus 0.25 ATR stop, fixed 2R target, 10 daily/3 weekly bars maximum holding. Stop wins if both levels touch within a bar; adverse opening gaps execute at open. No overlapping positions per symbol/setup. Separate setups can still share exposure.",
          "Net returns subtract an illustrative 0.20% round-trip cost. No order-book, circuit-limit, corporate-action adjustment, point-in-time sector membership, or portfolio-capital simulation. This is retrospective research on hand-designed rules, not out-of-sample evidence. EMA trails and sector-heat gates are not backtested here.",
          "",
          "| Timeframe | Setup | Trades | Net positive | Mean net | Median net |",
          "|---|---|---:|---:|---:|---:|"]
    if not frame.empty:
        for (tf,family),group in frame.groupby(["timeframe","setup"]):
            rows.append(f"| {tf} | {family} | {len(group)} | {group.net.gt(0).mean():.1%} | {group.net.mean():.2%} | {group.net.median():.2%} |")
        frame.to_csv("research/setup_replay_trades.csv",index=False)
    rows+=["","Groups absent from the table have zero qualifying completed trades. IPO needs verified listing metadata. Hidden Bearish is a review label, not a tested short strategy."]
    path=Path("data/intra_examples.csv")
    intr=[]
    if path.exists():
        d=pd.read_csv(path,parse_dates=["bar_end"])
        for (symbol,minutes),g in d.groupby(["symbol","minutes"]):
            b=g.set_index("bar_end").sort_index()
            next_allowed=43
            for i in range(43,len(b)-6):
                if i<next_allowed:
                    continue
                hit=watch(b.iloc[:i+1])
                if hit:
                    ret=b.close.iloc[i+6]/b.close.iloc[i+1]-1
                    intr.append({"symbol":symbol,"minutes":minutes,"date":str(b.index[i]),
                                 "status":hit["Status"],"net":ret-.002})
                    next_allowed=i+7
        rows+=["","## Intraday watchlist diagnostic",
               f"Archive coverage: {d.symbol.nunique()} selected example stocks, {d.bar_end.min()} through {d.bar_end.max()}.",
               "RSI 9, zone 38–48, prior buying, arriving/holding/recovering. Entry at following bar close, exit five bars later; 0.20% illustrative cost. Nonoverlapping observations per symbol/timeframe. This measures forward returns after watches, NOT support-entry execution or next-day profitability. Archive lacks volume, so volume confirmation cannot be tested.",
               "| Minutes | Observations | Net positive | Mean net |",
               "|---|---:|---:|---:|"]
        if intr:
            out=pd.DataFrame(intr)
            out.to_csv("research/intra_watch_replay.csv",index=False)
            for minutes,g in out.groupby("minutes"):
                rows.append(f"| {minutes} | {len(g)} | {g.net.gt(0).mean():.1%} | {g.net.mean():.2%} |")
    eod=[]
    if path.exists():
        for (symbol,minutes),g in d.groupby(["symbol","minutes"]):
            b=g.set_index("bar_end").sort_index()
            for day,session in b.groupby(b.index.normalize()):
                if session.index[-1].time()!=pd.Timestamp("15:30").time():
                    continue
                past_bars=b.loc[:session.index[-1]]
                if watch(past_bars) is None:
                    continue
                later=b[b.index.normalize()>day]
                if later.empty:
                    continue
                next_day=later[later.index.normalize()==later.index[0].normalize()]
                if next_day.index[-1].time()!=pd.Timestamp("15:30").time():
                    continue
                # Archive has no opens. Use next session's first completed bar close.
                ret=next_day.close.iloc[-1]/next_day.close.iloc[0]-1
                eod.append({"symbol":symbol,"minutes":minutes,"signal_date":str(day.date()),
                            "next_session":str(next_day.index[0].date()),"net":ret-.002})
        rows+=["","## End-of-day watch → next-session diagnostic",
               "Only 15:30 watches. Following available session: entry at its first completed bar close, exit at 15:30. The archive has no opens, so this does not measure opening-gap capture or support-confirmed execution. Cost assumption remains 0.20%.",
               "| Minutes | Watches with next session | Net positive | Mean net |",
               "|---|---:|---:|---:|"]
        if eod:
            out=pd.DataFrame(eod)
            out.to_csv("research/intra_next_session_replay.csv",index=False)
            for minutes,g in out.groupby("minutes"):
                rows.append(f"| {minutes} | {len(g)} | {g.net.gt(0).mean():.1%} | {g.net.mean():.2%} |")
        else:
            rows.append("No EOD watches with a complete next session in this archive.")
    Path("research/setup_validation.md").write_text("\n".join(rows)+"\n",encoding="utf-8")
    print("\n".join(rows),flush=True)


if __name__=="__main__":
    main()
