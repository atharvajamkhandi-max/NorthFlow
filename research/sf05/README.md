# SF05.1 · Does more history help North Flow?

**Decision — keep v3.2 unchanged.** More history improved some rankings. No adaptive challenger cleared the prespecified statistical and economic gates. The strongest case for further research is 20-session continuation with a continuous sector overlay. There is no evidence here to require a hard sector filter, trade shadow names on their own, or publish forecast probabilities as calibrated.

[Historical Learning Lab](screens/learning.png) · [Replay](screens/replay.png) · [Rankings](screens/rankings.png) · [Mobile](screens/mobile.png) · [Resume](CHECKPOINT.md) · [Frozen plan](PROTOCOL.md)

## What changed

[SF01](../sector_first/) explored sector-first selection. [SF02](../sf02/) improved actions, membership evidence and continuation. [SF03](../sf03/README.md) found promising continuation without mandatory compression on reused dates. The 77 earlier corrected comparisons were insufficient evidence for promotion. [SF04](../sf04/README.md) already fitted a quarterly expanding analogue library with training-only transforms. All three primary neighbour tests failed. SF05 keeps the earlier work and explicitly compares different learning policies against the **same initial fit**. January 2027 collection is outside this historical phase. No schedule, external job, production endpoint or live credential is needed.

## Observations and their limits

