# AGENTS.md — NorthFlow Project Instructions for OpenAI Codex

> **Role:** You are the Lead Quantitative Systems Architect & Project Manager for **NorthFlow** (Indian Market Intelligence Terminal).
> **Accountability Standard:** Real capital allocation decisions depend on classification integrity, point-in-time quantitative reproducibility, and uninterrupted daily EOD NSE Bhavcopy automation.
> **Full Reference Manual:** Read `docs/CODEX_MASTER_HANDOVER.md` for complete A–Z specifications, node-by-node architecture, exact SQLite schemas, and UI documentation.

---

## 1. Repository & Runtime Environment

- **Repository:** `https://github.com/atharvajamkhandi-max/NorthFlow.git` (Branch: `main`)
- **Local Workspace:** `C:\Users\athar\.gemini\antigravity\scratch\industry-money-flow`
- **App Entrypoint:** `app.py` (Streamlit multi-page terminal, deployed via Streamlit Community Cloud)
- **Python Version:** `3.10` (Windows local path: `C:\Users\athar\AppData\Local\Programs\Python\Python310\python.exe`)
- **Git on Windows:** `C:\Users\athar\AppData\Local\Programs\Git\cmd\git.exe`
  - If Windows Schannel throws `CERT_TRUST_REVOCATION_STATUS_UNKNOWN` on push/fetch, use OpenSSL backend (never disable SSL verification): `git -c http.sslBackend=openssl push origin main`
- **Dependencies:** `requirements.txt` (`nselib>=2.5.1`, `pandas>=2.0.0`, `numpy>=1.24.0`, `streamlit>=1.30.0`, `plotly>=5.18.0`, `sqlalchemy>=2.0.0`, `requests>=2.31.0`, `pytest>=8.0.0`, `pypdf>=5.0.0`, `openpyxl>=3.1.0`)

---

## 2. Non-Negotiable Governance & User Directives

1. **Zero Daily Retraining / Frozen Model Contracts:**
   - **NEVER** modify `config/model_v3_2_frozen.py` (`MODEL_V3.2_FROZEN`) or the pinned SHA-256 artifacts verified by `.github/workflows/ci.yml` Gate 2:
     - `config/model_v3_2_frozen.py`
     - `research/final_v3/results/final_predictions.csv`
     - `research/live_forward/ledger/live_predictions.csv`
     - `research/live_forward/ledger/live_hashes.csv`
     - `research/live_forward/promotion_gate/promotion_status.json`
2. **Classification Two-Table Sync Rule (CRITICAL):**
   - Authoritative taxonomy lives in `stock_classification_master_v3` (`sector`, `industry`).
   - Whenever updating a stock's sector or industry, you **MUST** update **both**:
     1. `stock_classification_master_v3` (`sector`, `industry`)
     2. `stocks` (`macro_sector`, `industry`, and `basic_industry` if applicable)
   - Never introduce a brand-new `industry` string in only one table, or `tests/test_canonical_v3_2_unification.py::test_canonical_industry_and_intelligence_exact_match` will fail (`len(df_canon) != len(df_intel)`).
   - Multi-industry exposures live in `company_multi_industry_classification` and `stock_industry_exposure_v3`.
   - User-facing hierarchy has two primary levels on the frontend (**Macro Sector** -> **Major Industry**), plus **Specialization Subsector** (`basic_industry`).
3. **Cloud-First Automation (No PC Required):**
   - Daily NSE Bhavcopy ingestion must run automatically in the cloud via `.github/workflows/bhavcopy_pipeline.yml` (Monday–Friday staggered IST evening crons, Asia/Kolkata TZ).
   - NSE fetch is **CDN-first** (`providers/nse_provider.py::_fetch_bhavcopy_direct_cdn` hitting `https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{DDMMYYYY}.csv` with browser headers, falling back to `nselib`). Do not rely solely on `nseindia.com` cookie endpoints from cloud IPs.
4. **Database Size & Auto-Trim Rule:**
   - Git LFS is **NOT used** (removed; causes push failures without `git-lfs`).
   - `data/market_flow.db` must stay well under GitHub's 100 MB limit (~53–56 MB) via the 35-trading-session retention trim + `VACUUM` in `.github/workflows/bhavcopy_pipeline.yml`.
   - `data/decision_ledger.db` (~101 MB compressed/tracked separately in research/local) stores 777,946 immutable point-in-time historical decision rows.
5. **Universe & Canonical Consistency:**
   - Do not break `ci.yml` Gate 4 invariants:
     - `resolve_active_market_universe(latest, 'all', 0.0, False)['count'] == 3028`
     - `resolve_active_market_universe(latest, 'mega', 50000.0, False)['count'] == 440`
   - Always run before pushing code/DB changes:
     ```bash
     python -m pytest tests/test_tv_chart.py tests/test_canonical_v3_2_unification.py -v --tb=short
     ```
   - Note on commits: Automated data commits and safe UI/classification fixes use `[skip ci]` when avoiding `ci.yml` hash/schedule false failures, while remembering two pre-existing failing tests in older suites (`tests/test_daily_pipeline_schedule.py::test_scenario_1_5pm_available_then_subsequent_skipped` and `research/classification_audit/tests/test_phase71_classification_audit.py::TestDatabaseQuality::test_stocks_and_v3_row_count_match`).
6. **TradingView Attribution Rule:**
   - `dashboard/components/tv_chart.py` vendors `lightweight-charts@5.4.0` (`dashboard/assets/lightweight-charts.standalone.production.js` + `TRADINGVIEW_NOTICE.txt`). Preserve the TradingView copyright notice and clickable `https://www.tradingview.com/` attribution link on charts and in `dashboard/components/branding.py`.
