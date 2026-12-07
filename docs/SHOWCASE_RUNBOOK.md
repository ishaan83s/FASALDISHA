# Showcase and controlled release runbook

Production frontend/backend intentionally remain at `c77071c2583e106a4554725ee4f501008707cf19`. Main is `6e1ce52`; this branch is not a production release. Local testing uses a separate SQLite database and protected Mumbai relay Preview at `434cb1a`.

## Verified scenarios — December 8 IST

Keep Legacy Seeded Demo Mode OFF. Reports are dated December 7. These selected scenarios do not establish coverage for every city or crop.

- Pune Onion: preset A, 25 quintals, 120 km; comparable Local/Local quotes from Gultekdi, Pimpri and Moshi. Pimpri wins under the displayed cost assumption. The authenticated CLI also verified 20 quintals/100 km, estimated net ₹75,353.
- Kota Wheat: preset C, 50 quintals, 100 km; comparable Other/Local quotes from Dei, Ramganjmandi and Atru. Ramganjmandi wins, estimated net ₹135,455 in the authenticated CLI.
- Ahmedabad Onion: preset D, 20 quintals, explicitly 300 km; Other/FAQ quotes from Vasana (₹2,850/q) and Surat (₹2,750/q). At 23.0225/72.5714, Vasana gives estimated net ₹56,831.40 versus Surat ₹44,615. Surat is about 207.7 km straight-line; do not imply both markets are local. Independently verified from downloaded authentic records and through the local UI. Different coordinates change transport costs.

Ahmedabad/Rajkot Cotton correctly withhold comparison because varieties/grades differ. Do not merge incompatible lots or weaken the two-market rule. Nashik Tomato is not an accepted live showcase example.

Local, uncommitted evidence: `/private/tmp/fasaldisha-three-state-preview-result.json` records authenticated imports, auth/input tests and analyses; `/private/tmp/fasaldisha-gujarat-onion-live-analysis.json` records the additional Gujarat analysis using a copy of those authentic records. `/private/tmp/fasaldisha-full-preview-state.json` identifies the running isolated DB/processes. No secrets are saved in these reports.

## Demonstration

Open `http://127.0.0.1:5173`; API is `http://127.0.0.1:8001`. Automatic price refresh is disabled on this local server and no relay credentials persist in it. Prices retain their original dates and age normally; weather is fetched separately.

Show crop, variety/grade, date and source, then gross proceeds minus estimated transport and entered handling charges. Haversine distances are straight-line estimates, not road routes. ₹2.5/q/km is editable. Upstream units were omitted: ₹/quintal is a disclosed convention, not proven by numeric floors. Point weather cannot establish road safety. ML timing remains disabled: training history is synthetic and the loaded encoder has a 1.9.0-to-1.9.1 compatibility warning.

## Coordinated production release — owner approval required

1. Approve the final PR SHA and release window. Inspect auto-deploy before merging: main updates can deploy both Vercel projects automatically; Render auto-deploy was disabled for the rollback. Do not merge and assume production stays frozen.
2. Record current frontend/backend/relay deployment IDs and configuration metadata; back up the actual production DB. Verify schema compatibility and persistent storage. Code rollback does not undo DB/config changes.
3. Build from the approved SHA. Frontend uses the production Render API URL. Relay root is `relay`, region `bom1`. Keep secrets server-side and verify production token pairing privately. Production relay URL is `https://fasaldisha-agmarknet-relay.vercel.app/api/agmarknet-relay`, never the protected Preview URL.
4. Deploy the expanded relay first. Verify missing/invalid auth 401, malformed input 400, authenticated state/crop queries and safe errors. Current production relay still uses the old Pune pilot.
5. Deploy Render at the approved SHA using its existing build/start configuration. Verify migrations, health and bounded live imports; confirm original dates, unit disclosures, all three scenarios and unavailable/mismatched-quote handling before frontend promotion. Never copy the local evidence DB into production.
6. Promote the matching frontend after backend acceptance. Repeat actual form tests for the three examples, EN/HI and a narrow screen. Verify stale-data/weather-outage behavior and record released IDs.

## Rollback

Known legacy frontend deployment: `53nFzUW2JDNyY6bwsRDUkFyXxgFJ`, source `c77071c`. Render legacy deployment: `dep-dcbh1vek1f9s73cdhc00`, same source. Confirm these deployments still exist immediately before release; retention is not guaranteed.

Restore the legacy frontend deployment and explicitly deploy Render commit `c77071c2583e106a4554725ee4f501008707cf19` while retaining current secrets/config. Avoid historical rollback actions that silently restore old environment variables. DB restoration requires a reviewed recovery plan; never delete current data automatically. Roll back the relay separately to its prior `6e1ce52` deployment only if needed. Verify health, frontend/API compatibility and the expected legacy analysis. Describe restored seeded/demo behavior honestly. Preserve the feature branch and all ongoing work.

## Final release preparation checks

Frontend lint, SSR checks and production build passed. Relay: 42 passed. Backend: 82 passed with isolated file-backed SQLite (7 known warnings). An initial in-memory SQLite invocation failed with missing tables across app/test connections; corrected file-backed invocation passed. No production database was involved.
