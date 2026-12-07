# Deploying Live AGMARKNET Pune Spot Prices on Render (`fasaldisha-backend`)

This guide covers preparing the Render backend to ingest Pune **Onion** and **Tomato** spot quotes through the isolated Mumbai Vercel relay and serve them through the normal farmer analysis flow (`demoMode=false`). Configuration and deployment require separate owner authorization; local implementation does not establish production readiness.

## Relay architecture and release gates

Browser → frontend → Render → authenticated Vercel Mumbai relay → `data.gov.in` resource `9ef84268-d588-465a-a308-a864a43d0070`.

- The Vercel project root must be `relay`; `relay/vercel.json` pins functions to `bom1`. Only `relay/api/agmarknet-relay.js` is shipped as an API endpoint. Do not restore preview verification or key-comparison endpoints, including the duplicate raw-record relay under `frontend/api` from older work.
- The relay owns the government API key. Render sends a separate private bearer token in the `Authorization` header. Neither credential belongs in frontend configuration, URLs, logs, or public responses.
- The relay retrieves allowlisted upstream fields. Render retains quote validation, exact market mapping, persistence, comparison, and freshness decisions. Current importer mappings cover APMC Pune, Pimpri, and Moshi; other upstream markets are skipped rather than guessed.
- The relay accepts exact Onion/Tomato and Maharashtra/Pune filters, limits of 1–500, and offsets of 0–10000. It rejects redirects and uses a 10-second upstream timeout and `Cache-Control: no-store` responses.
- Once a relay URL is configured, failures never fall back to a direct government request. Missing relay credentials, redirects, login HTML, malformed payloads, and transport errors fail the refresh while preserving prior real quotes and their report dates.
- Before production: resolve Vercel deployment protection for machine-to-machine access, verify the authorized government credential, confirm authoritative dataset units, and check retained older deployments/logs. Removing diagnostics from this source does not remove old deployments.
- Unit handling retains the existing pilot convention (`INR/quintal`) and explicit non-quintal rejection. The December 7 audit did not independently establish units from the authoritative upstream schema; obtain that evidence before release.

---

## Architecture & Scope Summary

- **Normal Mode (`demoMode=false`, default):** Shows reported AGMARKNET spot quotes, source (`AGMARKNET / data.gov.in`), reporting date, freshness (`CURRENT`, `DATED_LAST_KNOWN`, `UNAVAILABLE`), verified unit (`INR/quintal`), and batch **Estimated Gross Sale Value**. Legacy ML forecasts, synthetic buyer scores, sell-or-wait advice, and take-home estimates are **disabled** and never fall back to seeded `2026-08-21` demo rows.
- **Explicit Demo Mode (`demoMode=true`):** Keeps legacy August 2026 seeded scenarios accessible only when explicitly requested by the caller or UI checkbox.
- **Weather Note:** `backend/app/services/weather_service.py` and `GET /weather/live` fetch live meteorological telemetry from Open-Meteo (`REAL` / `CACHED_REAL` with 10-minute coordinate caching) and return an explicit `UNAVAILABLE` state (`impactLevel: "UNAVAILABLE"`, `null` telemetry) if Open-Meteo is unreachable—never falling back to seeded weather in normal mode (`demoMode=false`). Legacy deterministic `SEEDED` weather baselines remain strictly isolated to explicit `demoMode=true` scenarios.
- **No AGMARKNET Network Calls in Build or Farmer Requests:** `POST /analysis/run` reads local database observations. Feed requests run in the CLI/scheduled refresh or the opt-in background startup refresh.

---

## Confirmed Repo Configuration vs. Unconfirmed Render Dashboard Settings

Because the repository contains no `render.yaml` or Blueprint manifest, live Render service settings must be checked directly in the Render Dashboard.

| Setting | Expected Value from Repo | Where to Check in Render Dashboard |
|---|---|---|
| **Root Directory** | `backend` | Service **Settings** → **Build & Deploy** → **Root Directory** |
| **Build Command** | `pip install -r requirements.txt` | Service **Settings** → **Build & Deploy** → **Build Command** |
| **Start Command** | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` | Service **Settings** → **Build & Deploy** → **Start Command** |
| **Health Check Path** | `/health` (supports `GET` and `HEAD`) | Service **Settings** → **Health & Pre-Deploy** → **Health Check Path** |
| **Database (`DATABASE_URL`)** | Unconfirmed (defaults to `sqlite:///./fasal_disha.db` if unset) | Service **Environment** tab → check whether `DATABASE_URL` is defined |
| **Persistent Disk** | Unconfirmed (assumed none unless attached) | Service **Disks** tab → check whether a disk mount path exists |

