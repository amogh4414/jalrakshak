# JalRakshak API Contract — v1 (Multi-Role Platform)

Native Android clients use the [mobile API contract](MOBILE_API_CONTRACT.md) and the same backend and data store.

Use same-origin requests in the packaged app. On the LAN, open the address of the PC running Uvicorn (port `8000`). During separate frontend development (such as Muse on port `8081`), prefer a same-origin dev proxy forwarding `/api` and `/health` to `http://127.0.0.1:8000`. See [LAN startup guide](handoff/LAN_ACCESS.md) and [public hosting guide](handoff/PUBLIC_HTTPS.md).

## Limitation (mandatory on every result & published summary)

> `Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.`

Village representatives only receive **administrator-reviewed, explicitly published** summaries. Raw ML scores, unreviewed outputs, and internal operator requests are never exposed to village accounts.

---

## 1. Roles & Authentication (`jalrakshak.public_app:app`)

Three roles exist in SQLite (`users.role`): **`admin`**, **`operator`**, **`village`**.

Account statuses (`users.status`): **`active`**, **`pending`**, **`rejected`**, **`disabled`**.

- **Cookie:** `__Host-jal_session` (`HttpOnly`, `Secure`, `SameSite=Strict`, 8-hour TTL).
- **CSRF header on ALL write requests (`POST`, `PUT`, `PATCH`, `DELETE`):** `X-Jalrakshak-Request: 1` (missing header returns `403`).
- **Job scoping header:** `X-Jalrakshak-Job: <job_id>` required on screening, CSV, Analyst, and job-scoped reads. Unknown or unauthorized jobs return `403`.
- **Cache header:** All responses carry `Cache-Control: no-store`.

| Method & Path | Auth | Request body | Response |
|---|---|---|---|
| `POST /api/v1/login` | Public + CSRF header | `{user_id, password}` | `200` identity `{id, role, status, display_name, village_name, location}` + cookie. `401` wrong credentials; `403` pending/rejected/disabled (only after password verification); `429` rate limited (5/min/user, 30/min global). |
| `POST /api/v1/register/village` | Public + CSRF header | `{user_id, password (12–128 chars), village_name, display_name?, location?, contact?}` | `201` `{user, message}` with `role: "village"`, `status: "pending"`. Operators have **no** public self-registration. `409` duplicate ID; `422` invalid input. |
| `GET /api/v1/session` | Any active session | — | `200` identity `{id, role, status, display_name, village_name, location}` or `401`. |
| `POST /api/v1/logout` | Any active session + CSRF | `{}` | `204` revokes session & clears cookie. |

CLI provisioning remains backward compatible (creates active account):
```powershell
python -m jalrakshak.workspace <user_id> <admin|operator|village> [--name "..."] [--village "..."]
```

---

## 2. Job Data Isolation & Default Demo Job

- **Every newly created operational job** (`POST /api/v1/admin/jobs` or `POST /api/v1/admin/complaints/{id}/create-job`) has `is_demo: false`, `data_scope: "operational"`, and starts strictly with **0 samples, 0 predictions, 0 analyst requests, and 0 operator requests**.
- **Default Demo Job:** `id = "demo-default-water-screening"`, `name = "Default Demo Job (Preloaded)"`, `is_demo: true`, `data_scope: "demo"`. Seeded once idempotently with genuine `screen()` inference on the 5 official reference samples (`WQ-0047`, `WQ-0113`, `WQ-2750`, `WQ-0015`, `WQ-0315`). Admins are assigned automatically; operators only if explicitly assigned (or `assign_demo: true` on creation).
- **Global evaluation metrics vs job-specific statistics:**
  - `GET /api/v1/evaluation/metrics` (`admin`/`operator`) — returns offline holdout/validation metrics with `scope: "global_model_evaluation"`. Never mix these numbers with a job's sample counts.
  - `GET /api/v1/jobs/summary` (`admin`/`operator` + `X-Jalrakshak-Job`) — returns **strictly that job's** computed counts (`scope: "job"`, `is_demo`, `sample_count`, `flagged_count`, `dual_flagged_count`, `classifier_only_count`, `anomaly_only_count`, `below_cutoffs_count`, `disagreement_count`, `priority_counts`, `cluster_counts`, `analyst_count`, `operator_request_count`, `open_operator_requests`, `last_screened_at`).
