# North Flow SF03 · Can sector leadership improve stock selection?

**Decision — retain production as it is.** None of the four prespecified comparisons cleared the 5% family threshold. The most useful finding is narrower. Adding a modest sector weight improved continuation ranking relative to the same stock score alone. It still lost money after assumed costs. A hard sector priority did worse than the blend for continuation and shadow. The reversal pool lost heavily even with its strongest ranking.

[Strategy scorecards](SCORECARDS.md) · [Design lock](PROTOCOL.md) · [Four tests and sensitivity](primary.csv) · [Downloadable historical radar](radar.html) · [Experiment registry](../sector_first/EXPERIMENT_REGISTRY.md)

## Primary results

Signals from 1 July 2025 through 30 September 2026, with outcomes through 30 October. Each row averages matched signal dates equally. Sector returns are gross five-session group forecasts. Stock outcomes use next open through the stated close less an assumed 60 basis points round trip. The reference is evaluated on the same pool. A positive difference can still mean a loss.

| Question | Days held | Dates | SF03 | Reference | Difference in percentage points, marginal 95% CI | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| Emerging sectors vs 20-session momentum | 5 | 311 | −0.008% | +0.072% | −0.080 [−0.202, +0.047] | 0.6060 |
| Next leg vs SF02 H | 10 | 310 | −0.245% | −0.424% | +0.179 [−0.201, +0.592] | 0.7428 |
| Early shadow vs SF02 I | 5 | 310 | −0.451% | −0.598% | +0.148 [−0.017, +0.353] | 0.4648 |
| Reversal vs SF02 G | 10 | 309 | −1.673% | −1.632% | −0.041 [−0.352, +0.249] | 0.8010 |

These are **reused chronological research windows**. Fitted models predict forward outside each training fold, but earlier research already saw these periods. No fresh out-of-sample confirmation exists. The references are reconstructed v3.2 and rescored SF02 rules, so the figures do not describe production fills. [Scorecards](SCORECARDS.md) give all per-strategy comparisons, confidence intervals, frequencies, excursions, drawdowns, target frequencies and times, stop outcomes and market regimes. Their pooled trade means can differ from the paired date means above. CSV returns are fractions.

## What SF01 and SF02 established

SF01's broad static classifications and emphasis on future peaks allowed discovery but could not establish point-in-time sector selection or an executable payoff. SF02 improved dated membership, adjustments and rolling estimation. Its reported positive continuation result came from a different hold, pool and window. We retained the source panels, adjusted bars, action exclusions, model functions, historical vintages and ledger. We did not pool the different research designs. In the [original SF02 study](../sf02/README.md), later continuation H fell from +0.28% at 60 bp to −0.12% at 100 bp and −0.17% without Industrials. Combined M went from −1.25% early to +1.18% later with adjusted q of 0.378. Cost exposure, concentration and direction changes make both results fragile.

* In the [77 paired comparisons](audit77.csv), 53 changed sign between windows. At the nominal 5% level 15 passed early and nine later. None passed later Benjamini–Hochberg correction. The lowest later adjusted p was about 0.359. The median approximate lift detectable with 80% power across 77 tests was 2.82 percentage points.
* [Prior feature audit](prior_features.csv) shows continuation delivery rank correlations of +0.082 and +0.057 and prior 30-session impulse of +0.050 and +0.075. Reversal three-session relative strength went the wrong way in both windows, −0.056 and −0.057. Shadow volatility relationships were unstable. No later adjusted feature result justified adoption.
* Correlated picks and overlapping exits reduce effective observations. Multiplicity makes nominal winners less persuasive, while frequent direction changes and small effects also indicate instability. These data cannot uniquely attribute failures to low power, weak signal or changing regimes. More correlated variants would not solve that problem.
* All three strategies needed execution validation. Continuation lacked timing and retention analysis, shadow lacked direct leader-lag controls, and reversal lacked evidence that rebounds persisted. The sector test needed to distinguish newcomers from existing leaders.

## Sector prediction