> **Security rule:** Never paste full database connection URLs, passwords, or `DATA_GOV_API_KEY` values into Git, screenshots, logs, frontend `VITE_*` variables, or chat. When confirming your Render setup, only note the database type (`PostgreSQL`, `SQLite on disk`, or `unset / ephemeral SQLite`) and plan tier.

---

## Step 1 — Configure Relay and Backend Separately (Only When Authorized)

1. On the isolated **Vercel relay project**, configure masked server-side `DATA_GOV_API_KEY` (authorized government credential, not the published sample key) and `AGMARKNET_RELAY_TOKEN` in the intended environment. Preview branch variables do not establish production configuration. Never copy or rotate credentials without owner approval.
2. On **Render**, configure `AGMARKNET_RELAY_URL` as the selected HTTPS `/api/agmarknet-relay` endpoint, without embedded credentials, query, or fragment, and `AGMARKNET_RELAY_TOKEN` as the matching owner-approved token.
3. Render does not require `DATA_GOV_API_KEY` in relay mode. Do not remove an existing credential without owner approval. For optional direct local testing only, leave both relay variables empty and use a local government key; a token without a relay URL is a configuration error.
4. Optionally add/verify configuration variables (defaults shown match `backend/app/config/settings.py`):
   - `AGMARKNET_REFRESH_ON_STARTUP` = `true` *(recommended **only** when your Render service has no Shell tab or no shared database/cron access; off/`false` by default — triggers an asynchronous background import of Pune onion & tomato right after DB init without blocking startup)*
   - `AGMARKNET_TIMEOUT_SECONDS` = `15.0`
   - `AGMARKNET_MAX_RETRIES` = `2`
   - `LIVE_PRICE_CURRENT_MAX_AGE_DAYS` = `1`
   - `LIVE_PRICE_COMPARABLE_DATE_WINDOW_DAYS` = `0`
5. Click **Save** (or **Save Changes** — **not** "Save, rebuild, and deploy") so the secret and startup switch are stored safely while your branch deployment is still pending.

---

## Step 2 — Confirm Database Type & Storage Path

Check `fasaldisha-backend` **Environment** (`DATABASE_URL`) and **Disks** tabs, then follow the matching option below:

### Option A — Shared Managed PostgreSQL (`DATABASE_URL` starts with `postgresql://` or `postgres://`)
- **Code Readiness:**
  - `backend/requirements.txt` includes `psycopg2-binary>=2.9.9`.
  - `backend/app/db/session.py` normalizes Render `postgres://` URLs to `postgresql://`, enables `pool_pre_ping=True`, and runs dialect-safe compatibility migrations (`init_db()`) on both SQLite and PostgreSQL (`CREATE TABLE` / `ALTER TABLE ... ADD COLUMN` / `CREATE UNIQUE INDEX IF NOT EXISTS`).
- **Requirement:** The web service and any separate Render Cron Job must use the same Postgres database, `AGMARKNET_RELAY_URL`, and matching `AGMARKNET_RELAY_TOKEN`.
- **Credential Sharing:** Use a **Render Environment Group** linked to both services, or configure both secret variables identically on the Cron Job service.

### Option B — SQLite on a Persistent Disk (`Disks` shows a mount path, e.g. `/var/data`)
- **Environment Variable:** Set `DATABASE_URL` to an absolute 4-slash SQLite path inside the disk mount:
  ```text
  sqlite:////var/data/fasal_disha.db
  ```
- **Execution Constraint:** A separate Render Cron Job **cannot mount or access the web service's persistent disk**. You must run the refresh command inside **`fasaldisha-backend`’s own runtime** (via Render Shell or an in-container scheduler/background worker on the same instance) so it writes to the exact same `.db` file the API reads.

