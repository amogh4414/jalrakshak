# API Explanation — JalRakshak v1 (Web & Mobile)

Complete grouped reference of all routes in `Shared_Resources/API_CONTRACT.md` and `Shared_Resources/MOBILE_API_CONTRACT.md`, verified against `public_app.py`, `member4_api.py`, `investigations_api.py`, and `analyst_api.py`.

---

## Global Conventions & Required Headers

| Header / Rule | Value & Behavior |
|---|---|
| Base URL | Web portals: same-origin (`/api/v1/...`, proxied to `127.0.0.1:8000`). Android: HTTPS Dev Tunnel for port `8000` (no trailing slash). |
| Browser Auth | Cookie `__Host-jal_session` (`HttpOnly; Secure; SameSite=Strict; Max-Age=28800`). |
| Android Auth | `Authorization: Bearer m1_<43 urlsafe chars>` (no cookies). |
| CSRF / Write Header | `X-Jalrakshak-Request: 1` **mandatory on all `POST`, `PUT`, `PATCH`, `DELETE`** (including login & registration). Missing → `403`. |
| Job Scope Header | `X-Jalrakshak-Job: <job_id>` required on screening, CSV, job reads, operator requests/reports, and scoped Analyst queries. Invalid/unassigned → `403`. |
| Response Headers | `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`. |
| Timestamps | Unix seconds (integers). ISO date strings (`YYYY-MM-DD`) only for `submission_date` and `target_completion_date`. |
| Limitation | Every screening, Analyst, overview, complaint, and referral response carries `LIMITATION`. |

---

## 1. Authentication, Sessions & System Health

| Method & Path | Auth | Request | Success Response |
|---|---|---|---|
| `POST /api/v1/login` | Public + CSRF | `{user_id, password}` (4 KiB cap) | `200` identity `{id, role, status, display_name, village_name, location}` + sets `__Host-jal_session`. |
| `POST /api/v1/mobile/login` | Public + CSRF | `{user_id, password}` (4 KiB cap) | `200` `{access_token: "m1_...", token_type: "Bearer", expires_in: 28800, user}` (no cookie). |
| `POST /api/v1/register/village` | Public + CSRF | `{user_id, password (12–128), village_name, display_name?, location?, contact?}` | `201` `{user, message}` with `role: "village"`, `status: "pending"`. No public operator/admin signup. |
| `GET /api/v1/session` | Active session | — | `200` identity object (or `401`). |
| `POST /api/v1/logout` | Active session + CSRF | `{}` | `204` revokes active cookie or Bearer token only; clears cookie for browsers. |
| `GET /health` | Active session (`public_app`) / Public (`member4_api`) | — | `200` `{status: "ready"\|"partial"\|"unavailable", components: {regression, classification, anomaly, cluster}, limitation}`. |
| `GET /api/v1/openapi.json` | Active session (`public_app`) | — | `200` FastAPI OpenAPI inventory (replaces public `/docs`). |

**Rate limits:** Login `30/min` global & `5/min` per user; registration `20/min` global; Analyst `30/min` global & `8/min` per user. Concurrent login semaphore: `4` slots, `8.0s` wait timeout.

---

## 2. Evaluation Metrics & Job Workspace (`admin`, `operator`)

