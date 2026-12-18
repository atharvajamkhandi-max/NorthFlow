"""Replay the production daily rules over the most recent three calendar months."""
from pathlib import Path
import pandas as pd
from dashboard.components.swing_momentum import SETUPS, classify
from dashboard.components.technical_history import prices,continuous_window

matrix = prices()
start = matrix.index[-1]-pd.DateOffset(months=3)
events = []
latest = {}
for day in matrix.loc[start:].index:
    i = matrix.index.get_loc(day)
    bars = continuous_window(matrix,day).tail(120).dropna(axis=1)
    if len(bars)<120 or bars.empty:
        continue
    signals = classify(bars)
    for setup in SETUPS:
        names = signals.loc[signals[setup],"symbol"].tolist()
        latest[setup] = names
        if i+6 >= len(matrix):
            continue
        # Enter following close, measure five-session close-to-close return.
        returns = matrix.iloc[i+6][names]/matrix.iloc[i+1][names]-1
        baseline = (matrix.iloc[i+6][bars.columns]/matrix.iloc[i+1][bars.columns]-1).mean()
        for symbol,ret in returns.dropna().items():
            events.append((day,symbol,setup,ret,ret-baseline))
frame = pd.DataFrame(events,columns=["date","symbol","setup","return","excess"])
out = Path("research/swing_replay.md")
lines = [f"# Daily replay through {matrix.index[-1].date()}",f"Window begins {start.date()}. Entries at next close, exit five sessions later. Gross raw close returns, excluding missing endpoints. Repeated and overlapping signals counted. Excess is relative to the same session’s equal-weight eligible universe. No execution costs or verified corporate-action adjustments.","","| Setup | Observations | Positive | Mean | Median | Mean excess |","|---|---:|---:|---:|---:|---:|"]
for setup,g in frame.groupby("setup"):
    r=g["return"]
    lines.append(f"| {setup} | {len(g)} | {(r>0).mean():.1%} | {r.mean():.2%} | {r.median():.2%} | {g.excess.mean():.2%} |")
lines += ["","Latest archive matches (first ten alphabetically per group, before app universe filters):"]+[f"- {k}: {', '.join(sorted(v)[:10])}" for k,v in latest.items()]
out.write_text("\n".join(lines)+"\n",encoding="utf-8")
print(out.read_text(encoding="utf-8"))
