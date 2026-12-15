# NorthFlow — Complete A-to-Z Master Project Specification & Codex Handover

**Project:** NORTHFLOW — Indian Market Intelligence Terminal  
**Repository:** `https://github.com/atharvajamkhandi-max/NorthFlow.git` (branch `main`)  
**Workspace Path:** `C:\Users\athar\.gemini\antigravity\scratch\industry-money-flow`  
**Production Model Version:** `MODEL_V3.2_FROZEN` (Active & Frozen)  
**Shadow Models:** `EARLY_RADAR_V1_FROZEN`, `MODEL_V3_2_CONDITIONAL_SHADOW`  
**Charting Engine:** TradingView Lightweight Charts™ `v5.4.0` (vendored standalone IIFE) + Plotly `>=5.18.0`  
**Frontend / Runtime:** Python `3.10`, Streamlit `>=1.30.0` (tested on `1.61.1`), SQLite (`market_flow.db`, `decision_ledger.db`)

---

## 1. System Overview & End-to-End Data Flow

```text
[NSE Archives CDN: sec_bhavdata_full_{DDMMYYYY}.csv]  (Strategy 1 - Cloud Safe)
             │ (fallbacks: nselib bhav_copy_with_delivery -> bhav_copy_equities)
             ▼
[providers/nse_provider.py :: NSEProvider]
             │
             ▼
[pipeline/update_market_data.py :: MarketDataUpdater]  ──▶ daily_prices + market_benchmark (NIFTY SMALLCAP 250)
             │
             ▼
[pipeline/daily_runner.py :: DailyPipelineRunner]      (Auto-detects completed trading day & catches up missed days)
   ├── analytics/stock_metrics.py      :: StockMetricsCalculator      ──▶ stock_metrics
   ├── analytics/industry_metrics.py   :: IndustryMetricsCalculator   ──▶ industry_metrics
   ├── analytics/scoring.py            :: MoneyFlowScorer             ──▶ industry_metrics.score_today + stock_metrics.leadership_score
   ├── analytics/rotation.py           :: RotationDetector            ──▶ industry_metrics.status
   └── pipeline/ipo_classifier.py      :: classify_new_ipos           ──▶ auto-tags newly listed symbols
             │
             ▼
[.github/workflows/bhavcopy_pipeline.yml]
   ├── Trim daily_prices / stock_metrics / industry_metrics to latest 35 trading sessions + VACUUM
   ├── Run pytest tests/test_canonical_v3_2_unification.py
   └── Commit & push data/market_flow.db [skip ci] ──▶ Streamlit Community Cloud auto-deploys
```

---

## 2. Node-by-Node & File-by-File Architecture

