# Member 4 — Integration, Backend, Web Portals & Native Android App

> For the GitHub layout, run commands from the [repository root](../../README.md). The shared code lives in [jalrakshak](../../jalrakshak/), metrics in [evaluation](../../evaluation/) and trained pipelines in [artifacts](../../artifacts/). The source walk-throughs use the original submission filenames.

Member 4 integrates the four frozen ML screening models (`regression`, `classification`, `anomaly`, `cluster`) into a multi-role FastAPI platform backed by SQLite, exposes three web frontends plus a native Kotlin/Jetpack Compose Android client, and connects a grounded Gemini-assisted AI Analyst.

> **Mandatory screening limitation (shown on every result and published summary):**
> `Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.`

---

## Folder Inventory (`Member_4/`)

| Component | Path | Default Port / Target | Stack & Role |
|---|---|---|---|
| **Backend API** | [`backend/`](../../jalrakshak/) | `127.0.0.1:8000` | Python, FastAPI `0.136.3`, Uvicorn `0.48.0`, SQLite (WAL), scikit-learn `1.9.1`, `google-genai` `2.7.0` (optional). Entry points: `jalrakshak.public_app:app` (authenticated multi-role) and `jalrakshak.member4_api:app` (local unauthenticated demo). |
| **Operations Portal** | [`operations-frontend/`](../../operations-frontend/) | `127.0.0.1:8081` | Vanilla HTML/CSS/JS LIMS workspace for **administrators** and **operators**. Stdlib `server.py` proxies `/api/*` and `/health` same-origin to port `8000`. |
| **Connect Portal** | [`connect-frontend/`](../../connect-frontend/) | `127.0.0.1:8082` | Vanilla HTML/CSS/JS public civic portal for **Community Reporters** (internal role `village`). Includes 11 regional languages, optional GPS consent, and stdlib `server.py` proxy to port `8000`. |
| **Primary Editorial Console** | [`frontend/`](../../frontend/) | Served by port `8000` | Built-in static console (editorial archival palette, `Fraunces`/`Inter`/`IBM Plex Mono`) mounted at `/` by both `public_app:app` and `member4_api:app`. Supports landing, auth, village, operator, admin, global evidence, and AI Analyst drawer. |
| **Native Android App** | [`android-app/`](../../android-app/) | Connects to HTTPS port `8000` | Kotlin + Jetpack Compose + Material 3, MVVM + Repositories, OkHttp 5 + `kotlinx.serialization`, Android Keystore (`AES/GCM/NoPadding`) bearer token storage. `minSdk = 26`, `targetSdk = 36`, `compileSdk = 37`. |

Shared contracts, ML artifacts, and evaluation files live in [`../Shared_Resources/`](../Shared_Resources/). `backend/jalrakshak/training.py` automatically resolves `artifacts/` and `evaluation/` when local `artifacts/` or `evaluation/` folders are absent.

---

## Documentation Map

- [`CODE_EXPLANATION.md`](CODE_EXPLANATION.md) — Module-by-module walkthrough of every backend module, portal proxy, and Android layer.
- [`SYSTEM_ARCHITECTURE.md`](SYSTEM_ARCHITECTURE.md) — End-to-end Mermaid/ASCII architecture, 4-model inference pipeline, `load_models()` integrity checks, `public_app` vs `member4_api`, and 3-role isolation.
- [`API_EXPLANATION.md`](API_EXPLANATION.md) — Complete grouped guide to all web and mobile REST routes, headers, limits, and error codes (`401`/`403`/`404`/`409`/`413`/`415`/`422`/`429`/`503`).
- [`DATABASE_EXPLANATION.md`](DATABASE_EXPLANATION.md) — Complete 13-table SQLite schema, WAL/FK/migrations, `CMP-...` → job → report → decision → `WRK-XXXXXX` linkage, `BEGIN IMMEDIATE` atomicity, and cookie vs `m1_` Bearer sessions.
- [`AI_ANALYST_EXPLANATION.md`](AI_ANALYST_EXPLANATION.md) — Evidence extraction, all 7 modes, enum-only Gemini section selection, API key redaction, timeouts/rate limits, and deterministic fallback.
- [`VIVA_QUESTIONS.md`](VIVA_QUESTIONS.md) — 28 concrete JalRakshak-specific Q&A covering architecture, security, ML integration, database transactions, mobile, testing, and limitations.

