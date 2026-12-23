# JalRakshak Frontend Status — v3 Editorial Scientific Redesign

Updated: 2026-12-23
Scope: `frontend/` and `handoff/` only. Backend Python modules, ML artifacts, training scripts, and `evaluation/` files were untouched.

## Design Direction & Token System
Aesthetic: Editorial scientific minimalism combined with an industrial laboratory control system.
- Background `#F5F7F6`, surface `#FFFFFF`, primary text `#142823`, secondary text `#62746C`, accent `#087F73`, dark navigation `#102D28`, borders `#DCE5E0`, warning `#B7791F`, critical `#C34444`.
- Typography: `Manrope` (headings/UI), `DM Sans` (body/tables/forms), `IBM Plex Mono` (measurements, IDs, scores) with offline-safe system fallbacks and `tabular-nums`.
- 4px spacing scale, 6–10px radii, 1px hairline borders, minimal shadows, zero pastel pill spam, zero icon-per-label clutter.

## Completed Screens
1. **Login (`#portal-login`, `public_app:app` only):** Split composition with inline-encoded 19 KB WebP macro water-surface photograph (`#102D28` pine-teal ripples) so it loads with zero 401 requests or offline failures against `public_app.py`'s `PUBLIC` allowlist, paired with a clean credential form.
2. **Job Entry (`#portal-job`, `public_app:app` only):** Operational entrance for pasting an assigned Job ID, reopening session-recent jobs, and (admin only) creating a new job directly.
3. **Application Shell:** Compact `224px` (`196px` at `<=1140px`) `#102D28` vertical sidebar with persistent active job, account controls, API readiness dot, and slide-over mobile drawer at `<=900px`. Prominent screening-only notice containing `"cannot certify drinking water"` remains visible across all views.
4. **Overview (`#view-overview`):** Hairline-divided summary ledger strip (replaces 4-card KPI grid), wide 656-point Classification × Anomaly decision space scatter plot with border-left signal breakdown rail, and prioritized laboratory follow-up queue table with reference records (`WQ-0047`, `WQ-0113`).
5. **Manual Sample Entry (`#view-entry`):** Laboratory worksheet grouping all 9 canonical API inputs into 4 logical chemical sections (`Acidity and mineral balance`, `Solids and ionic strength`, `Disinfection and organics`, `Optical clarity`), aligned 3-column desktop grid, inline units/ranges/validation, and dominant `Analyse Sample` button.
6. **Analysis Results (`#view-results`):** Dedicated flagship demo screen reached immediately upon screening. Clear reading order: sample identity & summary band (single contextually primary Analyst CTA), 4-column readout ledger (pH Ridge estimate, class-0 review score candidly labelled non-calibrated, anomaly rarity score, K-Means cluster medians), disagreement explanation band, `±σ` deviation profile + **live sample pinned inside the 656-record holdout decision space**, Phase 3 training IQR deviations table, submitted measurements, and follow-up recommendations.
7. **Disagreements (`#view-disagreements`):** Interactive 2×2 agreement matrix, live deviation inspector, unclipped search input, and paginated divergence-sorted explorer.
8. **Model Analytics (`#view-analytics`):** Holdout vs validation split toggle, Regression table/bars/observed-vs-predicted scatter (candid weak-signal note `R² = 0.007`), Classification table/confusion matrix, Phase 3 7-classifier & review-budget sensitivity tables, K-Means k=2..6 silhouette/ARI chart, interactive cluster scatter, and `/validation_profiles.png` PCA figure.
9. **Batch CSV (`#view-batch`):** Native `POST /api/v1/screen-csv` upload using server-parsed `row.measurements`, ledger summary, filter tabs, `Explain batch` (up to 100 rows), CSV export, and row-click straight into `Analysis Results`.
10. **Admin (`#view-admin`, authenticated `admin` only):** Inline job creation & operator assignment forms, session-managed job directory table with Copy ID / Open actions, and live active-job sample & Analyst activity tables (`GET /api/v1/jobs/history`) with full paginated JSON export.
11. **AI Analyst Drawer (`frontend/analyst.js`):** Contextual evidence briefing drawer routed strictly through same-origin `POST /api/v1/analyst` (never calls Gemini from browser). Includes suggested questions, live sample/batch context bar, Markdown report download, deterministic fallback notes, and explicit `409` guidance for unscreened hosted samples.

