# SF01 experiment key
Base 9c55588. audit.json and inputs.json identify the frozen local inputs. All CSV performance claims in this folder use this dataset and the definitions below. Suffix each ID with period, strategy or pool, then model or feature to identify one experiment.

- SF01-S sector.csv. Top five qualifying broad sectors per signal date. Outside excludes current upper quartile. Leading retains only that quartile. Future top means upper quartile of next 20-session returns among sectors eligible at signal time with measurable outcomes.
- SF01-P stock.csv and paths.csv. Top five per session per strategy except all, which includes all eligible candidates. Identical starting pool for each comparison. Filters can reduce picks. Complete counts measure 20-session high coverage. Fills count available open-to-close observations.
- SF01-F bands.csv and features.csv. All eligible strategy signals. Bands use right-closed intervals. Binary variables are 0 or 1. Spreads use the highest versus lowest daily quintiles with observed high and exit. Ties may reduce coverage.
- SF01-C calibration.csv. Observed 7% hits and Brier errors per forecast bin. Weight by n for pooled errors. No post-hoc calibration.
- SF01-B bank_check.csv. Descriptive comparison on overlapping archived NIFTY BANK dates only.

Sessions run 18 Mar 2024 through 24 Dec 2026. Development starts Jan 2025. Validation 1 Jan–30 Jun 2026. Later evaluation 1 Jul–26 Nov 2026. These dates have appeared in older research and are not a pristine blind test. Quarterly refits purge 20 sessions. Later folds may train on earlier matured outcomes. No claim of independent samples.

## SF03 · Locked sector and stock forecast comparisons

Parent 8c63d34. [Design lock](../sf03/PROTOCOL.md) at 5d5e299. [Report](../sf03/README.md) and [scorecards](../sf03/SCORECARDS.md). Research branch only. No production change.

- SF03-A · Reused SF01/SF02 features and ledger. [77 comparisons](../sf03/audit77.csv), [planning](../sf03/planning.csv) and [source checks](../sf03/fund_checks.csv).
- SF03-S · [Four sector panels](../sf03/sectors.csv), 2/3/4/5/7/10 sessions, primary five-session emerging vs 20-session momentum.
- SF03-C, SF03-I, SF03-R · Continuation vs H at ten sessions, shadow vs I at five, reversal vs G at ten. [Primary tests](../sf03/primary.csv), [paired comparisons](../sf03/contrasts.csv), [paths](../sf03/trades.csv) and [transmission](../sf03/transmission.csv).
- SF03-V · [Offline historical radar](../sf03/radar.html) and opt-in Vite mode sf03. No production ranking changes.

July 2025 through September 2026 is reused development history. Outcomes through October 2026. Zero of four Holm rejections. No promotion. Preserve the first 126 NSE dates starting on or after 1 January 2027 plus 20 maturation dates, contingent on timestamped pre-outcome records. Reuse the external sf03 cache and checked-in CSVs before considering any rerun.

## SF04 · Historical pattern intelligence

Protocol 20c1418 on e3989ac. [Report](../sf04/README.md), [resume](../sf04/SF04_CHECKPOINT.md), [operations](../sf04/OPERATIONS.md). Development-only. No promotion.

- SF04-D · [Movement frequencies](../sf04/frequency.csv), [matched controls](../sf04/matched.csv), [sector transitions](../sf04/transitions.csv) and [stock anatomy](../sf04/anatomy.csv). 7,657 separated stock episodes, 2,820 matched successes.
- SF04-C, SF04-I, SF04-S · Continuation vs SF03 without compression, shadow vs SF03 and dated nonleaders vs momentum. [Primary tests](../sf04/comparisons.csv), [models](../sf04/models.csv) and [reliability](../sf04/reliability.csv). All point differences negative, no Holm rejections. Do not tune further on these dates.
- SF04-V · Historical preview only. SF04-L · Local journal, frozen archive adapter, no external schedule. SF03 January reservation preserved.

## SF05.1 · Historical learning

Protocol f824d77 on b2829a2. [Results](../sf05/README.md), [paired tests](../sf05/contrasts.csv), [folds](../sf05/folds.csv), [resume](../sf05/CHECKPOINT.md). Historical development only. No production change.

- SF05-A · Nonleader sector 5 sessions. Adaptive minus frozen −0.008 points, Holm .8490. Leadership and breadth diverged.
- SF05-B · Continuation 20 sessions. +0.691 points, Holm .0948. Quarterly expanding led constrained history, all matched continuation portfolios negative in the SF04 comparison.
- SF05-C · Shadow 5 sessions. +0.186 points, Holm .1376. Negative net portfolio.
- SF05-D · Exploratory 3-session sector, 10-session continuation, broad stock history, matched benchmarks and learning curves. No post-selection promotion.
- SF05-V · Opt-in research lab and replay. Expanding refit is descriptive. December stock-only check isolated. Preserve SF04 historical records and stop further tuning on these results.
