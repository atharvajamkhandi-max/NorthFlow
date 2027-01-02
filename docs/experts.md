# V4.6 forward comparison

Stock Desk → North Flow Experimental → V4.6 experts. Both clients read the same date-matched data/experts/latest.json via analytics.experimental.load. Earlier ranking lists and forward ledgers remain independent.

| Ranking | Research equivalent | Allocation |
|---|---|---|
| Original Hybrid | Hybrid | Five equal slots ordered by summed V4 and Upside ranks |
| Adaptive Switch | Switch | Same order, full or Timed Hybrid slot count |
| Sector Experts | Experts | Combined sector and stock rules plus the winning sector expert, five equal slots |
| Adaptive Experts | Routed Experts | Same expert order sized by V4.5 learned routing |
| Sector only | Sector only | Hybrid with peer leadership adjustment |

For each sector with five other eligible peers, choose the best mean five-session return of Core, Trend, Safety and Bounce on their top pick. Use the last 504 sessions lagged eight days, require 60 outcomes per candidate and default to Core. The score for the expert overlay follows the archived V4.6 combined route, including continuation, defensive, reversal, failed breakout and second strike rules.

Switch compares full and timed baskets over 252 sessions with at least 126 observations and an h+3 lag. Timed capacity counts up to five qualified V4.1 candidates under the monthly history rule. V4.5 routing uses 756 sessions and 60 prior observations per regime with fallback to the regime default. Source controls the budget, never the selected stock order. V4.4 is the capped inverse volatility Hybrid+ comparator. Reference the three compressed historical inputs ending Dec 31, 2026 in analytics. They seed the router, gate and sector histories only. Unmatured historical tail rows stay missing. No refitting of V3.2 or Hybrid weights.

Production uses the frozen Hybrid coefficients in v48.json.gz, the existing 170-session input, current industry classifications mapped to broad research sectors, unadjusted bars and archived turnover fallbacks. Unmapped sectors accrue their own histories. These are forward implementations and should not be expected to reproduce historical prices or universe changes. The previous V4.8 expert proxy is unchanged.

Run python -m analytics.experts after the daily price archive refresh. The first and late snapshots are excluded from the forward table. Inspect commit times before treating a snapshot as actionable. Dated files are immutable. Results accumulate once per 5/10/15/20-session horizon. Fills use next open and horizon close less 0.60 percentage point per invested slot. Cash, invalid paths and unavailable fills earn zero. Used is average priced capital, win rate uses priced positions, and net is average basket return across overlapping starts. No orders or paid services.

