# Market behaviour and Second Strike · handover 2026-12-29

Stock Desk → Tomorrow's watchlist → Performance → Market behaviour. Both frontends use data/behaviour.json. Production Priority and frozen v3.2 stay unchanged. This is exploratory research. No live buy rule is inferred from being first in a sorted table.

## Current checkpoint

686 distinct sessions, March 18 2024 through December 29 2026. 507,539 setup observations including overlapping labels and repeated stocks. Current classification is Correction, 26.6% of liquid names at or above SMA20. Diagnostics use only first breakouts with ten observable subsequent bars. Of 1,360 in the last 63 sessions, 26.8% closed back below the level next day, 46.8% failed by day three, 54.3% of failures reclaimed by day ten, and 42.1% closed above the breakout close on day five. Reclaim alone did not ensure profitable execution.

| Setup | Full 5D net % | Recent 5D dates | Recent 5D net % | vs Priority pp | Recent 20D dates | Recent 20D net % |
|---|---:|---:|---:|---:|---:|---:|
| Channel bounce | -0.519 | 57 | -0.404 | 0.518 | 42 | 1.039 |
| Resilient base | -0.541 | 58 | -0.581 | 0.346 | 43 | 0.003 |
| Failed breakdown | -0.585 | 58 | -0.602 | 0.326 | 43 | -0.382 |
| Support reversal | -0.604 | 58 | -0.881 | 0.046 | 43 | -1.054 |
| Hidden bullish | -0.495 | 58 | -0.913 | 0.014 | 43 | -2.107 |
| Stage two transition | -0.542 | 58 | -1.154 | -0.227 | 43 | -1.729 |
| Base-to-Boost | -0.478 | 58 | -1.232 | -0.305 | 43 | 0.746 |
| EMA 50 bounce | -0.698 | 58 | -1.295 | -0.367 | 43 | -1.856 |
| EMA 9 bounce | -0.79 | 58 | -1.333 | -0.405 | 43 | -1.568 |
| EMA 21 bounce | -0.714 | 58 | -1.338 | -0.411 | 43 | -1.591 |
| RSI range shift | -0.825 | 58 | -1.44 | -0.513 | 43 | -2.349 |
| First breakout | -1.022 | 58 | -1.447 | -0.519 | 43 | -2.444 |
| Three touches | -0.616 | 58 | -1.452 | -0.525 | 43 | -1.546 |
| Sector catch-up | -0.429 | 42 | -1.777 | -0.55 | 28 | -4.001 |
| RSI reset | -1.286 | 48 | -1.834 | -0.851 | 37 | -5.379 |
| Any reclaim | -1.065 | 56 | -1.884 | -0.875 | 41 | -1.925 |
| VCP release | -0.932 | 52 | -1.938 | -0.798 | 37 | -2.32 |
| Sector leader | -0.771 | 43 | -1.968 | -0.62 | 29 | -2.7 |
| RSI Tappa | -0.326 | 51 | -2.129 | -1.023 | 36 | -4.15 |
| Second Strike | -1.52 | 51 | -2.449 | -1.249 | 37 | -5.068 |

## Highest historical 5D mean among groups with 40+ matched dates

These are in-sample maxima across many comparisons. Negative leaders still lost money. Sector conditions exclude the stock under test. Sparse groups are omitted.