### Node A: Entrypoint & Configuration (`app.py`, `config/`, `.streamlit/`)
| File | Key Symbols & Responsibilities |
| :--- | :--- |
| `app.py` (116L) | `main()`: Calls `st.set_page_config`, `init_global_state()`, `apply_terminal_theme()`, checks `Database().get_existing_price_dates()`, renders sidebar (`render_northflow_sidebar_header`, `render_global_hierarchy_selector`, `render_trading_session_calendar`, `render_market_universe_selector`, `render_grouped_navigation`), routes all **13 pages**, and renders `render_northflow_trust_footer()`. |
| `.streamlit/config.toml` | Default dark base (`#000000`), emerald primary (`#10B981`), `headless = true`, `enableCORS = true`, `enableXsrfProtection = true`, `showErrorDetails = false`. |
| `config/settings.py` (173L) | Central paths (`DATABASE_PATH`, `INDUSTRY_OVERRIDES_PATH`, `SEED_CLASSIFICATIONS_PATH`, `CUSTOM_INDUSTRY_MAPPING_PATH`), `VALID_SERIES = ["EQ", "BE", "BZ", "SM", "ST", "SZ", "DR"]`, `BENCHMARK_INDEX = "NIFTY SMALLCAP 250"`, `MIN_STOCKS_FOR_RANKING = 5`, V1 weights (`SCORE_WEIGHTS`, `STOCK_LEADERSHIP_WEIGHTS`, `ROTATION_THRESHOLDS`), `MARKET_REGIME_CONFIG`, V2 weights (`MONEY_FLOW_V2_WEIGHTS`, `FLOW_STATE_V2_CONFIG`, `FLOW_CONFIRMATION_CONFIG`), `TIMEZONE = "Asia/Kolkata"`. |
| `config/model_v3_2_frozen.py` (78L) | **IMMUTABLE (SHA-256 pinned in CI).** Defines `MODEL_V3_2_FINGERPRINT` (Rank IC `0.1140`, HAC t-stat `8.42`, 5 walk-forward splits, 20D embargo), `FROZEN_INDUSTRY_FACTOR_WEIGHTS` (`breadth_50: 0.30, rs_20d: 0.25, breadth_20: 0.25, volume_strength: 0.20`), `FROZEN_STOCK_LEADERSHIP_WEIGHTS`, `FROZEN_PROBABILISTIC_PARAMS` (`Student-t`, `df=5`), `FROZEN_REGIME_MULTIPLIERS` (`1.25` to `0.70`). |
| `config/early_radar_v1_frozen.py` (60L) | Frozen spec `EARLY_RADAR_V1_FROZEN` for 5D early pre-breakout probability (`PRE_BREAKOUT >= 75`, `EARLY >= 65`, `WATCH >= 55`). |
| `config/model_v3_2_conditional_shadow.py` (61L) | `MODEL_V3_2_CONDITIONAL_SHADOW_FINGERPRINT` + `evaluate_conditional_eligibility()` (industry >= `55.0`, market breadth >= `40.0`, vol_ratio <= `1.50`). |

### Node B: Database Layer (`database/`, `data/`)
| File | Key Symbols & Responsibilities |
| :--- | :--- |
| `database/schema.py` (223L) | DDL definitions (`ALL_TABLE_DDLS`, `INDEXES`) for `stocks`, `daily_prices`, `market_benchmark`, `stock_metrics`, `industry_metrics`, `pipeline_logs`, `custom_industry_classification`. |
| `database/db.py` (377L) | `Database`: SQLite manager (`WAL` mode, `SQLITE_TIMEOUT=30.0`, `foreign_keys=ON`). Key methods: `get_connection()`, `initialize_schema()`, `insert_or_replace_df()`, `insert_or_ignore_df()`, `log_pipeline_event()`, `get_existing_price_dates()`, `get_existing_benchmark_dates()`, `get_active_stocks()`. |

#### Exact Tables in `data/market_flow.db` (~53.9 MB on GitHub, rolling 35–37 trading sessions)
- **`daily_prices`** (~124,056 rows): `date, symbol, series, open, high, low, close, previous_close, volume, turnover, delivery_quantity, delivery_percentage`
- **`stock_metrics`** (~124,056 rows): `date, symbol, close, return_1d, return_5d, return_20d, ema20, ema50, ema200, volume, avg_volume_20d, volume_ratio, rs_5d, rs_20d, is_breakout_20d, above_20ema, above_50ema, above_200ema, dist_ema20, dist_ema50, leadership_score, turnover, avg_turnover_20d, turnover_ratio, turnover_quality, high_proximity, trend_stack`
- **`industry_metrics`** (~13,333 rows): `date, industry, basic_industry, stock_count, avg_return_1d, median_return_1d, avg_return_5d, median_return_5d, avg_return_20d, median_return_20d, industry_rs_5d, industry_rs_20d, avg_volume_ratio, positive_breadth, ema20_breadth, ema50_breadth, ema200_breadth, breakout_count, breakout_percentage, avg_delivery_percentage, score_today, score_1d_ago, score_3d_ago, score_5d_ago, score_change_1d, score_change_3d, score_change_5d, status, is_low_sample, score_v2, reliability_score, reliability_label, score_v2_change_1d..5d, price_score, breadth_score, volume_score, trend_score, breakout_score, delivery_score, dir_vol_model_a/b/c, flow_confirmation, flow_state_v2, conflict_flags, fwd_return_5d/10d/20d`
- **`stocks`** (3,363 rows): `symbol, company_name, isin, series, industry, basic_industry, active, last_updated, macro_sector, sme_status`
- **`stock_classification_master_v3`** (3,363 rows — **Source of Truth**): `symbol, company_name, isin, sector, sector_id, industry, industry_id, industry_exposure_weight, sector_exposure_weight, classification_confidence, classification_source, classification_rationale, primary_business, business_description, effective_from, effective_to, last_verified, market_cap, index_membership`
- **`stock_industry_exposure_v3`** (3,064 rows): `symbol, industry, sector, exposure_weight, evidence_source, evidence_date, confidence, rationale`
- **`company_multi_industry_classification`** (3,541 rows): `id, symbol, company_name, macro_sector, niche_subsector, business_segment, segment_tag, is_core_revenue, segment_description`
- **`custom_industry_classification`** (21 rows): `symbol, custom_industry, custom_segment, classification_source, confidence, notes, updated_at`
- **`market_benchmark`** (~534 rows, 2024–present): `date, index_name, open, high, low, close, volume, turnover, return_1d, return_5d, return_20d`
- **`pipeline_logs`** (~223 rows): `id, timestamp, stage, trade_date, status, records_processed, message`

