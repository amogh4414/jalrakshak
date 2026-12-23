# Post-Screening Workflow — Backend Extension Requirements (for GPT/backend agent)

Do not restart the running backend on port 8000 without approval; a teammate uses
it for Android integration. Coordinate deployment.

## Current frontend implementation (persistent, no fake success)
- AI Analyst sends `use_gemini:true`; UI badges **Live Gemini analysis** only when
  `source==="gemini"`, otherwise **Deterministic fallback** + humanized
  `fallback_reason`.
- Operator investigation reports persist via existing
  `POST /api/v1/operator/requests` with `category:"other"`,
  title `[INVESTIGATION_REPORT] <job> / <sample>`, and `details` = JSON
  `{type:"investigation_report",version:1,status:"pending_administrative_review",report:{...}}`.
- Admin decisions persist via
  `POST /api/v1/admin/operator-requests/{id}/respond` with valid statuses
  (`open|in_review|approved|rejected|resolved`) and `response` = JSON
  `{type:"admin_decision"|"government_referral",action,justification,admin,at,...}`.
  Government escalation creates an **internal referral record only**
  (`transmitted:false`); nothing is sent to any department.
- Publish uses existing `POST /api/v1/admin/jobs/{id}/publish-summary`.

## Required first-class extension
### Tables
- `investigation_reports(id, job_id FK, complaint_id FK, operator_id FK, sample_id,
  measurements_json, regression_json, classification_json, anomaly_json,
  cluster_json, summary_json, ai_analysis_json, operator_observations,
  recommended_next_steps, status, created_at, updated_at)`
- `audit_events(id, entity_type, entity_id, actor_id, action, from_status,
  to_status, justification, metadata_json, created_at)` — append-only.
- `escalations(id, report_id FK, authority_category, priority,
  recommended_actions_json, justification, status[prepared|internal_referral|transmitted],
  transmitted_at, transmission_channel, created_by, created_at)`
- `complaint_attachments(id, complaint_id FK, uploader_id, storage_key,
  content_type, size_bytes, sha256, created_at)` (photo evidence, see below).

### Lifecycle statuses + validated transitions
`complaint_received → investigation_assigned → screening_completed →
report_submitted → pending_administrative_review →
{additional_testing_requested | revision_required | report_approved} →
escalation_prepared → referred_to_authority → action_pending → resolved`.
Reject invalid transitions with 409; every transition writes an audit event
(actor, timestamp, justification required for consequential actions).

### Endpoints
- `POST /api/v1/operator/jobs/{job_id}/reports` (assigned operator only)
- `GET /api/v1/operator/reports`, `GET /api/v1/admin/reports?status=`
- `POST /api/v1/admin/reports/{id}/decision`
  `{action:approve|additional_lab_testing|return_revision|administrative_intervention, justification}`
- `POST /api/v1/admin/reports/{id}/escalation`
  `{authority_category, priority, recommended_actions[], justification}`
- `GET /api/v1/admin/reports/{id}/audit`
- Keep existing operator-requests + publish-summary endpoints for Android/web
  compatibility; version new payloads (`version:1`).

### Authorization
- Operators: create/read own reports for assigned jobs only; **cannot approve,
  escalate or publish their own reports** (403), enforced server-side.
- Admins: review/decide/escalate/publish; cannot edit operator observations.
- Community reporters: only own complaints + published public summary/status;
  never internal notes, raw scores, audit or escalation internals.
- Android: same endpoints via bearer auth; identical status enum + error codes.

### Photo attachment endpoint (still pending)
`POST /api/v1/village/complaints/{id}/attachments` multipart field `file`,
JPEG/PNG/WebP ≤5 MB, magic-byte validation, EXIF stripped server-side,
private storage, download only for owning reporter + assigned operator/admin,
rate-limited, audited. Connect already calls this and honestly reports
not-uploaded until it exists.

### Government transmission
Only via a verified, authorized channel with delivery receipt stored on the
escalation row; until then status stays `internal_referral` and UI must say so.
