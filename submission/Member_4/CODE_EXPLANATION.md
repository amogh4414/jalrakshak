# Code Explanation — Member 4 Modules

Module-by-module walkthrough of the backend (`backend/jalrakshak/`), both stdlib portal proxies, and the native Android application (`android-app/`).

---

## 1. `backend/jalrakshak/schema.py` & `training.py`

### `schema.py`
Defines the single source of truth for canonical input schema and disclaimer:
- `FEATURES` (9 fields, case-sensitive): `ph`, `Hardness`, `Solids`, `Chloramines`, `Sulfate`, `Conductivity`, `Organic_carbon`, `Trihalomethanes`, `Turbidity`.
- `PH_FEATURES`: `FEATURES[1:]` (8 predictors used by Ridge Regression to estimate `ph`).
- `NULLABLE`: `{"ph", "Sulfate", "Trihalomethanes"}` — at most one may be `null`/omitted per sample.
- `LIMITATION`: `"Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water."`

### `training.py`
Shared path resolver and training utilities (the API never calls training):
- Resolves `ROOT = Path(__file__).resolve().parents[1]`, with `_SHARED = ROOT.parents[1] / "Shared_Resources"`.
- Falls back cleanly to `Shared_Resources/artifacts` (`ARTIFACTS`), `Shared_Resources/evaluation` (`REPORTS`), and `Shared_Resources/data` (`DATA`) when local folders are absent.
- Defines `digest(path)` (SHA-256 hex digest used for `split_id`), `pipeline(estimator, scale=False)` (`SimpleImputer(strategy="median")` + optional `StandardScaler` + estimator), `save_component(...)`, and `save_comparators(...)`.

---

## 2. `backend/jalrakshak/member4_api.py`

Local, unauthenticated FastAPI factory and core ML inference engine reused by `public_app.py`.

| Symbol | Responsibility |
|---|---|
| `RESULT_FIELDS` | Maps the 4 component names (`regression`, `classification`, `anomaly`, `cluster`) to their required response keys. |
| `load_models(directory)` | Loads `<name>.json` + `<name>.joblib`, verifies `component`, `version == "1"`, `sklearn_version == sklearn.__version__`, `tuple(meta["features"]) == expected`, and `tuple(model.feature_names_in_) == expected`. Forces `model__n_jobs=1` for deterministic single-vs-CSV floating-point parity. Returns `{}` if loaded manifests disagree on `split_id`. |
| `validate(payload)` | Rejects non-dict JSON, unknown keys, non-string `sample_id`, non-finite/negative numbers, `ph > 14`, missing required fields, or `> 1` missing nullable fields with HTTP `422` field error arrays. |
| `regress()` | Runs Ridge `model.predict(frame)[0]`; computes `residual = observed - estimate` only when `ph` is supplied. |
| `classify()` | Extracts `predict_proba(frame)[0, list(model.classes_).index(0)]` as `score` (class-0 review score, **not** calibrated probability); flags `dataset_label = 0` when `score >= meta["threshold"]`. |
| `detect()` | Negates `model.score_samples(frame)[0]` so higher = more unusual; flags when `score >= meta["cutoff"]`. When flagged, computes IQR offsets `(observed - median) / (q3 - q1)` from `deviation_reference`, sorts by `|offset_in_iqrs|` descending, and returns top 3. |
| `profile()` | Runs K-Means `predict(frame)[0]`, attaches cluster `label` and `comparisons` for each `salient_features` entry (`observed`, cluster `median`, `reference_median`). |
| `screen()` | Runs all 4 predictors independently (partial degradation supported if 1–3 components fail; HTTP `503` if 0 succeed). Collects `data_quality_flags` (missing predictor, outside `training_ranges`), `reasons`, and assigns `priority` (`verify_measurements`, `review_for_followup`, or `no_model_flag`). |
| `screen_csv()` | Parses strict UTF-8-SIG CSV (`csv.DictReader(..., strict=True)`), validates unique canonical headers, enforces `1–100` rows, converts blanks to `None`, runs `validate()` + `screen()` per row, and keeps valid rows alongside per-row errors for invalid ones. |
| `create_app(artifact_dir, workspace)` | Builds FastAPI app with `lifespan` (initializes SQLite store if provided, loads models, seeds Default Demo Job once, loads `analyst_metrics`, creates `GeminiAnalyst`, and closes it on shutdown). Disables `/docs`, `/redoc`, `/openapi.json` when `workspace` is set. Registers `/health`, `POST /api/v1/screen` (4 KiB cap), `POST /api/v1/screen-csv` (`text/csv`, 256 KiB cap), `POST /api/v1/screen-csv/upload` (`multipart/form-data`, single `file` part, 256 KiB + 8 KiB multipart overhead cap), calls `attach_analyst()`, and mounts `frontend/` at `/`. |