---

## Exact Run Commands (Windows PowerShell)

### 1. Install backend dependencies

```powershell
Set-Location -LiteralPath '<submission-root>\Member_4\backend'
python -m pip install -r ..\..\Shared_Resources\requirements.txt
# Optional: enable live Gemini evidence selection
python -m pip install -r ..\..\Shared_Resources\requirements-analyst.txt
```

### 2. Provision an initial administrator account

```powershell
Set-Location -LiteralPath '<submission-root>\Member_4\backend'
python -m jalrakshak.workspace local-admin admin --name "Lead Admin"
# Prompts securely for a 12-128 character password (hidden input)
```

For village accounts via CLI (active immediately):

```powershell
python -m jalrakshak.workspace gram-rep village --name "Ward Rep" --village "Narmada Puram"
```

### 3. Start the authenticated backend (Port `8000`, loopback)

```powershell
Set-Location -LiteralPath '<submission-root>\Member_4\backend'
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
# Optional: supply Gemini key via hidden prompt (never hardcode)
# $s = Read-Host 'Gemini API key' -AsSecureString
# $env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', $s).Password
python -m uvicorn jalrakshak.public_app:app --host 127.0.0.1 --port 8000 --workers 1 --limit-concurrency 64 --no-proxy-headers
```

To run the **local unauthenticated MVP mode** instead (single-user demos only, never expose publicly):

```powershell
python -m uvicorn jalrakshak.member4_api:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

### 4. Start the web portals (separate terminals)

**Operations Portal (Port `8081` — admin & operator):**

```powershell
Set-Location -LiteralPath '<submission-root>\Member_4\operations-frontend'
python server.py
# Open http://127.0.0.1:8081/
```

**Connect Portal (Port `8082` — Community Reporter / `village`):**

```powershell
Set-Location -LiteralPath '<submission-root>\Member_4\connect-frontend'
python server.py
# Open http://127.0.0.1:8082/
```

Override bind host/port or backend target with environment variables: `HOST`, `PORT`, `JALRAKSHAK_BACKEND_HOST`, `JALRAKSHAK_BACKEND_PORT`.

### 5. Build & run the Android app

Open `Member_4/android-app/` in Android Studio (`2026.2.3` or compatible with AGP `9.4.1`), or build from PowerShell:

```powershell
Set-Location -LiteralPath '<submission-root>\Member_4\android-app'
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
.\gradlew.bat testDebugUnitTest assembleDebug
adb install -r app\build\outputs\apk\debug\app-debug.apk
```

On the Sign In screen, tap **Connected Backend → Configure** and enter:
- **Remote / physical phone:** Port `8000` VS Code Dev Tunnel HTTPS URL (no trailing slash), e.g. `https://<id>-8000.inc1.devtunnels.ms`.
- **Android Emulator:** `http://10.0.2.2:8000`
- **USB physical phone with `adb reverse tcp:8000 tcp:8000`:** `http://127.0.0.1:8000`

Never point Android at portal ports `8081` or `8082`.

---

## Test Suites

### Backend unit & integration tests (7 files, 24 test methods)

| Test File | Count | Scope |
|---|---:|---|
| `test_mvp.py` | 9 | Single prediction parity vs saved predictions, validation & missing pH, CSV partial errors, Phase 3 IQR deviations, degraded artifacts |
| `test_platform.py` | 5 | Multi-role auth, job isolation, village complaints, operator requests, admin review & publishing |
| `test_analyst.py` | 4 | All AI Analyst modes, validation, deterministic fallback, Gemini selection filtering |
| `test_public.py` | 2 | `__Host-` cookie session lifecycle, CSRF enforcement, rate limiting, security headers |
| `test_investigations.py` | 2 | Report versioning, submit/review/approve/revise/testing, corrective work `WRK-XXXXXX`, referrals, atomic CMP sync |
| `test_analyst_conversation.py` | 1 | Conversational greeting, general, investigation, and saved sample ID lookup |
| `test_mobile.py` | 1 | `POST /api/v1/mobile/login`, `m1_` Bearer auth, multipart CSV upload, logout revocation |

