# SF05.1 checkpoint

Parent research/sf04 at b2829a2. Protocol f824d77. Use the tip of research/sf05. Historical simulation is complete. No merge, deployment, schedule or January dependency. Preserve prior protocols and leave v3.2 alone. [Decision and results](README.md).

## Completed stages

1. Historical coverage and SF01–04 audit. Added 28 annual files, 146,833,269 bytes. Pinned sources in manifest.csv. Kept the established 2024–26 cache.
2. Reused SF02 bars and classifications, SF03 sector features, statistical code and historical benchmarks, SF04 event definitions and saved predictions. Sample of 23,723 bars yielded 10,670 eligible observations including 4,395 mapped.
3. Prepared 17 raw and 17 observation partitions plus annual continuity snapshots. Separate path and sector stores. Monthly forecasts are saved before evaluation. Three initial timing and numeric tests passed.
4–5. Six jobs, three primary hypotheses, no hyperparameter search. Rejected sector warmup rows with missing momentum before scoring. Only those two job caches needed regeneration. Diagnostic directories are excluded. No decision came from the discarded forecasts.
6. Evaluated capital limits, error masks, matched historical references, leadership, calibration, market regimes and learning by half. Preserved the 2,701 monthly model evaluation records in folds.csv. Daily portfolios include cash between signal months. No adaptive test passed Holm.
7. Refit the expanding research fallback separately. For the later stock check, two preliminary NSE requests failed. One additional official file outside the initial 28-file extension repaired 8 November in memory. A row alignment bug was confined to the symbol-ordered December check. Fixed the gather order, added a shuffle regression test and verified all 17 historic partitions were sorted. No stock history replay was needed. Market data files are unchanged.
8. Added only an opt-in Learning lab to NorthFlow2. No new frontend dependencies. Replay loads the chosen pool and year after selecting a date. Outcome values are hidden in the UI until requested. They are in the static response and are not a blind validation vault. The ranking estimate uses the original forecast horizon even when revealing another horizon. Prior examples for the top item use up to 5,000 earlier evaluated rows or training history for the first block. Distances are standardized over historical fields and dates deduplicated. Examples are explanatory. Refit cases use the full eligible training set for each primary pool. December uses a limited tail of 20,000 stock cases.
9. 36 tests passed, three warnings from a pytest plugin and earlier SF02 indexing. Vite and TypeScript passed in sf05 and normal modes. The normal asset listing excludes both labs, the summary and replay chunks. Two browser passes checked lazy loading, interactions, replay reset, desktop and mobile widths and SF04 switching. Screens are in screens/. A layout adjustment after the first pass required one extra SF05 build over the two-build estimate. No additional backtest.
10. Research branch only. Stop here. Do not tune the same historical results or start a remote job on resume.

## Local resume

Run from the repository root in this worktree. A local preview uses the existing sibling snapshot. If the listener already responds, open http://127.0.0.1:4175/ and select **Learning lab**.

```powershell
$env:NORTHFLOW_REPLAY_DIR='../../outputs'
$env:PYTHONPATH='../../sf-tools'
$env:OPENBLAS_NUM_THREADS='1'
python -m research.sf05.resume
python -m pytest tests/test_tv_chart.py tests/test_canonical_v3_2_unification.py research/sf05/test_sf05.py research/sf04/test_sf04.py research/sf03/test_sf03.py research/sf02/test_sf02.py research/sector_first/test_sf.py -q --tb=short
```

The inventory alone checks expected artifacts. All stages were complete at publication. No training is needed for the UI. Only if rebuilding the local preview or restarting a stopped listener, use the relevant commands below.

```powershell
Push-Location northflow2
npm.cmd run build -- --mode sf05 --outDir ../../../outputs/sf05/preview
npm.cmd run build -- --outDir ../../../outputs/sf05/normal
Pop-Location
$app=(Resolve-Path ../../outputs/sf05/preview).Path
$data=(Resolve-Path ../nf-web/northflow2/public/data).Path
Start-Process -WindowStyle Hidden -FilePath (Get-Command python).Source -ArgumentList @('-m','research.sf04.preview',$app,$data,'--port','4175') -WorkingDirectory (Get-Location).Path
$env:NODE_PATH=(Resolve-Path ../../nf-ui-check/node_modules).Path
$env:CHROMIUM_PATH="$env:LOCALAPPDATA\ms-playwright\chromium_headless_shell-1217\chrome-headless-shell-win64\chrome-headless-shell.exe"
node research/sf05/browser.cjs
```

## Reproduction and storage

* Heavy input, forecast and ledger files remain under NORTHFLOW_REPLAY_DIR/sf05. Forecasts live in forecasts_POOL/YYYY-MM.parquet plus fits.csv and signature. The evaluation ledger matured.pq has signal date, entry, maturity, learnAfter, forecasts and path metrics. Filter y for resolved cases. Error bits from least significant are direction, 7% touch then nonpositive, 5% adverse, opening gap over 2%, predicted probability above 60% then nonpositive, cost-sensitive gross, negative market and nonpositive. −1 is unresolved. Each MODEL.picks file records portfolio acceptance. curves.csv holds daily wealth and drawdown. Keep weights and raw data local.
* A clean rebuild requires the SF02–04 source caches and dated snapshot described in those checkpoints. Use a separate cache copy. Restore the 28 earlier files from the pins with `python -m research.sf05.sources (2010..2023)` in PowerShell. Put the linked NSE file in sf05/nse08112026.csv and use the frozen repository data for 24 December. Its digest is checked in recent.py. A different date needs a new snapshot version.
* `python -m research.sf05.resume --run` verifies annual file hashes and runs missing stages with one worker and a 600 second limit per stage. In a clean rebuild keep the source tree separate from the published evidence so tracked summaries cannot mask missing evaluation files. Restore a damaged or partial cache from its original snapshot. Existing annual partitions are reused by filename. Changed methods, preprocessing, clocks, missing inputs or a changed data vintage require a fresh version. Never mix caches. Source stages in order are prepare, panel, walk, economics, evidence, diagnostics, publish, recent.
* Runtime from logs in seconds — archive downloads 13.6 + 90.2, annual preparation 228.8, panels and labels 91.6. Timed forecast loops were sector 3.89, continuation 9.62, shadow 5.52, broad 17.87, sector3 1.75 and base10 4.96. Discarded sector warmup checks added 4.79 + 2.17. Timings exclude loading and evaluation. The final Vite builds reported 14.98 and 11.14 seconds. Local SF05 files measured approximately 1.64 GB including diagnostics and preview. The website evidence is 3,049,529 bytes across all JSON files with a 117.77 kB gzip summary and replay chunks requested separately. No measured Codex token or credit counts were available.
