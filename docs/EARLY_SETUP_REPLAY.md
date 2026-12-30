# Tomorrow’s Watchlist · early setups

The 686-session input spans 18 March 2024 through 29 December 2026. After 21 sessions of context, the replay includes 665 reconstructed watchlists. Groups overlap. No rating data was available to validate personal sorting. Chart markers, stock profiles and lifecycle history are descriptive and excluded from ranking.

## Average net return by holding period (%)

| Group | 1 | 3 | 5 | 10 | 20 | Graded at 5 sessions |
|---|---:|---:|---:|---:|---:|---:|
| Priority | -0.415 | -0.405 | -0.413 | -0.331 | -0.141 | 32847 |
| Priority top 10 | -0.378 | -0.4 | -0.399 | -0.269 | -0.059 | 6442 |
| Quality top 10 | -0.406 | -0.34 | -0.352 | -0.218 | 0.067 | 6442 |
| Prime | -0.4 | -0.439 | -0.485 | -0.417 | -0.054 | 10188 |
| Early development | -0.409 | -0.401 | -0.43 | -0.381 | -0.116 | 36687 |
| Quiet accumulation | -0.26 | -0.149 | -0.249 | -0.154 | 0.519 | 2767 |
| Sector catch-up | -0.443 | -0.306 | -0.386 | -0.44 | 0.02 | 1537 |
| Prime / Broad | -0.29 | -0.118 | -0.304 | -0.208 | 0.301 | 5185 |
| Prime / Mixed | -0.542 | -0.802 | -0.985 | -0.884 | -1.244 | 3800 |
| Prime / Weak | -0.347 | -0.341 | -0.089 | -0.091 | 0.895 | 1203 |

The difference between the two top-ten lists over five sessions averaged +0.048 percentage points. A paired circular block bootstrap with 20-session blocks, 1,500 resamples and seed 42 produced a 95% interval from −0.105 to +0.197 points. The last quarter by time averaged −0.419% for Quality and −0.486% for original order. Keep original Priority as default. No new edge established.

## Scope and limitations

Entry at the next observed session open and exit at the horizon close, subtracting 0.30 percentage points. Exclude locked entry ranges and missing or zero-volume paths. Average first across names and then across dates. This measures overlapping events, not portfolio performance. Partial delivery coverage, current universe and industry labels, reconstructed pattern eligibility, price-times-volume turnover fallback and unadjusted corporate actions can bias estimates. Different groups cover different dates. No claims of institutional activity.

Quality uses a fixed 21-bar window including a locally seeded 14-period Wilder RSI. This can differ from full-history chart RSI. Structure 25, contraction and setup 20, peer participation 15, volume 15, RSI 10, delivery 10 and relative acceleration 5. Penalties for extreme moves, rejections and extensions. Prime requires 65 points plus structure checks. Regime splits use the liquid fraction at or above SMA20, broad from 60%, weak below 40%. Ratings only change personal ordering. Classic ratings last for the session. Cloudflare uses local browser storage.

## Reproduction

Use the cleaned lab panel and watch_patterns.parquet produced by analytics.watch_replay. Run python -m analytics.early_replay PATH_TO_LAB with this revision's quality scan and market database. Keep early_summary.json in data for both interfaces. Forward tracking starts with the next saved list. Existing records remain unchanged.