---

## 3. `backend/jalrakshak/public_app.py`

Production-style authenticated entry point (`app = create_public_app()`), bound to `127.0.0.1:8000`.

| Symbol | Responsibility |
|---|---|
| `COOKIE` | `"__Host-jal_session"` (`HttpOnly`, `Secure`, `SameSite=Strict`, `path="/"`, `max_age=SESSION_SECONDS` = 28,800s). |
| `PUBLIC` | Allowlist of unauthenticated paths: static assets (`/` through `/hero-river.webp`) plus `/api/v1/login`, `/api/v1/mobile/login`, `/api/v1/register/village`. |
| `STAFF_ENDPOINTS` | `/api/v1/screen`, `/api/v1/screen-csv`, `/api/v1/analyst`, `/api/v1/evaluation/metrics` (restricted to `admin` and `operator`). |
| `JOB_ENDPOINTS` | Screening, CSV/multipart upload, Analyst, and `/api/v1/jobs/{current,summary,history,export}`. Require `X-Jalrakshak-Job` and active assignment (except unscoped general/greeting Analyst requests without a job header). |
| `Limits` | Thread-safe sliding-window in-memory rate limiter (`defaultdict(deque)` + `Lock`). Purges expired keys on check. Limits: `login-global` 30/min, `login` 5/min/user, `reg-global` 20/min, `analyst-global` 30/min, `analyst` 8/min/user. |
| `read_json(request, max_bytes)` | Streams request body incrementally, rejecting oversized payloads with `413` before buffering further, and rejecting non-object/malformed JSON with `422`. |
| `Workspace.seed_demo_job(models)` | Loads up to 5 real reference rows (`demo_samples.csv` + `frontend/evaluation_snapshot.json` for `WQ-2750`, `WQ-0015`, `WQ-0315`), runs genuine `screen()`, and seeds `demo-default-water-screening` once via `store.ensure_demo_samples()`. |
| `authenticate` middleware | Allows `OPTIONS` preflight; enforces `X-Jalrakshak-Request: 1` on all `POST`/`PUT`/`PATCH`/`DELETE`; validates either `Authorization: Bearer m1_<43 urlsafe chars>` or non-`m1_` cookie; enforces role prefixes (`/api/v1/admin/`, `/api/v1/village/`, `/api/v1/operator/`); binds `request.state.{identity, session_token, mobile_session, job, store}`; stamps `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`. |
| `login_slots` | `asyncio.Semaphore(4)` with 8-second `asyncio.wait_for` timeout so concurrent logins queue cleanly instead of instantly returning `429` under `scrypt` CPU load. |
| `CORSMiddleware` | Registered **outermost** (after `attach_investigations`) so preflight `OPTIONS` and `401`/`403` errors carry CORS headers. Allows `127.0.0.1`/`localhost` on ports `8081` & `8082` plus comma-separated exact origins from `JALRAKSHAK_ALLOWED_ORIGINS`. |

