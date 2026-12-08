# Morning PostgreSQL Rollout Checklist (Neon FREE + Render)

## Local Neon CLI connection setup

The workspace is linked locally to the owner-selected Neon project and its `production` branch. `neon deploy` reviewed a Postgres-only no-change plan and pulled `DATABASE_URL` (pooled) and `DATABASE_URL_UNPOOLED` (direct) into the ignored workspace `.env.local`. Keep this file private; `.neon` is also ignored.

The Python backend loads workspace `.env.local`, then backend `.env` and `.env.local`, with process environment taking precedence. The browser continues calling the backend API; never use a `VITE_` prefix for database credentials or put database connections in React code. Use the direct connection for migrations and the pooled connection for application traffic. Do not run the PostgreSQL runtime integration suite against this linked production branch; use the separate disposable `pg-validation` database.

Local verification: both connections passed read-only `SELECT 1` and client-side TLS checks. No schema migrations, catalog seeding, imports, or production service changes were performed during connection setup. The PostgreSQL runtime gate has since passed on the separate `pg-validation` branch, using mocked HTTP fixture records; production migrations and fresh live-data acceptance remain separate steps.

> **Scope & Guardrails:** Production frontend/backend were intentionally restored to legacy `c77071c` by the owner. Frontend recovery deployment: `53nFzUW2JDNyY6bwsRDUkFyXxgFJ`; Render rollback: `dep-dcbiceivcj2c738isvlg`. Main and the expanded relay remain `a255b7f`. Do **NOT** change these deployed services overnight. Execute these steps only during your planned morning rollout window. Never commit or paste raw `DATABASE_URL` passwords or API tokens into Git, logs, screenshots, or chat.

---

## 1. Why Neon FREE PostgreSQL (vs. Render Free PostgreSQL)

- **Render Free PostgreSQL expires after 30 days** and deletes the instance if not upgraded.
- **Neon FREE PostgreSQL (`1 GB` free tier)** stores data separately from Render container restarts/redeploys, subject to Neon plan/account limits and supports standard `postgresql://` over TLS (`sslmode=require`).
- **Autosuspend & Pooling Readiness Already Built Into Code:**
  - `backend/app/db/session.py` normalizes `postgres://` → `postgresql://`, enforces `sslmode=require` by default on non-local hosts without downgrading URL-specified `verify-full`/`require`, enables `pool_pre_ping=True`, `pool_recycle=300`, `pool_size=5`, `max_overflow=5`, `pool_timeout=15`, and `connect_timeout=10` so Neon cold-start wakeups (~1–4s) reconnect cleanly.
  - `market_refresh_leases` uses transactional SQL rows (instead of session-locked `pg_try_advisory_lock`), so concurrency exclusion works identically on **Neon `-pooler` (PgBouncer)** and direct Neon connections.
  - If `DATABASE_URL` points to PostgreSQL and is unreachable or malformed, **the backend fails closed cleanly and never falls back silently to local SQLite.**

---

## 2. Exact Morning Neon Setup Fields (Owner Actions)

Create **one** free Neon project/database under your Neon account:

| Neon Dashboard Field | Recommended Morning Choice | Notes |
|---|---|---|
| **Cloud Provider** | AWS | Matches standard managed hosting routing |
| **PostgreSQL Version** | **PostgreSQL 16** (or 15+) | Matches compiled SQLAlchemy 2.0 `postgresql` dialect + `psycopg2-binary>=2.9.9` |
| **Region** | **Asia Pacific (Singapore `aws-ap-southeast-1`)** or closest AWS region to your Render web service | Match Render region (`Singapore` / `Oregon` / etc.) to minimize TLS RTT per query |
| **Plan / Compute** | **Free Plan** (`0.5–1 GB` / default free compute with autosuspend after 5m idle) | Sufficient for FasalDisha catalog + thousands of daily quotes; monitor storage in Neon console |
| **Connection String Type** | Copy the **Pooled** connection string (`-pooler`) or Direct string with `?sslmode=require` | Both work; keep full password strictly in your password manager & Render Environment |

**Masked Owner `DATABASE_URL` Pattern (Substitute Only in Render / Local Shell):**
```text
postgresql://neondb_owner:<PASSWORD>@ep-<project-id>-pooler.<region>.aws.neon.tech/neondb?sslmode=require
```
*(Verify `?sslmode=require` is present. Never share or commit the actual `<PASSWORD>`.)*

---

## 3. Render Backend Environment Variables (Morning Rollout Only)

On the **existing Render backend service (`fasaldisha-backend`, Root Directory `backend`)**, set/update in **Environment** (keep existing `AGMARKNET_RELAY_URL`, `AGMARKNET_RELAY_TOKEN`, `CORS_ORIGINS`, etc. intact):

