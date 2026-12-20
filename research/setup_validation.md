# Setup research validation
Rule version: setup-research-v1
Evaluation: 2026-09-18 through 2026-12-18. Coverage: {'Daily': 3328, 'Weekly': 2687}.

Daily/weekly: OHLCV research replay, price + volume confirmed signals only; previous 20 daily bars median close×volume >= ₹1 crore. Next-bar open entries, structural low minus 0.25 ATR stop, fixed 2R target, 10 daily/3 weekly bars maximum holding. Stop wins if both levels touch within a bar; adverse opening gaps execute at open. No overlapping positions per symbol/setup. Separate setups can still share exposure.
Net returns subtract an illustrative 0.20% round-trip cost. No order-book, circuit-limit, corporate-action adjustment, point-in-time sector membership, or portfolio-capital simulation. This is retrospective research on hand-designed rules, not out-of-sample evidence. EMA trails and sector-heat gates are not backtested here.

| Timeframe | Setup | Trades | Net positive | Mean net | Median net |
|---|---|---:|---:|---:|---:|
| Daily | Base-to-Boost | 127 | 32.3% | -2.86% | -3.81% |
| Daily | Coil Release | 149 | 33.6% | -2.08% | -2.42% |
| Daily | Hidden Spring | 123 | 35.8% | -1.29% | -1.68% |
| Daily | North Reset | 54 | 22.2% | -2.82% | -5.14% |
| Daily | Tappa Continuation | 8 | 25.0% | -5.76% | -4.98% |
| Daily | Third-Touch Launch | 408 | 29.2% | -2.17% | -3.49% |
| Weekly | Base-to-Boost | 2 | 50.0% | 0.50% | 0.50% |
| Weekly | Coil Release | 2 | 50.0% | 2.55% | 2.55% |
| Weekly | Hidden Spring | 8 | 62.5% | 0.39% | 3.42% |
| Weekly | North Reset | 7 | 57.1% | 0.33% | 6.75% |
| Weekly | Tappa Continuation | 2 | 0.0% | -4.27% | -4.27% |
| Weekly | Third-Touch Launch | 35 | 31.4% | -3.37% | -4.56% |

Groups absent from the table have zero qualifying completed trades. IPO needs verified listing metadata. Hidden Bearish is a review label, not a tested short strategy.

## Intraday watchlist diagnostic
Archive coverage: 4 selected example stocks, 2026-11-19 09:30:00 through 2026-12-18 15:30:00.
RSI 9, zone 38–48, prior buying, arriving/holding/recovering. Entry at following bar close, exit five bars later; 0.20% illustrative cost. Nonoverlapping observations per symbol/timeframe. This measures forward returns after watches, NOT support-entry execution or next-day profitability. Archive lacks volume, so volume confirmation cannot be tested.
| Minutes | Observations | Net positive | Mean net |
|---|---:|---:|---:|
| 15 | 19 | 31.6% | 0.62% |
| 60 | 8 | 62.5% | 2.52% |

## End-of-day watch → next-session diagnostic
Only 15:30 watches. Following available session: entry at its first completed bar close, exit at 15:30. The archive has no opens, so this does not measure opening-gap capture or support-confirmed execution. Cost assumption remains 0.20%.
| Minutes | Watches with next session | Net positive | Mean net |
|---|---:|---:|---:|
| 15 | 2 | 100.0% | 3.89% |
| 60 | 4 | 75.0% | 5.24% |
