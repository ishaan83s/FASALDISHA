# FasalDisha Showcase Runbook (9:30 AM IST Presentation)

> **Scope & Honesty Standard:** This runbook reflects only verified behavior on branch `feature/decision-engine-continuation`. Live authenticated AGMARKNET refresh credentials (`AGMARKNET_RELAY_URL`, `AGMARKNET_RELAY_TOKEN`, `DATA_GOV_API_KEY`) are not present in this local workspace, so multi-state Gujarat and Rajasthan end-to-end decision flows are verified against realistic fixture suites while Maharashtra Pune Onion/Tomato prices were also verified live against production AGMARKNET on Dec 7–8 IST.

---

## 1. What Is Supported vs. Explicitly Gated

| Capability | Normal Mode (`demoMode=false`, Default) | Explicit Demo Mode (`demoMode=true`) |
|---|---|---|
| **Best Supported Market Now** | **Active** whenever `>= 2` comparable `REAL`/`CACHED_REAL` quotes match crop, variety, grade, `INR/quintal`, and date window. Ranks by **Estimated Net Proceeds** (`gross - est. transport - entered handling charges`). | Legacy August 2026 seeded ranking (`SEEDED` prices + `SYNTHETIC` buyers) under explicit yellow Demo Banner. |
| **Transport & Handling Inputs** | Editable `transportRatePerQuintalPerKm` (default `₹2.5/q/km`) + optional `otherCostPerQuintal` (default `₹0/q`). Distances clearly labeled **straight-line Haversine** (not Google Maps road distance). | Uses `transportRatePerQuintalPerKm` against seeded baselines. |
| **Live Weather** | **Active** via `GET /weather/live` & Open-Meteo (`REAL`/`CACHED_REAL`), or explicit `UNAVAILABLE` with neutral UI if offline. Severe live weather triggers perishability transit caution. | Uses deterministic August 2026 Pune heavy-rain fixture for risk-override proof. |
| **Regional Animated Hero** | **Active** across Maharashtra, Gujarat, Rajasthan, and Default India scenes with night/weather sync, `prefers-reduced-motion`, and Pause/Play control. | Same visual scene with explicit Demo tags. |
| **7-Day Price Forecast & Hold/Wait Advice** | **Withheld (`UNAVAILABLE`)** — real multi-day history is insufficient (`<15` days) and existing XGBoost artifacts were trained on synthetic 2025 sine waves. | Enabled for legacy demo inspection only. |
| **Buyer Demand & Arbitrary Confidence** | **Withheld (`UNAVAILABLE`)** — `decisionConfidence = 0.0`; replaced with factual assumption & data-basis disclosures. | Synthetic demo buyer counts shown with `SYNTHETIC` badge. |

---

## 2. Three-State Showcase Scenarios (Normal Mode — `demoMode=false`)

### Scenario 1 — Maharashtra: Pune Onion *(Verified in Production + Fixture Suite)*
- **Inputs:** State `Maharashtra`, District `Pune`, Coordinates `18.5204°N, 73.8567°E`, Commodity `Onion`, Quantity `20 q`, Radius `100 km`.
- **What to show:**
  1. Comparable `Local / Local` quotes across `APMC Pune (Gultekdi)` (`₹2,850/q`), `APMC Pimpri Sub-Market, Pune` (`₹3,800/q`), and `APMC Moshi Sub-Market, Pune` (`₹2,650/q` — Dec 7 live production observation) while `Onion Green` is excluded.
  2. Best Supported Market selects **Pimpri** (`SELL_AT_RECOMMENDED_MANDI`) with transparent straight-line transport deduction (`₹2.5/q/km`) and withheld 7-day timing advice.
  3. **Live Cost Sensitivity Proof:** Enter high transport rate (`₹120/q/km`) + handling (`₹50/q`) -> decision shifts to closer **APMC Pune (Gultekdi)** (`SELL_NOW`).

