# Setup radar study

Run python -m research.setup_radar_review. Signal dates span December 19, 2025 through December 11, 2026. The first 155 sessions and last 80 are separated by five sessions. Each observation runs from next open to fifth close. Suppress repeat hits in the preceding five sessions within each block. The comparison uses the same day's equally weighted liquid universe.

| Pattern | Earlier observations | Earlier mean | Later observations | Later mean | Later excess |
|---|---:|---:|---:|---:|---:|
| RSI 38-48 after 70+ |1543|0.507%|902|0.296%|0.409%|
| Quiet EMA reclaim |1981|-0.107%|898|-0.628%|-0.068%|
| Tight flag |2756|-0.075%|1262|-0.427%|0.138%|
| RSI rebound |1463|-0.091%|828|-0.260%|-0.228%|
| Rising trend with tight range and quiet volume |5808|-0.041%|2605|-0.451%|0.242%|

The RSI reset was positive in both blocks. Later positive frequency was 50.89%. Keep forming resets visible. Use price response as ranking context. A tight flag uses a prior 8% advance, five closes within 5%, shrinking median volume, rising EMA 21 and RSI 50-70. Its later absolute mean was negative.

Historical OHLCV uses close times volume as a turnover proxy. Live selection uses recorded turnover. Results are gross, unadjusted for corporate actions and affected by overlapping market exposures. These component comparisons omit the final ranking, industry filters and execution costs. The later block was reviewed during development.

The range hypothesis follows the owner's examples and [RSI range research](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/relative-strength-index-rsi). [NSE momentum methodology](https://niftyindices.com/Methodology/Method_NIFTY_Equity_Indices.pdf) uses longer volatility-adjusted horizons. The radar uses shorter relative strength and directional efficiency for swing review.
