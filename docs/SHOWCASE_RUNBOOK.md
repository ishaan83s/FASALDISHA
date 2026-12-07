# FasalDisha Showcase Runbook (Before 7:30 AM / 9:30 AM IST Presentation)

> **Scope & Verification Boundary:**  
> - **LIVE Production (`c77071c`):** Intentionally kept untouched by owner for display stability. Do **not** present local continuation features as deployed to production until promoted separately.  
> - **Local Continuation Branch (`feature/decision-engine-continuation`):**  
>   - **LIVE-VERIFIED:** Dec 7 Pune Onion & Tomato quote ingestion (`6e1ce52` prior audit) + live local Open-Meteo weather fetches.  
>   - **FIXTURE-TESTED:** Three-state (`Maharashtra`, `Gujarat`, `Rajasthan`) and expanded-state Best-Supported-Market-Now decision math, negative proceeds, tie-breaks, omitted-unit disclosures, dated-cache fallbacks, and EN/HI mobile UI.  
>   - **BLOCKED FOR LIVE AGMARKNET OUTSIDE PUNE:** Standalone production Mumbai relay (`6e1ce52`) stays Pune-only until an isolated **Vercel `bom1` Preview** of `relay/api/agmarknet-relay.js` is authorized/deployed and run against `backend/scripts/verify_three_state_live.py --prompt-token`.

---

## 1. Supported vs. Explicitly Gated Capabilities

| Capability | Normal Mode (`demoMode=false`, Default) | Explicit Demo Mode (`demoMode=true`) |
|---|---|---|
| **Best Supported Market Now** | **Active** when `>= 2` comparable `REAL`/`CACHED_REAL` quotes match crop, variety, grade, `INR/quintal`, and date window. Ranks by **Estimated Net Proceeds** (`est. gross - est. straight-line transport - entered handling charges`). | Legacy August 2026 seeded ranking (`SEEDED` prices + `SYNTHETIC` buyers) under explicit yellow Demo Banner. |
| **Omitted Upstream Unit Disclosure** | Explicitly discloses `"UPSTREAM_OMITTED_CONVENTION"` when upstream AGMARKNET omits unit tags and enforces per-commodity wholesale quintal bounds (`₹100` veg / `₹500` wheat / `₹1,000` cotton, soybean, mustard). | Demo baseline fixture. |
| **Transport & Distance Labels** | Editable `transportRatePerQuintalPerKm` (default `₹2.5/q/km`) + optional `otherCostPerQuintal` (default `₹0/q`). Distances explicitly labeled **straight-line Haversine** (estimates only, not actual road routes/tolls). | Uses `transportRatePerQuintalPerKm` against seeded baselines. |
| **Live Weather** | **Active** via `GET /weather/live` & Open-Meteo (`REAL`/`CACHED_REAL`), or explicit neutral `UNAVAILABLE` UI if offline. | Deterministic August 2026 Pune heavy-rain fixture for risk-override proof. |
| **Catalog Boundary Clarity** | Separates `VERIFIED_MANDI_CATALOG` states from `NOT_MAPPED_IN_CATALOG` states (explicitly notes our app lacks verified mandi mappings without falsely claiming upstream AGMARKNET has no data). | Legacy demo scope. |
| **7-Day Price Forecast & Buyer Confidence** | **Withheld (`UNAVAILABLE`)** — `decisionConfidence = 0.0`; ML model was trained on synthetic 2025 sine waves (`certified = false`) without validated real multi-day history (`15+` days is an implementation minimum, not proof of accuracy). | Enabled only for explicit legacy Demo inspection. |

---

## 2. Three-State Showcase Scenarios (Normal Mode — `demoMode=false`)

1. **Maharashtra — Pune Onion *(LIVE-VERIFIED on Preview `434cb1a` `bom1` + Fixture Suite)*:**
   - Comparable `Local / Local` quotes across `APMC Pune (Gultekdi)` (`₹2,850`), `APMC Pimpri Sub-Market, Pune` (`₹3,800`), and `APMC Moshi Sub-Market, Pune` (`₹2,650`, 2026-12-07) -> Best Supported Market `APMC Pimpri Sub-Market, Pune` (`₹75,353` net), Open-Meteo `REAL` (`Clear Sky`, `21.3°C`).
   - High user-entered transport (`₹120/q/km`) + handling (`₹50/q`) shifts best supported market back to closest comparable yard (**Gultekdi**).
2. **Gujarat — Ahmedabad Cotton OR Rajkot Cotton *(Catalog/Parser Fixed; Pending Next Live Credential Run)*:**
   - State `Gujarat` (`data-region="gujarat"`): Primary scenario uses `Ahmedabad / Cotton` (`Viramgam APMC`, `Dhandhuka APMC`, cross-boundary `Kadi(Kadi cotton Yard) APMC`); documented alternative hub inside catalog uses `Rajkot / Cotton` (`Rajkot APMC`, `Gondal APMC`, `Jetpur(Dist.Rajkot) APMC`, `JASDAN APMC`, `Dhoraji APMC`).
   - Distinct yards (`Vasana` Onion/Veg vs `Jamalpur`; `Kadi Cotton Yard` vs `APMC Kadi`) remain strictly separate.
3. **Rajasthan — Kota Wheat & Missing-Data Guard *(Catalog/Parser Fixed; Pending Next Live Credential Run)*:**
   - State `Rajasthan`, District `Kota` / `Bundi` / `Baran`, Commodity `Wheat`, Radius `100 km` (`Kota APMC`, `Ramganjmandi APMC`, `Bundi APMC`, `Keshoraipatan APMC`, `Dei APMC`, `Atru APMC`).
   - Switching to single-quote / uncomparable `Mustard` demonstrates refusal to fabricate multi-market advice or fall back to seeded August 2026 prices.

---

## 3. Isolated Local Preview & Connectivity Outage Procedure

1. **Start Isolated Local Backend & Frontend (Never Uses Workspace `fasal_disha.db`):**
   ```bash
   # Populate temp DB using hidden relay token (if owner runs preview relay)
   cd backend
   PYTHONPATH=. .venv/bin/python3.14 scripts/verify_three_state_live.py \
     --db /tmp/fasaldisha_three_state_live.db \
     --relay-url "https://<preview-relay-host>/api/agmarknet-relay" \
     --prompt-token

   # Launch isolated API + UI preview
   DATABASE_URL=sqlite:////tmp/fasaldisha_three_state_live.db PYTHONPATH=. .venv/bin/uvicorn app.main:app --port 8001
   # In a second terminal:
   cd frontend && VITE_API_URL=http://127.0.0.1:8001 npm run dev -- --port 5173
   ```
2. **If Live AGMARKNET Feed Fails / Times Out:**
   - Do **not** delete `/tmp/fasaldisha_three_state_live.db`. Preserved prior real quotes render with original `reportedDate`, `CACHED_REAL` / `DATED_LAST_KNOWN`, amber dated-cache warning banners on both `DecisionHeroCard` and `LiveMarketDecisionCard`, and sanitized outage banner on `LivePriceComparisonCard`.
3. **If Open-Meteo Is Offline:**
   - Weather UI switches to neutral `WEATHER UNAVAILABLE` (`data-weather="unavailable"`) and adds a route-risk limitation bullet while keeping comparable net-proceeds market ranking active.