[All horizons, cohorts and ablations](sectors.csv) cover 2, 3, 4, 5, 7 and 10 sessions. We take the top three available groups per date. The primary pool excludes the current top quartile by 20-session return. Additional pools include all groups, incumbents, groups leaving the bottom quartile over five sessions and those with accelerating participation. The future leadership diagnostic is the trailing 20-session rank five days later. It overlaps today's history, so use forward returns for inference.

**Emerging** averages six inputs on the dated panel. These are rank movement over 2–5 sessions combined with three-session relative return and rank acceleration, change in residual momentum, performance in falling markets, Kalman trend change and cumulative shift detection, breadth acceleration and spreading gains, and turnover-share acceleration. Diffusion rewards falling concentration of positive contributions. Missing blocks receive neutral 0.5. **Durable** averages the 20-session rank, proportion of horizons beating the market over 2/3/5/10/20 sessions, downside resilience and breadth. **Transition** is their midpoint. The price-only variant omits unavailable participation and activity terms and uses rank in place of missing breadth. See [exact definitions](panels.py).

On dated nonleaders the simple 20-session benchmark beat the emerging and regularized models at five sessions (+0.072%, −0.008%, −0.037%). For incumbents durable strength and momentum were nearly tied (+0.172% and +0.164%). The industry Kalman score (+0.087% vs −0.052% momentum), official index acceleration (+0.10% vs −0.016%) and broad static durable score (+0.179% vs +0.164%) point in different directions. This sensitivity to universe and method argues against relying on a universal early-sector signal. Dropping each dated sector in turn left the primary difference negative in all 16 cases (−0.130 to −0.015 points). None of these secondary comparisons is confirmatory.

## Does sector-first help stocks?

Each stock model selects up to five candidates per signal date from the same strategy pool. Four equally weighted stock feature groups use cross-sectional percentile ranks with neutral missing inputs. SF03 adds 20% sector transition to 80% stock score. Strict sector-first sorts by rounded transition then stock score. Hierarchical uses half transition and half within-sector stock rank. Other comparisons include v3.2, SF02, price momentum, relative strength, breadth, ridge regression and removing one feature group at a time. See [definitions](stocks.py), [paired contrasts](contrasts.csv) and [top minus bottom quintile spreads](stock_features.csv).

| Strategy | SF03 minus stock score alone, points | SF03 minus strict sector-first | SF03 minus v3.2 |
|---|---:|---:|---:|
| Continuation | +0.40 [+0.15, +0.71] | +0.19 | +0.81 |
| Shadow | +0.04 [−0.08, +0.17] | +0.19 | +0.09 |
| Reversal | +0.18 [−0.03, +0.38] | −0.69 | −0.15 |

These comparisons are exploratory and unadjusted. Joint ridge earned −0.78%, −0.49% and −1.00% for continuation, shadow and reversal respectively. It failed to beat the best simple alternatives. The stock score alone still uses peer features and shadow requires a leading sector for eligibility. This isolates the extra ranking step within the candidate pools. It cannot establish a universal benefit versus unrestricted stock picking.

### Next-leg momentum and Base 2

The initial 20-session rise ends three sessions before selection. We require at least 5% appreciation and a 0–15% pullback, with no cap on the rise. We also retain the original ≥10% cohort. Blocks measure impulse and retention, compression over two, three and five sessions with narrow ranges, flow and higher lows, and relative strength with exhaustion. Sector change, delivery and volatility-scaled impulse showed positive spreads in both windows. Dry-up and retention were unstable. Fast relative strength was counterproductive. Delivery measures reported participation and does not identify the buyer.

* At ten sessions 21.21% touched +7%, only 10.38% ended there, and 43.51% earned positive net returns. Mean favorable and adverse excursions were +4.77% and −4.37%. Gross +0.36% became +0.06%, −0.24% and −0.64% at 30, 60 and 100 basis points. A +7% target with a −5% stop earned −0.56%. The next-close alternative earned −0.13%. On the narrower original cohort the ten-session figures were −0.32% for SF03, −0.39% for H and −0.90% for reconstructed v3.2. Of 1,550 picks, 1,393 opened within roughly 1% of the previous close. Only 13 gapped up over 3%. A large-gap rule has little support.
* Hierarchical ranking lost least at ten sessions (−0.07%). At 20 sessions the exploratory variant dropping compression averaged +0.586% net (+0.202% early, +0.849% later), staggered Sharpe 0.45 and maximum drawdown −14.52%. Its date-level interval was −1.00% to +2.38%, with about 41 effective dates. Selecting that combination after comparison compounds uncertainty. **Research only.**