| Variable | Recommended Value | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql://neondb_owner:<PASSWORD>@...neon.tech/neondb?sslmode=require` | Persistent shared Neon PostgreSQL database |
| `DB_SSL_MODE` | `require` | Explicit TLS floor if omitted from URL |
| `DB_CONNECT_TIMEOUT_SECONDS` | `10` | Bounded Neon cold-wake timeout |
| `DB_POOL_SIZE` | `5` | Modest connection pool for Render Free + Neon Free |
| `DB_MAX_OVERFLOW` | `5` | Burst ceiling |
| `DB_POOL_RECYCLE_SECONDS` | `300` | Recycle idle connections before Neon/NAT closes them |
| `AGMARKNET_PERIODIC_REFRESH_ENABLED` | `true` | Opt-in in-process 6-hour scheduler with startup catch-up |
| `AGMARKNET_PERIODIC_REFRESH_INTERVAL_SECONDS` | `21600` | `6` hours between successful runs |
| `AGMARKNET_PERIODIC_STARTUP_CATCHUP_ENABLED` | `true` | Immediately refreshes on boot/wake if no `SUCCESS` run within 6h |
| `AGMARKNET_REFRESH_ON_STARTUP` | `false` | Let the periodic coordinator handle catch-up without duplicate tasks |
| `OPEN_METEO_RATE_LIMIT_COOLDOWN_SECONDS` | `300` | Back off 5m (or upstream `Retry-After`, max 30m) on Open-Meteo `429` |
| `OPEN_METEO_STALE_FALLBACK_MAX_AGE_SECONDS` | `10800` | Serve honestly aged `CACHED_REAL` weather up to 3h while preserving original `observedAt` |

*(Dev/test defaults stay `AGMARKNET_PERIODIC_REFRESH_ENABLED=false` and `sqlite:///./fasal_disha.db` unless overridden.)*

---

## 4. Preferred Clean Initialization & Authentic Re-Import

The **cleanest and safest morning procedure** is initializing a fresh Neon schema + catalog and pulling authentic current quotes directly through the authenticated Mumbai relay (`bom1`):

1. **Before switching live Render traffic**, run idempotent migration & catalog seed locally (or via Render Shell once deployed) using your temporary shell variable (never saved to repo files):
   ```bash
   cd backend
   export DATABASE_URL='postgresql://neondb_owner:<PASSWORD>@<host>/neondb?sslmode=require'

   # 1. Initialize tables, apply versioned migrations (0001, 0002), and seed catalog bulk-idempotently
   .venv/bin/python -m scripts.db_migrate

   # 2. Verify idempotency (second run applies 0 new migrations) and inspect counts
   .venv/bin/python -m scripts.db_migrate --check-only
   ```
   *(All URL passwords in CLI output are automatically masked as `<REDACTED>`.)*

2. **Populate authentic live quotes into Neon** (using your configured `AGMARKNET_RELAY_URL` + `AGMARKNET_RELAY_TOKEN`):
   ```bash
   cd backend
   # Supply AGMARKNET_RELAY_URL / AGMARKNET_RELAY_TOKEN in shell env without printing/committing
   .venv/bin/python -m scripts.refresh_mandi_prices --states maharashtra gujarat rajasthan
   ```
   Expected result: exit code `0`, `status: "SUCCESS"`, `quotes_stored > 0`, `database_dialect: "postgresql"`.

3. **Run Read-Only Persistence Verification After Reconnecting:**
   ```bash
   cd backend
   .venv/bin/python -m scripts.db_migrate --check-only
   ```
   Confirm `real_quotes > 0` and `refresh_runs >= 1`.

### Secondary Optional Fallback: Transferring Existing Verified `REAL` Quotes from SQLite
Use [transfer_quotes_to_postgres.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/scripts/transfer_quotes_to_postgres.py) **only** if `data.gov.in` is unreachable during morning rollout and you already hold verified `REAL` quotes in a local SQLite `.db` file:
- Dry-run is the **default** (writes nothing), transfers **only** `REAL`/`CACHED_REAL` rows (`source != 'SEEDED'`, `fetched_at IS NOT NULL`) + `MarketRefreshRunModel` history, and never promotes `SEEDED` demo rows as `REAL`:
  ```bash
  cd backend
  # Inspect plan first (DRY_RUN)
  .venv/bin/python -m scripts.transfer_quotes_to_postgres \
    --source-url sqlite:///./fasal_disha.db \
    --target-url "$DATABASE_URL"

  # Execute only after verifying dry-run counts
  .venv/bin/python -m scripts.transfer_quotes_to_postgres \
    --source-url sqlite:///./fasal_disha.db \
    --target-url "$DATABASE_URL" \
    --execute
  ```

