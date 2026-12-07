> Current release preparation update (December 8 IST): authenticated Preview retrieval now imports 24 Maharashtra, 16 Gujarat and 11 Rajasthan quotes (see local sanitized report for authoritative counts). Pune Onion and Kota Wheat decisions passed the live CLI. Gujarat Cotton is correctly non-comparable; Ahmedabad Onion at explicit 300 km independently works with Vasana/Surat, including actual local UI verification. The showcase preset and 300 km control now expose that exact scenario. See SHOWCASE_RUNBOOK.md for current instructions; older checkpoint tables below describe historical verification boundaries. Production remains legacy c77071c; only the feature branch/Preview was pushed/deployed with owner approval. No production changes are authorized by this document.

# FasalDisha Continuation Checkpoint Status

> **Active Branch:** `feature/decision-engine-continuation`  
> **Critical Production Guard Preserved:** Production frontend & backend (`c77071c`), `main` (`6e1ce52`), standalone production Mumbai relay, `backup/live-mandi-before-production-sync` (`4bc4aff`), local stash `"Preserved local work before production sync 2026-12-08"`, and `/Users/ishaan/.codex/worktrees/local-agmarknet-relay/FASALDISHA` were **NOT modified**. No push, merge, deployment, or secret mutation was performed.

---

## 1. Status Separation Matrix (Implemented vs. Fixture-Tested vs. Live-Verified vs. Blocked)

| Capability | Status | Exact Evidence & Scope |
|---|---|---|
| **Production Display Baseline (`c77071c` / `6e1ce52`)** | **LIVE-VERIFIED (Prior Only)** | On Dec 7–8 IST on production `main`, AGMARKNET refresh ingested Dec 7 Onion & Tomato quotes (`APMC Pune`, `Pimpri`, `Moshi`) and preserved original report dates. **Does NOT verify** any new decision-engine or Gujarat/Rajasthan code on this continuation branch. |
| **Live Open-Meteo Weather (`weather_service.py`)** | **LIVE-VERIFIED + FIXTURE-TESTED** | Verified live HTTP calls (`weatherStatus: "ACTIVE"`) during isolated CLI run for Pune, Ahmedabad, and Kota, plus mocked outage/telemetry-missing regressions (`test_api.py`, `test_nationwide_coverage_and_ml_audit.py`). |
| **Three-State Real-Data Market Decision (`maharashtra`, `gujarat`, `rajasthan`)** | **MAHARASHTRA LIVE-VERIFIED; GUJARAT & RAJASTHAN MAPPING-FIXED & FIXTURE-TESTED** | On `434cb1a` `bom1` preview relay run, Maharashtra (`Pune Onion`) succeeded live (`91 rows -> 11 stored`, `APMC Pimpri Sub-Market, Pune` ₹75,353 net, Open-Meteo `REAL`). Gujarat (`88 rows -> 0`) and Rajasthan (`52 rows -> 0`) failed due to `" APMC"` suffixes (`Kota APMC`, `Ramganjmandi APMC`, `Bundi APMC`, `Kadi(Kadi cotton Yard) APMC`, `Rajkot APMC`, `Gondal APMC`, etc.) and `normalize_market_key` spacing after `)`. Added strict distinct-yard mappings, normalized all catalog keys identically, added `Rajkot Cotton` alternative, and added raw sanitized sample capture (`sampledRawRecords`) for next owner credential run. |
| **Omitted Upstream Unit Provenance & Commodity Sanity Bounds** | **IMPLEMENTED & FIXTURE-TESTED** | `inspect_quintal_unit(...)` enforces per-commodity wholesale quintal floors (`100` onion/tomato/potato, `500` wheat, `1000` soybean/mustard/cotton), stores `unit_provenance` (`UPSTREAM_EXPLICIT` vs `UPSTREAM_OMITTED_CONVENTION`), and renders explicit unit disclosures on both UI cards. |
| **Nationwide Catalog Expansion (10 Mapped States vs. Unmapped States)** | **IMPLEMENTED & FIXTURE-TESTED** | [india_catalog.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/db/seed/india_catalog.py) separates `VERIFIED_MANDI_CATALOG` (10 states, zero seeded prices for new hubs) from `NOT_MAPPED_IN_CATALOG` (unmapped states/UTs explicitly noting FasalDisha catalog absence rather than claiming AGMARKNET lacks coverage). |
| **7-Day Timing Forecast (`HOLD` / `WAIT`) in Normal Mode** | **GATED / BLOCKED ON REAL HISTORY** | `ForecastService.evaluate_real_history_timing_gate(...)` keeps timing advice withheld (`supported = false`). Strictly non-overlapping holdout check on `ml/data/processed_mandi_data.csv` (`train_date_range: 2025-01-15 to 2025-10-21`, `test_date_range: 2025-10-22 to 2025-12-30`, `11,340` test rows) gave `model_mae = 200.72` vs `naive_mae = 220.31`, **`certified = false`** (synthetic 2025 sine-wave generator, zero real AGMARKNET training series; `label_encoders.pkl` covers only 3 synthetic states & lacks `Mustard` / real sub-yards). |
| **End-to-End Authenticated Three-State Live Retrieval** | **BLOCKED (External Credentials & Relay Preview)** | Local workspace lacks `AGMARKNET_RELAY_TOKEN` and `DATA_GOV_API_KEY`; live standalone Mumbai relay remains on legacy Pune-only code (`6e1ce52`) to protect the display baseline. |

