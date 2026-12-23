> Archived QA record. For current portal routes and setup, see the [project guide](../README.md).

# JalRakshak Backend Integration & Independent QA Handoff

Updated: 2026-12-23
Shared backend: `jalrakshak.public_app:app` on port `8000`
Muse Operations frontend: `muse-frontend/` on port `8081` (read-only audited; NOT modified)
Muse Connect frontend: port `8082` (**not yet present in workspace**)
Graphify graph: `graphify-out/graph.json` (**not present in workspace**)

---

## 1. Backend Fixes Applied During This Integration Audit
Only minimal, targeted integration/concurrency fixes were made (no ML retraining, no frontend changes, no new infrastructure):
1. **`jalrakshak/public_app.py` — Port `8082` CORS support:** Added `http://127.0.0.1:8082` and `http://localhost:8082` to `allowed_origins()` defaults alongside `8081` (and trimmed trailing slashes on `JALRAKSHAK_ALLOWED_ORIGINS` entries).
2. **`jalrakshak/public_app.py` — 5-user concurrent login fix (REAL defect caught by QA!):** Previously `login_slots = asyncio.Semaphore(2)` + `if locked(): raise 429` immediately rejected users 3–5 signing in simultaneously with `429 Login is busy`. Updated to `Semaphore(4)` with an 8-second bounded `asyncio.wait_for(...)` queue so simultaneous demo logins succeed cleanly while preserving per-user (`5/min`) and global (`30/min`) rate limits.
3. **`jalrakshak/workspace.py` — SQLite busy timeout:** Increased `sqlite3.connect(..., timeout=10)` and added `PRAGMA busy_timeout = 5000` for smooth WAL writes under concurrent users.
4. **`API_CONTRACT.md` — Updated Section 7** with `8081` + `8082` and VS Code port-forwarding HTTPS proxy requirements.

---

## 2. Verified Independent QA Results

### A. Automated Integration Suite (`scratch/qa_integration_suite.py`)
| Check | Result | Notes |
|---|---|---|
| Legacy `.private/workspace.sqlite` **copy** migration | **PASS** | Original DB untouched. Copy preserved `amogh` (admin), `chinmay` (operator), `abc123` (`is_demo=0`, 0 samples), `bcd143` (`is_demo=0`, 0 samples), and cleanly created `Default Demo Job` with 5 real samples. |
| CORS (`8081`, `8082`, custom HTTPS Dev Tunnel origin) | **PASS** | All 6 allowed origins echoed cleanly on preflight; `https://evil.example` blocked. |
| `GET /health` 4/4 components ready | **PASS** | `regression`, `classification`, `anomaly`, `cluster` all `true`. |
| Newly created operational jobs start blank | **PASS** | `is_demo: false`, `sample_count: 0`. |
| **5 concurrent authenticated users** (admin + op1 + op2 + village-1 + village-2) | **PASS** | Zero errors after `login_slots` fix (caught & fixed 2× `429` failures on first run). |
| Single vs CSV exact classification score parity | **PASS** | `0.7093660829230681` == `0.7093660829230681`. |
| AI Analyst graceful fallback without key | **PASS** | Returns HTTP `200`, `source: "deterministic"`, `fallback_reason: "gemini_not_configured"`. |
| Concurrent cross-job count isolation | **PASS** | `op1` job = 3 samples (1 manual + 2 CSV), `op2` job = 3 samples; cross-job reads return `403`. |
| Cross-village complaint read isolation | **PASS** | `village-1` reading `village-2`'s complaint returns `404`. |
| `muse-frontend/server.py` `PATCH`/`DELETE` forwarding | **GAP (Muse)** | `do_PATCH=False`, `do_DELETE=False` (see Section 3). |

### B. Full Contract Unit Tests
`python -m unittest -v test_platform test_public test_analyst test_mvp.MVPTests.test_screening_api_against_saved_predictions test_mvp.MVPTests.test_input_validation_and_missing_ph test_mvp.MVPTests.test_batch_csv_keeps_good_rows_and_explains_errors test_mvp.MVPTests.test_phase3_anomaly_explanation_matches_training_reference`
- **15 / 15 PASSED in `27.018s`**.
- `test_mvp.MVPTests.test_degraded_artifacts` was not run inside the Windows sandbox (`TemporaryDirectory(dir=REPORTS)` ACL hang).

### C. Gemini AI Analyst Live Status (Honest Reporting)
- `google-genai` SDK: **installed (`True`)**.
- `GEMINI_API_KEY`: **NOT configured (`False`)** in this environment, so live Google Gemini cloud generation was **NOT** executed here; deterministic fallback mode was verified end-to-end.

### D. Preserved Trained Artifacts & Legitimate Data
- All 8 artifacts intact under `artifacts/`: `anomaly.{joblib,json}`, `classification.{joblib,json}`, `cluster.{joblib,json}`, `regression.{joblib,json}`.
- Existing `.private/workspace.sqlite` was read via safe copy only (never modified or wiped).

---

## 3. Exact API Contract Mismatches & Proxy Gaps Reported to Muse

