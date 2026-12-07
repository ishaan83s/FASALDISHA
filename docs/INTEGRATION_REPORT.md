# FasalDisha Master Integration Report (`feature/redesigned-ui-live-apis`)

## 1. Integrated Git Baseline
- **Integration Branch:** `feature/redesigned-ui-live-apis` (uncommitted staged/working tree ready for review)
- **Preserved Local Checkpoint:** `4af4dd4` (`feat: redesign frontend and integrate live Open-Meteo weather`)
- **Common Ancestor (`merge-base`):** `4c643563d0fa60d7b723659c642d61f185336334` (`feature: add Hindi English language toggle`)
- **Upstream Commit Integrated:** `origin/main` at `70885525fd4e9566a8cb22a2f0807c1515ebbc99` (`Merge pull request #7 from ishaan83s/diagnostic/agmarknet-connectivity`, including PR #6 live AGMARKNET spot prices and demo-mode boundary)
- **Git Safety:** Merged via `git merge --no-commit --no-ff origin/main`. Local `main` was untouched and nothing was pushed or deployed.

---

## 2. Preserved Local Features
- **Regional Animated 2D SVG Landscapes:**
  - `frontend/src/components/RegionalAnimatedBackground.tsx` & `RegionalAnimatedBackground.module.css`
  - Lazy-loaded SVG scenes under `frontend/src/components/regionalScenes/` (`MaharashtraScene.tsx`, `RajasthanScene.tsx`, `GujaratScene.tsx`, `DefaultIndiaScene.tsx`, `SceneSkyAndAtmosphere.tsx`)
  - Centralized config in `frontend/src/themes/regionalThemes.ts` (extended with an explicit neutral `unavailable` atmosphere mode when weather cannot be verified)
  - Pause/Play motion toggle and `prefers-reduced-motion` compliance
- **Redesigned Weather & Hero Components:**
  - `frontend/src/components/DecisionHeroCard.tsx` & `DecisionHeroCard.module.css`
  - `frontend/src/components/WeatherImpactCard.tsx` & `WeatherImpactCard.module.css` (Uiverse curved weather card with dynamic animated weather graphics and explicit `UNAVAILABLE` state)
- **Open-Meteo Live Weather Pipeline:**
  - `backend/app/api/routes/weather.py`, `backend/app/services/weather_service.py`, `backend/app/schemas/weather.py`
  - Shared dashboard-level `frontend/src/hooks/useLiveWeather.ts` (prevents redundant Open-Meteo fetches across `POST /analysis/run`, `DecisionHeroCard`, and `WeatherImpactCard` and rejects stale location responses)
- **Bilingual Support:** Full English & Hindi translation coverage (`frontend/src/i18n/*`).

---

## 3. Newly Integrated Upstream Features
- **AGMARKNET / `data.gov.in` Live Mandi Spot Price Ingestion:**
  - `backend/app/services/agmarknet_service.py`, `backend/app/services/agmarknet_probe.py`, `backend/app/services/market_data_service.py`, `backend/scripts/refresh_mandi_prices.py`
  - HTTPX API-key log redaction filter, idempotent quote upserts, strict variety/grade/unit/date comparability checks, and outage preservation of dated quotes.
- **Database Schema & Migrations:**
  - `backend/app/db/models.py`, `backend/app/db/session.py`, `backend/app/db/seed/seed_data.py`
  - `MarketRefreshRunModel`, unique quote observation keys, PostgreSQL `postgres://` URL normalization (`psycopg2-binary>=2.9.9` installed in `backend/.venv`), and dialect-safe SQLite/Postgres migrations.
- **Normal Mode vs. Explicit Demo Mode Boundary:**
  - `backend/app/services/analysis_service.py`, `backend/app/services/decision_engine.py`, `backend/app/services/ranking_service.py`, `backend/app/schemas/analysis.py`
  - Normal mode (`demoMode=false`, default) suppresses legacy ML forecasts, synthetic buyer demand, sell/wait advice, and take-home estimates while surfacing verified `LivePriceComparison` and independent Open-Meteo weather.
  - Explicit `demoMode=true` checkbox on `AnalysisFormPage.tsx` preserves legacy August 2026 seeded scenarios and judge-proof tests.
- **Frontend Spot-Price & Outage UI:**
  - `frontend/src/components/LivePriceComparisonCard.tsx` integrated into `ResultsDashboardPage.tsx`
  - Updated `AnalysisConfidenceCard.tsx`, `ForecastTrendChart.tsx`, `LocationContextBar.tsx`, `MandiRankingList.tsx`, `ReasoningPanel.tsx`, `WhyRecommendationDrawer.tsx`.

---

## 4. Merge Conflicts & Key Integration Resolutions
Only two files produced three-way Git conflicts (`UU`), resolved manually:
1. **`frontend/src/components/DecisionHeroCard.tsx`**: Merged upstream nullable `forecast` and `UNAVAILABLE` decision handling with the local `RegionalAnimatedBackground`, Pause/Play control, and glassmorphism styling. Added a dedicated Normal Mode (`demoMode=false`) overview that derives its price range strictly from `livePriceComparison.comparableGroups[0]` without emitting any legacy recommendation markers.
2. **`frontend/src/pages/ResultsDashboardPage.tsx`**: Merged upstream `LivePriceComparisonCard`, `demoMode` banner, and `live-mode-boundary-notice` with the local redesigned `DecisionHeroCard` and independent `WeatherImpactCard`, wired through a single shared `useLiveWeather` state.

Additional cross-branch alignment fixes:
- **`backend/app/schemas/common.py` & `frontend/src/types/index.ts`**: Added `RiskLevel.UNAVAILABLE` (`'UNAVAILABLE'`) so unavailable weather is never represented as `LOW` or `MODERATE` measured risk.
- **`backend/app/services/weather_service.py` & `risk_service.py`**: Separated `demo_mode=False` (live Open-Meteo or explicit `UNAVAILABLE`) from `demo_mode=True` (deterministic `SEEDED` scenarios); kept missing telemetry fields as `None` instead of `0.0`.
- **`backend/app/main.py`**: Preserved both upstream `AGMARKNET_REFRESH_ON_STARTUP` / `AGMARKNET_PROBE_ON_STARTUP` lifespan hooks and local `weather_router`.
- **`docs/API_CONTRACT_REFERENCE.md`, `docs/render-live-prices.md`, `docs/LOCAL_SETUP.md`**: Updated to reflect `GET /weather/live`, `demoMode`, `RiskLevel.UNAVAILABLE`, and live weather behavior in normal mode.

---

## 5. API Contract Changes
- **`GET /weather/live`** *(preserved local endpoint, hardened)*:
  - Query params: `latitude`, `longitude`, optional `stateId`, `districtId`, `locationName`.
  - Returns `APIEnvelope<WeatherSignal>` with `classification` (`REAL` | `CACHED_REAL` | `UNAVAILABLE`), `impactLevel` (`LOW` | `MODERATE` | `HIGH` | `CRITICAL` | `UNAVAILABLE`), and optional nullable Open-Meteo telemetry (`temperatureC`, `tempMaxC`, `tempMinC`, `weatherCode`, `conditionLabel`, `humidityPercent`, `windSpeedKmh`, `precipitationMm`, `precipitationProbability`, `locationName`, `observedAt`, `isDay`).
- **`POST /analysis/run`**:
  - Request adds optional `demoMode: boolean` (default `false`).
  - Response adds `demoMode`, `livePriceComparison` (`LivePriceComparison | null`), nullable `forecast` (`ForecastOutput | null`), `DecisionOutput` (`UNAVAILABLE` in normal mode), and live/unavailable `weather` in normal mode (`SEEDED` reserved for `demoMode=true`).

---

## 6. Environment Variables Required
### Backend (`backend/.env`, see `backend/.env.example`)
- `DATA_GOV_API_KEY` *(secret, backend-only — required for live AGMARKNET ingestion)*
- `DATA_GOV_BASE_URL` (default `https://api.data.gov.in/resource`)
- `DATA_GOV_RESOURCE_ID_AGMARKNET` (default `9ef84268-d588-465a-a308-a864a43d0070`)
- `AGMARKNET_REFRESH_ON_STARTUP` (default `false`)
- `AGMARKNET_PROBE_ON_STARTUP` (default `false`)
- `AGMARKNET_TIMEOUT_SECONDS` (default `15.0`)
- `AGMARKNET_MAX_RETRIES` (default `2`)
- `AGMARKNET_PAGE_LIMIT` (default `500`)
- `LIVE_PRICE_CURRENT_MAX_AGE_DAYS` (default `1`)
- `LIVE_PRICE_COMPARABLE_DATE_WINDOW_DAYS` (default `0`)
- `DATABASE_URL` (defaults to `sqlite:///./fasal_disha.db`)
- `CORS_ORIGINS` (comma-separated origins including `http://localhost:5173`)
- `SEEDED_RISK_OVERRIDE_SCENARIO_ENABLED`, `PEAK_ALERT_THRESHOLD`, `RADIUS_KM_DEFAULT`, `RADIUS_KM_MAX`, `TRANSPORT_RATE_PER_QUINTAL_PER_KM`

### Frontend (`frontend/.env`)
- `VITE_API_URL=http://127.0.0.1:8000` (for local integration testing)

---

## 7. Live Data Coverage, Limitations & Blockers
- **AGMARKNET Scope:** Currently restricted to **Pune Onion and Tomato** (`APMC Pune (Gultekdi)`, `APMC Pimpri Sub-Market, Pune`, `APMC Moshi Sub-Market, Pune`). Other districts/commodities honestly show unavailable quotes in normal mode.
- **Unverified Real AGMARKNET Ingestion Blocker:** `backend/.env` and `DATA_GOV_API_KEY` are not configured in this local workspace. Running `python -m scripts.refresh_mandi_prices --commodities onion tomato` cleanly returned `SKIPPED_MISSING_CONFIG` (exit code `1`), and keyless `probe_agmarknet()` timed out (`ReadTimeout`) against `api.data.gov.in`. Live AGMARKNET ingestion logic is verified via mocked tests in `test_live_mandi_prices.py`, **not** against a live `data.gov.in` key in this session.
- **Open-Meteo Weather:** Verified against live `https://api.open-meteo.com/v1/forecast` (`REAL` `30.6°C`, `Clear Sky`, `isDay: true` -> `CACHED_REAL` on repeat lookup), and failure/partial-payload integrity verified via automated regression tests.
- **Browser Visual Check Blocker:** Chrome DevTools MCP could not attach locally because Chrome remote debugging (`DevToolsActivePort`) was not active; UI rendering was verified via `dashboardOutage.test.mjs` SSR/HTML tests (`renderToStaticMarkup`) and Vite production bundling.

---

## 8. Tests Executed & Actual Results
| Suite / Check | Command | Result |
|---|---|---|
| Backend Pytest | `PYTHONPATH=. .\.venv\Scripts\pytest.exe tests -v` | **54 passed, 0 failed** (`test_agmarknet_probe.py`, `test_api.py`, `test_contracts_and_scenarios.py`, `test_integration_qa.py`, `test_live_mandi_prices.py`) |
| Frontend Lint | `npm run lint` (`oxlint`) | **0 warnings, 0 errors** (47 files) |
| Frontend UI/Outage Tests | `npm test` (`node tests/dashboardOutage.test.mjs`) | **Passed** (Empty Cache, One Stale, One Current, Two Comparable, Demo Mode, Live Open-Meteo Weather, Unavailable Weather, Hindi) |
| Frontend TypeScript + Build | `npm run build` (`tsc -b && vite build`) | **Passed** (4 lazy regional scene chunks + production bundle) |
| Live Local API Checks | `/health`, `/geography/*`, `/weather/live`, `POST /analysis/run` (`demoMode=false` & `true`) | **Passed** (`200 OK`; `REAL` -> `CACHED_REAL` Open-Meteo verified; normal vs demo boundary verified) |
| AGMARKNET CLI (no key) | `python -m scripts.refresh_mandi_prices --commodities onion tomato` | Exited `1` with `SKIPPED_MISSING_CONFIG` as expected |

---

## 9. Local Run & Deployment Instructions
- **Local:** See [docs/LOCAL_SETUP.md](./LOCAL_SETUP.md). Start backend (`uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload`) and frontend (`npm run dev`), then open `http://localhost:5173/`.
- **Render (Backend):** Set `DATA_GOV_API_KEY` (and optional `AGMARKNET_REFRESH_ON_STARTUP=true` or Cron Job) on Render per [docs/render-live-prices.md](./render-live-prices.md).
- **Vercel (Frontend):** Ensure `VITE_API_URL` points to your deployed Render backend URL once deployed.

---

## 10. Manual Peer Review Checklist
- [ ] Configure `backend/.env` with your personal `DATA_GOV_API_KEY` and run `python -m scripts.refresh_mandi_prices --commodities onion tomato` to verify live `IMPORTED_QUOTES` ingestion against `data.gov.in`.
- [ ] Open `http://localhost:5173/` and test Normal Mode (`demoMode` unchecked) for Pune Onion & Tomato, Kota Wheat, and Ahmedabad Cotton.
- [ ] Inspect Maharashtra (Pune fort, Bhagwa flags, Shivaji Maharaj artwork), Rajasthan (dunes, camel caravan, fort), and Gujarat (Bhunga houses, kites) animated scenes, Pause/Play button, dark/light modes, Hindi/English toggle, and mobile viewport (`390px`).
- [ ] Toggle `Legacy Seeded Demo Mode` (`demoMode=true`) and confirm demo banner, forecast chart, ranking cards, radar map, confidence card, and audit drawer render properly.
- [ ] Review `git diff` on `feature/redesigned-ui-live-apis` and commit/push manually when satisfied.
