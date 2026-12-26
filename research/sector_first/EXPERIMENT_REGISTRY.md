# SF01 experiment key
Base 9c55588. audit.json and inputs.json identify the frozen local inputs. All CSV performance claims in this folder use this dataset and the definitions below. Suffix each ID with period, strategy or pool, then model or feature to identify one experiment.

- SF01-S sector.csv. Top five qualifying broad sectors per signal date. Outside excludes current upper quartile. Leading retains only that quartile. Future top means upper quartile of next 20-session returns among sectors eligible at signal time with measurable outcomes.
- SF01-P stock.csv and paths.csv. Top five per session per strategy except all, which includes all eligible candidates. Identical starting pool for each comparison. Filters can reduce picks. Complete counts measure 20-session high coverage. Fills count available open-to-close observations.
- SF01-F bands.csv and features.csv. All eligible strategy signals. Bands use right-closed intervals. Binary variables are 0 or 1. Spreads use the highest versus lowest daily quintiles with observed high and exit. Ties may reduce coverage.
- SF01-C calibration.csv. Observed 7% hits and Brier errors per forecast bin. Weight by n for pooled errors. No post-hoc calibration.
- SF01-B bank_check.csv. Descriptive comparison on overlapping archived NIFTY BANK dates only.

Sessions run 18 Mar 2024 through 24 Dec 2026. Development starts Jan 2025. Validation 1 Jan–30 Jun 2026. Later evaluation 1 Jul–26 Nov 2026. These dates have appeared in older research and are not a pristine blind test. Quarterly refits purge 20 sessions. Later folds may train on earlier matured outcomes. No claim of independent samples.
