# North Flow Experimental

Stock desk → North Flow Experimental on both clients. Research only. No changes to frozen V3.2, production ranking or V4.8 files. The original Hybrid pool is used, with V4.8, V5.3, Warning (V5.3 half-size on V5.4 flags), Timing, Exposure and V5.5 (Timing + Exposure) as matched top-15 forward comparisons.

Run python -m analytics.experimental after archiving daily prices. Write-once dated snapshots lock orders before evaluation. First snapshot and snapshots created after the next weekday 09:15 IST cutoff are excluded. The cutoff is conservative around holidays. Check git publication times independently. Keep all dated files and results.json. latest.json is derived and only served for a matching session. Failed experimental jobs emit workflow warnings without preventing core prices from publishing. No daily training, tuning, paid API or order placement.

The weights in analytics/experimental.npz are exported from the offline V5.3 2026 annual fit, V5.4 and V5.5 2026Q4 fits and V5.4 December 31 setup tilts. Tilt stays frozen. V5.4 here supplies warnings only. Operational differences include current listings and industry taxonomy, actual listed date where present, 170-session V4.8 inputs and unadjusted chart prices. Missing or broken paths and locked entries return zero on the reserved slot. Net return subtracts 60 bp on filled weight. Setup groups overlap. Win uses priced positions. Empty ranking slots on short lists are excluded from displayed slot means. Forward returns do not compound. No historical backtests count toward forward results.

Signal-day market exposure falls by 25 points for weak and falling breadth and 25 for negative prior 63 mature top-15 ten-session baskets. The latter starts only when enough forward observations have matured. V5.5 waits up to three closes for the assigned confirmation, enters the following open and exits on the same signal-relative horizon as immediate entry. A missing trigger means cash.

The older V3.4 TradingAgents veto remains a separate shadow study, with different target definitions and inconsistent veto counts across the archived audits. See research/v61/tradingagents_veto_audit.csv and the Phase 63 and 64 reports. No new performance claim or automated veto is made.

