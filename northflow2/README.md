# North Flow 2.0 preview

This is a separate React/TypeScript application. Classic remains authoritative. The app link and existing pipeline stay in place. The export reads the existing published SQLite, Parquet and CSV data. It does not modify models or upload raw databases. Generated JSON is public when deployed. Confirm redistribution permission before public release.

## Local development

From this folder with Python 3.11, the parent requirements and Node 24 installed:

    npm ci
    python publish.py
    npm run build
    node validate.mjs
    npx wrangler dev --local --port 8790

The preview uses static assets and one small Worker endpoint at /api/status. Charts download by stock on demand. EMA overlays use available chart closes. The scanner uses the existing daily quality scan and the current session cap source. No cap is inferred when missing. Sector moves are equal-weighted averages with valid returns. Recent IPOs use NSE listing dates and include transfers. Watchlists use browser storage. Export lists on Classic and import under Watchlist > Lists & alerts on the new origin. Alerts run on page load only.

## Deployment
Workers Free serves the frontend. Deploy UI changes with wrangler deploy after validating. The public main workflow builds snapshots after the NSE pipeline and retries at 00:05 and 08:05 IST Tuesday through Saturday. It only pushes validated exports to nf2-data. No Cloudflare token is required for data updates. Keep this on standard public runners. The client pins a revision for each session. The bundled snapshot is a labelled backup. Reload to refresh. Replay starts with the first indexed snapshot. Intra uses independent completed bars from CSV, archived examples or a rate-limited provider. Classic remains available for older sessions, additional studies, advanced models and administration.
