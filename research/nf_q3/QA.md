# NF-Q3 evidence and capacity

**NOT YET.** No NF-Q3 scheduled run ID, protected deployment, signed-in read-back, live recovery or real supplemental provider response exists for this test. The public repository has write access but no verified private execution target, approved upstream evidence service, protected test hostname, scoped deployment credentials or verified rollback baseline. Actions policy inspection returned 403. Local Cloudflare login alone does not establish those permissions. See the [activation checklist](RUNBOOK.md).

## Hosted evidence from existing infrastructure only

Times are UTC, December 2026. These are legacy GitHub Actions logs. They establish what was already automated.

|Run|Start to finish|Observed result|
|---|---|---|
|[52389233205](https://github.com/atharvajamkhandi-max/NorthFlow/actions/runs/52389233205)|28 Dec 21:27:46 to 21:33:45|Scheduled ingestion. Fetched 3,600 raw rows at 21:28:43. Success.|
|[52390241602](https://github.com/atharvajamkhandi-max/NorthFlow/actions/runs/52390241602)|28 Dec from 21:33:47|Follow-on site export succeeded.|
|[52570360005](https://github.com/atharvajamkhandi-max/NorthFlow/actions/runs/52570360005)|29 Dec 17:03:23 to 17:09:23|Push-triggered ingestion. Fetched 3,608 raw rows at 17:04:22. Pipeline success at 17:06:20.|
|[52571489977](https://github.com/atharvajamkhandi-max/NorthFlow/actions/runs/52571489977)|29 Dec 17:09:25 to 17:11:34|Automatic export validated 3,602 stocks and charts and 777,946 ledger records.|
|[52636761106](https://github.com/atharvajamkhandi-max/NorthFlow/actions/runs/52636761106)|29 Dec 23:27:15 to 23:30:09|Scheduled duplicate guard skipped ingestion at 23:28:13.|

## Local evidence

* 45 focused tests passed in 24.92 seconds with one pytest dependency deprecation warning. Suites cover TV charts, canonical v3.2, watch performance, behaviour, early signals, cap range, NF-Quant, NF-OSS, Q2 and Q3. Q3 includes waiting, invalid inputs, calendar, thresholds, correction detection, interrupted builds, ordered recovery, private Git round-trip, damaged state, release failure and fast exit. Provider and publication fault tests use controlled local doubles.
* Replayed the archived, already parsed 29 December data against a disposable 28 December database. Ingestion took 87.34 seconds for 3,489 enabled records. Immediate rerun skipped with zero additions. Inspection found 192 BE/BZ records without either delivery value and 12 rounded-zero turnover records. No live source receipt was fabricated. This was a separate runner test from the parser and release tests.
* Checked archived sessions on 24, 28 and 29 December. Export checks included 3,602 symbols and charts, 2,961 caps, 305 watch opportunities, 178 daily scans and 777,946 archive entries. NF-Q2 was exercised in replay mode. No new training or production recommendation.
* TypeScript and Vite build passed, final Vite build 18.98 seconds. The main JS chunk exceeds the 500 kB warning threshold. Chromium with external requests blocked passed at 1,440 and 390 pixels. Final mood and panel times were 397/1,170 and 291/679 ms respectively on this computer. No hosted latency guarantee. Wrangler dry run packaged a 2.43 KiB Worker with ASSETS and version metadata. No upload.

To repeat the targeted suite with project dependencies installed, run from the repository root.

```sh
python -m pytest tests/test_tv_chart.py tests/test_canonical_v3_2_unification.py tests/test_watch_performance.py tests/test_behaviour.py tests/test_early.py tests/test_cap_range.py research/nf_quant research/nf_oss research/nf_q2 research/nf_q3 -q --tb=short
```

## Monthly planning estimate

No paid service was activated. Actual NF-Q3 hosted resource consumption has not been measured. Estimates assume 31 days, 22 successful closes, one full job per close and no expensive failures.

|Resource|Evidence and projection|
|---|---|
|GitHub Actions|372 polls, including 22 full jobs budgeted at 12 minutes each. At 1 minute per other poll, 614 Linux minutes. At 2 minutes, 964. Runner delays, recovery and competing projects affect capacity.|
|Artifacts and caches|No Actions artifact upload. Pip and npm dependency caches use account storage. Check actual usage against [GitHub allowances](https://docs.github.com/en/billing/concepts/product-billing/github-actions).|
|Private state|Rolling working set roughly 103.1 MB plus raw daily inputs, receipts, history and retained versions. Three example Q2 state sizes were 32,817, 44,541 and 55,928 bytes. Full rolling rewrites would represent about 2.27 GB/month before Git compression, plus new inputs and growth. Measure packed size, back up privately and arrange retention before [repository limits](https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits) become a constraint.|
|Worker and assets|3,665 files totaling 182,916,523 bytes. Largest file 7,639,791 bytes. Compare with [Cloudflare limits](https://developers.cloudflare.com/workers/platform/limits/). Expect 22 successful releases, status preflight and at least one protected verification per release. Normal user traffic and Access quotas are separate.|
|Transfer|About 4.02 GB/month for full-site uploads before asset reuse. About 2.27 GB/month for rolling restores at current size. Add code, source files, historical seed downloads, packages, read-back, retries and visitor traffic. No projection of unmeasured traffic as zero.|

A zero additional cost target depends on existing account usage, feed licensing, private storage growth and availability of a protected hostname. Check the first hosted month before guaranteeing capacity.
