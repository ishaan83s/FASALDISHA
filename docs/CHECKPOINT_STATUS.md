# FasalDisha Checkpoint Status (`feature/persistent-market-data`)

> **Active Branch:** `feature/persistent-market-data` (branched cleanly from `origin/main` `a255b7fb67f94a86f559e13c29c8fba6fd8fe8e2` after PR #9 merge)  
> **Overnight Guard Preserved:** Deployed showcase frontend/relay (`main` `a255b7f`) and Render (`a7f4247`), `backup/live-mandi-before-production-sync`, stashes, `/Users/ishaan/.codex/worktrees/local-agmarknet-relay/FASALDISHA`, and local isolated preview servers/scripts (`/private/tmp`) were **NOT** modified. No push, merge, deploy, secret mutation, or external hosting provisioning occurred.

---

## 1. Status Separation Matrix (Verified vs. Mocked vs. Not Executed)

| Capability | Verification Classification | Exact Observed Scope & Honest Boundary |
|---|---|---|
| **Baseline PR #9 Three-State Showcase (`a255b7f` / `a7f4247`)** | **LIVE-VERIFIED (Owner Production Run)** | Owner verified `97` `REAL` quotes imported; production passed **Pune Onion `100km`**, **Kota Wheat `100km`**, and **Ahmedabad Onion `300km`** (Preset D = Onion `20q` `300km` preserved). Production weather hit upstream Open-Meteo `HTTP 429` from Render shared IP. |
| **PostgreSQL URL Normalization, SSL, Pool Bounds & No-Silent-Fallback (`session.py`, `settings.py`)** | **UNIT/MOCK-VERIFIED (SQLAlchemy PG Dialect + URL Builder)** | Verified `postgres://` → `postgresql://` normalization, `sslmode=require` default on non-local hosts without downgrading explicit `verify-full`, Neon autosuspend bounds (`pool_pre_ping=True`, `pool_recycle=300`, `connect_timeout=10`, `pool_size=5`, `max_overflow=5`), strict failure on empty/incomplete URLs, and PostgreSQL `CreateTable` / DDL compilation for `schema_migrations` & `market_refresh_leases`. |
| **Secret & DB Password Redaction (`redaction.py`, `health.py`, `db_migrate.py`)** | **UNIT + API-TESTED** | Verified `mask_database_url(...)` and `redact_secrets(...)` preserve `?api-key=REDACTED` while masking PG passwords/URLs in exceptions, logs, CLI stderr, and `/health` (`database: "unhealthy"` without raw error text). |
| **Versioned Idempotent Migrations, Bulk Seeding & Restart Persistence (`db_migrate.py`, `transfer_quotes_to_postgres.py`)** | **FILE-BACKED SQLITE VERIFIED; LIVE POSTGRES NOT EXECUTED** | Verified running `init_db()` + `seed_database()` + `scripts.db_migrate` twice cleanly, bulk catalog seeding, `REAL` quote + `RefreshRun` survival across `engine.dispose()` restart, partial batch HTTP `429` rollback preserving prior `REAL` quotes & original dates, and dry-run/executed `REAL`-only transfer on isolated `/tmp` SQLite files. **Does NOT substitute for live PostgreSQL runtime execution.** |
| **Live PostgreSQL Runtime Container / Neon Execution (`test_postgres_runtime_integration.py`)** | **NOT EXECUTED** | Docker Desktop daemon unavailable locally (`/Users/ishaan/.docker/run/docker.sock` missing; no local `psql`/`postgres` service running). Gated test skipped explicitly (`SKIPPED`) when `TEST_POSTGRES_URL` is unset. Execute cleanly tomorrow against Neon or Docker via `TEST_POSTGRES_URL`. |
| **Concurrent Refresh Exclusion & Opt-In Periodic Lifecycle Refresh (`agmarknet_service.py`, `refresh_scheduler.py`, `main.py`)** | **MOCKED-TRANSPORT + THREAD/LIFESPAN TESTED** | Default `AGMARKNET_PERIODIC_REFRESH_ENABLED=false` keeps dev/tests deterministic. Verified in-process lock (`_REFRESH_PROCESS_LOCK`) + DB lease table (`market_refresh_leases`, including expired-lease reclaim), `6h` catch-up delay calculation, HTTP `429` `Retry-After` backoff, and clean FastAPI lifespan shutdown cancellation. Note: **in-process scheduler pauses when Render Free sleeps**. |
| **Open-Meteo HTTP `429` Cooldown & Honestly Aged Real Fallback (`weather_service.py`)** | **MOCKED-HTTP VERIFIED** | Verified HTTP `429` (`Retry-After: 120`) triggers bounded cooldown stopping uncached requests cleanly (`UNAVAILABLE` + `Rate-Limited` source label), preserves original `observedAt` under `CACHED_REAL` up to `3h` (`10800s`), and reverts to explicit `UNAVAILABLE` after expiry without fabricating telemetry or bypassing limits. |

---

## 2. Checkpoints on `feature/persistent-market-data`

1. **`a255b7f` (`origin/main`)** — Merged PR #9 three-state release base (Preset D Onion `20q` `300km`, AGMARKNET relay, timing gate).
2. **Checkpoint 1 — Persistent PostgreSQL Hardening, Versioned Migrations, Secret Redaction & CLI Tools:**
   - [redaction.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/config/redaction.py), [settings.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/config/settings.py), [models.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/db/models.py), [session.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/db/session.py), [seed_data.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/db/seed/seed_data.py), [health.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/api/routes/health.py), [db_migrate.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/scripts/db_migrate.py), [transfer_quotes_to_postgres.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/scripts/transfer_quotes_to_postgres.py), [.env.example](file:///Users/ishaan/Desktop/FASALDISHA/backend/.env.example).
3. **Checkpoint 2 — Non-Overlapping Refresh, Opt-In Lifecycle Scheduler, Weather `429` Cooldown, Tests & Rollout Docs:**
   - [http_backoff.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/utils/http_backoff.py), [agmarknet_service.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/services/agmarknet_service.py), [refresh_scheduler.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/services/refresh_scheduler.py), [weather_service.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/services/weather_service.py), [main.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/app/main.py), [test_persistent_db_scheduler_and_weather.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/tests/test_persistent_db_scheduler_and_weather.py), [test_postgres_runtime_integration.py](file:///Users/ishaan/Desktop/FASALDISHA/backend/tests/test_postgres_runtime_integration.py), [POSTGRES_ROLLOUT.md](file:///Users/ishaan/Desktop/FASALDISHA/docs/POSTGRES_ROLLOUT.md), [CHECKPOINT_STATUS.md](file:///Users/ishaan/Desktop/FASALDISHA/docs/CHECKPOINT_STATUS.md).

---

## 3. Exact Verification Commands & Results

- **File-Backed Full Backend Pytest Suite:**
  - Command: `cd backend && DATABASE_URL=sqlite:////tmp/fasaldisha_pg_full3.db PYTHONPATH=. .venv/bin/python -m pytest tests -v --tb=short`
  - Observed result: **90 passed, 1 skipped (`test_postgres_live_migrate_seed_import_restart_and_lease` — `NOT EXECUTED` due to unavailable local Docker/PG daemon), 0 failed** (`5.84s`, `7` existing deprecation/sklearn warnings).
- **Frontend:** Zero frontend files modified on `feature/persistent-market-data`.

---

## 4. Pending Owner Actions (Morning Rollout)

See [POSTGRES_ROLLOUT.md](file:///Users/ishaan/Desktop/FASALDISHA/docs/POSTGRES_ROLLOUT.md) for the exact step-by-step morning checklist:
1. Create free **Neon PostgreSQL 16** database in AWS region nearest Render; copy pooled `postgresql://...` string (`?sslmode=require`) into secret store.
2. *(Optional pre-deploy PG test)* Run `TEST_POSTGRES_URL="$DATABASE_URL" .venv/bin/python -m pytest tests/test_postgres_runtime_integration.py -v` on a scratch database/branch, or run `.venv/bin/python -m scripts.db_migrate` + `.venv/bin/python -m scripts.db_migrate --check-only` on the Neon DB.
3. Run `.venv/bin/python -m scripts.refresh_mandi_prices --states maharashtra gujarat rajasthan` with relay credentials to populate Neon authentically.
4. Set `DATABASE_URL`, PG pool/SSL vars, and `AGMARKNET_PERIODIC_REFRESH_ENABLED=true` (`21600`s, catch-up `true`, `AGMARKNET_REFRESH_ON_STARTUP=false`) on Render and deploy approved release branch.
