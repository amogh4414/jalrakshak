# JalRakshak Frontend Status — v4 Editorial Multi-Role Platform

Updated: 2026-12-23
Scope: Primary `frontend/` (+ single `"/hero-river.webp"` allowlist entry in `public_app.py`) and `handoff/`. `muse-frontend/` was inspected read-only and never modified.

## Design Benchmark Adoption (from `muse-frontend`)
Adopted Muse's editorial environmental-intelligence design system directly and connected **every role and screen to live SQLite-backed backend APIs** (no browser-local prototype stubs):
- **Palette:** Warm archival paper (`#f4f1e9`, `#ece7da`, `#fbfaf6`), deep river forest (`#0b3b36`, `#0e4d45`), mineral teal (`#16776b`), terracotta clay (`#b85c38`), amber (`#a66a12`), crimson (`#a83a32`), crisp ink rules (`#10201c`, `#d8d2c4`).
- **Typography:** `Fraunces` (display serif with italic hero emphasis & tabular serif numerals), `Inter` (body/UI), `IBM Plex Mono` (eyebrows, measurements, IDs, status tags), with offline-safe system fallbacks.
- **Visual System:** Hairline ledgers instead of repetitive card grids, sharp `2px` editorial radii, full-bleed misty river hero & sticky auth split (`hero-river.webp`), smooth cubic-bezier entrance transitions, pulsing pending-verification orbit, animated axis/SVG charts, toast feedback, and `prefers-reduced-motion` support.

## Implemented Live Multi-Role Workflows
1. **Public Landing (`#portal-landing`):** Full-bleed river hero, 3-role pathway summary, global offline model evidence band, `Create Village Account`, and `Sign in`.
2. **Auth & Village Verification (`#portal-login`, `#portal-register`, `#portal-pending`):**
   - Public village self-registration (`POST /api/v1/register/village`) → pending verification orbit screen.
   - Operators have no public self-registration.
   - Pending/rejected/disabled accounts receive clear `403` messages on login.
3. **Village Representative Portal (`role = "village"`):**
   - Strictly scoped sidebar (`My complaints`, `Submit complaint`, `Account status`). Never accesses screening, operator, admin, or global ML evaluation endpoints.
   - Complaint submission (`POST /api/v1/village/complaints`) with village, date, location, affected area, description, and observations.
   - Status timeline + **only administrator-reviewed, explicitly published summaries** (`published_summary`) with screening-only limitation.
4. **Admin Management Centre (`role = "admin"`):**
   - **Manage overview:** Live SQLite counts (`GET /api/v1/admin/overview`) separated from offline global evaluation + decision queue.
   - **Village approvals:** Pending/approved/rejected/all filter tabs, Approve & Reject (reason required).
   - **Complaints:** Review (approve/reject with reason), convert approved complaint into a **strictly blank operational job**, and assign an operator.
   - **Jobs & operators:** Create blank operational jobs, create operator accounts, inspect all jobs (`DEMO` vs `OPERATIONAL`), assign operators, enable/disable users (session revocation on disable), and **review/save draft/publish screening summaries to linked villages**.
   - **Operator requests:** Filter, approve, or resolve escalations with recorded admin responses.
5. **Operator Workspace (`role = "operator"`):**
   - **Assigned jobs** (`GET /api/v1/operator/jobs`) showing linked complaint context and separating `DEMO` from `OPERATIONAL`.
   - **Current job** (`GET /api/v1/jobs/summary` + `history`): Newly created operational jobs display a **strict empty state** (`No samples submitted yet`, 0 samples, 0 predictions, 0 history). Switching jobs clears stale client state and Analyst context immediately.
   - **Default Demo Job:** Clearly labelled `DEMO JOB · PRELOADED` with the 5 real reference samples.
   - **Manual entry (3-column Muse worksheet)**, **Analysis Results** (deep river `Result Hero`, 4-column readout ledger, deviation bars, reference cohort position scatter explicitly labelled offline context, Phase 3 IQR table), **Batch CSV**, **AI Analyst drawer** (same-origin `POST /api/v1/analyst`), and **job-linked Requests** (`POST/GET /api/v1/operator/requests`).
6. **Global Model Evidence (`#view-analytics`, `#view-disagreements`):**
   - Explicitly labelled global offline evaluation (NOT active job statistics), preserving regression, classification, Phase 3 7-classifier & budget tables, confusion matrix, clustering silhouette/ARI, and `/validation_profiles.png`.
7. **Local Unauthenticated Mode (`member4_api:app`):** Preserved for offline LAN demos (`0.0.0.0:8000`).

## Verification Summary
- **Static checks:** `node --check` passed on all 4 JS files; `"cannot certify drinking water"` present in `frontend/index.html`; zero hardcoded `localhost`/`127.0.0.1`/Gemini keys in `frontend/*`.
- **End-to-End Agent Browser QA (2 full screenshot-inspect-fix passes against live `public_app:app`):**
  - Caught & fixed in Pass 2: visible `.skip-link`, `ANOMALYPROFILE` / `SAMPLESSUMMARY` right-to-left table padding collision, sidebar `Sign out` clipping at `900px` height, `User ID` hint wrap, `Default Demo Job` assigned column label, literal `"null"` string from `replaceChildren()` (fixed with `.filter(Boolean)`), and admin complaints `Inspect` clipping inside `.split`.
  - Final pass verified: Landing (`1440`/`390`), Register → Pending orbit, Pending login blocked (`403`), Admin approves village, Admin creates operator & blank job (strictly 0 samples empty state), Default Demo Job separated (5 real records), Village submits complaint (`CMP-...`), Admin approves & creates blank job assigned to operator, Operator screens `WQ-0113` → Result Hero (`1440`/`390`) → AI Analyst → raises request (`REQ-...`), Admin publishes reviewed summary, Village views published summary with limitation notice — **0 console errors, 0 horizontal overflow across all tested viewports**.
- **Backend contract tests:** `test_platform` (5/5), `test_public` (2/2), `test_analyst` (4/4), `test_mvp` non-tempdir contract tests (4/4) — **15 / 15 passed in 28.414s**.
