# North Flow setup learning — 20 December 2026

## Owner-approved contract
- Preserve original model recommendations and legacy swing studies.
- Intraday RSI is Wilder RSI 9 on completed 15-minute and 1-hour closes.
- Swing RSI is Wilder RSI 14 on completed daily/weekly closes.
- Screenshot settings are evidence metadata, not overrides: screenshots 1–10 use RSI 9; 11–31 use RSI 14. EMA overlays shown are 9 and 15, despite the verbal discussion of 9/21.
- Intraday watch zone defaults to 38–48, configurable. A stock holding near 40–45 still qualifies after prior buying; a fresh crossing is not mandatory. Early recovery is optional.
- Aggressive entry preference means entry near defended support after a price response. Sector heat adds context, never removes invalidation.
- No obligation to produce trades. An empty qualified list is valid.
- Existing frozen model files and recommendation contracts are not retrained.

## What the examples support
Prior demand, controlled momentum reset, preserved price structure, then renewed buying are the recurring hypothesis. Separate a watch from a price/volume-confirmed candidate. Hidden bullish divergence requires a higher closing price at a lower RSI trough; a higher price high is not the definition. Hidden bearish uses a lower closing price at a higher RSI peak. Rising RSI lows with rising price lows describe improving trend structure, not hidden divergence.

Use independently paired, confirmed pivots. Two bars confirm pivots in this first implementation. Draw support from two already-known pivots and test the next touch without redrawing from future candles. A third touch does not guarantee a bounce.

User sector explanations (CDMO, dairy, defence, electronics, IPO appetite) are hypotheses until timestamped sector breadth and news are verified. Several views of one move are not independent evidence. Liquidity needs traded value and, for actual execution, spread/depth and circuit checks.

## Screenshot case register
All files have prefix "WhatsApp Image 2026-12-20 at" and suffix ".jpeg", from the supplied intra examples directory. Image numbers follow the user's order. Approximate prices are historical visual readings, not verified execution levels.

| Images | File time(s) | Symbol / timeframe | Interpretation and entry lesson |
|---|---|---|---|
| 1–2 | 11.38.25 AM; 11.39.06 AM | CENTUM 1h, daily | Three rising support lows and falling-resistance reclaim. RSI lows also rise. Prefer support response/retest before extension; prior supply approximately 4,500 then 5,000. |
| 3–5 | 11.45.31 AM; 11.47.44 AM; 11.48.44 AM | GREAVESCOT monthly, weekly, daily | Potential long-term hidden divergence, then falling-resistance clearance around 215–225. Monthly candle may be incomplete. Daily plateau is not automatically exact Tappa. |
| 6–9 | 11.49.40 AM; 11.50.29 AM; 11.51.03 AM; 11.51.41 AM | BAJAJHCARE monthly, weekly, daily, 15m | Monthly repeated floor is approximately equal-low, not strict divergence. Daily reclaim/pullback around 340–350 precedes gap expansion. 15m rising support around 445–455 against falling RSI is a separate candidate. Never assume pre-gap fills. |
| 10 | 11.52.57 AM | FAZE3Q hourly | Higher price low around 610–625 while RSI resets lower; resistance around 665–690 then 716. Verify exact pivots. |
| 11–12 | 12.09.21 PM; 12.09.58 PM | MOLBIO hourly, 15m | Triangle and RSI consolidation. Tool entry 1,142.3, stop 1,094.3. Target cropped. Same event on two timeframes. Verify listing metadata. |
| 13 | 12.11.25 PM | INDOMIM hourly | Ascending channel/support reset; RSI lows look approximately equal. Entry 937.7, stop 907.6; nearby 1,000 resistance matters before distant 1,285.4 target. |
| 14 | 12.12.44 PM | PARAGMILK daily | Higher support with potential lower RSI troughs. Entry 252.70, stop 228.50, target 377.20. Test lower-timeframe timing without arbitrarily tightening structural stop. |
| 15–16 | 12.13.52 PM; 12.14.24 PM | SYNCOMF daily, hourly | Stage-two consolidation and release. First 20.53/19.06/30.43; later 27.54/26.84/30.82 entry/stop/target. Separate episodes, correlated stock exposure. |
| 17–18 | 12.16.05 PM; 12.16.29 PM | IDEAFORGE weekly, daily | Initial reversal differs from later continuation. 434.50/361.60/868.45 and 680.95/611.55/924. Equal RSI floors are not strict hidden divergence. |
| 19–22 | 12.18.18 PM; 12.18.37 PM; 12.18.49 PM; 12.20.04 PM | MTARTECH weekly and three daily views | Successive bases then broad deterioration. 2,525.5/2,312/3,829.5 and 3,531.5/3,311/8,300. Fibonacci recovery alone is not confirmation beneath descending resistance. Test exit giveback. |
| 23–24 | 12.21.46 PM; 12.22.23 PM | SETL daily, earlier daily history | Clear three-touch rising support and rising RSI lows; earlier trend reversal is separate. 289.8/270.85/467.8 and 358.4/333.6/545.1. Support entry and resistance-clearance entry are different hypotheses. |
| 25–27 | 12.23.59 PM; 12.25.07 PM; 12.25.29 PM | HFCL monthly, two daily views | Successful-looking resets followed by structural breakdown. Do not keep classifying every later RSI 40 reading as bullish. Annotated narrow stops need volatility/fill checks. |
| 28 | 12.30.50 PM | MILKYMIST hourly | User IPO-base example with higher support and renewed expansion. Displayed 18.9R is a drawing, not realised return. Verify listing date and first overhead supply. |
| 29 | 12.31.32 PM | HPL 15m | Prior demand, deep reset and support response. 293.39/284.01/330.91 is about 4R before costs. Screenshot RSI14 differs from production intraday RSI9. |
| 30 | 12.33.54 PM | CPPLUS daily | Earlier support entry and later falling-resistance break must not be conflated. Entry 1,370.8, stop 1,281.8; target cropped. |
| 31 | 12.35.06 PM | RUBICON daily | First declining base, then higher horizontal base. 681.3/639.5/810.6 and 806.8/765.7/1,293.3. Record sequential bases separately. |

