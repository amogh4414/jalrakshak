# Antigravity API handoff — v1

Use same-origin requests in the packaged app. On the LAN, open the address of the PC running Uvicorn. The dashboard and relative API routes share TCP 8000. During local frontend development proxy `/api` and `/health` to `http://127.0.0.1:8000`. See the [LAN startup guide](handoff/LAN_ACCESS.md).

**POST /api/v1/screen** accepts a JSON object with optional string `sample_id` and the following case-sensitive keys. Use JSON numbers or null and send no label. Omitted measurements count as null. Accept at most one missing measurement (`ph`, `Sulfate` or `Trihalomethanes`). No unit conversion is performed.

| Key | Display unit |
|---|---|
| ph | pH |
| Hardness | mg/L |
| Solids | source ppm |
| Chloramines | source scale |
| Sulfate | mg/L |
| Conductivity | µS/cm |
| Organic_carbon | source scale |
| Trihalomethanes | source scale |
| Turbidity | NTU |

| Response field | Shape |
|---|---|
| sample_id | string or null |
| schema_version | `"1"` |
| status | `complete`, `partial` |
| regression | status, reason, artifact_version, target (`ph`), unit, estimate, observed, residual (observed minus estimate) |
| classification | status, reason, artifact_version, dataset_label (0 or 1), score (class-0 score), threshold |
| anomaly | status, reason, artifact_version, score (higher is more unusual), cutoff, flag (boolean) |
| cluster | status, reason, artifact_version, id (integer), label, comparisons (array of feature, observed, median, reference_median) |
| summary | action (display string), priority (`verify_measurements`, `review_for_followup`, or `no_model_flag`), reasons (string array), data_quality_flags (string array), limitation (display string) |

Component status is `ok` or `unavailable`. An unavailable component has a reason and null result values. A missing observed pH still permits an estimate and has null residual. The category and score refer to the dataset model, while the anomaly flag describes statistical rarity. Avoid using “safe” as a display label. Render the limitation in every result state.

**422** returns `{"detail":[{"field":"ph","message":"…"}]}` for unknown fields, unsupported missingness, non-finite or invalid measurements, or malformed JSON. **503** returns `{"detail":"…"}` if all models are unavailable. **GET /health** returns HTTP 200 with status (`ready`, `partial`, `unavailable`), components (map of component readiness booleans), and limitation. No sample history is stored.

**POST /api/v1/screen-csv** accepts raw UTF-8 CSV with `Content-Type: text/csv`, canonical column names, optional `sample_id`, and empty cells for supported missing values. Maximum 100 records and 256 KiB. File-level errors use 413, 415, 422 or 503 as appropriate. A valid file returns `{schema_version, limitation, rows}`. Each row contains `record` (1-based data-record number), `sample_id`, `result` (same shape as single sample, or null) and `errors` (array of field/message). Successful and invalid rows are returned in source order.

Each successful CSV row also includes `measurements`, the canonical input map used for inference. It is null on row errors. Use this map for the Analyst or manual-entry click-through instead of splitting the original CSV in the browser.

Follow-up categories are workflow rules. Verify missing, extrapolated, or unavailable evidence first. For complete inputs, either model flag requests review for possible lab follow-up. Cluster assignment and pH estimate supply context. The categories carry no safety rating or estimated health risk.

Phase 3 adds optional `anomaly.deviations` to v1. On flagged samples it lists up to three observed measurements by absolute distance from the training median, measured in training interquartile ranges. Entries have `feature`, `observed`, `training_median`, `training_q1`, `training_q3`, and signed `offset_in_iqrs`. Missing measurements are excluded. Unflagged results return an empty array. An unavailable detector can return null. These descriptive differences are distinct from detector feature attribution.

## AI Analyst

**POST /api/v1/analyst** accepts a JSON request with one of these modes:

| Mode | Input |
|---|---|
| `sample` | `sample` with canonical measurements |
| `question` | `sample` and `question` of 1–500 characters |
| `disagreement` | `sample` to compare the two independent screening signals |
| `batch` | `samples` array with 1–100 validated sample objects |
| `lab_report` | `sample` for a laboratory follow-up screening report |

Optional `use_gemini` defaults to true. Set it to false for local-only interpretation. Reuse the raw canonical input object from screening, including optional `sample_id` (up to 128 printable characters here). The server runs the established fitted pipelines and computes its own evidence. Requests containing client-supplied estimates, scores, or model labels are rejected. Submit valid rows from the batch CSV response. A 422 identifies invalid fields and may include an indexed batch path. Requests over 64 KiB return 413.

Responses include `schema_version`, `mode`, `title`, `source` (`gemini` or `deterministic`), `model` (provider model or null), `fallback_reason` (null on successful provider selection), `sample_ids`, ordered `sections` (objects with `id` and plain-text `text`), and `limitation`. Gemini selects approved section IDs. The server renders all factual content. Provider failure returns HTTP 200 with local evidence and a fallback code. Existing v1 screening and health response shapes are unchanged.

Use the existing Antigravity Analyst drawer and relative path. Render sections as text, always show the limitation, and use the source badge to distinguish online assistance from local interpretation. A lab report can be downloaded by composing the returned title, evidence sections and limitation. See [AI Analyst handoff](handoff/AI_ANALYST.md).

## Authenticated hosting

On `jalrakshak.public_app:app`, send `X-Jalrakshak-Request: 1` on write requests and use the same-origin session cookie. `POST /api/v1/login` accepts `user_id` and `password`, `GET /api/v1/session` returns the current identity and role, and `POST /api/v1/logout` revokes that session. Admin routes are `POST /api/v1/admin/jobs` with `name` and `POST /api/v1/admin/assignments` with `job_id` and `user_id`.

Send the active Job ID as `X-Jalrakshak-Job` for screening, CSV, Analyst, and `GET /api/v1/jobs/{current,history,export}`. Unknown or unauthorized jobs return the same 403. History and export support independent `sample_after` and `analyst_after` cursors. Hosted Analyst requests resolve previously saved sample IDs and exact canonical input values inside the authorized job. If a matching result is missing, it returns 409 and asks the operator to screen the sample first. The existing response payloads remain compatible. [Public hosting guide](handoff/PUBLIC_HTTPS.md)
