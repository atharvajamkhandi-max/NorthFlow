# Resume SF01
From the checkout root, PowerShell with pandas, pyarrow and numpy installed. Use the same cached trades.parquet and benchmark.parquet identified by inputs.json. The run writes intermediate parquet files there. Keep the cache private.

```powershell
$env:NORTHFLOW_REPLAY_DIR = (Resolve-Path '../../outputs').Path
$env:OPENBLAS_NUM_THREADS = '1'
python -m research.sector_first.engine
python -m research.sector_first.replay
python -m research.sector_first.checks
python -m research.sector_first.dashboard
python -m pytest research/sector_first/test_sf.py tests/test_tv_chart.py tests/test_canonical_v3_2_unification.py -q
```

Generated sf_sectors, sf_stocks and sf_ledger parquet files allow resuming without repeating upstream stages. Frozen results and the self-contained HTML are included. Optional caches are not redistributed. Different inputs require a new run ID. First two stages are historical research only.

Remaining work includes a full prior formula and report audit, point-in-time classifications and universe, industry-level replays, historical capital weights, verified adjustments, detailed fill modelling, official multi-sector panels, robust network and change-point tests, multiple comparison corrections, prospective daily logging and validated Cloudflare integration. No claims for unrun experiments.