| Method & Path | Headers / Query | Response |
|---|---|---|
| `GET /api/v1/evaluation/metrics` | — | `200` `{scope: "global_model_evaluation", note, metrics, demo_job_id, limitation}` (offline holdout only). |
| `GET /api/v1/jobs` | — | `200` `{jobs: [...], demo_job_id}` (caller's assigned jobs only). |
| `GET /api/v1/jobs/current` | `X-Jalrakshak-Job` | `200` job metadata (`is_demo`, `data_scope`, `status`, `complaint_id`, `sample_count`, `analyst_count`, `summary_published`, `admin_summary`). |
| `GET /api/v1/jobs/summary` | `X-Jalrakshak-Job` | `200` `{scope: "job", sample_count, flagged_count, dual_flagged_count, classifier_only_count, anomaly_only_count, below_cutoffs_count, disagreement_count, priority_counts, cluster_counts, analyst_count, operator_request_count, open_operator_requests, last_screened_at, limitation}`. |
| `GET /api/v1/jobs/history` | `X-Jalrakshak-Job`, `?sample_after=0&analyst_after=0` | `200` `{job_id, samples, analyst, samples_next, analyst_next}` (up to 500 per cursor page). |
| `GET /api/v1/jobs/export` | `X-Jalrakshak-Job`, `?sample_after=0&analyst_after=0` | `200` JSON attachment (`jalrakshak-job.json`) combining `job`, `summary`, and `history`. |

---

## 3. Screening, Batch CSV & AI Analyst (`admin`, `operator` + `X-Jalrakshak-Job`)

| Method & Path | Content-Type / Cap | Request | Response |
|---|---|---|---|
| `POST /api/v1/screen` | `application/json`, `4 KiB` | Optional `sample_id` + 9 canonical keys (at most 1 of `ph`, `Sulfate`, `Trihalomethanes` null) | `200` `{sample_id, schema_version: "1", status, regression, classification, anomaly, cluster, summary}`. Saved to active job. |
| `POST /api/v1/screen-csv` | `text/csv`, `256 KiB` | Strict UTF-8 CSV, 1–100 rows, unique canonical headers | `200` `{schema_version: "1", rows: [{record, sample_id, measurements, result, errors}], limitation}`. Valid rows saved. |
| `POST /api/v1/screen-csv/upload` | `multipart/form-data`, `256 KiB` (+ `8 KiB` framing) | Exactly 1 file part named `file` (`max_files=1, max_fields=0`) | Same `200` shape as raw CSV. Added for Android/multipart clients. |
| `POST /api/v1/analyst` | `application/json`, `64 KiB` | `{mode, sample?, samples?, sample_id?, question?, use_gemini?}` | `200` `{schema_version: "1", mode, title, source: "gemini"\|"deterministic", model, fallback_reason, sample_ids, sections: [{id, text}], limitation}`. |

Analyst modes: `general`, `investigation`, `sample`, `question`, `disagreement`, `batch`, `lab_report`. General/greeting `question` calls may omit `X-Jalrakshak-Job`. See [`AI_ANALYST_EXPLANATION.md`](AI_ANALYST_EXPLANATION.md) for full rules.

---

## 4. Village Water-Quality Complaints (`village` role only)

All reads/writes strictly scoped to `village_user_id == caller.id`.

| Method & Path | Request | Response |
|---|---|---|
| `POST /api/v1/village/complaints` | `{village_name?, location_details, affected_area, description, observations?, submission_date? (YYYY-MM-DD)}` (`8 KiB`) | `201` complaint with `id: "CMP-XXXXXXXX"`, `status: "submitted"`, `job_id: null`, `published_summary: null`, `workflow_status`, `progress_updates`, `corrective_work`, `limitation`. |
| `GET /api/v1/village/complaints` | — | `200` `{complaints: [...]}` (own complaints only). |
| `GET /api/v1/village/complaints/{complaint_id}` | — | `200` complaint detail (`404` if missing or owned by another village). |

**Legacy complaint `status` progression:** `submitted` → `under_review` → `approved` | `rejected` → `assigned` → `screening_complete` → `summary_published`.

**Public `workflow_status` / `progress_updates` codes:** `concern_received`, `complaint_verified`, `investigation_assigned`, `samples_analysed`, `report_submitted`, `under_administrative_review`, `additional_testing_requested`, `corrective_work_approved`, `no_corrective_work_recommended`, `work_awaiting_assignment`, `work_assigned`, `work_in_progress`, `work_completed`, `completion_verified`, `complaint_resolved`, `referral_prepared`, `referred_to_relevant_authority`, `reviewed_findings_available`, `investigation_resolved`, `complaint_rejected`.

---

## 5. Operator Workspace, Requests & Investigation Reports (`operator` / `admin`)

| Method & Path | Headers | Request | Response |
|---|---|---|---|
| `GET /api/v1/operator/jobs` | — | — | `200` `{jobs: [...], demo_job_id}` with linked safe `complaint` context. |
| `POST /api/v1/operator/requests` | `X-Jalrakshak-Job` | `{category, title, details}` (`8 KiB`). Categories: `additional_investigation`, `additional_lab_testing`, `resource_requirement`, `clarification`, `other`. | `201` `{id: "REQ-XXXXXXXX", status: "open", ...}`. |
| `GET /api/v1/operator/requests` | Optional `X-Jalrakshak-Job` | — | `200` `{requests: [...]}` (job-scoped if header present, else caller's own). |
| `POST /api/v1/operator/report` | `X-Jalrakshak-Job` (assigned active operator, non-demo) | `{version?, observations?, recommendations?, location?}` (`32 KiB`). Requires ≥1 screened sample. | `200` `Report` (`draft`). Re-invoking on a returned report creates `version + 1`. |
| `GET /api/v1/operator/report` | `X-Jalrakshak-Job` | — | `200` `Report` with `versions` and role-filtered `events`. |
| `PATCH /api/v1/operator/report` | `X-Jalrakshak-Job` | `{version, observations?, recommendations?, location?}` (`32 KiB`, draft author only) | `200` `Report` with refreshed evidence preview. |
| `POST /api/v1/operator/report/submit` | `X-Jalrakshak-Job` | `{version}` (draft author only; `location` must be set) | `200` `Report` (`submitted`, evidence frozen). |
| `GET /api/v1/operator/investigation-status` | `X-Jalrakshak-Job` | — | `200` `{job_id, investigation_status, events}`. |

---

## 6. Administrator Platform Management (`admin` role only)

| Method & Path | Request / Query | Response |
|---|---|---|
| `GET /api/v1/admin/overview` | — | `200` operational counts (registrations, users, jobs, samples split demo vs operational, complaints/requests by status) + separate `global_evaluation_metrics`. |
| `GET /api/v1/admin/registrations` | `?status=pending\|active\|rejected\|disabled\|all` | `200` `{registrations: [...]}` (village role accounts, no password/salt). |
| `POST /api/v1/admin/registrations/{user_id}/review` | `{decision: "approve"\|"reject", reason?}` (`reason` required on reject) | `200` updated account. Reject revokes sessions. |
| `GET /api/v1/admin/users` | `?role=&status=` | `200` `{users: [...]}`. |
| `POST /api/v1/admin/operators` | `{user_id, password (12–128), display_name?, assign_demo?: false}` | `201` active operator (`409` duplicate). |
| `PATCH /api/v1/admin/users/{user_id}` | `{status: "active"\|"disabled"}` | `200` updated user. Disabling revokes sessions. Cannot disable self (`409`). |
| `GET /api/v1/admin/complaints` | `?status=` | `200` `{complaints: [...]}` including linked `job`. |
| `GET /api/v1/admin/complaints/{complaint_id}` | — | `200` full complaint + linked `job` (`404` if missing). |
| `POST /api/v1/admin/complaints/{complaint_id}/review` | `{decision: "approve"\|"reject"\|"under_review", reason?}` (`reason` required on reject) | `200` updated complaint. |
| `POST /api/v1/admin/complaints/{complaint_id}/create-job` | `{name?, operator_user_id?}` | `201` `{job, complaint}`. Creates strictly blank operational job (`409` if not approved or job already linked). |
| `GET /api/v1/admin/operator-requests` | `?status=&job_id=` | `200` `{requests: [...]}` enriched with `job_name`, `job_is_demo`. |
| `POST /api/v1/admin/operator-requests/{request_id}/respond` | `{status, response}` (`open`, `in_review`, `approved`, `rejected`, `resolved`) | `200` updated request. |
| `GET /api/v1/admin/jobs` | — | `200` `{jobs: [...], demo_job_id}` with `assigned_users` & `open_requests`. |
| `GET /api/v1/admin/jobs/{job_id}` | — | `200` job detail, `assigned_users`, `summary`, `operator_requests`, `history`. |
| `POST /api/v1/admin/jobs` | `{name}` | `201` strictly blank operational job (`is_demo: false`, 0 samples). |
| `POST /api/v1/admin/assignments` | `{job_id, user_id}` | `204` assigns active `operator`/`admin` (`422` if `village`, `409` if inactive). Moves linked `approved` complaint → `assigned`. |
| `DELETE /api/v1/admin/assignments` | `{job_id, user_id}` | `204` removes assignment. |
| `POST /api/v1/admin/jobs/{job_id}/publish-summary` | `{summary_text (5–4000), publish?: true}` | `200` updated job + `limitation`. Legacy path; returns `409` once an `investigation_reports` row exists. |

---

## 7. Administrator Investigation Review, Corrective Work, Referrals & Exports (`admin` only)

All mutating bodies capped at `32 KiB`. Exact retries replay idempotently; conflicting replays or stale versions return `409`.

| Method & Path | Request / Query | Response |
|---|---|---|
| `GET /api/v1/admin/investigations/{job_id}/status` | — | `200` `{job_id, investigation_status, events}`. |
| `GET /api/v1/admin/reports` | `?after=&status=submitted\|in_review` | `200` `{reports: [ReviewQueueItem], next}` (100 per page). |
| `GET /api/v1/admin/reports/{report_id}` | — | `200` `Report` with full `versions`, `events`, and `work_order`. |
| `POST /api/v1/admin/reports/{report_id}/decisions` | `{version, decision, justification?, remarks?, priority?, recommended_action?, summary_text?}` | `200` `Report`. Decisions: `review`, `approve`, `return_for_revision`, `request_testing`, `recommend_intervention`, `publish`, `resolve`. `justification` (12–4000) required except `review`; `summary_text` (5–4000) required for `publish`; `recommended_action` required for `recommend_intervention`. |
| `POST /api/v1/admin/reports/{report_id}/corrective-work` | `{version, decision, confirmed: true, justification, priority?, public_summary?, work_description?, recommended_action?, responsible_authority?, target_completion_date?, remarks?}` | `200` `{decision, work_order}` (or `Report` for `additional_laboratory_testing_required`). Decisions: `corrective_work_required`, `no_corrective_work_required`, `additional_laboratory_testing_required`. |
| `GET /api/v1/admin/reports/{report_id}/work-order` | — | `200` `WorkOrder` (`id: "WRK-XXXXXX"`, `tracking_number: "CMP-XXXXXXXX"`). |
| `POST /api/v1/admin/reports/{report_id}/work-order/status` | `{version, status, confirmed: true, justification, remarks?\|completion_evidence?\|verification_details?}` | `200` updated `WorkOrder`. Allowed progression: `assigned` → `in_progress` → `completed` → `completion_verified` (final `resolved` happens via `decisions` → `resolve`). |
| `POST /api/v1/admin/reports/{report_id}/referral` | `{version, confirmed: true, authority, evidence_summary, verified_recipient?, recipient_verification?}` | `200` `Referral` (`status: "prepared"`). Requires approved report + active `recommend_intervention` event. Recipient and verification ref must be both set or both omitted. |
| `GET /api/v1/admin/reports/{report_id}/referral` | — | `200` `Referral`. |
| `POST /api/v1/admin/reports/{report_id}/referral/status` | `{version, confirmed: true, status, evidence_reference, channel?}` | `200` updated `Referral`. Statuses: `awaiting_external_submission`, `submitted_through_verified_channel` (`channel` req.), `acknowledged` (`channel` req.), `action_pending`. |
| `GET /api/v1/admin/reports/{report_id}/export` | — | `200` JSON attachment (`investigation-<report_id>.json`, approved reports only; omits `work_order`, keeps latest version & `submit`/`review`/`approve`/`recommend_intervention` events). |

**Enums:**
- `priority`: `routine`, `requires_attention`, `urgent`, `critical`.
- `recommended_action` (intervention): `further_laboratory_testing`, `water_source_inspection`, `distribution_system_investigation`, `treatment_or_remediation_assessment`, `alternative_water_supply_assessment`, `continued_monitoring`.
- `authority`: `gram_panchayat`, `municipal_water_department`, `district_administration`, `public_health_department`, `water_supply_authority`, `pollution_control_authority`, `other_authorized_authority`.

---

## 8. HTTP Error Codes

Errors return `{"detail": "message"}`, field validation arrays `{"detail": [{"field": "...", "message": "..."}]}`, or standard FastAPI query/path validation arrays (`loc`, `msg`, `type`).

| Status | Meaning in JalRakshak |
|---|---|
| `401` | Wrong credentials on login, or missing/malformed/expired/revoked cookie or `m1_` Bearer token. Do not auto-retry. |
| `403` | Missing `X-Jalrakshak-Request: 1` on write; pending/rejected/disabled account after password check; insufficient role; missing/unknown/unassigned `X-Jalrakshak-Job`; non-author editing draft report. |
| `404` | Missing resource, complaint owned by another village, or `sample_id` not found in the active job. |
| `409` | Duplicate `user_id`; disabling own admin account; stale report `version`; incompatible state transition; conflicting replay of a decision/work/referral mutation; demo job report attempt; closed investigation; legacy `publish-summary` when a report exists; Analyst legacy measurements not saved in active job; non-approved complaint job creation. |
| `413` | Request body exceeds endpoint limit (`4 KiB` auth/screen/admin, `8 KiB` complaints/requests/publish, `32 KiB` reports/decisions, `64 KiB` Analyst, `256 KiB` CSV). |
| `415` | Wrong `Content-Type` on `/api/v1/screen-csv` (must be `text/csv`) or `/api/v1/screen-csv/upload` (must be `multipart/form-data`). |
| `422` | Invalid JSON/CSV syntax, unknown/missing fields, out-of-bounds `ph` or negative/non-finite numbers, `> 1` missing nullable predictor, bad enum/date/length, `confirmed !== true`, assigning `village` to a job. |
| `429` | Rate limit exceeded (login `5/min/user`, `30/min` global; registration `20/min`; Analyst `8/min/user`, `30/min` global) or login semaphore wait timed out (`8s`). |
| `503` | No ML screening component available to return a result (artifact load/split mismatch failure). |