### Proxy Gap (`muse-frontend/server.py`)
- `server.py` only implements `do_GET` and `do_POST`. Add **`do_PATCH`** and **`do_DELETE`** forwarding (and `do_OPTIONS` if needed) so `PATCH /api/v1/admin/users/{user_id}` and `DELETE /api/v1/admin/assignments` do not fail with `405 Method Not Allowed`.
- Mirror that same proxy behavior on port **`8082` (Connect)**.

### Contract Mismatches: `muse-frontend/API_REQUIREMENTS.md` vs Live Backend `API_CONTRACT.md`
| Area | Muse Proposal | Live Backend (`API_CONTRACT.md`) |
|---|---|---|
| Public village registration | `POST /api/v1/village-registrations` | **`POST /api/v1/register/village`** |
| Registration status value | `"pending_verification"` | **`"pending"`** (`"active"`, `"rejected"`, `"disabled"`) |
| Admin list/review registrations | `GET /api/v1/admin/village-registrations`, `POST .../approve`, `POST .../reject` | **`GET /api/v1/admin/registrations?status=pending`**, **`POST /api/v1/admin/registrations/{user_id}/review`** `{decision: "approve"\|"reject", reason?}` |
| Village complaint fields | `{title, affected_area, location_description, latitude?, longitude?, location_consent, urgency}` | **`{village_name?, location_details, affected_area, description, observations?, submission_date?}`** |
| Admin complaint review | `/accept`, `/reject`, `/link-job`, `/authorise-summary` | **`POST /api/v1/admin/complaints/{id}/review`** `{decision: "approve"\|"reject"\|"under_review", reason?}`, **`POST /api/v1/admin/complaints/{id}/create-job`** `{name?, operator_user_id?}`, **`POST /api/v1/admin/jobs/{job_id}/publish-summary`** `{summary_text, publish?: true}` |
| Complaint status values | `accepted / job_created / screening / admin_review / summary_shared` | **`submitted / under_review / approved / rejected / assigned / screening_complete / summary_published`** |
| Operator list/disable & admin overview | `GET /admin/operators`, `POST /admin/operators/{id}/disable`, `GET /admin/villages`, `GET /admin/activity` | **`GET /api/v1/admin/users?role=operator\|village`**, **`PATCH /api/v1/admin/users/{user_id}`** `{status: "active"\|"disabled"}`, **`GET /api/v1/admin/overview`** |
| Operator requests | `{job_id, type, message}`, `POST .../resolve` | Header **`X-Jalrakshak-Job: <job_id>`**, body **`{category, title, details}`**; admin uses **`POST /api/v1/admin/operator-requests/{id}/respond`** `{status, response}` |
| `muse-frontend/index.html` header scoping | Sets `X-Jalrakshak-Job` on `screen`, `screen-csv`, `analyst`, `/api/v1/jobs/*` | Also include **`X-Jalrakshak-Job`** on `POST/GET /api/v1/operator/requests`, and call **`GET /api/v1/jobs/summary`** for job-specific counts. |

Existing 12 endpoints already called by `muse-frontend/index.html` (`/health`, `/api/v1/session`, `login`, `logout`, `admin/jobs`, `admin/assignments`, `jobs/current`, `screen`, `screen-csv`, `jobs/history`, `jobs/export`, `analyst`) **all match** the backend contract.

---

## 4. Startup Instructions (8000 / 8081 / 8082 + VS Code HTTPS Port Forwarding)

### Terminal 1 — Shared FastAPI Backend (`8000`, loopback)
```powershell
Set-Location -LiteralPath '.'
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
# Optional Gemini key via hidden prompt (never hardcode):
# $s = Read-Host 'Gemini API key' -AsSecureString
# $env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', $s).Password
python -m uvicorn jalrakshak.public_app:app --host 127.0.0.1 --port 8000 --workers 1 --limit-concurrency 64 --no-proxy-headers
```

### Terminal 2 — Muse Operations (`8081`, proxies `/api` & `/health` → `127.0.0.1:8000`)
```powershell
Set-Location -LiteralPath '.\muse-frontend'
python server.py
```

### Terminal 3 — Muse Connect (`8082`, once created; proxy `/api` & `/health` → `127.0.0.1:8000`)
Start with `PORT=8082` pointing to `JALRAKSHAK_BACKEND_PORT=8000`.

### VS Code Port Forwarding (HTTPS)
1. Forward **only** `8081` (Operations) and `8082` (Connect) — keep `8000` **Private / loopback only**.
2. Set forwarded visibility to **Public** only during the live demo and revert afterward.
3. Because each frontend proxies `/api/*` and `/health` same-origin to `127.0.0.1:8000`, `__Host-jal_session` (`Secure; HttpOnly; SameSite=Strict`) works over HTTPS without cross-subdomain cookie breakage.
4. **Do not** call `https://<id>-8000.devtunnels.ms` directly from `8081`/`8082` cross-subdomain pages; `SameSite=Strict` cookies will be withheld by browsers.
5. Note: When starting `public_app.py` against the existing `.private/workspace.sqlite` for the first time after this upgrade, it will idempotently migrate the schema in place, keep `amogh`, `chinmay`, `abc123`, and `bcd143` untouched, and seed only the separate `Default Demo Job`.