Also registers all auth, evaluation, job, village complaint, operator workspace/request, and admin routes, and delegates investigation workflow routes to `attach_investigations(app, store, read_json)`.

---

## 4. `backend/jalrakshak/workspace.py`

SQLite persistence layer, password hashing, and CLI provisioning tool.

- **Constants:** `SESSION_SECONDS = 8 * 3600`, `USER_ID` regex `[a-z0-9][a-z0-9_.-]{2,47}\Z`, `DEMO_JOB_ID = "demo-default-water-screening"`, status/category enums.
- **Security helpers:**
  - `password_hash(password, salt)` — `hashlib.scrypt(..., n=2**15, r=8, p=3, dklen=32, maxmem=64 * 1024**2)` with 16-byte random salt.
  - `token_digest(token)` — SHA-256 digest stored in `sessions.digest` (raw tokens are never persisted).
  - `login_with_status()` — always runs `scrypt` + `hmac.compare_digest()` even for missing users (constant-work mitigation) and reveals `pending`/`rejected`/`disabled` (`403`) **only after** password verification.
- **Path guard:** `Store.__init__()` refuses to place the SQLite file inside `frontend/`.
- **Connection context:** `Store.db()` opens SQLite with `timeout=10`, `row_factory = sqlite3.Row`, `PRAGMA busy_timeout = 5000`, `PRAGMA foreign_keys = ON`, commits via `with conn:`, and closes cleanly.
- **Initialization & migrations:** Enables `WAL`, creates core 8 tables + indexes, migrates pre-village `users` table safely if `'village'` is absent from `sqlite_master.sql`, applies additive `_ensure_columns()` migrations, ensures `DEMO_JOB_ID` exists and assigns active admins, then executes `investigations.SCHEMA`.
- **Canonicalization:** `canonical(measurements)` normalizes `-0.0` to `0.0` and sorts keys with `allow_nan=False` so Analyst lookups match saved samples deterministically.
- **Domain methods:** CRUD and scoped reads for users, registrations, jobs, assignments, `save_samples()` (checks job not `closed` inside `BEGIN IMMEDIATE`), `saved_samples()`, `sample_for_analyst()`, `analyst_context()`, `history()` (cursor pagination, 500 rows + 1 lookahead), complaints (`_complaint_dict(..., for_village=...)` hides `job_id`, `reviewed_by`, internal `review_reason`, and computes `progress_updates`, `workflow_status`, `corrective_work`), operator requests, `write_job_summary()`, `publish_job_summary()` (blocks legacy publish once a first-class report exists), and `admin_overview()`.
- **CLI (`main()`):** `python -m jalrakshak.workspace <user_id> <role> [--name ...] [--village ...]` with hidden `getpass` double-prompt.

---

## 5. `backend/jalrakshak/investigations.py`

Pure transactional state machine for first-class investigation reports, administrative decisions, corrective work orders, and government referrals.

- **`SCHEMA`:** Creates 5 tables (`investigation_reports`, `investigation_report_versions`, `government_referrals`, `investigation_events`, `investigation_work_orders`) and index `investigation_review_queue` inside `BEGIN IMMEDIATE; ... COMMIT;`.
- **State maps:** `REVIEW_ACTIONS`, `WORK_NEXT` (`awaiting_assignment` → `assigned` → `in_progress` → `completed` → `completion_verified` → `resolved`), `WORK_PUBLIC` (citizen-safe labels), `REFERRAL_NEXT` (strictly forward manual transitions).
- **Evidence freezing:** `_snapshot()` captures every screened sample for the job, the linked complaint's `location_details`, the latest non-greeting `analyst_history` entry with `sample_ids`, and model limitation notes. Draft saves refresh this snapshot; `submit` freezes it permanently on that version.
- **Role-filtered views:** `_view(conn, row, export=False)` strips `REFERRAL_PRIVATE_EVENTS` and limits event details to `OPERATOR_FEEDBACK` (`approve`, `return_for_revision`, `request_testing`) when viewed by operators. Only `export=True` includes full events and `work_order`.
- **Idempotency & conflict safety:** Every mutating method runs inside `BEGIN IMMEDIATE`, enforces `_require_version(row, version)` (HTTP `409` on stale version), and replays exact duplicate decisions cleanly while raising `409` on conflicting replays.
- **Atomic `resolve`:** Checks that any linked complaint has either a work order (`completion_verified`) or `no_corrective_work` event, and any referral is in `acknowledged` or `action_pending`. Atomically transitions referral → `resolved`, work order → `resolved` (with `work_resolved` audit event), job → `closed`, and updates `complaints.updated`.
- **Public projections:** `public_progress()` and `public_work()` derive the citizen-facing milestone timeline and `WRK-XXXXXX` summary without exposing scores or internal actors.