#### Exact Tables in `data/decision_ledger.db` (101.5 MB)
- **`dim_entities`** (4,014 rows): `entity_key, entity_type, entity_id, entity_name, parent_industry, parent_sector`
- **`dim_model_versions`** (1 row): `model_key, version_name`
- **`fact_historical_decisions`** (777,946 rows): `trade_date, entity_key, model_key, score, rating_action, flow_state, early_radar_score, alert_level, prob_1d, prob_3d, prob_5d, expected_lead_days, breadth_50, confidence_score, risk_score, regime_label, close_price, row_hash`

### Node C: Data Providers & Ingestion Pipeline (`providers/`, `pipeline/`, `scripts/`)
| File | Key Symbols & Responsibilities |
| :--- | :--- |
| `providers/nse_provider.py` (431L) | `NSEProvider`: Strategy 1 `_fetch_bhavcopy_direct_cdn()` (`https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{DDMMYYYY}.csv`, zero cookies required), Strategy 2 `nselib.capital_market.bhav_copy_with_delivery()`, Strategy 3 `bhav_copy_equities()`. Also `get_index_data()`, `get_trading_days()`, `get_trading_holidays()`, `get_security_universe()`. |
| `pipeline/update_market_data.py` (128L) | `MarketDataUpdater`: `ingest_single_date()`, `sync_benchmark_data()`, `backfill_historical_data()` (idempotent). |
| `pipeline/daily_runner.py` (296L) | `DailyPipelineRunner`: `get_ist_now()`, `get_latest_completed_trading_day()` (prevents midnight runner drift if triggered before 16:30 IST), `run_checkpoint()` (auto-catches up any missing trading days between DB `MAX(date)` and latest completed trading day, runs analytics, runs `classify_new_ipos`, logs to `pipeline_logs`). |
| `scripts/daily_update.py` (97L) | CLI entrypoint (`--date`, `--checkpoint`, `--force`), exports `NEW_DATA`, `TRADE_DATE`, `PIPELINE_STATUS` to `GITHUB_OUTPUT`, runs `VACUUM` + auto git push if local. |
| `pipeline/update_classification.py` (248L) | `ClassificationUpdater`: 4-tier classification merge (`industry_overrides.csv` -> `seed_classifications.json` -> NSE universe -> fallback). |
| `pipeline/custom_classification.py` (157L) | `CustomClassificationResolver`: syncs Layer 2 custom segments (`data/custom_industry_mapping.csv`). |
| `pipeline/ipo_classifier.py` (246L) | `classify_new_ipos(conn)`: keyword-based auto-classifier for newly listed IPO symbols. (Note: file begins with UTF-8 BOM `\ufeff`). |
| `pipeline/prospective_radar_runner.py` (100L) | `generate_daily_prospective_snapshot()` with SHA-256 audit logging. |
| `pipeline/record_daily_decisions.py` (154L) | `record_daily_decisions_for_date()`: appends immutable rows to `decision_ledger.db`. |
| `pipeline/historical_365d_expansion.py`, `historical_data_auditor.py`, `scheduler.py` | Historical expansion, quality auditing, Windows Task Scheduler helper (legacy/optional). |