---

## 2. Checkpoints & Review Fixes Completed on `feature/decision-engine-continuation`

1. `956a7bb` — Integrated friend's regional animated UI scenes and live Open-Meteo weather while preserving PR #8 relay safety and error redaction.
2. `d04fbe7` — Added 3-state real-data Best-Supported-Market-Now decision flow (`otherCostPerQuintal`, straight-line Haversine disclosures, dated-cache fallback, timing gate) and showcase runbook.
3. `929d5cd` — Expanded India catalog (`10` mapped states vs. unmapped states), expanded relay allowlist, and added ML encoder/backtest audit script ([backtest_real_history.py](file:///Users/ishaan/Desktop/FASALDISHA/ml/backtest_real_history.py)).
4. `434cb1a` — Renamed `NOT_MAPPED_IN_CATALOG`, added `unit_provenance` (`UPSTREAM_EXPLICIT` vs `UPSTREAM_OMITTED_CONVENTION`), per-commodity sanity bounds, UI `assumptionsAndLimitations`, mobile stacked cards, strict ML holdout date audit, and [verify_three_state_live.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/scripts/verify_three_state_live.py).
5. `b8626de` — Distinct Physical Yards, Observed `bom1` AGMARKNET Mappings & Verifier Raw Sample Capture:
   - **Distinct Physical Yards & Observed `bom1` Market Strings:** Added dedicated yards without conflation (`mandi_ahmedabad_vasana` restricted to Onion/Tomato/Potato vs `mandi_ahmedabad_jamalpur`; `mandi_kadi_cotton_yard` restricted to Cotton vs `mandi_kadi`; `mandi_viramgam`, `mandi_dhandhuka`, `mandi_jetpur`, `mandi_jasdan`, `mandi_dhoraji`; Rajasthan `mandi_keshoraipatan`, `mandi_dei`, `mandi_atru`), mapped observed `" APMC"` / Maharashtra strings (`APMC Lasalgaon`, `APMC Solapur`, `APMC Chattrapati Sambhajinagar`, `APMC Ahilyanagar`, `Kota APMC`, `Ramganjmandi APMC`, `Bundi APMC`, etc.), and fixed `_build_verified_market_mappings()` to normalize every key with `normalize_market_key(...)`.
   - **Workspace `.venv` ML Dependency Alignment:** Installed declared `requirements.txt` packages (`pandas 3.1.2`, `numpy 2.5.5`, `scikit-learn 1.9.1`, `xgboost 3.4.1`, `joblib 1.6.0`) locally so serialized ML artifacts load cleanly (`model loaded: True, features: 22`) while keeping `timing_advice` gated (`REAL_DATA_FORECAST_MODEL_CERTIFIED = False`).
   - **Verifier Enhancement:** Updated [verify_three_state_live.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/scripts/verify_three_state_live.py) to include `Gujarat — Rajkot Cotton (Saurashtra Reporting Hub)` alongside `Ahmedabad Cotton` and record capped `sampledRawRecords` (`state, district, market, commodity, variety, grade, arrival_date, min/modal/max, unit`) cleanly without secrets.
6. **Point-Weather Copy, Normal-Mode Preset & Fractional INR Consistency Checkpoint (`HEAD`)**:
   - **Origin Point Weather Disclosures:** Updated [en.ts](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/i18n/locales/en.ts), [hi.ts](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/i18n/locales/hi.ts), [WeatherAlert.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/WeatherAlert.tsx), and [decision_engine.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/services/decision_engine.py) to replace unsupported `"Safe road transit"` / `"weather radar"` / corridor claims with honest `"Origin Point Weather"` / `"CLEAR POINT WEATHER"` copy noting local weather alone cannot verify road or route safety.
   - **Normal-Mode Preset Copy:** Updated [LocationPicker.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/LocationPicker.tsx), [en.ts](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/i18n/locales/en.ts), and [hi.ts](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/i18n/locales/hi.ts) so example presets match live spot-market comparison (`Live Spot Compare`, `Grain Cluster`, `Cross-District`) without promising `"Risk Override"` or `"Standard Hold"` outside Demo Mode.
   - **Consistent Fractional Paise Formatting:** Extracted shared [currency.ts](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/utils/currency.ts) (`formatInr`, `formatInrNumber`) for [DecisionHeroCard.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/DecisionHeroCard.tsx), [LiveMarketDecisionCard.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/LiveMarketDecisionCard.tsx), and [LivePriceComparisonCard.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/LivePriceComparisonCard.tsx) alongside backend `_format_inr_amount(...)` so fractional-paisa net proceeds, gross sale value, and transport costs format identically (e.g., `₹95,000`, `₹792.50`, `₹94,207.50`).

---

## 3. Observed Post-Fix Verification Results

| Check | Exact Command | Result |
|---|---|---|
| **Backend Pytest (Workspace `.venv`)** | `cd backend && rm -f /tmp/fasaldisha_final_ui.db && DATABASE_URL=sqlite:////tmp/fasaldisha_final_ui.db PYTHONPATH=. .venv/bin/python -m pytest tests -v --tb=short` | **82 passed, 0 failed** (7 warnings) |
| **Frontend Lint, SSR Tests & Build** | `cd frontend && npm run lint && npm test && npm run build` | **`oxlint`: 0 errors / 0 warnings (49 files); `npm test`: PASSED (incl. Point Weather & Fractional INR SSR checks); `tsc -b && vite build`: PASSED (`106ms`)** |
| **Relay Test Suite** | `cd relay && npm test` | **42 passed, 0 failed** |
| **Isolated Verifier Smoke Run (`b8626de`)** | `backend/.venv/bin/python scripts/verify_three_state_live.py --import-captured-json <tmp-cap>` | **Exited 0** (Maharashtra Pune Onion `₹75,353`, Gujarat Ahmedabad/Kadi Cotton `₹220,099.5`, Gujarat Rajkot Cotton `₹227,427.3`, Rajasthan Kota Wheat `₹133,241.5`) |
| **ML Artifact Load in `.venv`** | `backend/.venv/bin/python -c "... _load_ml_model() ..."` | **`model loaded: True features: 22`** (`timing_advice` remains `UNAVAILABLE`) |

---

## 4. Preview-Only Authorization Request (To Live-Verify Gujarat & Rajasthan Safely)

To test authentic live AGMARKNET retrieval for **Maharashtra, Gujarat, and Rajasthan** without altering live production (`c77071c` / `6e1ce52`):
1. **Preview Relay Deployment Parameters (Requires Owner Approval / Execution):**
   - **Git Branch / SHA:** `feature/decision-engine-continuation` at latest checkpoint commit SHA
   - **Vercel Project:** Existing AGMARKNET relay project (Preview deployment **ONLY**; zero production promote/alias changes)
   - **Root Directory:** `relay`
   - **Region:** `bom1` (Mumbai)
   - **Environment Scope:** `Preview` only — requires preview `DATA_GOV_API_KEY` and a separate preview `AGMARKNET_RELAY_TOKEN`
2. **Owner Hidden-Credential Local Verification Command (Writes Only to `/tmp`):**
   ```bash
   cd backend
   PYTHONPATH=. .venv/bin/python3.14 scripts/verify_three_state_live.py \
     --db /tmp/fasaldisha_three_state_live.db \
     --relay-url "https://<preview-relay-host>/api/agmarknet-relay" \
     --prompt-token
   ```
   *(Uses `getpass` hidden terminal input; secrets are never stored in files, CLI args, or shell history.)*
3. **Isolated Local UI + API Preview Commands (Does NOT touch production or workspace `fasal_disha.db`):**
   ```bash
   # Terminal 1 — Isolated Backend on :8001 using temp DB
   cd backend && DATABASE_URL=sqlite:////tmp/fasaldisha_three_state_live.db PYTHONPATH=. .venv/bin/uvicorn app.main:app --port 8001
   # Terminal 2 — Local Frontend pointing to :8001
   cd frontend && VITE_API_URL=http://127.0.0.1:8001 npm run dev -- --port 5173
   ```