## Reproducible research groups
Implemented in analytics/setup_patterns.py. Parameters are versioned hypotheses, not statistically optimised probabilities.

- North Reset: prior 20 RSI readings peak >=70, at least 60% >=40, prior price window shows >=3% advance; current close near support and RSI within configurable 38–48 or a recent reset followed by reclaim.
- Hidden Spring: two confirmed RSI troughs, 3–35 bars apart, latest within seven bars; higher corresponding close, lower RSI; prior buying or rising EMA21 context.
- Third-Touch Launch: first two confirmed low pivots separated by at least three bars, upward slope, next test at least three bars later, no intervening closing breakdown beyond the tolerance. Current candle holds line and improves on prior close.
- Base-to-Boost: >10% advance before a 20-bar consolidation no wider than 15%, above EMA50. Show both forming and breakout candidates.
- IPO Launchpad: verified listing age 14–365 calendar days, ten-bar base <=15%, close above base and RSI>=50. Unknown listing dates yield no IPO label.
- Tappa Continuation: RSI previously >=78 in 12 bars, four-bar pullback floor 55–65, rising EMA21 trend and support proximity. This is a transparent approximation of the owner's 80→60→bounce idea.
- Coil Release: three nonoverlapping five-bar ranges contract by at least 15% each, volume dries up, trend improves and price clears the final range. A measurable VCP-style proxy, not a claim to reproduce every hand-drawn VCP.
- Hidden Bearish: paired confirmed RSI peaks, lower close with higher RSI, price below EMA21. Review/avoid group only; no short recommendation.

Entry references are prior two-bar high, structural low minus 0.25 ATR, and prior 20-bar high as resistance. They are review levels; actual next-bar gaps can invalidate the plan. Price plus relative volume >=1.2 gives a separate confirmation state. No probabilities are displayed.

## Intraday next-session watchlist
analytics/intraday_watch.py runs RSI9 on native 15m and 60m bars, never interpolated daily prices.
- Arriving: current RSI in zone after previous reading above it.
- Holding: current RSI remains in zone following the buying regime.
- Recovering: one of the previous two readings was in zone and current RSI is rising just above it (at most zone high+10, capped at60).
- Both timeframes can be displayed together; a blank match cell is not zero RSI.
- EOD requires the 15:30 closing bar; stale selected-session data is excluded.
- Recent source is a selected-symbol shortlist (default12, max40), not an exhaustive exchange scan. Export accepts broader native-bar datasets.
- Prior-session watch must be reviewed for next-day gaps, support, liquidity and volume.
- Four-symbol archive lacks volume and cannot validate the universe's execution or next-day edge.

## Listing metadata contract
Optional data/verified_listing_dates.csv columns: symbol,listing_date,verified.
Only rows with verified=true are used. Dates must come from independently verified exchange/listing records. Never infer an IPO from the first row of a rolling archive.

## Validation and next improvements
Run python -m research.replay_setup_groups. Read research/setup_validation.md for actual measured coverage and outcomes. Keep losers and zero-signal groups. Never reinterpret retrospective handpicked success images as an out-of-sample success rate.

The first replay tests structural stops and fixed2R targets; EMA9/21/50 trails, first-obstacle partial exits, sector gates and overnight execution remain separate experiments. Pre-register alternatives, split chronologically, group repeated stock events, measure drawdown/MFE/MAE and slippage, then retain changes only if unseen results support them. No autonomous retraining or ongoing background learning is implied. Preserve versioned cases/rules and explicit future reviews.
