# System Architecture — JalRakshak

End-to-end architecture connecting residents, laboratory operators, and administrators across three web portals and a native Android app to the FastAPI backend, SQLite store, four frozen ML pipelines, and grounded Gemini AI Analyst.

---

## 1. High-Level Topology

```mermaid
flowchart LR
    subgraph Clients["Clients (3 Roles)"]
        C1["Community Reporter<br/>(role: village)<br/>Connect Portal :8082"]
        C2["Operator / Admin<br/>Operations Portal :8081"]
        C3["All Roles<br/>Editorial Console :8000/"]
        C4["All Roles<br/>Native Android App<br/>(Kotlin / Compose)"]
    end

    subgraph Edge["Transport & Same-Origin Proxies"]
        P8082["connect-frontend/server.py<br/>HTTPS Dev Tunnel :8082<br/>(__Host- cookie same-origin)"]
        P8081["operations-frontend/server.py<br/>HTTPS Dev Tunnel :8081<br/>(__Host- cookie same-origin)"]
        T8000["VS Code Dev Tunnels HTTPS :8000<br/>(Android Bearer m1_...)"]
    end

    subgraph Backend["FastAPI Backend (127.0.0.1:8000)"]
        PUB["jalrakshak.public_app:app<br/>CORS (outermost) + Auth/CSRF/Job MW<br/>+ Rate Limits + Security Headers"]
        INV["investigations_api.py /<br/>investigations.py"]
        MVP["member4_api.py<br/>validate() + screen() + screen_csv()"]
        ANA["analyst_api.py<br/>7 Modes + Deterministic Templates"]
    end

    subgraph Data["Storage & Models"]
        DB[("SQLite WAL<br/>.private/workspace.sqlite<br/>13 tables, FK=ON")]
        ART["artifacts/<br/>4 joblib + 4 json manifests"]
        EVAL["evaluation/<br/>Offline holdout metrics"]
    end

    GEM["Google Gemini API<br/>(gemini-3.5-flash)<br/>Enum-only section IDs<br/>12s timeout, optional"]

    C1 --> P8082 --> PUB
    C2 --> P8081 --> PUB
    C3 --> PUB
    C4 --> T8000 --> PUB

    PUB --> INV --> DB
    PUB --> MVP
    PUB --> ANA
    PUB --> DB
    MVP --> ART
    ANA --> EVAL
    ANA -. "optional, redacted" .-> GEM
```

```text
  [Citizen: Connect :8082] ──▶ server.py proxy ──┐
  [Ops/Admin: Ops :8081]   ──▶ server.py proxy ──┤  (Cookie: __Host-jal_session
  [Editorial UI :8000/]    ──▶ same-origin     ──┼──▶ + X-Jalrakshak-Request: 1
  [Android App (HTTPS)]    ──▶ Dev Tunnel :8000 ─┘     or Bearer m1_...)
                                      │
                                      ▼
                     jalrakshak.public_app:app (loopback :8000)
          ┌───────────────────────────┼───────────────────────────┐
          ▼                           ▼                           ▼
   SQLite (WAL, FK=ON)      4 Frozen ML Pipelines         AI Analyst Engine
   13 tables, BEGIN IMM.    regression / classification   analyst_api.py (7 modes)
   job & role isolation     anomaly / cluster (.joblib)   + optional Gemini 3.5 Flash
```

---

## 2. How One Submitted Sample Passes Through All Four ML Models

Whether submitted individually (`POST /api/v1/screen`), via raw CSV (`POST /api/v1/screen-csv`), or via multipart CSV (`POST /api/v1/screen-csv/upload`), every sample executes the exact same deterministic path in `member4_api.py`:

