# JalRakshak Android API contract · v1

**Base URL** is the HTTPS URL for port **8000** from the host's VS Code Ports panel, without a trailing slash. Make it configurable. The backend also runs at `http://127.0.0.1:8000` on the laptop. Ports 8081 and 8082 are browser portals. No Android requests should target those ports. Use HTTPS outside local development.

## Native additions — implementation status

The routes marked new are present in the updated local backend. They require its restart and forwarding before Android can use them. Existing routes are shared with the browser portals.

| Method and path | Status in this handoff | Contract |
|---|---|---|
| POST `/api/v1/mobile/login` | New | JSON `{"user_id":"operator-one","password":"<password>"}`. Send `X-Jalrakshak-Request: 1`. Returns `200 {"access_token":"m1_…","token_type":"Bearer","expires_in":28800,"user":{"id":"operator-one","role":"operator","status":"active","display_name":null,"village_name":null,"location":null}}`. No session cookie. |
| POST `/api/v1/logout` | Existing, extended | Send bearer. Returns 204, immediately revoking only that token. Browser logout still revokes its cookie session. |
| GET `/api/v1/session` | Existing, extended | Identity object as above. |
| POST `/api/v1/screen-csv/upload` | New | Multipart with exactly one part called `file`, a UTF-8 CSV file. Same response as raw CSV. |
| GET `/api/v1/openapi.json` | New | Authenticated FastAPI operation inventory. This contract and the linked v1 reference specify manually parsed request fields and report shapes. |

Tokens are opaque, expire eight hours after issuance, and are invalidated when an administrator disables the account. Store the token using Android Keystore-backed storage, omit it from logs, and clear it on logout or 401. No refresh endpoint. Use `Authorization: Bearer <access_token>` on protected calls, without cookies. Send `X-Jalrakshak-Request: 1` on every write, including public registration and login. For job-scoped calls send `X-Jalrakshak-Job: <id>`. The ID selects a job; it never confers access.

## Existing authentication and community routes

| Method and path | Roles | Request → response |
|---|---|---|
| POST `/api/v1/register/village` | Public | `{user_id,password,village_name,display_name?,location?,contact?}` → 201 `{user,message}`, pending account. |
| POST `/api/v1/village/complaints` | Village | `{village_name?,location_details,affected_area,description,observations?,submission_date?}` → 201 complaint. |
| GET `/api/v1/village/complaints` | Village | → `{complaints:[Complaint]}`, own submissions only. |
| GET `/api/v1/village/complaints/{id}` | Village | → own Complaint, or 404. Published summary appears only after admin publication. |
| GET `/health` | Active account | → `{status,components,limitation}`. |

Complaint status starts at `submitted`, proceeds through `under_review`, then `approved` or `rejected`. An approved complaint can be linked to an investigation and assigned. Once assigned, it can reach `screening_complete` and `summary_published`. Village accounts cannot read job internals or raw inference.

```json
{"location_details":"Community tap near the school","affected_area":"North ward","description":"Residents reported visibly cloudy water at the community tap.","observations":"Reported after the morning supply.","submission_date":"2026-12-23"}
```

## Existing job, screening and Analyst routes

Staff means admin or operator. Assigned job means the matching header is required and the authenticated account must be assigned. Operational jobs start empty. Only `demo-default-water-screening` has seeded records.

| Method and path | Scope | Request → response |
|---|---|---|
| GET `/api/v1/jobs`, `/api/v1/operator/jobs` | Staff | → `{jobs,demo_job_id}`, assigned jobs only. |
| GET `/api/v1/jobs/current` | Assigned job | → job metadata. |
| GET `/api/v1/jobs/summary` | Assigned job | → job counts, scope, demo flag and last screening time. |
| GET `/api/v1/jobs/history`, `/api/v1/jobs/export` | Assigned job | Optional `sample_after`, `analyst_after` → stored records and separate cursors. Export is JSON attachment. |
| GET `/api/v1/evaluation/metrics` | Staff | → global model evaluation, distinct from job data. |
| POST `/api/v1/screen` | Assigned job | Canonical sample JSON → `{schema_version,sample_id,status,regression,classification,anomaly,cluster,summary}`. Saves result. |
| POST `/api/v1/screen-csv` | Assigned job | Raw `text/csv` → `{schema_version,limitation,rows}`. Saves valid rows. |
| POST `/api/v1/analyst` | Assigned job | `{mode,sample?,samples?,question?,use_gemini?}` → `{schema_version,mode,title,source,model,fallback_reason,sample_ids,sections,limitation}`. |
| GET `/api/v1/operator/requests` | Staff | Optional job header → `{requests}`; without it, caller's own requests. |
| POST `/api/v1/operator/requests` | Assigned job | `{category,title,details}` → 201 request. |

Sample request, using the source units documented in the [v1 reference](API_CONTRACT.md):