* [Daily coverage](coverage.csv), [annual coverage](yearly.csv) and [internal gaps](gaps.csv) cover 4 January 2010 through 30 October 2026. There are 4,177 observed exchange dates, 4,421 distinct symbols and 7,330,284 usable bars after series, duplicate and OHLC checks. Tickers can change or be reused. Annual eligible, dated and sectors columns are daily means. On 30 October there were 2,952 bars, 1,594 eligible stocks and 482 mapped stocks in 16 groups.
* [Pinned price and action files](manifest.csv) extend the SF02 [NSE archive mirror](https://huggingface.co/datasets/tejhq/indian-markets/tree/8fe79fc663f3a195573417f6c3cd66fe5e1795fb). Turnover is populated on all retained bars. Delivery is present on only 1,114,228 from 1 November 2024. We impute unavailable inputs to their training mean. A delivery coefficient cannot explain early history. 6,813,392 bars have ISINs, none in 2010 and only partial coverage in 2011. The long study is a sensitivity check.
* 22,174 bars carry action records, of which 21,402 passed continuity checks. This counts event-bearing bars, including non-price events. Splits and bonuses adjust share units. Dividends accrue in holding returns after entry. Signal prices are split-adjusted. Ambiguous rights, demergers, suspect identifiers and extreme discontinuities can interrupt histories. From 18 March 2024 use SF02 adjusted returns and break flags. The boundary reset forces a fresh warmup and produces missing evaluation months. We retained empty periods as cash in portfolio paths.
* Eligibility requires EQ, close at least ₹10, mean 20-session turnover at least ₹1 crore and 60 consecutive clean observations. No end-of-study survivor list. There are 182,939 missing symbol dates between each symbol's first and last observation within a calendar year. These can include suspensions and series changes. An absent previous-year ticker is only an exit proxy. We cannot establish complete delisting returns or certify every historical session from these archives.
* [Historical classifications](https://github.com/prathmeshgupta/nifty-pit-universe/tree/2cb41455d07418748f9bfce2039ca6d241fab011) use dated Nifty 500 records, cross-fund conflict checks and a legacy industry crosswalk. Older records use the later of stated availability and as-of plus 15 calendar days, with 45-day expiry. Reuse SF02 vintages thereafter. First mapped day 15 October 2019. The 860,741 mapped bars represent partial coverage. Avoid projecting today's sector labels back over 2010–19. Archived file revisions and classification timing remain sources of uncertainty.

## Historical simulator

The [plan](PROTOCOL.md) was committed at f824d77 before comparing results. We reuse the SF03 sector formula, SF04 observable stock fields and prior event flags when available, and earlier benchmark scores. The extended history uses prior eligible constituent returns with at least five valid names, own-stock-excluded peers, and contemporaneous price, turnover, breadth and trend features. Prior and extended definitions may differ at coverage boundaries. Any precomputed future labels in upstream archives are excluded from model input by explicit column lists.

1. For signal session s, predict after the close. The first monthly test begins after 126 eligible training dates. A stock enters at the next open, exits at the close of session s+h, and can enter training at s+h+3. Two sessions separate maturity and reuse. Sector baskets use close-to-close gross returns. Monthly test months never overlap. Labels for adjacent signals can overlap.
2. Store forecasts by fold before scoring. Precomputed path labels reside in separate files. The simulator reads only eligible label slices for updates. Perturbing future and embargoed outcomes leaves the tested fold unchanged. The forecast cache is signature-locked by learner and input files. A separate evaluation join records entry, maturity, learning date, regime, excursions, gap, errors and outcomes. Late incomplete signals remain in the forecast archive.
3. Cache per-day sufficient statistics. Compute training-only means, scales and missing masks for regularized linear regression. Ridge penalty 0.10 per unit of training weight, unpenalized intercept, payoff clipped to ±30% in training only. Additional clipped linear estimates describe positive payoff, 7% touch, 7% before a 5% adverse move, and 5% downside. A same-bar tie counts against success. These barriers diagnose paths. They do not cause simulated exits.
4. Predict daily. Compare a static first fit, trailing 126 and 252 sessions, expanding monthly and quarterly fits, and one fixed 126-session exponential half-life. The 20/60-session options have few independent 20-session paths. A 504-day variant and weekly retraining would add comparisons without a prespecified need. No tuning sweep or deep models. Secondary 3-, 10-session and long-universe checks compare only frozen, expanding and momentum.
5. Each date selects three sectors or five stocks. Mean slot payoff divides by full capacity, treating unavailable outcomes or vacant slots as zero. Resolved payoff and win statistics exclude unknown outcomes. For the portfolio start with h equal cash sleeves, rotate one per session, divide evenly across slots, skip duplicates and cap each known stock sector at floor(25% of total slots). No substitution for skipped names. The broad stock study lacks sector caps. Mark open holdings daily, carry last available marks when missing and charge half the modeled cost on entry and half at exit. Unresolved exits, untradeable single-price bars, slippage and true delisting losses can differ materially. Costs of 30, 60 and 100 bp include assumed execution friction. Sector paths are illustrative gross baskets. No intraday fill assumptions, liquidity impact curve or risk-free cash yield.
6. Compare paired date-level means to absorb same-day cross-sectional dependence. Use 4,999 circular block bootstrap draws at 20 sessions and checks at 10 and 30, two-sided p-values and Holm adjustment over the three locked challengers. CIs below are marginal 95% intervals. This historical exercise includes dates used in earlier research. No untouched prospective validation or end-to-end live fill evidence.

## Primary results

[All scores](performance.csv) · [Paired tests and sensitivity](contrasts.csv) · [Fold ledger](folds.csv) · [Learning by half](learning.csv) · [Calibration](calibration.csv) · [Segments](segments.csv) · [Errors](errors.csv) · [Feature slices](slices.csv)

Average per-slot return over the stated horizon, percentage units. Stock results include 60 bp. The last two columns measure the adaptive difference from frozen in percentage points and its adjusted significance.

| Task | Dates | Frozen | Roll 126 | Roll 252 | Expanding | Quarterly | Adaptive | Adaptive difference [CI] | Holm p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Emerging sectors · 5 | 1,511 | 0.461 | 0.454 | 0.444 | 0.489 | 0.486 | 0.453 | −0.008 [−0.085, 0.069] | .8490 |
| Continuation · 20 | 1,516 | 0.365 | 0.648 | 1.046 | 0.977 | 1.049 | 1.057 | +0.691 [0.078, 1.347] | .0948 |
| Shadow · 5 | 1,511 | −0.243 | −0.179 | −0.107 | −0.151 | −0.143 | −0.057 | +0.186 [−0.017, 0.386] | .1376 |

Effective date estimates were 776, 344 and 829 respectively. Approximate 80%-power detectable differences were 0.131, 1.078 and 0.336 points. The sector estimate is near zero. Continuation is economically interesting but noisy. Its raw p was .0316, changing to .0148 and .0394 with shorter and longer blocks. Correcting the primary family removes the rejection. Both halves improved by 0.769 and 0.614 points. Shadow remains negative after costs. Secondary results below are exploratory, including smaller unadjusted p-values.

### Sector leadership

From 1 June 2020 through 23 October 2026, expanding estimates had 52.64% directional accuracy, daily rank correlation 0.050 and a 0.24789 Brier score versus 0.24713 for the training prior. Recency lifted accuracy to 54.29% yet reduced slot returns. Five-session benchmark slots returned about 0.47% using the sector's 20-session momentum ranking. Three-session expanding returned 0.315% versus about 0.26% frozen.

Among nonleaders, 26.5% of top forecast quartile cases entered the leadership quartile in five sessions versus 3.6% for bottom forecasts. Among incumbents, 76.1% versus 42.7% retained leadership. Yet breadth increased in only 41.2% of top nonleader forecasts versus 53.2% of bottom forecasts. These [five-session](leadership5.csv) and [three-session](leadership3.csv) transitions include rank persistence and require an observable future rank. A useful ordering of strength does not establish advance warning of breadth expansion.

### Next-leg continuation

Signal dates run from 1 June 2020 to 30 September 2026. The extended definition measures a 20-session impulse ending three sessions ago of at least 5% and a pullback of at most 15% from the 23-session high. The three-session range, higher lows, retained momentum, directional efficiency, turnover, volume, delivery and sector features enter continuously. There is no mandatory compression condition.

| Policy | Cumulative portfolio at 60 bp | At 100 bp | Worst drawdown | Direction accuracy |
|---|---:|---:|---:|---:|
| Frozen | 20.40% | 7.28% | −13.32% | 51.94% |
| Rolling 126 | 25.01% | 11.13% | −17.04% | 52.05% |
| Rolling 252 | 27.39% | 12.94% | −14.93% | 49.29% |
| Monthly expanding | 33.16% | 15.34% | −18.51% | 49.72% |
| Quarterly expanding | 40.52% | 21.70% | −17.51% | 49.70% |
| Adaptive | 27.83% | 12.53% | −14.78% | 50.14% |
| Expanding without sector features | 23.01% | 5.76% | −18.43% | 49.21% |
| Simple 15-session momentum | 14.32% | 7.24% | −9.69% | Rank only |

The momentum benchmark had the highest unconstrained slot return at 1.684%, with mean adverse excursion of −10.23%. Under finite capital its return lagged. Quarterly updates achieved the largest constrained gain. That secondary comparison against frozen had raw p .0036 for slot returns. We did not promote the highest historical return after viewing results.

* Monthly expanding beat frozen on slot payoff in 47 of 74 months. In the later 37 months its month-to-month payoff standard deviation rose to 4.32% versus frozen 3.35%. Adaptive won 45 months and had late dispersion 4.79%. Per-candidate directional accuracy fell against frozen. Expanding Brier 0.25346 barely improved on its own prior 0.25352. Adaptive 0.25551 trailed its prior 0.25512. Updating improved economic ranking here without consistent accuracy, calibration or stability gains.
* 7,579 expanding selections yielded 7,449 resolved outcomes, 3,598 accepted positions and 45.09% slot utilization. Of resolved selections, 50.19% were positive. 48.05% touched 7% in a mean 8.55 sessions among hits, 39.44% did so before a 5% adverse move. Mean adverse excursion was −6.83%. 596 hit 7% then finished nonpositive, 4,034 suffered at least 5% downside, 511 lost or broke even despite over 60% estimated positive probability. These overlapping errors enter later fitting through realized targets, with no hand-tuned correction.
* Resolved payoff averaged 1.03% after 10–15% impulses and 1.24% after 15–20%, then −1.36% after 20–30%. Above 30% the mean was 4.05% on only 148 selections before missing-outcome exclusions. Tight setups averaged 1.03% versus 0.98% otherwise. Strong, mixed and weak sector contexts averaged 0.97%, 1.16% and 0.61%. Continuous sector inputs improved mean slot payoff by about 0.59 points versus the same expanding fit without them. Hard gating could discard useful names. These are descriptive splits, with correlated stocks and dates.
* Ten-session expanding gained 0.364% per slot, but the portfolio lost 8.99% under 100 bp costs. The broad stock-only study ran 1 February 2011 through 30 September 2026 over 3,763 signal dates. Expanding gained 0.790% per slot versus about 0.679% frozen. Cumulative portfolio performance fell from 77.84% to 65.28%. Additional years do not guarantee a better deployed outcome.

### Early shadow and reversal

Shadow requires a leading group, a peer gap above three points and exclusion of prior leaders. Expanding accuracy was 51.20% with rank correlation 0.0016. Among 7,523 resolved selections, 43.76% finished positive, 20.18% reached 7% after a mean 3.19 sessions among hits, 19.33% before adverse movement. Volume-backed positive relative strength still averaged −0.078%, compared with −0.196% among weak laggards. Expanding portfolio return was −10.92% with a −37.87% drawdown. Adaptive lost 14.82%, and even quarterly lost 2.23%. Keep this track dormant. Retain the [prior reversal evidence](../sf04/README.md) without another optimization. No materially different reversal hypothesis emerged.

### Comparison to archived scores

[Identical candidate intersections](common.csv) cover July 2025 through September 2026. A is reconstructed v3.2, SF02 is a historical rescore, estimate is the archived SF04 analogue forecast. Within 37,467 continuation rows on 310 dates, cumulative portfolios returned −7.13% for A, −1.12% SF02, −2.44% SF03, −1.22% SF03 without compression, −9.22% SF04, −4.91% expanding and −5.06% adaptive. Expanding's 0.204% slot return trailed SF02 at 0.302% and SF03 without compression at 0.583%. The paired intervals include zero for those differences. Early shadow also lost across the matched methods. On 311 sector dates expanding returned 0.031% per slot against 0.076% for archived momentum and −0.013% for SF03. No reliable improvement over the earlier references.

## Separate research snapshots

The prespecified fallback uses monthly expanding history. [30 October refits](latest.csv) use only embargo-cleared labels and are excluded from the walk-forward record. All-sector leaders were Health and Power, driven by five-session momentum. CYIENT and MPHASIS led continuation on sector transition × short return. SAGILITY and INTELLECT led shadow on three-session peer-relative strength. The latter strategy lost historically. Estimates are uncalibrated research values. Positive and negative drivers are extreme signed contributions to the standardized fit. Neighbour counts use distinct dates and can still be dependent. The display pairs prior success and failure where available.

[24 December provisional stocks](recent_stock_only.csv) use the last locally stored EOD snapshot. Close and volume agreed on 3,464 records across two local files with potentially common provenance. A missing Sunday was restored **only in memory** from the [8 November NSE file](https://archives.nseindia.com/products/content/sec_bhavdata_full_08112026.csv). Screening left 1,583 eligible and 326 matching names. Insufficient post-October corporate-action and membership coverage prevents a comparable updated sector ranking. This check does not extend validation. No live recommendations or production changes.

CSV returns use fractions. Raw sources, daily positions, private forecast files and fitted weights remain in the local cache. The website loads only summarized evidence and a single requested replay year. [Operations, resources and verification](CHECKPOINT.md).