- **Switching jobs:** Always pass `X-Jalrakshak-Job` explicitly on every request and clear frontend in-memory/state caches when the active job changes. All history/summary responses include `job_id` and `Cache-Control: no-store`.

| Method & Path | Role | Headers / Query | Response |
|---|---|---|---|
| `GET /api/v1/evaluation/metrics` | `admin`, `operator` | — | `{scope: "global_model_evaluation", note, metrics, demo_job_id, limitation}` |
| `GET /api/v1/jobs` | `admin`, `operator` | — | `{jobs: [...], demo_job_id}` (caller's assigned jobs only) |
| `GET /api/v1/jobs/current` | `admin`, `operator` | `X-Jalrakshak-Job` | Job object including `is_demo`, `data_scope`, `status`, `complaint_id`, `sample_count`, `analyst_count`, `summary_published`, `admin_summary` |
| `GET /api/v1/jobs/summary` | `admin`, `operator` | `X-Jalrakshak-Job` | Job-specific counts only (`scope: "job"`) |
| `GET /api/v1/jobs/history` | `admin`, `operator` | `X-Jalrakshak-Job`, `?sample_after=0&analyst_after=0` | `{job_id, samples, samples_next, analyst, analyst_next}` |
| `GET /api/v1/jobs/export` | `admin`, `operator` | `X-Jalrakshak-Job`, `?sample_after=0&analyst_after=0` | `{job, summary, job_id, samples, samples_next, analyst, analyst_next}` (JSON attachment) |

---

## 3. Screening, Batch CSV & AI Analyst (preserved v1 shapes)

**POST /api/v1/screen** (`admin`, `operator` + `X-Jalrakshak-Job` in hosted mode; public in local `member4_api:app`) accepts a JSON object (max 4 KiB) with optional string `sample_id` and case-sensitive keys. At most one nullable field (`ph`, `Sulfate`, or `Trihalomethanes`) may be blank/null. No unit conversion is performed.

| Key | Display unit |
|---|---|
| ph | pH (0–14, nullable) |
| Hardness | mg/L |
| Solids | source ppm |
| Chloramines | source scale |
| Sulfate | mg/L (nullable) |
| Conductivity | µS/cm |
| Organic_carbon | source scale |
| Trihalomethanes | source scale (nullable) |
| Turbidity | NTU |

Response fields: `sample_id`, `schema_version` (`"1"`), `status` (`complete`/`partial`), `regression`, `classification` (`score` = class-0 review score, not calibrated probability), `anomaly` (includes Phase 3 `deviations` up to 3 IQR offsets when flagged), `cluster`, `summary` (`action`, `priority`, `reasons`, `data_quality_flags`, `limitation`).

- **422** returns `{"detail":[{"field":"ph","message":"…"}]}`. **503** if all models unavailable.
- **GET /health** returns HTTP 200 `{status, components, limitation}` (session-protected on `public_app:app`).
- **POST /api/v1/screen-csv** accepts raw UTF-8 CSV (`Content-Type: text/csv`, max 100 rows / 256 KiB). Valid rows include canonical `measurements` alongside `result`. Saved automatically to the active job in hosted mode.
- **POST /api/v1/analyst** (`mode`: `sample`, `question`, `disagreement`, `batch` 1–100 rows, `lab_report`; optional `use_gemini`, max 64 KiB). In hosted mode, resolves previously saved `sample_id` + exact canonical measurements inside the active job; returns **`409`** if unscreened. Provider failures gracefully return HTTP 200 deterministic evidence with `fallback_reason`. See [AI Analyst handoff](handoff/AI_ANALYST.md).

---

## 4. Village Water-Quality Complaints (`village` role only)

Only verified `active` accounts with `role = "village"` may call `/api/v1/village/*`. Every read/write is strictly scoped to `village_user_id == caller.id`.

| Method & Path | Request body | Response |
|---|---|---|
| `POST /api/v1/village/complaints` | `{village_name?, location_details, affected_area, description, observations?, submission_date? (YYYY-MM-DD)}` | `201` complaint with unique `id` (`CMP-XXXXXXXX`), `status: "submitted"`, `job_id: null`, `published_summary: null`, `limitation`. |
| `GET /api/v1/village/complaints` | — | `200` `{complaints: [...]}` (caller's own complaints only). |
| `GET /api/v1/village/complaints/{complaint_id}` | — | `200` complaint detail (`404` if missing or owned by another village). `published_summary` is populated **only** when `summary_published == true`. |

### Complaint Status Transitions
`submitted` → `under_review` → `approved` | `rejected` (rejection requires `reason`)
`approved` → `assigned` (automatically when admin creates a blank screening job with an operator assigned, or assigns an operator later)
`assigned` → `screening_complete` (admin saves draft reviewed summary with `publish: false`)
`assigned` | `screening_complete` → `summary_published` (admin publishes reviewed summary with `publish: true`)

---

## 5. Operator Workspace & Requests (`operator` or `admin`)

| Method & Path | Headers | Request body | Response |
|---|---|---|---|
| `GET /api/v1/operator/jobs` | — | — | `200` `{jobs: [...], demo_job_id}` (assigned jobs with linked safe `complaint` metadata: village name, location, affected area, description, observations, submission date, status). |
| `POST /api/v1/operator/requests` | `X-Jalrakshak-Job` (must be assigned) | `{category, title, details}` | `201` request (`REQ-XXXXXXXX`, `status: "open"`). Categories: `additional_investigation`, `additional_lab_testing`, `resource_requirement`, `clarification`, `other`. |
| `GET /api/v1/operator/requests` | Optional `X-Jalrakshak-Job` | — | `200` `{requests: [...]}`. With header: requests for that assigned job; without header: requests submitted by caller. |

Request statuses: `open` → `in_review` | `approved` | `rejected` | `resolved`.

---

## 6. Admin Management Centre (`admin` role only)

All `/api/v1/admin/*` endpoints return `403` for `operator` and `village` roles.

| Method & Path | Request / Query | Response |
|---|---|---|
| `GET /api/v1/admin/overview` | — | Operational counts (`pending_village_registrations`, `approved_villages`, `rejected_villages`, `active_operators`, `disabled_operators`, `operational_jobs`, `demo_jobs`, `operational_samples`, `demo_samples`, `complaints_by_status`, `operator_requests_by_status`), separate `global_evaluation_metrics`, `demo_job_id`, `limitation`. |
| `GET /api/v1/admin/registrations` | `?status=pending\|active\|rejected\|disabled\|all` | `{registrations: [...]}` (village role accounts; no password/salt fields). |
| `POST /api/v1/admin/registrations/{user_id}/review` | `{decision: "approve"\|"reject", reason?}` (`reason` required on reject) | Updated account. `approve` activates account; `reject` marks rejected and revokes any sessions. |
| `GET /api/v1/admin/users` | `?role=&status=` | `{users: [...]}` |
| `POST /api/v1/admin/operators` | `{user_id, password (12–128 chars), display_name?, assign_demo?: false}` | `201` active operator account. `409` duplicate ID. |
| `PATCH /api/v1/admin/users/{user_id}` | `{status: "active"\|"disabled"}` | Updates status; disabling revokes all sessions immediately. Cannot disable self (`409`). |
| `GET /api/v1/admin/complaints` | `?status=` | `{complaints: [...]}` including linked `job` info. |
| `GET /api/v1/admin/complaints/{complaint_id}` | — | Full complaint detail + linked `job` (`404` if not found). |
| `POST /api/v1/admin/complaints/{complaint_id}/review` | `{decision: "approve"\|"reject"\|"under_review", reason?}` (`reason` required on reject) | Updated complaint. |
| `POST /api/v1/admin/complaints/{complaint_id}/create-job` | `{name?, operator_user_id?}` | `201` `{job, complaint}`. Creates a **strictly blank** operational job (`is_demo: false`, 0 samples) linked to the approved complaint. `409` if not approved or job already exists. |
| `GET /api/v1/admin/operator-requests` | `?status=&job_id=` | `{requests: [...]}` enriched with `job_name`, `job_is_demo`. |
| `POST /api/v1/admin/operator-requests/{request_id}/respond` | `{status, response}` | Updated request with `admin_response`, `responded_by`, `responded_at`. |
| `GET /api/v1/admin/jobs` | — | `{jobs: [...], demo_job_id}` (all jobs with `is_demo`, `assigned_users`, `sample_count`, `analyst_count`, `open_requests`, `complaint_id`, `summary_published`). |
| `GET /api/v1/admin/jobs/{job_id}` | — | Full job progress, `assigned_users`, `summary`, `operator_requests`, `history`. |
| `POST /api/v1/admin/jobs` | `{name}` | `201` blank operational job (`is_demo: false`, 0 samples). |
| `POST /api/v1/admin/assignments` | `{job_id, user_id}` | `204` assigns active `operator` or `admin` (`422` if `village`, `409` if disabled/pending). Moves linked `approved` complaint to `assigned`. |
| `DELETE /api/v1/admin/assignments` | `{job_id, user_id}` | `204` removes assignment. |
| `POST /api/v1/admin/jobs/{job_id}/publish-summary` | `{summary_text, publish?: true}` | Updates reviewed summary; when `publish: true`, sets `summary_published: true`, job `status: "reviewed"`, and linked complaint `status: "summary_published"`. |

---

## 7. Running with Muse's Frontends (Ports 8081 & 8082) + VS Code HTTPS Port Forwarding

Shared backend runs on loopback port **`8000`**:
```powershell
python -m uvicorn jalrakshak.public_app:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

- **Port `8081`** — JalRakshak Operations (admin / operator)
- **Port `8082`** — JalRakshak Connect (community reporter / village)

### Option A (Required for VS Code Port Forwarding HTTPS & Recommended Locally): Same-Origin Proxy
Because `__Host-jal_session` uses `Secure; HttpOnly; SameSite=Strict`, **cross-subdomain calls across separate `*.devtunnels.ms` HTTPS URLs (`-8081` → `-8000` or `-8082` → `-8000`) will NOT carry cookies.** Run a same-origin proxy on both `8081` and `8082` forwarding `/api/*` and `/health` to `http://127.0.0.1:8000`, and expose only `8081` and `8082` (or `8000` for the built-in primary UI).

Your proxy must forward `GET`, `POST`, `PATCH`, and `DELETE`. The bundled `muse-frontend/server.py` forwards all four. Restart a running proxy to pick up this change. Keep forwarded Android traffic on the backend port.

Example `vite.config.ts`:
```ts
server: {
  port: 8081, // or 8082 for Connect
  proxy: {
    "/api": { target: "http://127.0.0.1:8000", changeOrigin: false },
    "/health": { target: "http://127.0.0.1:8000", changeOrigin: false },
  },
}
```

### Option B: Narrowly Scoped Development CORS (HTTP loopback / explicit origins only)
`jalrakshak.public_app:app` enables `CORSMiddleware` **outermost** (so preflight `OPTIONS` and `401`/`403` error responses carry CORS headers) **only** for:
- `http://127.0.0.1:8081`, `http://localhost:8081`
- `http://127.0.0.1:8082`, `http://localhost:8082`
- Optional comma-separated exact origins via `JALRAKSHAK_ALLOWED_ORIGINS` (e.g. `https://<id>-8081.devtunnels.ms,https://<id>-8082.devtunnels.ms`).

Allowed headers: `Content-Type`, `X-Jalrakshak-Request`, `X-Jalrakshak-Job`. Always send `credentials: "include"` and `X-Jalrakshak-Request: 1` on writes.

## 8. Shared QA & Muse Coordination Notes
See [handoff/INTEGRATION_QA.md](handoff/INTEGRATION_QA.md) for the exact API mismatch list between `muse-frontend/API_REQUIREMENTS.md` and the live backend, proxy gaps, concurrency QA results, and multi-port startup checklist.
