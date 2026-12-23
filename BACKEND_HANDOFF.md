# Investigation workflow — Muse and Android

Use the existing browser cookie or Android bearer session. Send
`X-Jalrakshak-Request: 1` on writes. For operator report routes send the
active job ID in `X-Jalrakshak-Job`. The same `/api/v1` base applies to both
clients.

| Button or screen | API |
|---|---|
| Generate draft / revise returned report | POST /api/v1/operator/report |
| Preview / history | GET /api/v1/operator/report |
| Save observations and recommendations | PATCH /api/v1/operator/report |
| Request lab testing as operator | POST /api/v1/operator/requests, category additional_lab_testing |
| Submit report | POST /api/v1/operator/report/submit |
| Pending reviews | GET /api/v1/admin/reports |
| Review report | GET /api/v1/admin/reports/{report_id} |
| Approve / return / request lab testing / recommend intervention / publish / resolve | POST /api/v1/admin/reports/{report_id}/decisions |
| Prepare referral | POST /api/v1/admin/reports/{report_id}/referral |
| View referral | GET /api/v1/admin/reports/{report_id}/referral |
| Record external progress | POST /api/v1/admin/reports/{report_id}/referral/status |
| Download official reviewed report | GET /api/v1/admin/reports/{report_id}/export |
| Community progress | GET /api/v1/village/complaints/{complaint_id} |

See API_CONTRACT.md for schemas and transition rules. Render the server's
returned version on every mutation. Refresh on 409. Never show referral
delivery based on the prepare action alone.

## Corrective-work buttons

| Button | Endpoint |
|---|---|
| Approve report | POST /api/v1/admin/reports/{id}/decisions with decision approve |
| Approve corrective work | POST /api/v1/admin/reports/{id}/corrective-work with decision corrective_work_required and confirmed true |
| Record no corrective work | POST /api/v1/admin/reports/{id}/corrective-work with decision no_corrective_work_required and confirmed true |
| Request additional testing during review | POST /api/v1/admin/reports/{id}/corrective-work with decision additional_laboratory_testing_required and confirmed true |
| Track assignment, progress and verification | GET /api/v1/admin/reports/{id}/work-order and POST /api/v1/admin/reports/{id}/work-order/status |
| Resolve complaint | POST /api/v1/admin/reports/{id}/decisions with decision resolve |
| View CMP progress | Existing GET /api/v1/village/complaints/{complaint_id}, render workflow_status, progress_updates and corrective_work |

Report approval and corrective-work approval are distinct buttons. After a
successful corrective decision the original CMP response carries the public
decision and timeline. Existing structured operator requests remain available
as legacy records. Start a first-class report from the saved investigation
evidence to use these new actions. The secure report export is an authenticated
JSON attachment. Government referral preparation creates a local record, and
external status requires recorded channel and evidence.

See [migration and deployment](handoff/BACKEND_DEPLOYMENT.md).
