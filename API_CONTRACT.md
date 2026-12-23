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
- **POST /api/v1/analyst** accepts conversational questions and ID-based saved evidence. See [Analyst request formats](#analyst-request-formats) for authenticated access, saved sample and investigation context, and legacy v1 measurement requests. Provider failures return HTTP 200 deterministic evidence with a fallback reason.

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

## 9. Investigation reports, corrective work and referrals

These routes use the authenticated `public_app`. Browser clients use the
existing secure session cookie. Android clients use
`Authorization: Bearer <access_token>`. Writes require
`X-Jalrakshak-Request: 1` and `Content-Type: application/json`. Operator
routes require `X-Jalrakshak-Job: <job_id>` and an active assignment.
Administrator routes use the report or job ID in the path. All responses
use `Cache-Control: no-store`. Timestamps are Unix seconds.

| Method and full path | Role | Request | HTTP 200 response |
|---|---|---|---|
| POST /api/v1/operator/report | Assigned operator | Draft input; include current `version` to revise a returned report | Report |
| GET /api/v1/operator/report | Assigned operator | None | Report and history |
| PATCH /api/v1/operator/report | Assigned draft author | Draft input with `version` | Report with refreshed draft evidence |
| POST /api/v1/operator/report/submit | Assigned draft author | `{version}` | Report |
| GET /api/v1/operator/investigation-status | Assigned operator | None | Investigation status |
| GET /api/v1/admin/investigations/{job_id}/status | Admin | None | Investigation status |
| GET /api/v1/admin/reports | Admin | Optional `after` cursor and `status` of `submitted` or `in_review` | Review queue items with a nullable `next` cursor |
| GET /api/v1/admin/reports/{report_id} | Admin | None | Report and full decision history |
| POST /api/v1/admin/reports/{report_id}/decisions | Admin | Decision input | Report |
| POST /api/v1/admin/reports/{report_id}/corrective-work | Admin | Corrective decision input | Decision event and nullable `work_order`. Lab-testing branch returns Report. |
| GET /api/v1/admin/reports/{report_id}/work-order | Admin | None | WorkOrder |
| POST /api/v1/admin/reports/{report_id}/work-order/status | Admin | Work progress input | WorkOrder |
| POST /api/v1/admin/reports/{report_id}/referral | Admin | Referral input | Referral |
| GET /api/v1/admin/reports/{report_id}/referral | Admin | None | Referral |
| POST /api/v1/admin/reports/{report_id}/referral/status | Admin | Referral progress input | Referral |
| GET /api/v1/admin/reports/{report_id}/export | Admin | None | Reviewed report as a secure JSON attachment |

Draft input uses optional `observations`, `recommendations` (each up to 4,000
characters), and `location` (up to 500 characters). Linked complaints supply a
default location. Unlinked investigations must set a location before submitting.
Draft creation requires screened evidence. A save refreshes the evidence preview.
Submission freezes the preview on that version. AI analysis is optional.

Decision input uses `{version, decision, justification?, remarks?, priority?,
recommended_action?, summary_text?}`. `justification` needs 12–4,000 characters
for every decision except `review`. `summary_text` is required for `publish`.
`recommended_action` is required for `recommend_intervention`. Priority defaults to
`routine`. Decision values are `review`, `approve`, `return_for_revision`,
`request_testing`, `recommend_intervention`, `publish`, and `resolve`.

Corrective decision input uses `{version, decision, confirmed: true, justification,
priority?, public_summary?, work_description?, recommended_action?,
responsible_authority?, target_completion_date?, remarks?}`. Decision values are
`corrective_work_required`, `no_corrective_work_required`, and
`additional_laboratory_testing_required`. The first two require an approved report
and the original linked complaint. Both require a separate public summary.
Required work also needs a work description (12–4,000 characters), corrective
action and responsible authority (up to 500 characters each), and accepts a target
date in YYYY-MM-DD format. The laboratory option applies to a submitted report
awaiting an outcome and uses the standard `request_testing` transition. It
returns the Report. If the decision is no corrective work, its event's `remarks`
holds the public summary.

Work progress input uses `{version, status, confirmed: true, justification,
remarks?, completion_evidence?, verification_details?}`. `assigned` and
`in_progress` require a meaningful internal note in `remarks`. `completed`
requires `completion_evidence`. `completion_verified` requires
`verification_details`. Evidence fields are text or references and require
12–4,000 characters. The decision `resolve` closes the job and marks verified
work `resolved`. All work assignments refer to recorded internal workflow.
External government submission is recorded through the referral workflow.

Referral input uses `{version, confirmed: true, authority, evidence_summary,
verified_recipient?, recipient_verification?}`. `evidence_summary` requires
12–4,000 characters. Provide both recipient details and the verification reference
or omit both. Referral preparation uses the recorded intervention decision's
priority and recommended action. The authority enum is `gram_panchayat`,
`municipal_water_department`, `district_administration`,
`public_health_department`, `water_supply_authority`,
`pollution_control_authority`, and `other_authorized_authority`.

Referral progress input uses `{version, confirmed: true, status,
evidence_reference, channel?}`. The reference requires 12–4,000 characters.
A channel is required for external submission and acknowledgement. Save the
actual receipt, registry reference, or auditable manual confirmation text.
The API stores the channel and evidence in the audit event.

Priority values are `routine`, `requires_attention`, `urgent`, and `critical`.
Intervention actions are `further_laboratory_testing`, `water_source_inspection`,
`distribution_system_investigation`, `treatment_or_remediation_assessment`,
`alternative_water_supply_assessment`, and `continued_monitoring`.

### Response shapes

```text
ReportVersion = {report_id: string, version: integer, operator_id: string,
  status: ReportStatus, evidence: Evidence, observations: string,
  recommendations: string, created: integer, submitted: integer|null}
Report = ReportVersion + {job_id: string, versions: ReportVersion[], events: Event[],
  investigation_status: string, work_order?: WorkOrder|null}
Evidence = {complaint_id: string|null, job_name: string, location: string|null,
  samples: {record_id: integer, sample_id: string|null, created: integer,
            measurements: object, screening: ScreenResponse}[],
  analysis: {record_id: integer, result: AnalystResponse}|null, limitations: string[]}
Event = {id: string, report_id: string, version: integer, type: string, created: integer,
  actor_id?: string, remarks?: string, justification?: string, priority?: string,
  recommended_action?: string}
ReviewQueueItem = {report_id: string, version: integer, status: ReportStatus,
  operator_id: string, submitted: integer, job_id: string, job_name: string}
InvestigationStatus = {job_id: string, investigation_status: string,
  events: {type: string, version?: integer, created: integer|null}[]}
WorkOrder = {id: string, complaint_id: string, tracking_number: string, job_id: string,
  report_id: string, version: integer, decision_id: string, status: WorkStatus,
  details: {work_description: string, recommended_action: string, responsible_authority: string,
    priority: string, target_completion_date: string|null, public_summary: string,
    administrative_remarks: string},
  approved_by: string, approved_at: integer, updated: integer,
  completion_evidence: string|null, verification_details: string|null}
Referral = {id: string, report_id: string, version: integer, status: ReferralStatus,
  created: integer, details: {job_id: string, location: string, authority: string,
    verified_recipient: string|null, recipient_verification: string|null, evidence_summary: string,
    decision: Event, supporting_report: string, limitation: string}}
```

Existing village complaint list and detail responses add `workflow_status`,
`progress_updates: string[]`, and
`corrective_work: {work_order_id: string|null, status: string, summary: string}|null`.
Use `workflow_status` for the current display state and `progress_updates` for
public milestone codes. The existing CMP ID and legacy `status` remain available.
Public workflows use `concern_received`, `complaint_verified`,
`investigation_assigned`, `samples_analysed`, `report_submitted`,
`under_administrative_review`, `additional_testing_requested`,
`corrective_work_approved`, `no_corrective_work_recommended`,
`work_awaiting_assignment`, `work_assigned`, `work_in_progress`, `work_completed`,
`completion_verified`, `complaint_resolved`, `referral_prepared`,
`referred_to_relevant_authority`, `reviewed_findings_available`,
`investigation_resolved`, and `complaint_rejected` as applicable.

Example approval request and relevant fields on the original complaint:

```json
{
  "version": 2,
  "decision": "corrective_work_required",
  "confirmed": true,
  "justification": "The reviewed evidence supports inspecting the affected distribution line.",
  "work_description": "Inspect the distribution line serving the school tap.",
  "recommended_action": "Inspect and document the affected section",
  "responsible_authority": "Municipal Water Department",
  "priority": "urgent",
  "target_completion_date": "2027-01-15",
  "public_summary": "Corrective inspection has been approved internally."
}
```

```json
{
  "id": "CMP-8D4A7C32",
  "status": "assigned",
  "workflow_status": "work_awaiting_assignment",
  "progress_updates": ["concern_received", "complaint_verified", "investigation_assigned",
    "samples_analysed", "report_submitted", "corrective_work_approved", "work_awaiting_assignment"],
  "corrective_work": {
    "work_order_id": "WRK-000001",
    "status": "work_awaiting_assignment",
    "summary": "Corrective inspection has been approved internally."
  }
}
```

### Transitions and errors

- An assigned operator takes screened samples into `draft`, then submits that
  version to `submitted`. An admin can mark it `in_review`. Both states are
  in the review queue. Either review state can move to `approved`,
  `revision_required`, or `additional_testing_requested`. The last two
  allow a new draft version. Submitted evidence remains historical.
- Report approval allows a separate corrective-work decision. The required-work
  branch creates a single work order with the original complaint's CMP ID and
  updates its tracking projection atomically. Work moves from
  `awaiting_assignment` to `assigned`, `in_progress`, `completed`,
  `completion_verified`, then `resolved`. The no-work branch creates a
  decision and updates the same CMP tracker.
- An approved report can be published, recommended for intervention, or
  resolved by an admin subject to outstanding work and referral checks.
  Prepare a referral after recording the intervention recommendation.
  Preparation yields `prepared`. The draft value is reserved for unsent
  drafts. `prepared` can move to `awaiting_external_submission` or
  `submitted_through_verified_channel`. Awaiting submission can move to
  confirmed submission. Confirmed submission can move to `acknowledged`
  or `action_pending`. Acknowledgement can also advance to pending action.
  An admin can close a referral from acknowledged or pending action through
  the investigation's `resolve` decision. External actions are manual.
- Existing operator requests remain available, including additional lab
  requests. The legacy publish-summary endpoint remains available for jobs
  without a first-class report. Once a report exists, publish through the
  report decision using `decision: "publish"`.
- Errors use `{"detail":"…"}` except existing field validation arrays.
  `401` requires sign-in, `403` indicates role, assignment or write-header
  failure, `404` indicates an unavailable record, `409` indicates a
  stale version, incompatible transition or conflicting replay, `413`
  indicates an oversized request, and `422` indicates invalid input.
  Exact consequential decision retries are replayed, and conflicting
  outcomes are serialized through SQLite write transactions.

### Analyst request formats

Use a signed-in admin or operator session and `X-Jalrakshak-Request: 1`.
Pass `X-Jalrakshak-Job` for saved evidence. The server rejects an invalid
or unauthorized job header. A general question can omit the job header.
The response retains `schema_version`, `mode`, `title`, `source`, `model`,
`fallback_reason`, `sample_ids`, `sections`, and `limitation`.

| Purpose | JSON body |
|---|---|
| Greeting or general question | `{"mode":"question","question":"Hi","use_gemini":true}` |
| Ask about the active investigation | `{"mode":"question","question":"Analyse my investigation and tell me what to do next"}` |
| Force investigation context | `{"mode":"investigation","question":"Explain the flags"}` |
| Explain one saved sample | `{"mode":"sample","sample_id":"WQ-0047"}` |
| Ask about one saved sample | `{"mode":"question","sample_id":"WQ-0047","question":"Why was it flagged?"}` |

Investigation questions use up to 100 of the most recently saved screenings,
including CSV uploads. The response identifies when that set is a subset.
An authorized empty investigation returns a message explaining how to add
evidence. Sample ID lookup is scoped to the active job and uses the latest
saved row for that ID. Missing IDs return 404. Existing callers may still
pass one canonical `sample` object or 1?100 canonical `samples` in batch
mode. In the hosted app those legacy measurements must match saved
screenings in the active job. The request body limit is 64 KiB.

## 10. Validated missing-measurement screening

Browser clients use `?missing_policy=validated` on `POST /api/v1/screen`,
`POST /api/v1/screen-csv` and `POST /api/v1/screen-csv/upload`. The existing
session, job and request headers are required. The original v1 validation and
DTO behavior remain the default for callers that omit the query parameter.

In validated mode, unavailable measurements may be null or omitted. CSVs may
contain a subset of the canonical measurement columns with at least one
measurement header. Present values use the original numerical validation and
source units. Each validated result adds:

```text
measurement_evidence = {
  policy: "validated",
  status: "measured" | "estimated" | "insufficient",
  measured: { [measurement]: number },
  estimated: { [measurement]: { value: number, lower: number, upper: number, nominal_coverage: number } },
  unavailable: string[],
  message: string|null
}
```

A missing pattern can be estimated only if its exact combination passed the
predeclared checks for every missing target. Available inputs have to be inside
the supporting training ranges. An estimated screening remains `partial` and
requires measurement verification. If the pattern is unsupported, inference
is withheld and HTTP 200 returns `status: "partial"`, unavailable component
results, and `summary.action: "Insufficient data — laboratory testing required."`
A valid CSV row with insufficient evidence is a screening outcome, while an
invalid input remains a row validation error. The current trained manifest has
zero approved patterns. Saved sample measurements remain raw, with estimates
and evidence inside the screening output. Investigation snapshots and reviewed
exports preserve both.

## 11. Optional Karnataka groundwater comparison

Append `&groundwater_profile=karnataka` to any of the three validated screening
routes in section 10. The query option also works with the legacy policy and
preserves its required fields. An omitted option preserves the original output.
An unknown region returns 422. Authentication and job isolation are unchanged.
Only select this option for Karnataka groundwater, and for a CSV only if all
rows meet that condition.

`POST /api/v1/screen?missing_policy=validated&groundwater_profile=karnataka`
accepts this subset from CGWB 2022–23 serial 10.

```json
{"Conductivity":1690,"Hardness":379,"Sulfate":100}
```

Conductivity must be measured in µS/cm at 25 °C, total hardness in mg/L as
CaCO₃ and sulfate in mg/L. The additional field in the returned screening
result or valid CSV row result has this shape.

```json
{
  "groundwater_profile": {
    "status":"ok",
    "model_id":"cgwb-karnataka-2019-20-k2-v1",
    "label":"Lower mineralization profile",
    "measured":{"Conductivity":1690,"Hardness":379,"Sulfate":100},
    "training_medians":{"Conductivity":591.5,"Hardness":160.0,"Sulfate":52.0},
    "limitation":"Descriptive Karnataka groundwater chemistry only. No potability labels or safety inference."
  }
}
```

The example still returns `status: "partial"` at the top level and requires
laboratory testing. The regional label can describe higher or lower
mineralization. Missing, out-of-range inputs or an unavailable regional model
produce `{status:"unavailable",model_id:string,reason:string}` in that field.
No estimated values enter this comparison. It is stored in the screening
snapshot and has no effect on any original decision.

For staff, `GET /api/v1/evaluation/metrics` keeps the nine-field held-out score
in `metrics.cluster`. When the regional model is loaded, the separate top-level
`groundwater_profile` includes `weighted_silhouette`, `weighted_validation_silhouette`,
`scored_folds`, `scored_rows`, `fold_silhouettes` (array of numbers),
`folds_passing_size_and_separation` and `in_range` (the same test fields
restricted to measured values within each training fold's ranges).