### Node D: Quantitative Analytics & Storage (`analytics/`, `storage/`, `quant_lab/`)
| File | Key Symbols & Responsibilities |
| :--- | :--- |
| `analytics/canonical_v3_2_service.py` (369L) | **Single Source of Truth for Production UI.** `get_model_fingerprint()`, `get_canonical_hierarchy_quant_scores()`, `get_canonical_industry_quant_score()`, `get_canonical_sector_quant_score()`, `get_canonical_stock_quant_score()`. Enforces `N >= 5` primary breadth rule (`ELIGIBLE_PRIMARY` vs `INSUFFICIENT_BREADTH`). Note: when `macro_sector` is selected, queries `stock_classification_master_v3`. |
| `analytics/stock_metrics.py` (173L) | `StockMetricsCalculator`: returns (1D/5D/20D), EMA 20/50/200, volume/turnover ratios, 20D high proximity, trend stack, RS vs NIFTY Smallcap 250, 20D breakout flag. |
| `analytics/industry_metrics.py` (128L) | `IndustryMetricsCalculator`: aggregates stock metrics into `industry_metrics`. |
| `analytics/scoring.py` (190L) | `MoneyFlowScorer`: cross-sectional 0–100 industry Money Flow Score (`score_today`) + stock `leadership_score`. |
| `analytics/scoring_v2.py` (435L) | `MoneyFlowScorerV2`: decomposed 6-factor V2 model (`price`, `breadth`, `directional_volume`, `trend`, `breakout`, `delivery`) + divergence/conflict detection. |
| `analytics/rotation.py` (141L) | `RotationDetector`: assigns rotation states (`STRONG`, `STRENGTHENING`, `EMERGING`, `WEAKENING`, `EXHAUSTION`, `WEAK`, `NEUTRAL`). |
| `analytics/market_regime.py` (220L) | `MarketRegimeAnalyzer`: classifies macro market regime (`BULLISH`, `BULLISH_NARROW`, `ROTATION`, `BEARISH`, `SIDEWAYS`). |
| `analytics/market_cap_service.py` (235L) | `MarketCapService`, `get_market_cap_service()`: authoritative market-cap & source provenance tiering. |
| `analytics/backtesting.py` (119L) | `MoneyFlowBacktester`: evaluates quintile forward returns. |
| `storage/decision_ledger.py` (308L), `decision_ledger_query_service.py` (179L), `canonical_forecast_service.py` (174L), `dynamic_retention_service.py` (77L) | Immutable star-schema historical decision ledger (`decision_ledger.db`), read-only timeline queries, canonical forecast projection, and dynamic trading window queries. |
| `quant_lab/` | Offline research toolkit (`data/`, `features/`, `emergence/`, `experiments/`). |

### Node E: Every UI Page & Component (`dashboard/`, `dashboard/components/`)

