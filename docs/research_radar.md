# Research radar v1

Open Stock screener > Research radar. Early sector radar also has a Sector ignition panel. Research screens are exploratory, separate from the frozen scores and existing recommendations.

The EOD job runs python -m analytics.radar after updating prices and indices. Each run keeps the previous sessions and recomputes the latest session. It retains 210 sessions at most. The first backfill uses current active symbols and industry mapping, so historical comparisons have survivorship and classification bias. Daily turnover needs seven sessions, delivery needs three recent observations plus six of the prior seven. Missing intraday candles cannot be reconstructed from daily prices. Use Tomorrow's radar > Intraday reset to scan selected stocks or provide completed bar CSVs.

Ignition requires three or more peers up over 2% on at least 1.5 times normal volume, at least 20% of the liquid industry surging and 60% advancing. Hidden accumulation and delivery changes are proxies. No inference about buyer identity is possible.

Personal setups reuses daily RSI 14 rules and adds compression, EMA pullback, failed breakdown, tight flag and cooldown candidates. The chart examples motivated the rules. Historical similarity compares numerical features with scaled RMS distance at most one, taking the closest completed observation per stock, up to 30. It does not compare image pixels or estimate a win probability.

Lifecycle stages describe current conditions with five sessions of setup context. Risk flags take priority for failed breaks, support losses or bearish divergence. Confirmed requires a close above both previous highs, rising RSI and relative volume at least 1.2. Daily preparation defaults to confirmed candidates with no warnings.

Performance counts first occurrences of each run separately, including later failures. Forward changes are unadjusted close observations, not executed trades. Best and worst use subsequent closes. Overlap, corporate actions, missing histories, costs and order fills limit interpretation. Use Window to compare earlier and recent periods, then compare warnings and peer activity before proposing rule changes. Keep rules fixed for forward validation. No automatic parameter changes.
