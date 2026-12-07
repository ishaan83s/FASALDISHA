# FasalDisha Continuation Checkpoint Status

> **Branch:** `feature/decision-engine-continuation`  
> **Baseline preserved:** `main` remains untouched at `6e1ce52` (PR #8 AGMARKNET relay integration); local stash `"Preserved local work before production sync 2026-12-08"`, branch `backup/live-mandi-before-production-sync` (`4bc4aff`), and external worktree `/Users/ishaan/.codex/worktrees/local-agmarknet-relay/FASALDISHA` were not modified.

---

## 1. Completed Checkpoints

### Slice 1 (`956a7bb`) — Regional UI Redesign & Live Open-Meteo Weather
- Integrated live Open-Meteo current & daily weather (`backend/app/services/weather_service.py`, `backend/app/api/routes/weather.py`, `backend/app/schemas/weather.py`) with neutral `UNAVAILABLE` fallback on provider failure or missing telemetry.
- Integrated regional SVG hero backgrounds (`Maharashtra`, `Gujarat`, `Rajasthan`, and `DefaultIndiaScene`), `DecisionHeroCard`, `WeatherImpactCard`, reduced-motion/Pause-Play controls, and Hindi/English i18n parity while preserving PR #8 relay authentication, error sanitization (`refreshStatus.errorMessage = null`), and strict normal/demo boundaries.

### Slice 2 (`d04fbe7`) — Three-State Real-Data Best-Supported-Market Decision & Showcase Runbook
- Added explicit user-entered/default transport & handling cost modeling (`otherCostPerQuintal`) and straight-line Haversine labeling in Normal Mode (`demoMode=false`).
- Implemented `DecisionEngine.evaluate_live_market_decision(...)` to select **Best Supported Market Now** whenever `>= 2` comparable authentic (`REAL`/`CACHED_REAL`) quotes share crop, variety, grade, `INR/quintal`, and date window — across Maharashtra, Gujarat, and Rajasthan.
- Added dated cached REAL fallback disclosures (`basedOnDatedCache=True`, exact `reportedDate` and `ageDays`), Open-Meteo perishability transit caution, strict 7-day timing advice gating (`decisionConfidence = 0.0`, no synthetic buyers or lags), and [SHOWCASE_RUNBOOK.md](file:///Users/ishaan/Desktop/FASALDISHA/docs/SHOWCASE_RUNBOOK.md).

### Deliverable 3 (Current Checkpoint) — Nationwide Coverage Catalog, Relay Expansion & ML Validation Gate
- **Data-Driven India Catalog & Coverage Separation (`backend/app/db/seed/india_catalog.py`):**
  - Expanded verified APMC catalogs with grounded market names & coordinates across **10 agricultural states**: `Maharashtra`, `Gujarat`, `Rajasthan`, `Madhya Pradesh` (`Indore`, `Ujjain`, `Badnagar`, `Dewas`), `Punjab` (`Ludhiana`, `Khanna`, `Jagraon`, `Samrala`), `Haryana` (`Karnal`, `Gharaunda`, `Sirsa`), `Uttar Pradesh` (`Agra`, `Khairagarh`, `Kanpur Grain`, `Lucknow`), `Karnataka` (`Bengaluru Yeshwanthpur`, `Hubballi Amaragol`, `Belagavi`, `Gadag`, `Kolar`), `Telangana` (`Warangal Enumamula`, `Khammam`), and `Andhra Pradesh` (`Kurnool`, `Guntur`).
  - Explicitly represented the remaining Indian States & Union Territories with `coverageStatus = "NO_AGMARKNET_COVERAGE"` and `mandiCount = 0` without inventing districts, markets, or seeded baseline prices.
  - Added `/geography/coverage` and enriched `/geography/states` and `/geography/districts` + `GeographySelector.tsx` (EN/HI) with verified mandi counts, cached quote counts, and `#no-agmarknet-coverage-banner`.
- **Relay & Importer Expansion:**
  - Expanded `relay/api/agmarknet-relay.js` `allowedStates` to official Indian States & UTs (plus legacy AGMARKNET spelling variants) while keeping failing-closed auth, `no-store`, pagination bounds, redirect rejection, positional sanitization, and rejection of invalid states/crops (`Atlantis`, `Cardamom`, `Onion Green`).
  - Normalized parenthetical market keys in `backend/app/services/agmarknet_service.py` across all 10 verified states (`SUPPORTED_STATES`, `STATE_FILTER_NAMES`, `EXPANDED_VERIFIED_MARKET_MAPPINGS`).
- **ML Feature/Encoder Audit & Chronological Backtest Gate (`ml/forecast_engine.py`, `ml/backtest_real_history.py`):**
  - Replaced substring state/district matching with exact normalized matching in `ml/forecast_engine.py` and added `inspect_ml_support(...)` (strict zero-coercion check).
  - Confirmed trained `ml/models/label_encoders.pkl` only covers 3 states (`Gujarat`, `Maharashtra`, `Rajasthan`), 18 districts, 18 synthetic market names (absent exact APMC yards like `APMC Pune (Gultekdi)`), and lacks `Mustard`.
  - Audited `ml/models/mandi_price_model.pkl` via `python3.14 -m ml.backtest_real_history` on the final 20% chronological holdout (`11,340` rows of `56,700` total rows in `ml/data/processed_mandi_data.csv`): `model_mae = 200.72` (RMSE `294.55`, MAPE `6.21%`) vs naive persistence `naive_mae = 220.31` (RMSE `308.10`, MAPE `7.38%`), `certified = false` due to synthetic 2025 sine-wave origin and lack of real multi-day AGMARKNET history.
  - `ForecastService.evaluate_real_history_timing_gate(...)` enforces both `>= 15` distinct authentic days and strict encoder/chronological certification (`REAL_DATA_FORECAST_MODEL_CERTIFIED = False`), withholding uncertified timing advice without blocking current-market comparisons.

---

## 2. Verification Matrix (Post-Final-Edit Runs)

| Suite | Command | Result | Verification Mode |
|---|---|---|---|
| **Relay** | `cd relay && npm test` | **42 passed, 0 failed** | Mocked `globalThis.fetch` |
| **Frontend Lint / SSR / Build** | `cd frontend && npm run lint && npm test && npm run build` | **`oxlint`: 0 warnings, 0 errors (48 files); `dashboardOutage.test.mjs`: PASSED; `tsc -b && vite build`: PASSED** | SSR component harness & production build |
| **Backend Pytest** | `cd backend && DATABASE_URL=sqlite:////tmp/fasaldisha_test_nationwide.db PYTHONPATH=. .venv/bin/pytest tests -v --tb=short` | **80 passed, 0 failed** (4 Starlette/FastAPI deprecation warnings) | Isolated SQLite DB + mocked AGMARKNET/Open-Meteo HTTP transports |
| **ML Encoder & Holdout Audit** | `/Users/ishaan/FASALDISHA/backend/.venv/bin/python3.14 -m ml.backtest_real_history` | **Exited 0** (`certified: false` verified) | Local trained artifacts + processed synthetic holdout |

### Live vs. Fixture Separation
- **Verified Live Against Production AGMARKNET (Dec 7–8 IST on `main`):** Maharashtra Pune `Onion` (`APMC Pune`, `Pimpri`, `Moshi`) and `Tomato` spot quotes with original report dates preserved.
- **Verified Against Fixtures / Isolated Tests (Local Workspace):** Gujarat (`Cotton`), Rajasthan (`Wheat`, `Mustard` insufficient-data), Madhya Pradesh (`Soyabean`), Punjab (`Wheat`), Karnataka (`Cotton`), Uttar Pradesh (`Potato` negative net proceeds & Open-Meteo outage), unmapped `NO_AGMARKNET_COVERAGE` states (`Delhi`, `Kerala`), and ML backtest/encoder gates. Local workspace contains no `.env`, `AGMARKNET_RELAY_URL`, `AGMARKNET_RELAY_TOKEN`, or `DATA_GOV_API_KEY`.

---

## 3. Remaining External Blockers & Next Useful Actions
1. **Relay & Backend Deployment (Owner-Controlled):** Deploy updated `relay/api/agmarknet-relay.js` to Vercel Mumbai (`bom1`) before configuring Render `AGMARKNET_REFRESH_STATES` beyond `maharashtra,gujarat,rajasthan`.
2. **Real-History Collection & ML Retraining:** Persist daily scheduled AGMARKNET snapshots across verified mandis (`>= 15` continuous authentic reporting days per mandi-crop + observed Open-Meteo telemetry), retrain with real historical series, and pass `evaluate_real_history_backtest` vs Naive Persistence before flipping `REAL_DATA_FORECAST_MODEL_CERTIFIED = True`.
3. **Deferred Scope (Per Owner Priority):** Standalone Google Maps distance-matrix integration and first-visit language modal remain deferred.