### Option C — SQLite on Ephemeral Container Storage (`DATABASE_URL` unset & no Disk attached, No Shell Tab)
- **What Happens:** `DATABASE_URL` defaults to `sqlite:///./fasal_disha.db` (inside the container's `backend/` working directory). At server startup, `app.main` creates the SQLite file and runs `init_db()` + `seed_database()`. Note that Git ignores `*.db`, so no local SQLite file ships from Git.
- **Recommended Solution Without Shell (`AGMARKNET_REFRESH_ON_STARTUP=true`):**
  - Setting `AGMARKNET_REFRESH_ON_STARTUP=true` (off by default) runs the Pune **onion** and **tomato** AGMARKNET refresh automatically in a background thread right after `init_db()` and `seed_database()` succeed.
  - Startup and `/health` are **never blocked**, and the server starts normally even if AGMARKNET times out or fails (errors are redacted before logging and `DATA_GOV_API_KEY` is never exposed).
  - Whenever Render restarts, deploys, or wakes an idle Free container on ephemeral storage, startup cleanly re-initializes the DB and re-runs the background import.
- **Limitations vs. Shared Postgres / Disk:**
  - Any request sent in the first few seconds after cold boot (while the background refresh is still running or if AGMARKNET timed out) returns `LIVE_PRICES_UNAVAILABLE` with zero fabricated or seeded prices until the background import commits.
  - Because Free web services sleep when idle and reset ephemeral files, this acts as startup/wake-up refresh rather than a fixed-schedule daily cron job. Keep `AGMARKNET_REFRESH_ON_STARTUP=false` if you switch later to a scheduled Postgres Cron Job.

---

## Step 3 — Deploy the Updated Code (When Approved)

When ready to deploy `feature/live-mandi-prices` (or the merged branch containing these commits):

1. Confirm service **Settings**:
   - **Root Directory:** `backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - *(If your Render service uses Root Directory `.` instead of `backend`, confirm Build runs `pip install -r backend/requirements.txt` and Start runs `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`, and use `cd backend` before running the CLI.)*
2. Trigger **Manual Deploy** → **Deploy latest commit** (or deploy via PR merge when approved).
3. Watch deploy logs:
   - FastAPI startup automatically runs `init_db()` (creates `market_refresh_runs` and adds `variety`, `grade`, `unit`, `source`, `provider_market_name`, `provider_market_id`, `fetched_at`, and `uq_mandi_price_observation` to `mandi_prices`) and `seed_database()` (adds `mandi_pune_pimpri` and `mandi_pune_moshi` without fake demo prices).
4. Verify health:
   ```bash
   curl -fsS https://fasaldisha-backend.onrender.com/health
   ```

---

## Step 4 — Verify the Import (No Shell Tab Required with `AGMARKNET_REFRESH_ON_STARTUP=true`)

### Option 1 — Startup Background Refresh (No Shell Tab & No `DATABASE_URL`)

When `AGMARKNET_RELAY_URL`, `AGMARKNET_RELAY_TOKEN`, and `AGMARKNET_REFRESH_ON_STARTUP=true` are configured in Render:

1. FastAPI starts immediately, initializes SQLite schema & catalog (`init_db()` + `seed_database()`), and launches Pune onion & tomato ingestion in a background worker thread without blocking `/health`.
2. Open Render **Logs** for `fasaldisha-backend` and verify the non-secret startup outcome:
   - Scheduled: `AGMARKNET_REFRESH_ON_STARTUP enabled: scheduling background Pune onion and tomato refresh.`
   - Success (`IMPORTED_QUOTES`): `Startup AGMARKNET refresh completed: status=SUCCESS classification=IMPORTED_QUOTES quotes_stored=... quotes_skipped=... summary=...`
   - Valid feed with zero usable Pune onion/tomato records (`ZERO_USABLE_QUOTES`): `Startup AGMARKNET refresh completed: status=SUCCESS classification=ZERO_USABLE_QUOTES quotes_stored=0 ...`
   - Failure/timeout (`FAILED`): `Startup AGMARKNET refresh finished without importing new quotes: status=FAILED classification=FAILED summary=...` *(server keeps running cleanly; normal flow continues returning `UNAVAILABLE` with zero seeded prices)*.
3. Check `livePriceComparison.refreshStatus` — status transitions from `NEVER_RUN` to `SUCCESS`, `FAILED`, or `SKIPPED`. Public `errorMessage` stays null; operational details are confined to redacted internal logs/refresh records. The farmer sees a generic outage message.

### Option 2 — Manual / Cron CLI Run (If Using Shell or Shared PostgreSQL Cron)

Execute the CLI from the **`backend`** directory with relay configuration and the target database:

```bash
cd backend   # skip if Shell opens directly in Root Directory `backend`
python -m scripts.refresh_mandi_prices --commodities onion tomato
```

- **Prerequisites:** `AGMARKNET_RELAY_URL` and `AGMARKNET_RELAY_TOKEN` set in runtime environment; `DATABASE_URL` identical to the web service; working directory `backend/` so `scripts` and relative SQLite paths match `uvicorn`.
- **Idempotency & Outage Safety:** Re-running updates existing quotes in place without creating duplicates. Network failures abort before committing partial batches and preserve last-known cached quotes with their original `price_date`. Full request URLs and keys are redacted before logging or saving `market_refresh_runs.error_message`.

### Interpreting Exit Codes & Outcome Classification

Both startup logs and CLI JSON (all credentials redacted) distinguish:

| `result_classification` | `status` | CLI Exit Code | Meaning |
|---|---|---|---|
| `IMPORTED_QUOTES` | `SUCCESS` | `0` | Valid AGMARKNET quotes (`quotes_stored > 0`) were normalized and persisted in DB. |
| `ZERO_USABLE_QUOTES` | `SUCCESS` | `0` | AGMARKNET returned `200 OK`, but `0` usable quotes matched Pune Onion/Tomato after exact crop/market/unit checks (check `records_fetched`, `skip_reasons`, `unmapped_markets`); prior cached quotes remain untouched. |
| `FAILED` | `FAILED` | `1` | HTTP error, timeout, or DB failure (check sanitized `error_message`); prior cached quotes were preserved. |
| `SKIPPED_MISSING_CONFIG` | `SKIPPED` | `1` | Feed configuration is missing or invalid (including relay URL/token). |

---

## Step 5 — Set Up Recurring Refreshes

- **No Shell & Ephemeral SQLite (`DATABASE_URL` unset):**
  - Keep `AGMARKNET_REFRESH_ON_STARTUP=true` enabled so every deploy, restart, or Free-tier wake-up from sleep automatically re-imports fresh quotes in the background. Note that fixed-schedule daily updates while sleeping/idle are not available until durable storage (Postgres or persistent disk) is added.
- **If using Shared PostgreSQL (Recommended for scheduled refreshes):**
  1. Set `AGMARKNET_REFRESH_ON_STARTUP=false` on the web service (optional once Cron owns refreshes, or keep `true` for cold starts).
  2. Create a **Render Cron Job** pointing to the same repository & branch.
  3. Set **Root Directory** to `backend`, **Build Command** to `pip install -r requirements.txt`, and **Command** to:
     ```bash
     python -m scripts.refresh_mandi_prices --commodities onion tomato
     ```
  4. Choose an owner-approved schedule and share `DATABASE_URL`, `AGMARKNET_RELAY_URL`, and `AGMARKNET_RELAY_TOKEN` via a private Render Environment Group. The government key remains on Vercel.
- **If using SQLite on a Persistent Disk:**
  - Do **not** use a separate Cron Job service (disks cannot be shared across services). Schedule refreshes inside the web service runtime/process using `run_scheduled_mandi_price_refresh()`, pointing to `sqlite:////<mount-path>/fasal_disha.db`.

---

## Step 6 — End-to-End Verification (`demoMode=false`)

1. **API Check (Normal Farmer Flow — Demo Mode Off):**
   Wait ~5–15 seconds after deploy/startup logs confirm the background task finished, then query:
   ```bash
   curl -fsS -X POST https://fasaldisha-backend.onrender.com/analysis/run \
     -H "Content-Type: application/json" \
     -d '{
       "stateId": "maharashtra",
       "districtId": "pune",
       "latitude": 18.5204,
       "longitude": 73.8567,
       "commodityId": "onion",
       "quantityQuintals": 20,
       "radiusKm": 100
     }'
   ```
   Verify in the JSON response:
   - `"demoMode": false`
   - `"forecast": null` and `"nearbyMandis": []`
   - `"decision"`: `"finalRecommendation": "UNAVAILABLE"`, `"decisionConfidence": 0.0`
   - `"livePriceComparison"`:
     - `"refreshStatus.status"` is `"SUCCESS"` (with `"lastSuccessAt"` populated; if `"FAILED"`, prior quotes keep original dates and empty cache never falls back to seeded prices).
     - If AGMARKNET returned `>= 2` matching Pune markets today (e.g. `APMC Pune (Gultekdi)`, `APMC Pimpri Sub-Market, Pune`, `APMC Moshi Sub-Market, Pune` sharing crop, variety, grade, `INR/quintal`, and reporting date): `"comparisonAvailable": true`, quotes display `"source": "AGMARKNET / data.gov.in"`, `"unit": "INR/quintal"`, authentic `"reportedDate"`, `"freshness": "CURRENT"`, and `"estimatedGrossSaleValue"`.
     - If the upstream feed has `< 2` comparable quotes on that date (e.g. only 1 mandi reported or varieties/dates differ): `"comparisonAvailable": false` with the exact `"unavailableReason"` and any available observations shown honestly — never filled with demo values.
   - Repeat with `"commodityId": "tomato"`.

2. **UI Check (`https://fasaldisha.vercel.app`):**
   - Select **Maharashtra → Pune**, **Onion** (and then **Tomato**), leave **Legacy Seeded Demo Mode** unchecked (`demoMode=false`), and submit.
   - Confirm **"Reported Mandi Price Comparison"** appears with real reported prices, `"Estimated Gross Sale Value"`, reporting dates, freshness badges, and `"AGMARKNET / data.gov.in"` source — while legacy forecast charts, synthetic buyer demand cards, sell-or-wait headlines, and take-home estimates remain hidden.
