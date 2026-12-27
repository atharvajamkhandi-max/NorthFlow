# SF02 · Dated sector and corporate-action research

**Decision — keep v3.2 unchanged.** Use [the interactive comparison](report.html) locally. This is a historical research snapshot. No signals were sent to the live application.

## What changed since SF01

The same attached method was used. SF01's frozen weights, fit code, North Flow price archive, benchmark and delivery cache were reused. SF01 results were left intact. SF02 restricts the sample to dated passive-fund holdings with a usable industry. The change in universe, event policy and cutoff means SF01 and SF02 scores cannot be compared as if only the model changed.

[Source versions and hashes](sources.csv) identify the market series. Local inputs are those in [SF01](../sector_first/inputs.json) and [its price manifest](../sector_first/audit.json). SF02 uses the overlap through 30 October 2026. No current industry was backfilled.

## Evidence and limits

1. [Dated holdings archive](https://github.com/prathmeshgupta/nifty-pit-universe/tree/2cb41455d07418748f9bfce2039ca6d241fab011). The source is monthly passive portfolio disclosures. The latest complete snapshot replaces the preceding one after the later of its assumed availability date and month end plus 15 calendar days. No carry past 45 days. Exact ISIN, duplicate rejection and disagreement checks against three sibling portfolios. The portfolios share a provider. Their agreement is corroboration, not independent certification. The delay is conservative but publication timestamps are unverified.
2. [Monthly coverage](membership.csv) and [primary-source checks](fund_checks.csv). We matched 324,224 stock-days, 675 distinct symbols and 53 industry labels before eligibility filters. 291,627 stock-days also matched a sibling portfolio. Top ten industry weights were independently reconstructed for the Nifty 500 fund against [March 2025 p5](https://www.motilaloswalmf.com/content/dam/motilal-mf/downloads/mf/factsheet/2025/apr/d4801-most-factsheet-march-2025-passive.pdf#page=5), [August 2025 p5](https://www.motilaloswalmf.com/content/dam/motilal-mf/downloads/mf/factsheet/2025/sep/deb0e-most-factsheet-august-2025-passive.pdf#page=5) and [June 2026 p6](https://www.motilaloswalmf.com/content/dam/motilal-mf/downloads/mf/factsheet/2026/jul/Factsheet%20June%202026%20Passive1.pdf#page=6). All 30 were within 0.07 percentage points. This verifies aggregate consistency on those dates only. The [crosswalk](mapping_overlap.csv) compares with today's labels diagnostically. The 16 broad groups in features.py are our own mapping. Unmapped industries stay outside rankings. This does not verify all NSE/BSE constituents.
3. [Market data](https://huggingface.co/datasets/tejhq/indian-markets) and [event audit](actions.csv). Of 1,581,734 valid bars, 1,574,748 had a local match. Every common close agreed within ₹0.005 and volumes matched exactly. The comparison covers close and quantity, not all OHLC fields. Use of archived NSE and BSE records from a common intermediary leaves vendor risk. Dated ISIN resolves ticker changes where unique. Event type, ex-date, issuer prefix and terms provide a second-exchange comparison. Paired rows are counted separately. Single-source actions passing the issuer and plausibility filters were also used.
4. Applied 167 splits, 125 bonuses and 4,470 dividend records. Factors follow announced face-value or bonus terms. Shares compound forward from ex-date, prices scale by cumulative shares and volumes inversely. Dividends go to holders before ex-date, excluded on the entry date. Sector returns include cash. Touch targets and stock technical indicators use split/bonus-adjusted prices. 267 of 481 raw moves over 25% were associated with usable events. These are partial checks, not a clean bill of health. [Reliance's 1:1 bonus](https://nsearchives.nseindia.com/content/circulars/FAOP64621.pdf) on 28 October 2024 reconciled from −49.76% to +0.49%. The [Tata Motors demerger](https://nsearchives.nseindia.com/content/circulars/FAOP70615.pdf) on 14 October 2025 matched despite the TMPV alias. It remains a break because entitlement valuation is missing.
5. Rights, demergers, unresolved large changes, missing bars and issuer changes break continuity. A fresh 60-session run is needed. Missing future outcomes stay in pick counts. Excluding interrupted paths from observed performance can still bias means. Missing-hit bounds are in ranking.csv. Grossly abnormal observations can be real, including rallies. No factor was inferred from the price drop alone. Raw and event-level records remain in the private cache.

## Experiment key and chronology

Every result below uses SF02, the sources above, EQ members with 60 clean sessions, price ≥ ₹10, 20-session average traded value ≥ ₹1 crore, usable benchmark and qualifying group. A group needs at least five covered stocks. Sector daily returns average returns of prior eligible members with available quotes. Group breadth and stock peer statistics use the contemporaneous panel at the close. The latter exclude the stock for peer returns. The market factor is an internal basket. Sector rank normalization uses endpoints 0 and 1. Changing composition and missing quotes are remaining risks.

**Early** signal dates are 1 July–31 December 2025. **Later** dates are 1 January–30 September 2026. Outcomes extend through October 2026. Quarterly expanding fits use a 20-session purge plus two-session embargo. See [training cutoffs](folds.csv). No random temporal split. These periods overlap earlier project research and are not an untouched final holdout.

- SF02-S [sector tests](sector_tests.csv) compare top three sectors per date over 1, 2, 3, 4, 5, 7, 10, 15 and 20 sessions, including currently leading and outside groups. Future top means top quartile of realized 20-session returns. In the later outside sample, 20-day momentum reached 27.57%, rank acceleration 24.32%, emerging score 27.39% and Kalman slope change 29.01%, each on 555 selections. This is exploratory. No reliable early leader advantage established.
- SF02-P [stock comparisons](ranking.csv) take up to five per date, except pool. Reversal requires a prior 15% drawdown and positive three-day recovery. Continuation requires a 10% or larger 20-session advance ending three sessions ago with a close within 15% of the subsequent 23-session high. Shadow requires 15-session peer lag over three points, leading group and exclusion of prior leaders. Combined is their union with no double counting. Each model is compared inside the same pool. Signals can recur.
- A reconstructs the frozen formula with available historical observations, not archived production calls. B–E mix A with one sector feature at 75/25. F combines group and within-group ranks. G, H, I proxy the supplied reversal, continuation and shadow hypotheses using percentile inputs. J blends them equally. K uses a regularized joint regression rank plus group strength, L blends K with distances to disjoint historical examples, M adds leader impulses at lags 1, 2, 3, 4, 5, 7 and 10. L is tested on individual strategies. Ridge targets clip gross exits at ±25% during fitting only. The independent ablation removes explicit group columns but retains peer-derived features. Lead associations do not establish causality. See [score definitions](models.py), [features](features.py), [70-method inventory](methods.csv) keyed to [OpenVibes](https://openvibes.si/quant-math). Deferred methods have no performance claim.
- SF02-P outcome is a high in sessions 1–15 or 1–20 measured from signal close. Net exit is next open through session 20 close with eligible cash distributions less 60 basis points round trip. Prices and rates are historical proxies. No portfolio compounding. Daily means paired with A use a circular 20-date bootstrap with 1,999 draws. BH correction is within period across nonbaseline ranking tests. None of the 77 later tests passed 5%. Confidence intervals are unadjusted and there are few independent blocks.
- SF02-C [calibration](calibration.csv) tests monotonically constrained target probabilities. The reference Brier uses the realized sample rate as a diagnostic. Later shadow 7% Brier was 0.2303 versus 0.2459. Reversal and continuation did not beat that reference. No production probabilities. [Feature IC](feature_ic.csv) reports cross-sectional Spearman associations with exits, with separate multiplicity control. None passed 5% later.
- SF02-X [execution](execution.csv) also checks strict penetration of a next-day limit 0.5% below close, prior high breakout entry, and 7% target versus 5% stop with gap and same-bar stop priority. Stop scenarios omit interim dividends on triggered exits. No guaranteed fills, actual fee schedules or calibrated impact. Per-slot stress treats unavailable returns as zero. [Horizon tests](horizon.csv) end 30-day signals earlier. [Robustness](coverage.csv), [base slices](bases.csv), [leave-one-sector-out](jackknife.csv) and [sensitivity](sensitivity.csv) are diagnostic. Base slices describe the existing continuation cohort, not independently optimized starts.

## Decision record

| SF02-P continuation | +5% within 20 | +7% within 20 | Net at 60 bp | Net at 100 bp |
|---|---:|---:|---:|---:|
| Early A | 58.19% | 47.22% | +0.65% | +0.25% |
| Early H | 56.69% | 42.52% | +0.72% | +0.32% |
| Later A | 62.57% | 51.48% | −1.19% | −1.59% |
| Later H | 64.32% | 52.64% | +0.28% | −0.12% |

Later H had 913 selections and 908 complete paths. It stayed positive in 15 of 16 sector omissions, falling to −0.17% without Industrials. The stop-first variant returned −0.75%. H is worth monitoring, not deployment. Combined M averaged +1.18% later versus A at −1.62%, but −1.25% early versus +0.14% for A. Its later adjusted q was 0.378. The later hit rate at +7% was 53.92% versus 51.85%. These historical differences are unstable.

## Resume

Run from the repository root with the SF01 Python environment, requests, pypdf, pytest, numpy, pandas and pyarrow. Use the same benchmark and delivery cache. New inputs require a new ID. Preserve the private cache outside Git.

```powershell
$env:NORTHFLOW_REPLAY_DIR = (Resolve-Path '../../outputs').Path
$env:OPENBLAS_NUM_THREADS = '1'
python -m research.sf02.sources
python -m research.sf02.audit
python -m research.sf02.features
python -m research.sf02.models
python -m research.sf02.evaluate
python -m research.sf02.execution
python -m research.sf02.robustness
python -m research.sf02.registry
python -m research.sf02.report
python -m pytest research/sf02/test_sf02.py research/sector_first/test_sf.py tests/test_tv_chart.py tests/test_canonical_v3_2_unification.py -q
```

Resume from bars.parquet, features.parquet, scores.parquet or ledger.parquet inside the sf02 cache. Remaining work requires dated full-market constituent files, exact release timestamps, missing entitlement values, broker-specific cost and fill evidence, portfolio exposure accounting, and prospective untouched signals. Do not deploy on this evidence. No changes to scheduled jobs, rankings or the Cloudflare site.
