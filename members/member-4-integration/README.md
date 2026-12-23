# Member 4 — API Integration, Auth, AI Analyst, Tests & Frontend

**Branch:** `member-4-integration`  
**Owned files:**
- Backend & Auth: [`jalrakshak/member4_api.py`](../../jalrakshak/member4_api.py), [`jalrakshak/public_app.py`](../../jalrakshak/public_app.py), [`jalrakshak/workspace.py`](../../jalrakshak/workspace.py)
- AI Analyst: [`jalrakshak/analyst_api.py`](../../jalrakshak/analyst_api.py), [`jalrakshak/gemini_analyst.py`](../../jalrakshak/gemini_analyst.py), [`requirements-analyst.txt`](../../requirements-analyst.txt)
- Frontend (v3 Editorial Scientific Redesign): `frontend/index.html`, `frontend/style.css`, `frontend/app.js`, `frontend/charts.js`, `frontend/portal.js`, `frontend/analyst.js`, `frontend/phase3_snapshot.json`, `frontend/validation_profiles.png`
- Contracts & Deployment: [`API_CONTRACT.md`](../../API_CONTRACT.md), [`handoff/PUBLIC_HTTPS.md`](../../handoff/PUBLIC_HTTPS.md), [`handoff/AI_ANALYST.md`](../../handoff/AI_ANALYST.md), [`handoff/FRONTEND_STATUS.md`](../../handoff/FRONTEND_STATUS.md), [`handoff/LAN_ACCESS.md`](../../handoff/LAN_ACCESS.md)
- Automated Tests: [`test_mvp.py`](../../test_mvp.py), [`test_analyst.py`](../../test_analyst.py), [`test_public.py`](../../test_public.py)

## Assigned Task

Own the FastAPI inference service, authenticated multi-user job workspace (`public_app.py` + `workspace.py`), grounded AI Analyst (`analyst_api.py` + optional Gemini evidence selector), v3 static frontend dashboard, automated test suite, and VS Code Dev Tunnels HTTPS deployment workflow.

## Required Inputs and Expected Outputs

### Core Screening (Loopback & Authenticated)
- `GET /health` → `{status: "ready"|"partial"|"unavailable", components: {...}, limitation}` (session-protected on `public_app:app`)
- `POST /api/v1/screen` → single JSON sample (`<= 4 KiB`, `sample_id` optional + 9 canonical keys; at most one nullable field in `ph`, `Sulfate`, `Trihalomethanes`; no `Potability`).
- `POST /api/v1/screen-csv` → raw UTF-8 `Content-Type: text/csv` (`<= 100` rows, `<= 256 KiB`). Returns `{schema_version, rows: [{record, sample_id, measurements, result, errors}], limitation}`.

### AI Analyst (`POST /api/v1/analyst`, `<= 64 KiB`)
- Modes: `sample`, `question` (`1–500` chars), `disagreement`, `batch` (`1–100` samples), `lab_report`.
- Optional `use_gemini` (default `true`). Gemini selects approved backend section IDs only; factual text and `limitation` are rendered deterministically. Provider failure returns HTTP 200 with deterministic fallback and `fallback_reason`.
- On `public_app:app`, requests resolve previously saved sample IDs and canonical inputs inside the active authorized job; unscreened samples return `409`.

### Authenticated Hosting (`jalrakshak.public_app:app`)
- Requires same-origin session cookie (`__Host-jal_session`, `Secure; HttpOnly; SameSite=Strict`) and `X-Jalrakshak-Request: 1` on write requests.
- Auth routes: `POST /api/v1/login`, `GET /api/v1/session`, `POST /api/v1/logout`.
- Admin routes (`role == "admin"`): `POST /api/v1/admin/jobs`, `POST /api/v1/admin/assignments`.
- Job-scoped routes (require `X-Jalrakshak-Job`): `/api/v1/screen`, `/api/v1/screen-csv`, `/api/v1/analyst`, `GET /api/v1/jobs/{current,history,export}`. Unauthorized/unknown jobs return `403`.
- Accounts and job history persist in SQLite (`JALRAKSHAK_DB`, default `.private/workspace.sqlite`, **strictly gitignored**).

## Model Artifact Names Loaded at Startup

Loaded read-only from `artifacts/` (must match `sklearn_version`, `version: "1"`, feature schema, and identical `split_id`):
- `artifacts/regression.joblib` + `artifacts/regression.json`
- `artifacts/classification.joblib` + `artifacts/classification.json`
- `artifacts/anomaly.joblib` + `artifacts/anomaly.json`
- `artifacts/cluster.joblib` + `artifacts/cluster.json`

## Relevant Verification Suites

- [`test_mvp.py`](../../test_mvp.py) — split integrity, train-only transformers, live API parity, 422/413/415/503 handling, comparator loading, IQR deviations, thread-safe concurrency.
- [`test_analyst.py`](../../test_analyst.py) — deterministic fallback across all 5 modes, mocked Gemini evidence selection & secret redaction, timeout/error resilience, rejection of client-supplied predictions.
- [`test_public.py`](../../test_public.py) — unauthenticated `401`, CSRF header `403`, rate limits `429`, logout revocation, role & cross-job isolation, persistence, `409` on unscreened Analyst requests, no refit/rerun during Analyst lookup.

## Execution Instructions

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-analyst.txt  # Optional, for Gemini

# Run full test suite (requires data/water_potability.csv + regenerated exports)
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m unittest -v test_public test_mvp test_analyst

# Provision accounts & start authenticated HTTPS backend on loopback
python -m jalrakshak.workspace demo-admin admin
python -m jalrakshak.workspace operator-one operator
python -m uvicorn jalrakshak.public_app:app --host 127.0.0.1 --port 8000 --workers 1 --limit-concurrency 64 --no-proxy-headers
```

See [`handoff/PUBLIC_HTTPS.md`](../../handoff/PUBLIC_HTTPS.md) for VS Code Dev Tunnels setup and [`handoff/AI_ANALYST.md`](../../handoff/AI_ANALYST.md) for hidden `GEMINI_API_KEY` configuration.

## Integration Contract

- Preserve [`API_CONTRACT.md`](../../API_CONTRACT.md) (`schema_version: "1"`).
- Always display `summary.limitation` (`"...cannot certify drinking water."`) and never use `"safe"` as a display label.
- Keep `GEMINI_API_KEY`, passwords, `.env` files, and `.private/*.sqlite` strictly out of Git, frontend code, logs, and URLs.
- Use same-origin relative routes (`/api/...`, `/health`) in `frontend/*`.
- Note: `frontend/evaluation_snapshot.json` is gitignored pending dataset license verification; keep a local copy when testing full Overview/Disagreements/Analytics charts.
- Commit your work on `member-4-integration` under your own Git identity and open a PR to `main` after tests pass.
