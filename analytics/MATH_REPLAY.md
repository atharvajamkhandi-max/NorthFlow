# NorthFlow setup and sector research

The production scorer remains frozen. The table below summarizes retrospective evaluation on 98 signal dates, July 1 through November 19, 2026. Prices through December 18 complete the forward windows. Results do not measure trade returns.

| Daily selection | Ranking | 5% / 15 | 7% / 15 | 5% / 20 | 7% / 20 | Mean | Down 7% |
|---|---|---:|---:|---:|---:|---:|---:|
| Top 20 stock candidates | v3.2 replay |62.23|51.72|65.45|55.59|58.75|51.74|
| Top 20 stock candidates | Logistic |64.59|52.81|68.12|56.99|60.63|61.08|
| Top 20 stock candidates | Ridge |64.64|52.76|68.27|56.99|60.67|61.13|
| Top 20 EMA 20 reclaim | v3.2 replay |59.25|48.79|63.28|53.67|56.25|49.82|
| Top 20 EMA 20 reclaim | Logistic |61.84|52.18|65.44|56.64|59.02|58.22|
| Top 5 EMA 21 pullback | v3.2 replay |58.67|44.52|61.82|48.18|53.30|54.39|
| Top 5 EMA 21 pullback | Logistic without delivery |62.35|49.63|66.51|53.49|57.99|58.55|
| Top 5 early sectors | Mean constituent v3.2 |15.10|7.35|20.61|10.20|13.32|18.63|
| Top 5 early sectors | Mean constituent volatility |21.63|12.25|27.35|15.10|19.08|19.88|

## Interpretation

- The full stock logistic ranking improved the mean by 1.88 percentage points. The paired 95% interval runs from -0.32 to +4.18. The ridge model improved it by 1.92 points with an interval from -0.21 to +4.06. Neither result establishes consistent superiority. More selected stocks also experienced large declines.
- Removing delivery from the stock logistic ranking reduced the mean from 60.63% to 60.06%. For EMA 20 reclaim the difference was only 0.05 points. EMA 21 pullback did better without delivery. A universal delivery requirement is unsupported.
- The volatility ranking improved early sector mean hits by 5.77 points, interval +2.09 to +9.95. Early means five-session mean constituent change no greater than +2%, including declining sectors. High volatility can imply movement in either direction. Peer ridge achieved 18.21% versus 17.81% for plain ridge. There is no clear evidence that cross-sector transmission adds value.
- The EMA 21 pullback difference was +4.69 points, interval +1.02 to +8.32 over 456 picks per model. Compare the separate family CSV for other patterns. These comparisons were explored after inspecting aggregate results. The volatility, peer and downside experiments also followed the initial comparison. Intervals are unadjusted for model search. Require fresh prospective observations before changing rankings.

## Measurement

For each horizon h in 15 and 20, a stock hit uses max(high[t+1 ... t+h]) / close[t] - 1 at thresholds 5% and 7%. Missing sessions invalidate the window. Mature signal dates must allow 20 sessions even for the 15-session columns. Compute daily fractions before averaging across dates and equally across all four targets. Downside is the pooled fraction with a subsequent closing price at least 7% below signal close over 20 sessions. A pick can meet both criteria. Repeated suggestions count again. Intervals resample paired daily differences with 2,000 circular 20-session block replicates.

The stock pool uses replay liquidity, at least 21 contiguous observations, and a quality pattern or EMA 20 reclaim. This is a reconstruction before final trade qualification. The family file caps selections at five per day, including days with fewer. Multi-pattern stocks can appear in multiple families. Compare only within one pool. Sector eligibility requires at least ten eligible members at signal time. Sector outcomes use the peak subsequent closing level of a synthetic daily equal-weight basket with prior-day eligible members and available consecutive returns. The reference is mean constituent v3.2, not an official sector index or the production rotation algorithm.

## Methods

Features include 1- and 5-session change, benchmark relative strength, trend flags, EMA distance, volume ratio, turnover, volatility compression, and first and second differences of five-session momentum. Twenty-session beta is covariance with NIFTY 500 divided by its variance. Correlation divides covariance by both standard deviations. Market-adjusted daily movement subtracts beta times market return. Delivery features include reported percentage matched by symbol, date, close and volume, three versus twenty-session changes, interactions with volume, missingness and sector averages. Sector breadth and dispersion capture participation.

Training starts with signals on December 19, 2024. Refit at the start of each 2026 quarter using only rows with completed 20-session outcomes strictly before that quarter. Each refit uses its own training medians, 1st and 99th percentile clipping and standardization. January–June validation ends before outcomes could cross into July. October refitting includes matured earlier July–September signals. The later evaluation is walk-forward, not an untouched prospective trial.

Fit four separate L2 logistic regressions or ridge linear probability estimates (clipped to 0–1) and average their outputs for ranking. Penalty is 0.002 times training size, intercept excluded. The similarity model fits ridge to Gaussian similarities to 32 historical landmarks. Peer ridge adds a 120-session lagged regression forecast using median-adjusted sector returns and excluding the target sector predictor. Balanced subtracts one quarter of estimated downside probability from the logistic mean. Brier is mean squared probability error across candidates and targets, omitted for non-probability rankings. Lower is better.

Current active membership and classification, unadjusted price changes, sparse trading, missing delivery, and overlapping observations limit interpretation. No transaction execution, costs or realized profit are modeled. Later evaluation has about five independent 20-session blocks.

## Reproduce

Use the frozen December 18 replay artifacts described in REPLAY.md and the December 21 classification database. Set NORTHFLOW_REPLAY_DIR to the directory containing clean_features.parquet, trades.parquet and benchmark.parquet. Run from the repository root.

    python -m analytics.math_panel
    python -m analytics.math_replay
    python -m analytics.math_families

The scratch directory receives panels, quarterly predictions, math_results.csv and math_families.csv. The CSV snapshots beside this report retain the aggregate results. Columns h15_5 through h20_7 are hit percentages. Coverage is complete 20-session outcomes among selected picks. Lift, lo and hi are percentage points against the matching v32 ranking. Sigma denotes volatility. The 50/50 blend averages technical and v3.2 scores.