[Holding periods](holding.csv) · [Entry gaps](timing.csv) · [Continuation risk](continuation_risk.csv) · [Detailed trade diagnostics](trades.csv)

### Early shadow and transmission

The original strong-sector laggard pool requires a participation shortfall versus peers and excludes prior leaders. We scored raw and adjusted gaps, closure and acceleration, independent residual recovery, and participation including turnover, leader movement and risk. Sector shift, measured participation and moderate shortfalls looked more useful than rapid closure. Omitting closure had the highest five-session mean (−0.39%). Breadth alone had better risk-adjusted performance, still negative.

[Separately ranked cohorts](trades.csv) lost about 0.87% for established leaders, 0.78% for emerging leaders, 0.47% for activated shadows and 0.63% for inactive laggards. Their dates and sample sizes differ. See also [all candidate strata](cohorts.csv). In [distributed-lag tests](transmission.csv), adding five lagged leader moves to own history, peer and market controls degraded predictive fit and selection return at every horizon from one through five sessions in both tested pools. This is a Granger-style forecast comparison with regularization, without a causal interpretation. **Reject leader transmission as an actionable rule on this evidence.**

### Early reversal

For stocks recovering over three sessions after a drawdown of at least 15%, we tested relative divergence, downside stabilization and higher lows, trend and residual change, and pressure and volume support. Emerging sector strength had the most consistent positive spread. The structural block was weak later. Faster price recovery and the divergence and pressure scores favored poorer outcomes. Breadth alone lost least at ten sessions (−0.92%). SF03 drawdown reached −43.36%. Of 1,524 [complete paths](recovery.csv), 516 were profitable by day five, 54.07% of those were positive at day 20, and only 15.75% of all paths were positive at all three checkpoints. **Reject the current reversal score.**

## Inference, execution and limitations

[Planning](planning.csv) used earlier SF02 noise before running the new comparisons. Effective dates were about 62 for sectors, 78 for continuation, 38 for shadow and 84 for reversal. The estimated 80%-power minimum lifts were 0.33, 2.13, 2.02 and 1.38 percentage points respectively using a four-test Bonferroni planning threshold. The stock proxies use 20 sessions and are approximate. The corresponding observed design estimates using the new primary horizons were 243, 149, 218 and 212 effective dates and 0.21, 0.67, 0.32 and 0.51 points. Effective sample size is daily variance divided by squared bootstrap standard error, capped at the actual number of dates. It is a noise diagnostic.

Quarterly expanding regressions use training-only scaling, 20-session purging and two extra sessions of separation for stocks, and a 40-calendar-day gap for sectors. The early window ends 31 December 2025. The later window starts 1 January 2026. Rank portfolios are paired by date before resampling, keeping contemporaneous cross-stock and sector shocks together. We use 4,999 circular block draws with 20 sessions per block, 10/30 sensitivity, a centered two-sided test and Holm correction across the four primary tests. See [absolute intervals](absolute_ci.csv), [sector omissions](sector_deletions.csv) and [stock omissions](stock_deletions.csv). Deleting a sector reranks candidates without retraining. Overlap, repeated symbols, sector persistence beyond the block and shared data histories limit precision. Marginal intervals and all secondary rankings, subgroup results and feature spreads are descriptive. They do not carry simultaneous coverage.

* Signals use end-of-day information. Relative returns compare gross outcomes with the measured eligible peer set or market. Regimes use the sign of the stock-weighted mean of trailing sector returns at selection. See [regimes](regimes.csv) and [candidate strata](cohorts.csv).
* Paths are checked after ranking. Missing or broken observations reduce measured fills. Single-price exit bars are flagged. Missing paths contribute zero to the staggered simulation. Missingness and lack of liquidity may bias results. A high touching a target does not guarantee a fill. Stop diagnostics assign a same-bar tie to the stop and use the worse open on a gap down. There is no stop in the primary test.
* Staggered portfolios allocate one holding-period fraction of capital to five slots per day and mark daily, charging 30 bp per side. Sharpe uses square-root-252 scaling and zero risk-free rate. These are scenario costs, with no calibrated market impact, capacity test, order book or verified fill history. No inference of institutional purchases, intraday sequence or fund flows is possible.

