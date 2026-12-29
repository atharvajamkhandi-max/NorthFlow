# Private NF-Q1 build and handoff

Branch research/nf-quant. Start with the current branch HEAD, [checkpoint](checkpoint.json) and [register](registry.csv), extending NF-OSS a58b18d. Protocol e0a98ae. NF-QUANT-01 through 08 completed as a private candidate. Use git rev-parse HEAD for the release identifier. No production approval, cloud operation, workflow change or migration of old records.

## Website

Market mood remains the landing page. Select Explore opportunities or the new navigation item. The lazy page explains qualification and shows both lists with each selection's own history. A selection reveals supporting and contradictory evidence, linked sector, historical distributions, chart and stock desk. Tracking includes the last 60 snapshot sessions and marks unfinished or interrupted observations. The first snapshot has no earlier queue history. The two lists can initially coincide. Sector radar links to the original directory and constituents. The stock desk shows matched experimental entries and an explicit outside-list state. Screener, Setups & entries, intraday, charts, personal lists and IPO tools remain available. No release code is enabled in the standard build.

28 December 2026 local market snapshot • 3,598 stocks and charts, 1,430 eligible, 295 qualifying. Primary exclusion reasons were price/liquidity 916, other series 659, funds 299, no quote 102, short or incomplete 102, missing sector 83 and continuity 7. A missing quote cannot establish suspension. No attempt to assign unavailable ratings. IPO history remains available independently. Today’s broader eligibility uses the last 24 observed daily bars, EQ, positive priced and traded data, average turnover ≥ ₹1 crore over 20 sessions and close ≥ ₹10. Research had stricter 60-session checks and dated membership. A previous-close mismatch above 1% or daily change above 25% conservatively interrupts current measurement. This is not comprehensive corporate-action coverage. Validate dated adjustment coverage and issuer changes before any production use. A calendar gap or lost feed may require recovery from retained exports.

## Reproduce locally

From the repository root use the existing Python and northflow2 npm environments. NORTHFLOW_REPLAY_DIR points outside Git to the existing outputs cache. The research environment also used the existing sf-tools path. No new runtime package. Reuse valid snapshots, including the original 28 December export. For a new export the existing upstream job runs northflow2/publish.py after the Bhavcopy pipeline. Stage in a private workspace. Do not commit public/data or publish the outputs.

```powershell
python -m research.nf_oss.verify
python -m research.nf_quant.verify --full
python -m pytest research/nf_quant research/nf_oss tests/test_tv_chart.py tests/test_canonical_v3_2_unification.py -q
$state = Join-Path $env:NORTHFLOW_REPLAY_DIR 'nf_oss/quant1/state'
$web = Join-Path $env:NORTHFLOW_REPLAY_DIR 'nf_oss/quant1/web'
python -m research.nf_quant.schedule --state $state --as-of 2026-12-28
Push-Location northflow2
npm.cmd run build -- --mode quant --outDir $web
Pop-Location
python -m research.nf_quant.schedule --state $state --web $web --as-of 2026-12-28
python -m http.server 4189 --bind 127.0.0.1 --directory $web
```

The explicit date is for the saved private replay only. Do not backdate the live runner. Without local caches, verify.py without --full verifies the 14 tracked artifacts. The eleven extra local files include the immutable SF05.1 inputs, ranking cache and daily comparisons. Do not rerun study.py on the locked directory. It is the historical build recipe. A different hypothesis needs a new run directory and protocol.

## Scheduling and failure recovery

The existing scheduled acquisition and exporter are unchanged. The private integration point is immediately after a complete validated export, before serving the new bundle. The one-shot job is `python -m research.nf_quant.schedule --state $state`. Run the ordinary upstream export in the same private workspace. A long-running alternative `python -m research.nf_quant.schedule --state $state --watch` checks local export/DB modification times every five minutes on weekdays from 16:00 IST through midnight. Use the existing Vite server with `npm run dev -- --mode quant --host 127.0.0.1` for that local mode. Reload to view a changed snapshot. For immutable static hosting, use the matching staged build with --web, validate and switch versions together after approval. The watch loop is implemented but was not left running. An isolated one-shot hook was tested. No CI service has been connected to private durable storage and the private branch does not run the main branch schedule.