```mermaid
flowchart TD
    A["Input JSON or CSV row<br/>9 canonical keys + optional sample_id"] --> B["validate(payload)<br/>Finite >= 0, pH in [0,14],<br/>at most 1 null in {ph, Sulfate, Trihalomethanes}"]
    B -->|invalid| E422["HTTP 422 field error array<br/>(or row errors in CSV)"]
    B -->|valid| C["Build 1-row pandas DataFrame<br/>(np.nan for missing field)<br/>Check training_ranges -> outside set"]

    C --> M1["1. Regression (Ridge)<br/>Features: PH_FEATURES (8 cols, excludes ph)<br/>Output: estimate, observed, residual"]
    C --> M2["2. Classification (Random Forest)<br/>Features: FEATURES (9 cols)<br/>Output: class-0 score, threshold, dataset_label"]
    C --> M3["3. Anomaly (Isolation Forest)<br/>Features: FEATURES (9 cols)<br/>Output: -score_samples, cutoff, flag,<br/>top 3 IQR deviations if flagged"]
    C --> M4["4. Clustering (K-Means, k=2)<br/>Features: FEATURES (9 cols)<br/>Output: cluster id, label,<br/>salient_features comparisons"]

    M1 & M2 & M3 & M4 --> G["Aggregate status ('complete' / 'partial')<br/>0 ready -> HTTP 503"]
    G --> H["Derive data_quality_flags, reasons,<br/>priority & action"]
    H --> I["Save to SQLite samples table<br/>(public_app only, BEGIN IMMEDIATE;<br/>rejects if job status='closed')"]
    I --> J["Return schema_version='1' JSON<br/>+ mandatory LIMITATION"]
```

### Priority & Action Decision Rules (`screen()`)

1. **`data_quality_flags`** populated if:
   - A nullable input is missing (`"{key} is missing; models that use it apply their training median."`).
   - Any observed measurement falls outside the training min–max range recorded in `meta["training_ranges"]`.
   - Fewer than 4 components returned `status: "ok"`.
2. **Priority precedence (first match wins):**
   - `flags` non-empty → `priority = "verify_measurements"`, `action = "Verify measurements and review available signals."`
   - Else `classification.dataset_label == 0` **or** `anomaly.flag is True` → `priority = "review_for_followup"`, `action = "Review flagged signals for possible laboratory follow-up."`
   - Else → `priority = "no_model_flag"`, `action = "No model flag in this screen."`
3. **Disagreement note:** When both classifier and anomaly detector succeed and their flags differ (`classification_flag != anomaly_flag`), `reasons` appends: `"The models assess different signals: dataset-label association and statistical rarity."`
4. **Single vs CSV score parity:** `load_models()` sets `model__n_jobs=1` on any estimator exposing that parameter so floating-point accumulation order is identical across single JSON and batch CSV requests.

---

## 3. Model Loading & Bundle Integrity (`load_models()`)

At server startup (`lifespan`), `member4_api.load_models(artifact_dir)` validates all four artifacts (`regression`, `classification`, `anomaly`, `cluster`) before accepting requests:

1. **Manifest check (`<name>.json`):**
   - `meta["component"] == name`
   - `meta["version"] == "1"`
   - `meta["sklearn_version"] == sklearn.__version__` (currently `1.9.1`)
   - `tuple(meta["features"]) == (PH_FEATURES if name == "regression" else FEATURES)`
2. **Joblib pipeline check (`<name>.joblib`):**
   - `tuple(model.feature_names_in_) == expected_features`
   - Forces `model__n_jobs = 1` when present.
3. **Cross-bundle split check:**
   - Computes `{meta["split_id"] for _, meta in models.values()}` (SHA-256 of `cleaned.csv`: `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`).
   - If more than one distinct `split_id` is detected across loaded components, **all** models are rejected (`return {}`) so predictions can never mix incompatible data splits.
4. **Graceful degradation:** If 1–3 individual components fail validation, the remaining components still load (`/health` reports `"partial"`). If 0 load, `/health` reports `"unavailable"` and screening returns HTTP `503`.

---

## 4. `public_app:app` vs `member4_api:app`