Run in PowerShell:

```powershell
Set-Location -LiteralPath '<submission-root>\Member_4\backend'
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m unittest -v test_investigations test_public test_mobile test_platform test_mvp test_analyst test_analyst_conversation
```

### Android JVM unit & contract tests (3 suites, 16 tests)

| Suite | Count | Scope |
|---|---:|---|
| `ApiClientContractTest` | 6 | Mobile login header/Bearer parsing, 4-model screen response, multipart CSV upload, 401 callback, 422/409 parsing, Analyst JSON |
| `ScreeningValidationTest` | 6 | Valid payload, single nullable `ph`, rejecting 2 missing nullable fields, required fields, bounds, `NaN` rejection |
| `SessionManagerLogicTest` | 4 | HTTPS normalization, loopback HTTP allowance, remote HTTP rejection, token expiry check |

Run via `.\gradlew.bat testDebugUnitTest` (uses MockWebServer; 16/16 passing reported in `android-app/docs/TEST_REPORT.md`).

---

## Troubleshooting

| Symptom | Root Cause | Fix |
|---|---|---|
| Browser login succeeds but next request returns `401` on LAN HTTP | `__Host-jal_session` requires `Secure` (HTTPS or `localhost`/`127.0.0.1`) | Use `http://127.0.0.1:8081` locally, or forward ports `8081`/`8082` via VS Code Dev Tunnels (HTTPS). |
| Cross-subdomain calls `https://<id>-8081.devtunnels.ms` → `https://<id>-8000.devtunnels.ms` lose cookies | `SameSite=Strict` + `__Host-` prefix block cross-subdomain cookie transmission | Always route web portals through their same-origin `server.py` proxy (`/api/*`, `/health` → `127.0.0.1:8000`). |
| `403 Same-origin request header required.` on write | Missing `X-Jalrakshak-Request: 1` header on `POST`/`PUT`/`PATCH`/`DELETE` | Add `X-Jalrakshak-Request: 1` to every mutating request, including `/api/v1/login` and `/api/v1/register/village`. |
| `403 Job unavailable or you are not assigned.` | Missing/unknown/unassigned `X-Jalrakshak-Job` header | Send an assigned job ID; check `GET /api/v1/jobs` or assign the operator via `POST /api/v1/admin/assignments`. |
| `503 No screening component is available.` | `load_models()` rejected artifacts (`sklearn_version` mismatch, mismatched `split_id`, or missing `.joblib`/`.json`) | Confirm `scikit-learn==1.9.1` matches artifact manifests in `artifacts/*.json` and all 4 share the same `split_id`. |
| AI Analyst returns `source: "deterministic"` with `fallback_reason: "gemini_not_configured"` | Neither `GEMINI_API_KEY` nor `GOOGLE_API_KEY` is set in the Uvicorn process env | Set `$env:GEMINI_API_KEY` in the same PowerShell session before launching Uvicorn (or accept deterministic fallback). |
| `502 Backend unavailable on port 8000` in Operations/Connect | Portal `server.py` cannot reach `127.0.0.1:8000` | Start `jalrakshak.public_app:app` on port `8000` or update `JALRAKSHAK_BACKEND_HOST`/`JALRAKSHAK_BACKEND_PORT`. |
| Android rejects backend URL | Non-HTTPS remote URL entered | Use HTTPS (`*.devtunnels.ms`) for remote hosts; plain HTTP is allowed only for `127.0.0.1`, `localhost`, and `10.0.2.2`. |
| `409` on report/work/referral mutation | Stale `version` or incompatible state transition | Re-fetch the report/work-order/referral and retry with the server's latest `version`. |
| Note on `connect-frontend` photo uploads | Frontend attempts optional `POST /api/v1/village/complaints/{id}/attachments`, which is not yet implemented in the backend | Expected limitation documented in `connect-frontend/README.md`; the complaint itself still saves normally. |
| Note on `backend/jalrakshak/member4_api.py` syntax in older integration note | `DUAL_PORTAL_INTEGRATION.md` flagged an extra comma in an earlier copy's decorator | Current submission copy has valid Python syntax (trailing comma in keyword args); verify anytime with `python -m py_compile jalrakshak\member4_api.py`. |