| Condition | Setup | Dates | Mean net % | vs Priority pp |
|---|---|---:|---:|---:|
| Choppy | Base-to-Boost | 147 | -0.642 | 0.129 |
| Correction | RSI Tappa | 191 | 0.328 | 0.301 |
| Mixed | Sector catch-up | 120 | -0.312 | 0.625 |
| Recovery | RSI Tappa | 55 | 0.671 | 1.081 |
| Uptrend | Stage two transition | 78 | -0.218 | -0.133 |
| Neutral | RSI Tappa | 514 | -0.176 | 0.407 |
| Strong | RSI Tappa | 285 | -0.112 | 0.487 |
| Weak | Stage two transition | 352 | -0.402 | 0.045 |
| Choppy / Neutral | Base-to-Boost | 144 | -0.654 | 0.079 |
| Choppy / Strong | Support reversal | 125 | -0.525 | 0.369 |
| Choppy / Weak | VCP release | 43 | -0.874 | -0.195 |
| Correction / Neutral | RSI Tappa | 142 | 1.261 | 1.351 |
| Correction / Strong | RSI range shift | 62 | 0.703 | 0.814 |
| Correction / Weak | Hidden bullish | 208 | 0.174 | 0.14 |
| Mixed / Neutral | Channel bounce | 139 | -0.58 | 0.346 |
| Mixed / Strong | Sector catch-up | 120 | -0.312 | 0.625 |
| Mixed / Weak | Second Strike | 49 | -0.441 | 0.68 |
| Recovery / Neutral | Three touches | 60 | -0.06 | 0.335 |
| Recovery / Strong | VCP release | 52 | 0.538 | 0.601 |
| Uptrend / Neutral | Base-to-Boost | 65 | -0.144 | -0.027 |
| Uptrend / Strong | Failed breakdown | 44 | 0.28 | 0.758 |
| AGRICULTURE & AGROCHEMICALS | EMA 50 bounce | 133 | 0.063 | 0.273 |
| ALUMINIUM & COPPER | First breakout | 109 | 1.169 | 1.744 |
| AUTO ANCILLARIES | Failed breakdown | 244 | 0.01 | 0.479 |
| AUTOMOBILE | VCP release | 52 | 1.01 | 1.56 |
| AVIATION | Support reversal | 82 | 0.166 | 0.641 |
| BANKING | RSI reset | 59 | 0.985 | 1.171 |
| BEVERAGES & DISTILLERIES | EMA 50 bounce | 78 | 0.39 | 0.077 |
| BUILDING MATERIALS | Failed breakdown | 178 | -0.093 | 0.106 |
| CAPITAL GOODS & MACHINERY | RSI Tappa | 172 | 0.474 | 1.253 |
| CAPITAL MARKETS | Failed breakdown | 169 | 0.935 | 1.246 |
| CEMENT | RSI Tappa | 51 | 0.732 | 1.242 |
| CHEMICALS | Failed breakdown | 271 | 0.105 | 0.399 |
| COMMERCIAL TRADING | Support reversal | 114 | -0.809 | -0.518 |
| CONSTRUCTION & INFRASTRUCTURE | RSI Tappa | 140 | 0.164 | 0.743 |
| CONSUMER DURABLES | Sector catch-up | 81 | 0.072 | 0.306 |
| CONSUMER ELECTRICALS | Stage two transition | 90 | 0.726 | 0.94 |
| CONSUMER ELECTRONICS | Hidden bullish | 58 | 3.183 | 3.451 |
| DAIRY & MILK PRODUCTS | First breakout | 54 | 1.391 | 1.838 |
| DATA CENTERS & CLOUD | EMA 21 bounce | 42 | -0.046 | 0.368 |
| DEFENCE & AEROSPACE | RSI Tappa | 80 | 4.012 | 3.687 |
| E-COMMERCE & QUICK COMMERCE | Channel bounce | 67 | 1.544 | 1.867 |
| EDUCATION & EDTECH | Sector catch-up | 54 | 0.457 | 1.047 |
| ELECTRICAL EQUIPMENT | Sector catch-up | 107 | 1.159 | 1.125 |
| EMS & ELECTRONICS | VCP release | 72 | 0.345 | 0.631 |
| EV & BATTERY | Support reversal | 68 | -0.806 | -0.514 |
| EXCHANGE TRADED FUNDS | Resilient base | 185 | -0.163 | 0.426 |
| FERTILIZERS | RSI Tappa | 40 | 0.235 | 0.687 |
| FINANCE | Resilient base | 48 | -0.032 | -0.083 |
| FINANCE & NBFC | Sector catch-up | 103 | 0.016 | 0.501 |
| FINTECH & PAYMENTS | Hidden bullish | 121 | 0.621 | 0.875 |
| FMCG & PERSONAL CARE | Sector catch-up | 68 | 0.77 | 0.815 |
| FOOD PROCESSING | EMA 21 bounce | 330 | 0.256 | 0.649 |
| FOOTWEAR | Failed breakdown | 60 | 0.338 | 0.824 |
| HEALTHCARE SERVICES | Second Strike | 40 | 1.274 | 1.846 |
| HOTELS & HOSPITALITY | Failed breakdown | 158 | -0.493 | -0.186 |
| INSURANCE | Failed breakdown | 89 | -0.235 | 0.221 |
| IT SERVICES | VCP release | 147 | 0.627 | 1.016 |
| JEWELLERY | Stage two transition | 105 | 0.631 | 0.96 |
| LOGISTICS & SUPPLY CHAIN | EMA 50 bounce | 132 | 0.354 | 0.549 |
| MEDIA & ENTERTAINMENT | Three touches | 350 | 0.034 | 0.41 |
| METALS & FABRICATION | Three touches | 140 | -0.098 | 0.4 |
| MINING & MINERALS | EMA 21 bounce | 122 | -0.041 | 0.492 |
| OIL & GAS | EMA 50 bounce | 144 | 0.0 | -0.066 |
| ONLINE TICKETING & TRAVEL | Sector leader | 68 | 0.092 | 0.059 |
| PAINTS & COATINGS | EMA 50 bounce | 68 | -0.292 | 0.23 |
| PAPER & PACKAGING | RSI Tappa | 115 | 1.44 | 1.718 |
| PHARMACEUTICALS | Failed breakdown | 314 | 0.044 | 0.615 |
| PLASTICS & POLYMERS | Hidden bullish | 45 | -0.03 | -0.395 |
| POWER | Hidden bullish | 367 | -0.179 | 0.242 |
| PROFESSIONAL & CONSUMER SERVICES | Sector catch-up | 63 | 0.25 | 0.231 |
| RAILWAYS | Sector catch-up | 70 | 0.964 | 1.226 |
| REAL ESTATE | RSI Tappa | 131 | 0.74 | 1.49 |
| RENEWABLE ENERGY | Sector catch-up | 71 | 0.143 | -0.058 |
| RETAIL | RSI Tappa | 56 | 0.433 | 1.395 |
| RICE | Hidden bullish | 105 | 0.873 | 1.703 |
| SERVICES & MEDIA | RSI Tappa | 60 | 0.029 | 0.297 |
| SHIPBUILDING & PORTS | Failed breakdown | 61 | 0.633 | 0.535 |
| STEEL | Hidden bullish | 431 | -0.212 | 0.312 |
| SUGAR & BIO-ETHANOL | First breakout | 148 | 0.317 | 0.595 |
| TEA & COFFEE | EMA 50 bounce | 46 | 0.847 | 0.766 |
| TELECOM | RSI Tappa | 53 | 0.698 | 1.354 |
| TEXTILES | RSI reset | 78 | 0.033 | 0.145 |
| TYRES & RUBBER | Failed breakdown | 46 | 0.377 | 0.684 |
| WATER TREATMENT | EMA 50 bounce | 45 | 0.722 | 0.981 |

