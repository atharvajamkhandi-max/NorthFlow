# SF04 checkpoint

Base e3989ac verified. Read [protocol](PROTOCOL.md) and [registry](../sector_first/EXPERIMENT_REGISTRY.md). Reuse NORTHFLOW_REPLAY_DIR/sf03. No production writes. January 2027 deadline requires authorization and dated feeds. No schedules enabled.

Stages 1–5 complete. Cached 218,747 stock rows, 7,657 distinct episodes and 2,820 same-date sector pairs. Three trajectory comparisons failed. Do not refit. Stage 6 local journal and capture adapter, no cloud writes. Stage 7 preview passed at 1440 px and 390 px. Normal build excludes research assets.

Stage 8 passed. Read [report](README.md) and [operations](OPERATIONS.md). Evidence is development only. Reuse ../../outputs/sf04/{stocks,sectors,pairs,predictions,daily}.parquet and retrieval.json from work/nf-sector. No retraining, no cloud change, no paid work. Research branch research/sf04. Production v3.2 unchanged. Terminal data cut 2026-09-30. Snapshot examples are illustrative. Gaps include incomplete classification/action coverage, no live feed adapter or independent receipt store, sparse effective dates and uncalibrated frequencies. SF04 tests require scipy in the existing research environment.

**Resume instruction** — Read this checkpoint, then OPERATIONS.md prospective gate. Verify git status and the cached manifests. Prioritize the SF03-specific pre-close data handoff, official calendar and external receipt design before the first January 2027 session. Require approval before cloud changes. If the deadline passed, audit contemporaneous receipts only and mark unsupported sessions missing. Never recreate them. Do not rerun SF01–04, tune on the reserved window or enable a rejected model.