### Scenario 2 — Gujarat: Ahmedabad Cotton *(Verified via Fixture Integration Suite)*
- **Inputs:** State `Gujarat`, District `Ahmedabad`, Coordinates `23.0225°N, 72.5714°E`, Commodity `Cotton`, Quantity `30 q`, Radius `100 km`, Transport `₹3.0/q/km`, Other Charges `₹25/q`.
- **What to show:**
  1. Gujarat landscape (`data-region="gujarat"`) + live Open-Meteo telemetry.
  2. Verified Gujarat APMCs (`Bavla`, `Dholka`, `Kadi`, `Unjha`) with `Shankar-6 / FAQ` compared cleanly while `Local` variety (`Kadi`) stays uncombined and `Cotton Seed` is excluded.
  3. Recommends highest net-proceeds yard (**APMC Dholka**) after transport + handling charges.
- **Note on Live Provider Availability:** Requires deploying updated `relay/api/agmarknet-relay.js` (expanded from Pune-only to Maharashtra/Gujarat/Rajasthan) and running `python -m scripts.refresh_mandi_prices --states gujarat --commodities cotton` with live credentials.

### Scenario 3 — Rajasthan: Kota Wheat & Missing-Data Guard *(Verified via Fixture Integration Suite)*
- **Inputs:** State `Rajasthan`, District `Kota`, Coordinates `25.1800°N, 75.8300°E`, Commodity `Wheat`, Quantity `50 q`, Radius `100 km`.
- **What to show:**
  1. Rajasthan landscape (`data-region="rajasthan"`) + cross-district comparison (`APMC Kota (Bhamashah)`, `APMC Bundi`, `APMC Baran`).
  2. **Negative/Insufficient-Data Proof:** Switching to `Mustard` with only 1 valid market (plus a `< ₹100` unit anomaly excluded) displays the single quote honestly and marks the multi-market recommendation `UNAVAILABLE` without falling back to `2026-08-21` seeded prices.

---

## 3. Live Connectivity & Outage Fallback Procedure

1. **Before Demo (If Live Relay Credentials Are Available in Local `.env`):**
   ```bash
   cd backend
   PYTHONPATH=. .venv/bin/python -m scripts.refresh_mandi_prices --states maharashtra gujarat rajasthan --commodities onion tomato wheat mustard cotton soybean potato
   ```
   Confirm `status: "SUCCESS"` and non-zero `quotes_stored` in the redacted JSON summary.
2. **If Live AGMARKNET Relay Fails / Times Out During Showcase:**
   - **Do NOT reset the database.** Prior authentic quotes remain preserved with their original `price_date` (`CACHED_REAL` / `DATED_LAST_KNOWN`).
   - Both `DecisionHeroCard` (`DATED CACHE MARKET COMPARISON`) and `LiveMarketDecisionCard` automatically surface the amber dated-cache banner showing exact `reportedDate` and `ageDays`, plus the generic sanitized outage alert on `LivePriceComparisonCard`.
3. **If Open-Meteo Weather Is Offline:**
   - Weather card & hero render neutral `WEATHER UNAVAILABLE` (`data-weather="unavailable"`) and add a limitation note while keeping market net-proceeds comparisons functional.
4. **If Demonstrating Legacy 7-Day Forecast / Risk Override (Optional):**
   - Explicitly check **`Legacy Seeded Demo Mode`** on the input form so the yellow `Legacy Demo Mode Active (Not Live Market Quotes)` banner stays clearly visible.

---

## 4. Remaining External Blockers
- **Credentials & Live Relay Deployment:** `AGMARKNET_RELAY_URL`, `AGMARKNET_RELAY_TOKEN`, and `DATA_GOV_API_KEY` are absent in this local workspace, and the live Vercel relay on `main` still restricts queries to `Maharashtra/Pune/Onion|Tomato` until owner deployment.
- **ML Forecasting:** Requires >=15 days of authentic daily AGMARKNET history per market/commodity plus retraining and chronological backtesting before enabling normal-mode hold-vs-sell advice.
- **Google Maps Routing:** Deferred; road distance/travel times require server-side API key + billing configuration.