#### Sidebar & Shared Shell
1. **Brand Header & Footer** (`dashboard/components/branding.py`): `render_northflow_sidebar_header()`, `render_northflow_trust_footer()` (includes TradingView Lightweight Charts™ link).
2. **Global Hierarchy Lens** (`dashboard/components/global_state.py`): `Major Industry` (default, `industry`), `Macro Sector` (`macro_sector`), `Specialization Subsector` (`basic_industry`).
3. **Trading Session Calendar** (`dashboard/components/trading_calendar.py`): `get_available_nse_sessions_cached()` (`ttl=15`), `render_trading_session_calendar()`, `First / Prev / Next / Latest` quick navigation buttons, and auto-advancement when a newer session date arrives (`_last_seen_latest_session`).
4. **Market Universe Selector** (`dashboard/components/universe_service.py`): Point-in-time presets (`All Equities (Universal)` 3,028, `Exclude SME Platform`, `Market Cap >= Rs 100 Cr` up to `>= Rs 50,000 Cr` Mega-Cap 440, plus custom sliders).
5. **Grouped Navigation Rail** (`dashboard/components/navigation.py` — 5 groups, **13 pages**):
   - **COMMAND:**
     1. `📈 Market Overview` (`dashboard/overview.py`) — Macro Regime hero panel, Industry Position vs Stock Recommender mode toggle, analytical card grid, 1-click constituent drilldown.
     2. `🕯️ Chart Terminal` (`dashboard/chart_terminal.py`) — Full-page TradingView Lightweight Charts™ v5.4.0 terminal: universe search, Top 20D Breakouts / Top 20D RS presets, custom Entry/Stop-Loss/Target price-line plotter with live R:R, `Local DB (~35D)` / `3M` / `6M` / `1Y` / `2Y` timeframes, EMA 20/50/200, Volume, NIFTY Smallcap 250 normalized alpha comparison, and last 20 NSE bhavcopy/delivery rows.
     3. `🎯 Quality Picks & Trade Tracker` (`dashboard/components/picks_tracker_service.py`) — Pre-breakout VCP / 20-EMA demand confluence / Pre-breakout coil setups across Daily (1–3D), Weekly (1–2W), Monthly (1–3M), Long-Term (6–12M), plus **Trade Lifecycle & Accuracy Ledger**, each with interactive TradingView charts showing Buy Zone, Stop-Loss, Target 1, Target 2, and Entry Date arrow markers.
     4. `🎯 Industry Intelligence` (`dashboard/phase13_intelligence_terminal.py`) — Executive cockpit, cascading Sector -> Industry -> Subsector filters, rotation wheel, 4-quadrant matrix, accumulation gauge, and return bell curve (`dashboard/components/charts.py`).
   - **MARKET:**
     5. `🌊 Industry Flow` (`dashboard/industry_flow.py`) — Breadth-filtered cross-sectional ranking (Cards/Table) + 1-click constituent stocks drilldown.
     6. `🔄 Rotation Map` (`dashboard/rotation.py`) — 4-quadrant rotation scatter plot.
   - **DISCOVERY:**
     7. `📡 Early Sector Radar (Shadow)` (`dashboard/components/early_radar_shadow_service.py`) — `EARLY_RADAR_V1_FROZEN` pre-breakout probability signals.
     8. `🚀 Emerging Rotations` (`dashboard/emerging.py`) — Early capital acceleration spikes.
     9. `🏭 Industries Explorer` (`dashboard/industries_explorer.py` + `dashboard/industry_detail.py`) — Sector directory, deep-dive V2 6-factor breakdown, Plotly history/RS/volume charts, constituent table, and expandable TradingView constituent candlestick inspector.
     10. `⚡ Stock Screener` (`dashboard/stock_screener.py`) — Multi-factor stock filtering (Sector, Hierarchy, Action, Min Score, Trend Alignment, Search) + expandable TradingView Chart Inspector.
   - **RESEARCH:**
     11. `🔮 Live Forward Validation (Shadow)` (`dashboard/live_forward_validation_ui.py`) — Out-of-sample shadow scorecard & forward accountability (`research/live_forward/`, `research/v63/`).
     12. `🧠 Historical Decision Memory` (`dashboard/decision_memory.py`) — Read-only point-in-time historical decision audit & timelines powered by `decision_ledger.db`.
   - **SYSTEM:**
     13. `🛡️ Data Health` (`dashboard/data_quality.py`) — DB freshness, date coverage, pipeline checkpoint logs.
     14. `⚙️ Settings & Methodology` (`dashboard/settings_view.py`) — Model architecture & frozen governance specs.
     *(Note: `dashboard/backtest_view.py` also exists as a standalone helper module).*
