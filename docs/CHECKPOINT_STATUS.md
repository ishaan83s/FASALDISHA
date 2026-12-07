# FasalDisha Continuation Checkpoint Status

> **Active Branch:** `feature/decision-engine-continuation`  
> **Critical Production Guard Preserved:** Production frontend & backend (`c77071c`), `main` (`6e1ce52`), standalone production Mumbai relay, `backup/live-mandi-before-production-sync` (`4bc4aff`), local stash `"Preserved local work before production sync 2026-12-08"`, and `/Users/ishaan/.codex/worktrees/local-agmarknet-relay/FASALDISHA` were **NOT modified**. No push, merge, deployment, or secret mutation was performed.

---

## 1. Status Separation Matrix (Implemented vs. Fixture-Tested vs. Live-Verified vs. Blocked)

| Capability | Status | Exact Evidence & Scope |
|---|---|---|
| **Production Display Baseline (`c77071c` / `6e1ce52`)** | **LIVE-VERIFIED (Prior Only)** | On Dec 7–8 IST on production `main`, AGMARKNET refresh ingested Dec 7 Onion & Tomato quotes (`APMC Pune`, `Pimpri`, `Moshi`) and preserved original report dates. **Does NOT verify** any new decision-engine or Gujarat/Rajasthan code on this continuation branch. |
| **Live Open-Meteo Weather (`weather_service.py`)** | **LIVE-VERIFIED + FIXTURE-TESTED** | Verified live HTTP calls (`weatherStatus: "ACTIVE"`) during isolated CLI run for Pune, Ahmedabad, and Kota, plus mocked outage/telemetry-missing regressions (`test_api.py`, `test_nationwide_coverage_and_ml_audit.py`). |
| **Three-State Real-Data Market Decision (`maharashtra`, `gujarat`, `rajasthan`)** | **IMPLEMENTED & FIXTURE-TESTED (Live Upstream Pending Relay Preview)** | `DecisionEngine.evaluate_live_market_decision(...)` + UI ([DecisionHeroCard.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/DecisionHeroCard.tsx), [LiveMarketDecisionCard.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/LiveMarketDecisionCard.tsx)) verified with mocked AGMARKNET payloads, hand-worked math (gross, straight-line Haversine transport, default `₹2.5/q/km`, explicit `otherCostPerQuintal`, negative net proceeds, exact distance tie-breaks, distant higher-price trade-offs), mobile layout (`sm:hidden`), negative INR formatting (`−₹...`), and EN/HI rendering. |
| **Omitted Upstream Unit Provenance & Commodity Sanity Bounds** | **IMPLEMENTED & FIXTURE-TESTED** | `inspect_quintal_unit(...)` enforces per-commodity wholesale quintal floors (`100` onion/tomato/potato, `500` wheat, `1000` soybean/mustard/cotton), stores `unit_provenance` (`UPSTREAM_EXPLICIT` vs `UPSTREAM_OMITTED_CONVENTION`), and renders explicit unit disclosures on both UI cards. |
| **Nationwide Catalog Expansion (10 Mapped States vs. Unmapped States)** | **IMPLEMENTED & FIXTURE-TESTED** | [india_catalog.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/db/seed/india_catalog.py) separates `VERIFIED_MANDI_CATALOG` (10 states, zero seeded prices for new hubs) from `NOT_MAPPED_IN_CATALOG` (unmapped states/UTs explicitly noting FasalDisha catalog absence rather than claiming AGMARKNET lacks coverage). |
| **7-Day Timing Forecast (`HOLD` / `WAIT`) in Normal Mode** | **GATED / BLOCKED ON REAL HISTORY** | `ForecastService.evaluate_real_history_timing_gate(...)` keeps timing advice withheld (`supported = false`). Strictly non-overlapping holdout check on `ml/data/processed_mandi_data.csv` (`train_date_range: 2025-01-15 to 2025-10-21`, `test_date_range: 2025-10-22 to 2025-12-30`, `11,340` test rows) gave `model_mae = 200.72` vs `naive_mae = 220.31`, **`certified = false`** (synthetic 2025 sine-wave generator, zero real AGMARKNET training series; `label_encoders.pkl` covers only 3 synthetic states & lacks `Mustard` / real sub-yards). |
| **End-to-End Authenticated Three-State Live Retrieval** | **BLOCKED (External Credentials & Relay Preview)** | Local workspace lacks `AGMARKNET_RELAY_TOKEN` and `DATA_GOV_API_KEY`; live standalone Mumbai relay remains on legacy Pune-only code (`6e1ce52`) to protect the display baseline. |