| Aspect | `jalrakshak.public_app:app` (Hosted / Production) | `jalrakshak.member4_api:app` (Local MVP) |
|---|---|---|
| Intended use | Multi-role web portals, Dev Tunnels HTTPS, native Android app | Offline single-user local screening demos |
| Authentication | Mandatory (`__Host-jal_session` cookie or `Authorization: Bearer m1_...`) | None (all endpoints open) |
| CSRF protection | `X-Jalrakshak-Request: 1` required on every `POST`/`PUT`/`PATCH`/`DELETE` | None |
| OpenAPI / Docs | `/docs`, `/redoc`, `/openapi.json` disabled; authenticated `GET /api/v1/openapi.json` | Default FastAPI `/docs`, `/redoc`, `/openapi.json` enabled |
| Persistence | SQLite WAL (`Store`), 13 tables, `Default Demo Job` seeded once | Stateless (in-memory models only; no DB writes) |
| Job scoping | `X-Jalrakshak-Job` checked against `assignments` table | None |
| Investigation workflow | Full reports, decisions, `WRK-XXXXXX`, referrals, exports | Not attached |
| AI Analyst source | Saved job records only (`409`/`404` if unscreened) | Scores supplied measurements directly |
| Rate limiting | Sliding-window `Limits` + `login_slots` `Semaphore(4)` | None |
| CORS & Security headers | Outermost `CORSMiddleware` + `no-store`, `nosniff`, `DENY`, `no-referrer` | None |
| Shared inference code | Calls `create_app(workspace=Workspace(...))` — identical ML math | Calls `create_app()` directly |

---

## 5. Strict Three-Role Isolation (`village`, `operator`, `admin`)

Isolation is enforced **server-side** on every request inside `public_app.py`'s `authenticate` middleware, `workspace.py`, and `investigations.py` — never trusted to frontend UI hiding.

| Layer | `village` (Community Reporter) | `operator` | `admin` |
|---|---|---|---|
| **Allowed prefixes/endpoints** | `/api/v1/village/*`, `/api/v1/session`, `/api/v1/logout`, `/health` | `/api/v1/operator/*`, `STAFF_ENDPOINTS`, `JOB_ENDPOINTS` (assigned only), `/api/v1/evaluation/metrics` | Everything except `/api/v1/village/*` (admin cannot impersonate village submission) |
| **Account creation** | Public `POST /api/v1/register/village` → starts `pending` (cannot log in until approved) | Admin-only (`POST /api/v1/admin/operators`) or CLI | CLI only (`python -m jalrakshak.workspace`) |
| **Job access** | Zero job access (`403` on all `JOB_ENDPOINTS` & `STAFF_ENDPOINTS`); cannot be assigned (`422`) | Assigned jobs only via `assignments` table; unassigned job ID returns `403` | Assigned jobs on `/api/v1/jobs/*`; full visibility on `/api/v1/admin/jobs/*` |
| **Complaint visibility** | Own complaints only (`WHERE village_user_id = ?`); other villages' IDs return `404` | Read-only safe complaint context on assigned jobs only | All complaints + review/link/job creation |
| **Sensitive data redaction** | `_complaint_dict(for_village=True)` sets `job_id=None`, `reviewed_by=None`, hides internal `review_reason` (unless rejected), hides raw ML scores & operator requests | `_view(export=False)` hides `REFERRAL_PRIVATE_EVENTS` and limits event remarks to `OPERATOR_FEEDBACK` | Full audit trail, raw scores, `WRK-XXXXXX`, referrals, official exports |
| **Demo vs operational** | Never sees demo jobs | Sees `demo-default-water-screening` only if explicitly assigned; **cannot** submit demo job into administrative review (`409`) | Auto-assigned to `demo-default-water-screening`; operational jobs always start blank (`is_demo: false`, 0 samples) |
| **Revocation** | Admin reject/disable immediately executes `DELETE FROM sessions WHERE user_id=?` | Admin disable immediately deletes all sessions (cookie + `m1_` Bearer) | Cannot disable self (`409`) |

### Note on Global Evaluation vs Job Metrics
- `GET /api/v1/evaluation/metrics` returns offline holdout metrics tagged `scope: "global_model_evaluation"`.
- `GET /api/v1/jobs/summary` returns strictly that job's saved record counts tagged `scope: "job"`.
- Both UIs and API responses keep these strictly separated so global dataset metrics are never confused with an operational investigation's counts.
