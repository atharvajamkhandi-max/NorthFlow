# NF-Q3 · private daily release

Start with the [bridge activation report](ACTIVATION.md). The default private workflow now consumes existing snapshots in **analysis mode**. The original full-input path below describes **enhanced mode** only.

**NOT YET demonstrated on hosted infrastructure.** The integration branch contains a scheduled job, HTTPS receiver, checks, daily adapter, publish gate and tests. No live job, account change, AI call, raw data publication or paid service was activated.

## What changed

The public application already has a [Bhavcopy workflow](../../.github/workflows/bhavcopy_pipeline.yml) and [site data exporter](../../.github/workflows/northflow2.yml). The former calls daily_update.py, DailyPipelineRunner and NSEProvider. The latter validates the application data, writes nf2-data and advances its pointer. Export success does not certify a Worker code deployment. Q2 still needed a prepared bundle.

The [private workflow](../../.github/workflows/nf-q3.yml) in enhanced mode runs the following path on its approved private default branch.

1. Check the calendar and journal with the standard library. Stop on a confirmed publication. The job has one writer, skips dependency installation on the cold path and fetches only a dated Bhavcopy until one is available.
2. [Acquire](control.py) the dated CSV and approved evidence, index and cap files over HTTPS. Check the raw date before the legacy parser assigns one, reject duplicate rows before deduplication, verify counts, hashes, series, identity and price continuity. See the [source contract](SOURCE.md). A 404, 204 or 425 stays pending. Other errors fail the run. Scheduled retries resume from the last sealed day. Exposed secrets and user-input URLs are absent from the public assets.
3. [Run](daily.py) the existing runner with the [verified provider](intake.py). Update the daily database, security master, confirmed classifications, listing dates, benchmark, indices and caps. Keep historic chart bars and archived closes before the existing 35-session trim. Preserve the rolling history needed by technical calculations. Write metrics for the new date. Reuse historical files and reread rolling windows where indicators require them. Existing aggregate and export routines still do some full-window work.
4. Refresh scan cache, forward watchlists, Second Strike, market and sector behaviour, radar and shadow signals. Preserve the contributor's saved and replayed watch results, voting, cap filters and technical setup comparisons. The two independent Evidence components now have distinct filenames. Legacy watch performance stays distinct from NF-Q2 close-based signals.
5. Run publish.py including the canonical v3.2 stock calculations, market mood, sector history, leadership, breadth, opportunities, IPO coverage, custom scan histories, charts, research, watch views and setup signals. Run the existing Q2 handoff and both Q1 ranking functions. Keep independent ranks, combined overlap, supporting and contradictory factors, first and repeated picks, strengthening, weakening and sector context. Only observations after the signal close count toward the next 20 sessions. The marks retain first touches for +5/7/10/15/20%, favorable and adverse excursions, closing change and maturity. Recovered dates without a verified publication receipt are labeled reconstructed. No refitting or historical study was repeated.
6. Validate each chronological recovery export. Never publish the missing intermediate dates as today's market. Build the latest quant-mode site, validate the complete directory and write the candidate digest. Push private sealed state before release. A failed build leaves the previous website in place. A failed publication can reuse sealed recommendations and rebuild the web output. New upstream input differing from sealed state requires investigation.
7. [Publish](release.py) a single Worker plus assets version with Wrangler. Check the Access-protected hostname, Cloudflare version ID and byte equality of market, recommendations and freshness files. Retry read-back after 3, 8, 16 and 32 seconds. Request the previous verified version if read-back repeatedly fails. Record publication and the version ID in the private branch only after verification. Git and Cloudflare are separate services. Check for a matching deployed version before retrying an unacknowledged release. A rejected rollback or indeterminate provider timeout needs incident review.
8. The dashboard shows the dated session, NF-Q2 version, Worker version time or local build time and expected-session delay. It derives waiting and delay from IST and a short calendar in the last good version. It cannot distinguish an upstream delay from a failed job. Detailed stages, retries and errors stay in the administrator journal. Do not treat preview data as live.

## Timetable

|IST|UTC cron, every day|
|---|---|
|16:00, 17:00, 18:00, 19:00, 20:00, 21:00, 23:00|30 10-14,15,17 * * *|
|16:30, 17:30, 18:30, 19:30|0 11-14 * * *|
|07:17 recovery|47 1 * * *|

The first qualifying poll is at least 30 minutes after the official close. Normal close is 15:30 IST. Weekends and [2026](https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf) and [2027](https://nsearchives.nseindia.com/content/circulars/CMTR78111.pdf) holidays resolve to the previous completed session. Special sessions require a verified close override. If a special close falls outside the polling window, the next scheduled check handles it. Unknown calendar years fail closed. Maintain amendments before they take effect. [GitHub scheduled events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) use the default branch and can be delayed or dropped. There is no exact-time guarantee. A missed run is caught by later polls. An independent alert for missing heartbeats is still advisable.

## Verification and release

Read the [runbook](RUNBOOK.md) and [test and cost report](QA.md). Research baseline 7a8bcee and main through 8028b2c are integrated. No change to the live public branch. Production activation requires separate approval after isolated hosted verification.