---

## 5. Acceptance Checks (Before Production Cutover and Again After Deployment)

0. **Live PostgreSQL gate:** Run the integration suite against a disposable local Postgres database or separate Neon test branch. A skipped suite or SQLite/DDL-only test is not acceptance. Do not point integration tests at production data.
1. **`GET /health`**: returns HTTP `200`, `"status": "healthy"`, `"database": "healthy"` (if degraded, returns `"unhealthy"` with zero leaked DB strings).
2. **Idempotency & Restart Persistence**: restart/redeploy Render service, then confirm quotes & `market_refresh_runs` persist in Neon (`db_migrate --check-only` shows identical `applied_migrations` `["0001_initial_compatibility_schema", "0002_refresh_leases_and_lookup_indexes"]` and untouched `real_quotes`).
3. **Showcase Scenarios (`demoMode=false`)**:
   - **Maharashtra — Pune Onion (`100 km`)**: Supported multi-market live decision (`LIVE_SUPPORTED_DECISION`).
   - **Rajasthan — Kota Wheat (`100 km`)**: Supported live decision across mapped Rajasthan yards (`Kota` / `Bundi` / `Baran` depending on daily arrivals).
   - **Gujarat — Ahmedabad Onion (`300 km`)**: Supported live decision across `Vasana` / `Surat` (preserving Preset D = Onion `20q` `300km`).
4. **Open-Meteo Rate-Limit Handling**: if Open-Meteo returns `429`, check logs show bounded cooldown instead of tight retry bursts; UI shows either honestly aged `CACHED_REAL` telemetry (preserving original `observedAt`) or explicit `WEATHER UNAVAILABLE`.

---

## 6. Backup & Rollback Plan

- **Before rollout:** Record the currently deployed frontend/backend legacy SHA (`c77071c`) and their deployment IDs above. Keep the candidate PostgreSQL database separate from the legacy SQLite service. Back up the candidate DB before migrations.
- **Database safety:** Schema migrations are additive (`CREATE TABLE IF NOT EXISTS` / `ALTER TABLE ADD COLUMN` / `CREATE INDEX IF NOT EXISTS`) and never drop/truncate tables or relabel rows. Failed/partial fetches or HTTP `429` roll back atomically, leaving prior `REAL` quotes and their original report dates untouched.
- **Instant rollback on Render:**
  1. Restore the matching legacy frontend and Render `c77071c` together, retaining current secrets. Restore the previous DATABASE_URL configuration (currently absent/SQLite) only as part of that coordinated recovery; clearing it by itself starts an empty local cache and does not restore the prior service. Never point the legacy backend at the new PostgreSQL database during rollback.
  2. Neon data stays intact untouched for forensic inspection or branch restore in the Neon console.

---

## PostgreSQL validation evidence

Real Neon PostgreSQL validation on `pg-validation` passed (87.39s). Repeated migration/seed/import was idempotent; previously stored observations survived reconnect and a partial upstream outage; another database connection could not acquire an existing refresh lease. A separate process verified the same rows using the pooled endpoint over client TLS. The upstream HTTP fixture is intentionally mocked; this is database acceptance, not evidence of new AGMARKNET retrieval. Production Neon was checked read-only and still has zero public tables. SQLite regressions: 93 passed; the one gated PG test was run separately against Neon.

## 7. Explicit Operational Limitations (Read Before Display)

1. **In-Process Scheduling Pauses When Render Free Sleeps:**
   - Enabling `AGMARKNET_PERIODIC_REFRESH_ENABLED=true` solves durable persistence in Neon + non-overlapping 6-hour refreshes **while the web process is awake** + automatic startup catch-up on wake.
   - Because Render Free web services spin down after ~15 minutes of inactivity, **unattended 24/7 cron execution while asleep requires a separate approved external cron trigger or paid always-on worker later**.
2. **Actual PostgreSQL Runtime Tests Locally:**
   - Docker remains optional: the previously unexecuted test has now passed against real Neon PostgreSQL on the isolated `pg-validation` branch in [test_postgres_runtime_integration.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/tests/test_postgres_runtime_integration.py) via `TEST_POSTGRES_URL`.
3. **Storage & Quota Awareness:**
   - Check Neon storage usage (`1 GB` free cap) occasionally; current FasalDisha catalog + ~100–300 daily quotes use a few megabytes.
   - Respect upstream `data.gov.in` & Open-Meteo rate limits cleanly (`6h` market refresh interval + bounded `Retry-After` backoff; zero IP rotation/bypass).
