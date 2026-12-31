# NF-Q3 activation and recovery

## Approval boundary

The integration branch is for review. It cannot run the private schedule in the public upstream. No permission, billing, DNS, feed subscription or production change is part of this commit. Activation requires an authorized isolated target. Live publication requires a separate release decision.

## Prepare the isolated service

For the minimal **analysis** test, use the [bridge checklist](ACTIVATION.md) instead of the enhanced feed and database requirements in steps 1, 3 and 5 below. The Access, rollback and acceptance tests apply in both modes. Set NF_INPUT_MODE explicitly. Keep separate state branches in separate restricted repositories or explicitly migrate a reviewed checkpoint before changing modes.

### Enhanced mode only

Set NF_INPUT_MODE=enhanced. Leaving this variable blank in the hosted workflow selects analysis mode.

1. Confirm rights for unattended collection, processing, retention and delivery to authorized viewers. Connect an approved automatic provider to the [input contract](SOURCE.md). Test its original bytes, holiday behavior, revisions, master, actions and timestamps against the intake checks. Do not construct evidence from the file under test.
2. Use a restricted, trusted private repository with the reviewed integration revision on its default branch. Keep unrelated workflows off during provisioning. Restrict changes to trusted maintainers. Do not copy secrets from working directories. The Actions token must be allowed to write private-state. The job uses no personal GitHub access token. Protect the default branch separately and restrict environment access to it.
3. Seed from a verified checkpoint at a completed market close. Include the corresponding data/market_flow.db, chart_history, archived_closes.parquet, watch_history, classifications, indices, caps, listings and all other data dependencies in the private code checkout. The integrated example seed is 2026-12-29. Verify its actual maximum session before setting NF_SEED. Start with a separate orphan branch named private-state containing journal/.keep only, or restore an entire compatible verified state branch including its receipts, rolling database, source archives, versions, published and NF-Q2 directories. Never initialize a publication receipt by hand. A blank start records signals from the next session. Do not discard an existing ledger to reseed.
4. Prepare a dedicated Cloudflare account or restricted test scope, Worker northflow-q3-private and protected hostname. Keep workers.dev and preview URLs disabled. Require Access on the entire hostname including assets, with a service token for read-back. Verify anonymous requests cannot read any assets. Configure the route outside the bundle. Verify it survives deployment. Use a known-good private baseline with /api/close-status returning the Worker version and dated session, and verify rollback is available. This is a prerequisite even for the first test release.
5. Set repository variables NF_SEED, NF_FEED_BASE (HTTPS), optional NF_BHAV_BASE, NF_SPECIAL_CLOSES (JSON mapping official special dates to IST HH:MM), NF_SITE (protected HTTPS origin only), NF_BASELINE_VERSION (verified UUID). Update calendar.py before any exchange amendment or new unsupported year. Set NF_FEED_AUTHORIZED=yes only after verifying rights.
6. Configure the northflow-isolated environment with NF_PRIVATE_ACCOUNT, NF_PRIVATE_DEPLOY (least privilege for the test Worker), NF_ACCESS_ID and NF_ACCESS_SECRET. Supply NF_FEED_TOKEN if required. Use no external AI secrets. Ensure unattended jobs and the expected runner budget are permitted. Require no daily environment review after activation. Enable the reviewed scheduled workflow and set repository variable NF_Q3_MODE to authorized-private last, only with approval.

## Hosted acceptance test still required

* Wait for a real schedule event. Preserve event ID, revision, UTC start and completion, stage logs, expected date, source receipt hashes and private commit IDs. Exclude tokens and raw inputs from shared evidence.
* Verify the feed, validated row counts, prior and new DB dates, archived charts and watch checks. For analysis mode verify the pinned export and source revisions, aggregate coverage and absence of signals. For enhanced mode also verify model ranks, original signal records and subsequent marks. Use at least two sessions for outcome updates. Verify the protected website, version ID, three asset hashes, UI and negative anonymous access test.
* Capture the next scheduled no-op. It should skip the engine checkout, installation, calculation and deployment. Verify the private branch remains unchanged.
* On an isolated test copy only, temporarily deny the publication step its test deployment credential. Verify the failed stage and intact previous site. Restore the credential and verify recovery from the sealed date with identical signals and no duplicates. Also exercise a missing session and delayed input. Verify read-back failure handling and the previous known version before relying on rollback.
* Record actual Actions minutes, storage growth, network bytes and Worker requests. Check [GitHub scheduling constraints](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) and compare with [QA](QA.md). No production cutover on partial success.

## Operation and rollback

The journal in private-state records expected, session, latestAvailable, checked, updated, retries, acquisition, validation, database, analytics, history, build, publication, failure, sealed, published, model, version and lastSuccess. Inspect Actions for errors before the first journal write or during storage outages. A scheduled retry continues from the last durable checkpoint. Preserve all branches and receipts during incidents.

For a rollback, clear NF_Q3_MODE, wait for any active writer to finish, and verify which version actually serves the private hostname. From northflow2 in the approved account, use the previous verified version with `npx wrangler rollback <uuid> --config private.jsonc --message "Restore verified close"`. Check status, session, access restrictions and asset hashes. Record the incident, reconcile the journal with the actual served version and keep original recommendation ledgers. Review provider corrections separately as described in SOURCE.md. Test the repaired revision in isolation before re-enabling. Back up private history before storage limits approach. Do not force-push the archive.

Production adoption would require choosing the approved private destination, validating the corresponding account, seed and route, then switching to a single writer. The existing public workflows and live site remain unchanged. Do not point this release at the public preview or expose restricted files.