6. **Charting Components & Theme**:
   - `dashboard/components/tv_chart.py` (876L): Vendored TradingView Lightweight Charts™ v5.4.0 component (`render_tv_candlestick_chart`, `render_tv_stock_inspector`, `load_stock_chart_data`, `load_benchmark_series`). Uses `st.iframe` with fallback to `st.components.v1.html`.
   - `dashboard/components/charts.py` (458L): Plotly visualizations.
   - `dashboard/components/theme.py`: Dual `dark` (`#000000`) / `light` (`#F6F8FB`) institutional theme system.
   - `dashboard/components/analytical_card.py`, `topbar.py`, `header.py`, `metric_strip.py`, `status_badge.py`, `v3_intelligence_loader.py`.

---

## 3. GitHub Actions CI/CD Workflows (`.github/workflows/`)

1. **`.github/workflows/bhavcopy_pipeline.yml`** ("Scheduled NSE Bhavcopy Pipeline"):
   - **Triggers:** Staggered weekday crons at off-peak minutes (`17/47` from `13:17 UTC` / `18:47 IST` to `16:47 UTC` / `22:17 IST`, `Mon–Fri`) + manual `workflow_dispatch` (`trade_date`, `force`).
   - **Steps:** Checkout (`fetch-depth: 0`) -> Python 3.10 + pip install -> Pre-run DB state -> `python scripts/daily_update.py` -> Conditional (`NEW_DATA == 'true' || force == 'true'`) trim to 35 trading sessions + `VACUUM` + size < 95 MB check -> `python -m pytest tests/test_canonical_v3_2_unification.py -q --tb=short` -> Commit & push `data/market_flow.db` with `[skip ci]`.
2. **`.github/workflows/ci.yml`** ("NorthFlow CI Release Gates"):
   - Runs on pushes without `[skip ci]` and PRs to `main`/`master`.
   - **Gate 1:** Regex secret scan.
   - **Gate 2:** SHA-256 hash verification of the 5 frozen files.
   - **Gate 3:** Pytest regression suite (`tests/ research/v73_filter_consistency/ research/classification_audit/tests/`).
   - **Gate 4:** Application smoke & invariant checks (`u_all['count'] == 3028`, `u_50k['count'] == 440`).

---

## 4. Historical Bugs Resolved & Critical Operational Gotchas

1. **Two-Table Classification Split (`INOXINDIA` bug):** Updating `stock_classification_master_v3` alone left `stocks.macro_sector` stale. Always update **both** tables.
2. **New Industry Name Desync (`NEEDS_MANUAL_REVIEW` bug):** Introducing an arbitrary industry name in `stock_classification_master_v3` without syncing `stocks` caused `test_canonical_industry_and_intelligence_exact_match` to fail (`376 != 377`).
3. **Midnight Queue Drift:** GitHub Actions public runner queues frequently delay runs by 2–16 hours past midnight IST. `DailyPipelineRunner.get_latest_completed_trading_day()` targets the previous completed session when invoked before `16:30 IST`, and loops chronologically to backfill any missed days.
4. **Empty DB Commit Churn:** Running `VACUUM` when `0` new rows were ingested previously dirtied SQLite headers and triggered false `chore(data)` commits. `daily_update.py` now gates trim/vacuum/tests/commit behind `NEW_DATA=true`.
5. **Streamlit Session Pinning & Cloud Caching:** `trading_calendar.py` uses `ttl=15` and tracks `_last_seen_latest_session` so browsers advance automatically when a new trading session arrives. If Streamlit Cloud doesn't restart after a push, use **Manage app -> Reboot app**.
6. **GitHub Push / Git LFS:** Git LFS is disabled. Keep `market_flow.db` trimmed to 35 trading days (~53–56 MB). On Windows, if Schannel fails OCSP (`CERT_TRUST_REVOCATION_STATUS_UNKNOWN`), push via `git -c http.sslBackend=openssl push origin main`.
7. **Known Pre-Existing Test Quirks (Do Not Regress New Features Against These Unknowingly):**
   - `tests/test_daily_pipeline_schedule.py::test_scenario_1_5pm_available_then_subsequent_skipped` fails because explicit `--date` passes bypass the `max_db_date_str` idempotency branch in `daily_runner.py`.
   - `research/classification_audit/tests/test_phase71_classification_audit.py::TestDatabaseQuality::test_stocks_and_v3_row_count_match` fails (`3363` vs `3028` active).