- Existing upstream data supplies timestamped prices, stocks, indicators and chart files. Only the short daily window of new snapshot features is processed. The ranker reads no future marks. No AI service, trained challenger or external network is used for routine analysis. No daily retraining. Preserve the two winners until another locked historical comparison warrants review.
- Exact-date and coverage checks, matching prices and selected chart closes precede immutable daily sealing. One writer per version. Keep state on durable local storage, outside served files. Seal a single batch per day with creation timestamp, signal date, version, inputs digest, rank, issuer symbol and queue history. The EOD trade date is the observation cutoff, separate from later calculation time. A duplicate restores stored results. Conflicting inputs for a sealed date fail closed. The initial implementation hashes the whole DB and snapshot, so unrelated database changes can also require review.
- The job updates only open observations with genuine subsequent bars. Interrupted observations remain incomplete. Historical recommendations stay unchanged. The last 60 entries per day sequence feed the UI. Monitoring compares recent matured median, +7 frequency by rank, coverage, missingness and unique stocks, and changes in candidate count, momentum and participation against recent sessions. Historical reference cohorts use fixed nonoverlapping 20-session windows. Rolling list memory and confirmation runs are separate. Do not infer a calibrated probability.
- Preserve the existing publisher's market and status validation. Keep the last **complete** build active if a job fails. Retry transient errors up to three times. A mismatched date hides evidence, and stale snapshots remain labelled. If a session is missed, process the matching archived private inputs sequentially before resuming. Never fill an absent day with fabricated rows. Place an empty file named paused under the private state root to pause the scheduled hook.
- Private publication is atomic per artifact. Do not serve a half-written upstream market bundle. Keep prior versions of the full static directory and corresponding sealed batches. Rollback by pointing the private server back to the previous validated directory or using the standard non-quant build. No database rollback. There is no live release to undo.

## QA and resource measurements

15 automated tests passed, with a dependency deprecation warning. The existing Node validator checked 3,598 chart and scan histories and 777,946 archived records. Two identical post-export invocations recovered one sealed date. A 70-session real-input replay produced 700 picks. Of 500 matured, 498 checked paths agreed on high, low and terminal moves with NF-OSS within 0.0001 percentage point. Two interrupted observations remained incomplete. Replayed top-five continuation order matched the historical study every day. Future-label perturbation left the first fit unchanged. See [replay diagnostics](results/qa.json). The real-input replay supplied historical factors directly. The current full-snapshot adapter was tested separately on the saved export.

Set CHROME_BIN to Chromium and NODE_PATH to the existing test installation containing playwright-core. Run `node research/nf_quant/ui.cjs http://127.0.0.1:4189/`. Desktop 1440×940 and mobile 390×844 checked selection, chart, stock desk, tracking, sector drill-down, navigation, overflow, stale and missing responses with remote traffic disabled. Private screenshots stay under NORTHFLOW_REPLAY_DIR. baseline.cjs measured three fresh browser contexts on each local build. Median market mood ready was 1,111 ms for the original and 715 ms for the candidate. Local snapshot loading differs from the original's network fallback. This does not establish a production speedup. The final local browser pass opened the panel in 1.08 s desktop and 1.18 s mobile.

Research took approximately 17.3 CPU seconds for the study, including two sets of 55 monthly fits. The private day took 4.14 s wall time, a same-day restore about 0.45–0.68 s. Initial JSON was 14,179 bytes and a 60-session history test about 321 kB. Compressed initial JS changed from 160.57 to 160.82 kB. The lazy panel adds 4.37 kB JS plus about 1 kB CSS compressed. The local staging build contained 3,665 files and its largest asset was 7,676,023 bytes, within [Cloudflare's documented free static asset limits](https://developers.cloudflare.com/workers/platform/limits/) of 20,000 files and 25 MiB each. This is not an account quota or deployment check. Existing local compute and storage suffice for the measured workload. No incremental subscription, hosted inference or cloud resource was purchased.

**Next gate** • Confirm live session completeness, market-data distribution rights, permanent private state retention, robust dated corporate actions and taxonomy parity. Production promotion requires separate approval. No approved or validated automatic model replacement.
