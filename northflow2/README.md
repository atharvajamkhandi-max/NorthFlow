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

Use only a verified Workers Free account with no paid products. Never change the Streamlit DNS or deployment. First deploy the validated build using wrangler deploy on the separate workers.dev preview. Configure a single-account Workers Scripts Edit token and account ID in GitHub Actions secrets CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID. Set the repository variable NORTHFLOW2_FREE_VERIFIED to true only after checking the account plan, free CI allowance and public distribution permissions. The separate preview workflow follows successful scheduled data workflows or a manual dispatch. Disable it before any billing changes. A failed validation prevents deployment. GitHub schedules can be delayed. No database service, container, paid storage, or custom domain is required.

## Parity checklist

Preview includes daily chart browsing, index strip, stock filters, day/20-day returns, pattern filters, sector browsing, local watchlists and closing alerts. Use Classic for historical session replay, advanced studies, intraday, advanced scan formulas, full research reports, exports and administration. Do not retire Classic until these are ported, model outputs compared and user data transferred.

Preview now includes browser-local numeric rule sets, industry intelligence, rotation radar and map, setup tracking, performance summaries and data health. Live preview https://northflow-v2-preview.northflow-60f76d.workers.dev/ requires republishing for each session until the workflow is configured.