```json
{"sample_id":"FIELD-104","ph":7.2,"Hardness":180,"Solids":18000,"Chloramines":7.1,"Sulfate":330,"Conductivity":420,"Organic_carbon":14,"Trihalomethanes":65,"Turbidity":4.2}
```

Input numbers must be finite. At most one of `ph`, `Sulfate`, or `Trihalomethanes` may be omitted or null. CSV limit: 100 records and 256 KiB file. Each result row is `{record,sample_id,measurements,result,errors}`. Invalid rows carry null measurements/result and field errors.

```csv
sample_id,ph,Hardness,Solids,Chloramines,Sulfate,Conductivity,Organic_carbon,Trihalomethanes,Turbidity
FIELD-104,7.2,180,18000,7.1,330,420,14,65,4.2
```

Analyst modes: `sample`, `question`, `disagreement`, `batch`, `lab_report`. Use the exact sample ID and input values already saved to the active job. Batch uses `samples` (1–100), all other modes use `sample`. Question mode also requires `question` (max 500 characters). `use_gemini:false` selects local interpretation. `sections` is an array of `{id,text}`. Provider unavailability returns a normal deterministic response. Display the screening disclaimer on all results; the tool cannot certify drinking water.

## Existing administrator routes

All paths below are under `/api/v1/admin` and require an active admin bearer.

| Method and path | Request → response |
|---|---|
| GET `/overview` | → platform counts and separate global evaluation. |
| GET `/registrations?status=pending` | → `{registrations}`. |
| POST `/registrations/{user_id}/review` | `{decision:"approve" or "reject",reason?}` → updated account. |
| GET `/users?role=&status=` | → `{users}`. |
| POST `/operators` | `{user_id,password,display_name?,assign_demo?}` → 201 operator. |
| PATCH `/users/{user_id}` | `{status:"active" or "disabled"}` → updated account. |
| GET `/complaints?status=`, `/complaints/{id}` | → `{complaints}` or individual complaint with linked job. |
| POST `/complaints/{id}/review` | `{decision:"under_review" or "approve" or "reject",reason?}` → updated complaint. |
| POST `/complaints/{id}/create-job` | `{name?,operator_user_id?}` → 201 `{job,complaint}`, blank investigation. |
| GET `/jobs`, `/jobs/{id}` | → all jobs or one job's progress. |
| POST `/jobs` | `{name}` → 201 blank job. |
| POST or DELETE `/assignments` | `{job_id,user_id}` → 204. |
| GET `/operator-requests?status=&job_id=` | → `{requests}`. |
| POST `/operator-requests/{id}/respond` | `{status,response}` → updated request. |
| POST `/jobs/{id}/publish-summary` | `{summary_text,publish?}` → update; publish defaults true. |

## Error handling

Errors use `{"detail":"message"}` or a validation array such as `{"detail":[{"field":"ph","message":"…"}]}`. Standard FastAPI path/query validation can also emit `loc`, `msg`, and `type` entries. 401: missing, expired or revoked credential. 403: insufficient role, unauthorized/missing job, or missing write header. 404: absent resource or complaint owned by another village. 409: duplicate/conflicting state or Analyst input has no saved match. 413: oversized upload. 415: wrong media type. 422: invalid fields. 429: rate limit. 503: models unavailable. Do not retry authorization failures automatically.

## Response DTO details

Screen response component objects all include `status` (`ok` or `unavailable`), nullable `reason` (string), and nullable `artifact_version` (string). Component-specific fields may be null if unavailable.

| Component | Fields and types |
|---|---|
| regression | `target`, `unit` strings; `estimate`, `observed`, `residual` numbers, with observed and residual also null when pH is missing |
| classification | `dataset_label` integer 0 or 1; `score`, `threshold` numbers |
| anomaly | `score`, `cutoff` numbers; `flag` boolean; `deviations` array with string `feature` and numbers `observed`, `training_median`, `training_q1`, `training_q3`, `offset_in_iqrs` |
| cluster | `id` integer, `label` string and `comparisons` array of `{feature, observed, median, reference_median}`, where the measurement values are numeric and observed may be null |
| summary | `action`, `priority`, `limitation` strings; `reasons`, `data_quality_flags` string arrays. Priorities are `verify_measurements`, `review_for_followup`, and `no_model_flag`. |

Complaint objects contain string fields `id`, `village_user_id`, `village_name`, `location_details`, `affected_area`, `description`, `submission_date` (ISO date), `status`, and `limitation`; nullable strings `observations`, `review_reason`, `reviewed_by`, `job_id`; integer Unix time fields `created`, `updated`, and nullable `reviewed_at`. `published_summary` is null or `{text,reviewed_by,reviewed_at,limitation}`. A village response always hides the raw job ID. Admin details can include a linked `job` object.

Job history returns `{job_id,samples,analyst,samples_next,analyst_next}`. Sample rows contain `id,user_id,created,measurements,result`. Analyst rows contain `id,user_id,created,question,result`. Cursors are numeric IDs or null. Dates represented as numbers are Unix seconds. Keep the Job ID header unchanged when following cursors.