## Data provenance

1. Dated research uses SF02 historical fund disclosures, its publication delay convention, ISIN mapping, adjusted NSE bars and eligibility screens. The broad groups cover 16 sectors. The narrower industry check requires corroborated classifications. Other funds from the same manager are imperfect corroboration. Neither map represents a complete historical exchange membership file. The proxies require at least five observed returns per group using preceding eligible members. Stock ranking additionally requires reconstructed v3.2 coverage. This excludes many young or illiquid issues.
2. [Thirty extra reconciliations](fund_checks.csv) compare archived fund industry weights with [July 2025](https://www.motilaloswalmf.com/content/dam/motilal-mf/downloads/mf/factsheet/2025/aug/31c99-most-factsheet-july-2025-passive.pdf#page=5), [September 2025](https://www.motilaloswalmf.com/content/dam/motilal-mf/downloads/mf/factsheet/2025/oct/6b93e-most-factsheet-september-2025-passive.pdf#page=6) and [January 2026](https://www.motilaloswalmf.com/content/dam/motilal-mf/downloads/mf/factsheet/2026/feb/cd5cb-most-factsheet-january-2026-passive.pdf#page=5) disclosures. All absolute differences were within 0.05 percentage points. This checks aggregate weights only. We verified that the [ITC demerger](https://nsearchives.nseindia.com/content/circulars/FAOP65975.pdf) on 6 January 2025 remained excluded as a break. No new adjustment factor was inferred. The inherited action coverage remains incomplete.
3. Official comparisons use archived NSE closing levels of ten Nifty indices covering Auto, Bank, Energy, FMCG, IT, Media, Metal, Pharma, Realty and Consumer Durables. These are price-only tests. They do not reconstruct historical constituents. The provisional SF01 broad static universe is sensitive to survivorship, mapping changes and adjustment gaps. Keep these variants separate.

## Reproduction and next checkpoint

The [protocol](PROTOCOL.md) was frozen in commit 5d5e299. **Reserve the first 126 NSE sessions on or after 1 January 2027 plus 20 sessions for outcomes.** Before reviewing outcomes, preserve the original rules, timestamped membership, inputs and selections for each day. If those records are missing, block confirmation. Do not recreate a blind history using revised files. The 20-day compression ablation is an exploratory follow-up requiring its own prospective protocol. No live collector, scheduled job or deployment was enabled.

Read the checked-in summaries without running the replay. For a deliberate rebuild, set NORTHFLOW_REPLAY_DIR to the existing replay cache with the SF02 parquet files, sf_sectors.parquet and the archived nse index CSVs. Use the prior SF02 Python environment with pandas, NumPy, pyarrow, requests, pypdf and pytest. Set OPENBLAS_NUM_THREADS to 1. From the repository root run the modules below in order. The verification step caches the three PDFs. Intermediates, including bars, selection ledgers, paths and daily comparisons, live in the sf03 subdirectory of the replay cache outside Git.

```powershell
foreach ($stage in 'stats','verify','panels','sector','stocks','trades','inference','diagnostics','radar','tables') {
    python -m "research.sf03.$stage"
    if ($LASTEXITCODE) { throw "Failed $stage" }
}
python -m pytest research/sf03/test_sf03.py research/sf02/test_sf02.py research/sector_first/test_sf.py tests/test_tv_chart.py tests/test_canonical_v3_2_unification.py -q
```

Open radar.html locally for the 30 September 2026 snapshot. For the existing Cloudflare-compatible interface, use npm run dev -- --mode sf03 in northflow2 with the normal snapshot available. Select SF03 research under Research. Scores are relative research ranks, never calibrated probabilities. The opt-in build loads the precomputed HTML lazily inside a sandboxed frame. Normal builds exclude the research view. The [browser check](browser.cjs) uses playwright-core and CHROMIUM_PATH, SF03_PREVIEW and SNAPSHOT for the local browser executable, opt-in build directory and local data directory. No production resources are required.
