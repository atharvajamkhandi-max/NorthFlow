# Swing momentum casebook · batch 1

Source: 17 annotated TradingView screenshots supplied by the strategy author. Identifiers below are filename time suffixes. Multiple timeframes of one symbol constitute one case.

| Case | Charts | Reading to carry forward |
| --- | --- | --- |
| Vimta Labs | 205240 weekly | Price holds a shelf as the marked RSI lows descend. Review the shelf before treating oscillator weakness as a breakdown. |
| Marksans Pharma | 205512 daily, 205647 weekly, 210014 hourly | The hourly drawing distinguishes an aggressive reclaim of a short falling line from clearance of the longer overhead line. These are separate possible triggers. |
| AEQUS | 210553 daily, 210658 hourly | Daily support zone and shorter falling resistance. An intraday break can precede clearance of the daily range. |
| Gabriel | 210755 daily, 210901 three-hour | Relative resilience of price during the RSI reset. The lower-timeframe example uses three-hour bars. |
| Laurus Labs | 220735 daily | Marked rising price lows against falling RSI lows during an advance. The author attributes sector support to CDMO interest and cites a 145% move. Entry, exit and contemporaneous news dates are unverified. |
| Aditya Birla Money | 221718 daily | Compare closing lows against RSI troughs. The later surge and fade make the outcome sensitive to the trailing rule. |
| Optiemus Infracom | 222100 daily | Long descending resistance and a later reclaim. The width of the prior structure matters when comparing this with a short base. |
| Thomas Cook | 222613 weekly, 222657 daily | Corresponding higher-timeframe trend and shorter momentum reset. Treat both images as one observation when evaluating outcomes. |
| Nucleus Software | 223249 daily | Basing price with declining RSI followed by expansion. Examine the last pre-expansion close to avoid using the jump to justify an earlier entry. |
| Astra Microwave | 223611 weekly, 223658 monthly | Compare the weekly reset with the longer structure. A monthly signal is only observable after the relevant monthly close. |
| Fineotex Chemical | 224129 daily | Explicit stage-two advance, consolidation, descending resistance and breakout. A horizontal range breakout is a conservative, reproducible proxy for the drawn line. |

## First implementation

Floor Reclaim, Hidden Divergence and Stage Two Breakout are daily watch conditions defined in dashboard/components/swing_momentum.py. Numerical tolerances and windows are initial implementation choices. The bullish RSI range is a context hypothesis, not a forecast. Sector breadth is a tie-breaking context measure. It does not measure cash inflows or identify a news catalyst. Weekly/monthly annotations and hourly entry lines are retained for future validation. Neither the author's example return nor a move measured from a chart is a tested strategy return.

For calibration, record two timestamps per setup: first eligible daily close and first tradable lower-timeframe confirmation. Compare failed and successful setups using identical pivot, trigger and exit definitions. Record whether an earlier aggressive entry or later resistance clearance was intended.

## Entry preference

After a daily setup qualifies, sector conditions guide the author's hourly entry choice. In a hot sector, the author looks for an aggressive entry at support. Otherwise, the author waits for the more conservative resistance clearance. A trader who prefers to scale in can split entries across those two triggers. Position fractions are unspecified. Record sector evidence as it stood at the decision time. The author recognised heat when Laurus, Morepen and Sai Life rose together on volume. The screen uses two other advancing industry peers at 1.5× relative volume as an initial proxy. Theme peers can span official classifications. Support identification and timing still need hourly evidence.

## Batch 2 and scanner integration

See [31-chart case register and versioned setup rules](setup_learning_2026_12_20.md) and [measured setup validation](setup_validation.md). Owner reconfirmed RSI9 intraday and RSI14 swing. Stock screener now separates research setup groups from the original model and legacy swing studies.