---

## 2. Checkpoints & Review Fixes Completed on `feature/decision-engine-continuation`

1. `956a7bb` — Integrated friend's regional animated UI scenes and live Open-Meteo weather while preserving PR #8 relay safety and error redaction.
2. `d04fbe7` — Added 3-state real-data Best-Supported-Market-Now decision flow (`otherCostPerQuintal`, straight-line Haversine disclosures, dated-cache fallback, timing gate) and showcase runbook.
3. `929d5cd` — Expanded India catalog (`10` mapped states vs. unmapped states), expanded relay allowlist, and added ML encoder/backtest audit script ([backtest_real_history.py](file:///Users/ishaan/Desktop/FASALDISHA/ml/backtest_real_history.py)).
4. **Current Review & Fix Checkpoint (`HEAD`)**:
   - **Renamed `NO_AGMARKNET_COVERAGE` → `NOT_MAPPED_IN_CATALOG`** across backend schemas/services, EN/HI UI locales ([en.ts](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/i18n/locales/en.ts), [hi.ts](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/i18n/locales/hi.ts)), [GeographySelector.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/GeographySelector.tsx), and tests so catalog unmapped states never falsely assert upstream provider absence.
   - **Added omitted-unit provenance & per-commodity bounds** in [agmarknet_service.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/services/agmarknet_service.py), [models.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/db/models.py), [session.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/db/session.py), [market_data_service.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/services/market_data_service.py), [decision_engine.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/services/decision_engine.py), [LivePriceComparisonCard.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/LivePriceComparisonCard.tsx), and [LiveMarketDecisionCard.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/LiveMarketDecisionCard.tsx). Also added `"kota(grain)"` alias and refined Baran/Bundi coordinates in [seed_data.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/db/seed/seed_data.py).
   - **Fixed UI gaps & mobile layout:** Rendered `assumptionsAndLimitations` list, explicit tie-break notices, proper `−₹...` negative currency formatting in rose red, and stacked `sm:hidden` mobile cards in [LiveMarketDecisionCard.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/LiveMarketDecisionCard.tsx) + [DecisionHeroCard.tsx](file:///Users/ishaan/Desktop/FASALDISHA/frontend/src/components/DecisionHeroCard.tsx).
   - **Verified ML split boundary strictly** in [backtest_real_history.py](file:///Users/ishaan/Desktop/FASALDISHA/ml/backtest_real_history.py) (`test_date > train_max_date`, `strict_non_overlapping_dates: true`) and added [verify_three_state_live.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/scripts/verify_three_state_live.py) for hidden-input (`getpass`) isolated live verification.

---

## 3. Observed Post-Fix Verification Results

| Check | Exact Command | Result |
|---|---|---|
| **Relay Tests** | `cd relay && npm test` | **42 passed, 0 failed** (mocked `globalThis.fetch`) |
| **Frontend Lint, SSR & Build** | `cd frontend && npm run lint && npm test && npm run build` | **`oxlint`: 0 warnings, 0 errors (48 files); `dashboardOutage.test.mjs`: PASSED; `tsc -b && vite build`: PASSED** |
| **Backend Pytest** | `cd backend && rm -f /tmp/fasaldisha_test_review.db && DATABASE_URL=sqlite:////tmp/fasaldisha_test_review.db PYTHONPATH=. .venv/bin/pytest tests -v --tb=short && rm -f /tmp/fasaldisha_test_review.db` | **81 passed, 0 failed** (4 Starlette/FastAPI deprecation warnings) |
| **ML Audit CLI** | `/Users/ishaan/FASALDISHA/backend/.venv/bin/python3.14 -m ml.backtest_real_history` | **Exited 0** (`strict_non_overlapping_dates: true`, `certified: false`) |
| **Isolated Live Verifier CLI** | `backend/scripts/verify_three_state_live.py --import-captured-json <tmp-cap>` | **Exited 0** (Pune Onion / Ahmedabad Cotton / Kota Wheat + live Open-Meteo `ACTIVE`) |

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
