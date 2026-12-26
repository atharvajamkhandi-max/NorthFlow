# SF01 results
See EXPERIMENT_REGISTRY.md for universe, input versions and dates. All figures below are SF01-P later unless otherwise indicated. The 7% event is a high relative to the signal close within 20 sessions. The net metric uses the next open through session 20 close minus 60 basis points.

|Continuation ranker|Picks|Complete highs|7% hits|Measured exits|Net mean|
|---|---:|---:|---:|---:|---:|
|v32|510|509|56.8%|502|−1.95%|
|Expanding logistic|510|507|60.6%|494|−4.53%|

On successful logistic selections the mean lowest move through the first hit day was −4.87%, including the entire hit candle. Exact ordering is unknown. Excluding >25% daily jumps as a diagnostic still left −3.79% net. No future jump was used to decide a pick.

Highest observed 20-session hit frequencies across different pools were leader sector_first at 5% (72.1%), leader base at 7% (62.5%) and rolling continuation at 10%,15%,20% (50.3%,35.1%,24.3%). These are exploratory maxima across multiple tests. The highest mean divided by standard deviation among ranked variants was leader v32, still negative. All ranked variants had negative mean net exits. Sector-first filtering had mixed effects. SF01-F later regime bands show continuation net −0.38% in rising markets versus −3.11% otherwise. Reversal was less negative in declining markets than continuation or shadow. These are overlapping signal returns, not portfolio returns.

See the three strategy reports and SECTOR_INTELLIGENCE.md for the other research questions. Signal frequencies and exposure counts are in stock.csv, bands.csv and paths.csv.