---

## 6. `backend/jalrakshak/investigations_api.py`

FastAPI route adapter attached by `public_app.py` via `attach_investigations(app, store, read_json)`.

- Input validation helpers: `text_field()` (whitespace trimming + min/max bounds), `choice()` (strict enum check), `version()` (requires exact `int >= 1`, rejects `bool`).
- `operator_context(request)` extracts and bounds-checks `X-Jalrakshak-Job` (1–64 chars).
- Registers 16 routes covering operator report lifecycle (`POST/GET/PATCH /api/v1/operator/report`, `POST /submit`, `GET /investigation-status`), admin status/queue/review (`GET /admin/investigations/{job_id}/status`, `GET /admin/reports`, `GET /admin/reports/{id}`, `POST /decisions`), corrective work (`POST /corrective-work`, `GET /work-order`, `POST /work-order/status`), referrals (`GET/POST /referral`, `POST /referral/status`), and secure export (`GET /export` returning `Content-Disposition: attachment; filename="investigation-<report_id>.json"` with `work_order` popped and events filtered to `submit`, `review`, `approve`, `recommend_intervention`).
- Enforces `confirmed: true` on consequential mutations (`corrective-work`, `work-order/status`, `referral`, `referral/status`) and strict `date.fromisoformat()` validation for `target_completion_date`.

---

## 7. `backend/jalrakshak/analyst_api.py` & `gemini_analyst.py`

### `analyst_api.py`
Attaches `POST /api/v1/analyst` (64 KiB body cap).
- Classifies the request into one of 7 modes (`general`, `investigation`, `sample`, `question`, `disagreement`, `batch`, `lab_report`) plus greeting detection via regex (`GREETING`, `INVESTIGATION_QUESTION`).
- Resolves evidence strictly from saved job records in hosted mode (`store.analyst_context`, `store.sample_for_analyst`, or `store.saved_samples` — missing/mismatched legacy measurements return `409`, missing `sample_id` returns `404`).
- Builds deterministic backend-authored text blocks (`sample_sections`, `batch_sections`, `performance_section`, `followup`, `admin_review`, `GENERAL_SECTIONS`).
- Optionally delegates **section ID ordering/selection only** to `GeminiAnalyst.choose()`.
- Redacts the Gemini API key before saving `analyst_history`.

### `gemini_analyst.py`
- Reads `GEMINI_API_KEY` (fallback `GOOGLE_API_KEY`) and `GEMINI_ANALYST_MODEL` (default `"gemini-3.5-flash"`).
- Lazy-initializes `google.genai.Client(..., vertexai=False)` with `TIMEOUT_SECONDS = 12` and `HttpRetryOptions(attempts=1)`.
- Verifies model supports `generateContent` via `models.get()` once per lifecycle.
- Enforces strict JSON schema enum (`properties.sections.items.enum = list(sections)`) and rejects any invalid/extra key or unknown ID.
- Uses `thinking_config={"thinking_level": "low"}` for `gemini-3.5-flash` / `gemini-3.5-flash-lite`.
- Single-flight guard (`busy`), 2-second spacing (`next_call`), cooldown backoff (`retry_after` = 30s default, 60s on `429`), and total exception sanitization (never logs or returns provider exception text).