## Files Modified
- `frontend/index.html`
- `frontend/style.css` (includes inline base64 WebP login water photograph)
- `frontend/charts.js` (added `highlightPoint` cohort overlay + v3 palette)
- `frontend/portal.js` (full Login / Job Entry / Admin / `JalPortalReady` integration preserving `X-Jalrakshak-Request: 1` & `X-Jalrakshak-Job`)
- `frontend/analyst.js` (v3 editorial drawer styling + scroll-to-top of new briefing + `409` message)
- `frontend/app.js` (worksheet groups, dedicated Results screen, single primary CTA, mobile drawer lock, waits for `JalPortalReady`)

Unchanged & preserved: `frontend/evaluation_snapshot.json`, `frontend/phase3_snapshot.json`, `frontend/validation_profiles.png`.

## Verification Summary
- **JS syntax & static scans:** `node --check` passed on all 4 JS files. Zero hardcoded `localhost`, `127.0.0.1`, or direct Gemini API endpoints in `frontend/*`. `"cannot certify drinking water"` verified present in `frontend/index.html`.
- **Browser QA Cycle 1 (`agent-browser`, `member4_api:app` + `public_app:app` with temp SQLite DB):**
  - Caught horizontal overflow on `results_390` (`535px > 390px`), `Trihalomethanes` unit label wrapping, stretched `Turbidity` input, dual primary CTA buttons on disagreeing results, Analyst drawer jumping past briefing heading, and `WQ-0113` scatter label touching `cls 0.655` line.
  - Zero console errors in both unauthenticated local and authenticated `public_app:app` modes; verified Login → Job Entry → Create Job → Assign Operator → Admin activity → Screen `WQ-0113` → Hosted Analyst (`Sample explanation`) end-to-end.
- **Browser QA Cycle 2 (after targeted fixes):**
  - **15 / 15 viewports/screens passed `scrollWidth <= innerWidth`** across `1440×900`, `1024×768`, and `390×844` (including `results_390`: `390 == 390`, `analyst_drawer_390`: `390 == 390`), **0 console errors**.
  - Screenshots inspected visually confirm crisp 3-column worksheet alignment, single primary CTA on Results, clean `WQ-0113` overlay positioning, Analyst opening at top of briefing, and clean mobile layouts.
- **Automated backend contract tests:**
  - `test_analyst`: 4/4 passed
  - `test_public`: 2/2 passed
  - `test_mvp` (4 non-tempdir tests: `test_screening_api_against_saved_predictions`, `test_input_validation_and_missing_ph`, `test_batch_csv_keeps_good_rows_and_explains_errors`, `test_phase3_anomaly_explanation_matches_training_reference`): 4/4 passed in 0.757s.
  - Note: `test_degraded_artifacts` uses `TemporaryDirectory(dir=REPORTS)` which previously hung under the Windows sandbox ACLs; not re-run inside sandbox.

## Blockers & Notes
- Backend has no global `GET /api/v1/admin/jobs` listing route, so the Admin jobs directory tracks jobs created or opened during the current browser session (`sessionStorage`) and transparently notes this in the UI.
- For authenticated internet hosting via Dev Tunnels, serve `jalrakshak.public_app:app` on loopback (`127.0.0.1:8000`) per `handoff/PUBLIC_HTTPS.md`. For local LAN hackathon testing without auth, `jalrakshak.member4_api:app` remains compatible on `0.0.0.0:8000` (`http://10.60.218.182:8000/`).
