# Frontend Audit, Selective Restoration & Honest UI Design Notes

> **Branch:** `feature/persistent-market-data`  
> **Inspected Baseline:** `feature/redesigned-ui-live-apis`, legacy `c77071c`, `origin/main` (`a255b7f`)  
> **Scope Constraints Preserved:** No whole-app rewrite, no added npm dependencies, no live radar imagery claims without permitted feeds, no invented data/paid APIs, no ML/maps/multicrop/catalog expansion, and Preset D (`Ahmedabad Onion 20 q / 300 km`) preserved.

---

## 1. Inspected Gaps & Bugs Fixed

| Element | Prior State on `a255b7f` | Restored / Fixed Implementation | Reason & Safety Boundary |
|---|---|---|---|
| **Radar-Style Market Proximity Panel (`MandiLocationRadarMap.tsx`, `ResultsDashboardPage.tsx`)** | Component existed on disk yet rendered **only** in Demo Mode (`demoMode=true`). Normal Mode had no spatial market visualization. | Restored into Normal Mode sidebar above weather, supporting `liveMarketDecision.rankedOptions`, quotes-only observations, empty-radius states, and optional catalog `latitude`/`longitude`. | Strictly separated **decorative sweep animation** + Haversine distance scan (`Decorative Spatial Scan • Not Live Weather Radar`) from precipitation radar. |
| **Open-Meteo Point Telemetry vs. Weather Radar (`WeatherImpactCard.tsx`, `WeatherImpactCard.module.css`, `en.ts`, `hi.ts`)** | `observedAt` was not surfaced in card UI, subtitle contrast was low (`alpha 0.6–0.72`), and navbar tagline still said `Live Weather Routing`. | Added `Observed: {time}` timestamp (for live & aged `429` cached fallback), explicit `"Point forecast only (not precipitation radar)"`, WCAG contrast bump (`alpha 0.86–0.90`), and `"Live Point Weather"` navbar tagline. | Ensures HTTP `429` aged-cache weather displays honest timestamp provenance and never implies precipitation radar or route safety. |
| **Timing Pill Purity (`LocationContextBar.tsx`)** | Only showed legacy `Best Day: Day X` when `forecast` existed; no timing chip shown in Normal Mode. | Guarded `bestDayPill` strictly on `result.demoMode && forecast` and added `7d Timing: Withheld` badge in Normal Mode. | Prevents timing leakage and keeps the 7-day withholding decision explicit at the top of results. |
| **Desktop & Mobile Table / Header Layout (`App.tsx`, `LiveMarketDecisionCard.tsx`, `LivePriceComparisonCard.tsx`)** | Verified via live headless browser (`1280×800` & `390×844`): (1) Mobile `<header>` brand touched `New Search` button (`0 px` gap); (2) Desktop Net Proceeds table overflowed container by `157.75 px` (`835.75 px` vs `678 px`); (3) Mobile Reported Mandi Quotes remained a wide 7-column `<table>`; (4) Clustered Pune nodes (`2.93–15.86 km`) overlapped center labels. | (1) Compact mobile header padding/gap (`15.66 px` gap); (2) Compact 6-column Net Proceeds desktop table (`676 px <= 678 px`); (3) Mobile stacked quote cards (`sm:hidden`) on `LivePriceComparisonCard`; (4) Center origin standoff (`44 px`) + 2D node separation in `MandiLocationRadarMap`. | Verified on actual Desktop (`1280×800`) and Mobile (`390×844`) viewports with zero page overflow and zero console/network errors. |
| **Reduced Motion & Accessibility** | SVG scan spin/pulse lacked pause button & `motion-reduce:animate-none`; preset/radius buttons lacked `aria-pressed`; SVG markers lacked keyboard fallback. | Added `prefers-reduced-motion` listener, Tailwind `motion-reduce:animate-none`, manual Pause/Play toggle, keyboard `tabIndex`/`onKeyDown` on SVG nodes, accessible quick-select market pills, and `aria-pressed` states on presets/radius controls. | Supports EN/HI, light/dark themes, keyboard navigation, and reduced-motion accessibility. |

---

## 2. Intentionally Deferred / Excluded Legacy Elements (With Reasons)

1. **Live Precipitation / Storm Radar Imagery:** Intentionally omitted. Open-Meteo `forecast` returns single-coordinate weather telemetry, not radar reflectivity tiles or storm cell polygons; adding live radar imagery later requires an explicitly permitted radar tile feed with real scan timestamps.
2. **Road Turn-by-Turn Navigation / Google Maps Routing:** Intentionally omitted per owner scope boundaries. Distances remain transparently labeled as `STRAIGHT_LINE_HAVERSINE`.
3. **7-Day Price Trend Chart, Synthetic Buyers & Analysis Confidence Card in Normal Mode:** Kept isolated inside explicit `demoMode=true` (`Result` bannered as Legacy Demo Mode) because real multi-year AGMARKNET training series and verified buyer feeds are not yet established.