---

## 8. Portal Proxies (`operations-frontend/server.py` & `connect-frontend/server.py`)

Both are dependency-free Python `ThreadingHTTPServer` + `SimpleHTTPRequestHandler` servers:

| Setting | Operations (`operations-frontend/server.py`) | Connect (`connect-frontend/server.py`) |
|---|---|---|
| Default `HOST:PORT` | `127.0.0.1:8081` | `127.0.0.1:8082` |
| Backend target env | `JALRAKSHAK_BACKEND_HOST` / `JALRAKSHAK_BACKEND_PORT` (`127.0.0.1:8000`) | Same |
| Proxied paths | `/api/*`, `/health`, `/health?*` | Same |
| Forwarded methods | `GET`, `POST`, `PATCH`, `DELETE`, `PUT` (non-API writes return `405`) | Same |
| Upstream timeout | `60s` | `30s` |
| Hop-by-hop headers stripped | `connection`, `keep-alive`, `proxy-*`, `te`, `trailers`, `transfer-encoding`, `upgrade`, `host`, `content-length` | Same |
| Preserved headers | `Cookie`, `Set-Cookie`, `X-Jalrakshak-Request`, `X-Jalrakshak-Job`, `Content-Type`, `Content-Disposition` | Same |
| Upstream failure | Returns `502` JSON | Returns `502` JSON |
| Caching | Always stamps `Cache-Control: no-store` | Always stamps `Cache-Control: no-store` |

Because the browser communicates strictly with `8081` or `8082`, `__Host-jal_session` remains same-origin even behind VS Code Dev Tunnels HTTPS.

---

## 9. Native Android App (`android-app/`)

Clean layered MVVM architecture under `app/src/main/java/com/jalrakshak/mobile/`:

| Package | Key Classes / Responsibility |
|---|---|
| `domain/model/` | Pure Kotlin `@Serializable` DTOs matching `API_CONTRACT.md` & `MOBILE_API_CONTRACT.md`, plus `SampleValidator` (enforces finite non-negative numbers, `0 <= ph <= 14`, at most one null among `ph`, `Sulfate`, `Trihalomethanes`). |
| `data/session/` | `SessionManager` encrypts `m1_...` bearer tokens at rest using Android Keystore (`AES/GCM/NoPadding`) inside private `SharedPreferences`. `ServerUrlPolicy` mandates HTTPS for remote hosts and allows plain HTTP only for `127.0.0.1`, `localhost`, and `10.0.2.2`. |
| `data/remote/` | `JalRakshakApiClient` wraps OkHttp 5 (`15s` connect, `25s` read/write, `35s` call timeouts), injects `Authorization: Bearer`, `X-Jalrakshak-Request: 1`, and `X-Jalrakshak-Job`, builds multipart CSV uploads (`/api/v1/screen-csv/upload`), and parses errors via `ApiErrorParser`. |
| `data/repository/` | Role-focused repositories (`AuthRepository`, `CommunityRepository`, `OperatorRepository`, `AdminRepository`) exposing `ApiResult` and `StateFlow<AuthSessionState>`. |
| `ui/` | Jetpack Compose + Material 3 ocean/teal theme (`theme/`), custom Canvas scientific charts (`PhScaleChart`, `ThresholdGaugeBar`, `IqrDeviationChart`, `ClusterComparisonBars` in `components/`), role-gated `NavHost`s (`navigation/`), and feature modules: `auth/`, `community/`, `operator/`, `admin/`. |

Zero on-device ML inference, zero embedded Gemini API keys, and no authoritative local database—all state syncs directly with the FastAPI backend on HTTPS port `8000`.