## Implementation and limits

* analytics/behaviour_signals.py computes existing setup_patterns rules over contiguous valid runs with Wilder RSI14. It skips repeated market volume totals (11 repeats in 2024 matching the cleaned panel). Run python -m analytics.behaviour_signals after changing detectors or correcting archive history. Normal updates append the next sessions to data/behaviour_patterns.parquet.
* python -m analytics.behaviour rebuilds the comparative report. The Bhavcopy workflow runs it after watchlist scoring, stages both outputs and allows core data updates to continue on failure. The UI hides stale studies. Verify the first scheduled run and its nf2-data publication. Cloudflare schema 10, Streamlit dashboard/components/behaviour.py.
* Existing replay top ten through Dec 28 from early_final.parquet are frozen in data/behaviour_baseline.csv. Later dates use the saved watch_history top flag. Full rankings use the current quality scan universe, historical listing membership is incomplete. Liquidity uses seven-session mean close × shares above 1 crore and mean shares at least 40,000. Require 21 valid observations and no 20-session single-day move above 25% absolute. Data may include corporate actions, historic sector labels may differ, and the current universe can bias results.
* First breakout clears the preceding 20-session high from a non-breakout close on at least 1.5 times trailing mean volume. Second Strike needs a close below that fixed ceiling within 1–3 bars with lower volume and lower RSI still at least 35, intervening lows within 7% below the ceiling and first reclaim by day 10, upper-half close on rising volume at least the prior ten-session average. Any reclaim drops the extra support, volume and RSI checks. Failed breakdown undercuts 20D support then reverses. Channel bounce requires an 18% or narrower prior band and less than 2.5% absolute SMA20 change in ten sessions.
* Market states combine liquid SMA20 breadth and ten-session signed efficiency of median daily moves. Sector strength requires at least five other liquid members, 60% breadth and 2% mean five-day gain, clipped at ±10% per peer. Weak requires below 40% breadth and a negative peer mean. See analytics/behaviour.py for precedence.
* Next open to horizon close less assumed 0.30 percentage points, excluding missing or locked entry bars and incomplete paths. Mean returns and positive proportions weight dates equally. Difference uses only matched dates against the original market-wide Priority top ten, not a sector-neutral benchmark. Table counts are distinct dates, not independent trials. These are overlapping event studies, not capital-weighted portfolios. Verify forward before changing default rankings. Next research should include sector-matched controls and non-overlapping forward windows.
* Earlier exploratory rank experiments are preserved in analytics/rank_experiment.py and docs/rank_comparison.csv. The local lab panel and early_final.parquet are required for those experiments only.
