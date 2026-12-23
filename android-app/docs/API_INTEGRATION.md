# Backend Integration Documentation

This Android client strictly implements the documented contracts in:
- `API_CONTRACT.md` (v1 screening, CSV, and grounded AI Analyst contract on `main`)
- `MOBILE_API_CONTRACT.md` (native Bearer-auth mobile additions & community/operator/admin contract on branch `origin/feature/mobile-api`)

## Required HTTP Headers

| Header | When sent | Value |
|---|---|---|
| `Authorization` | All authenticated routes | `Bearer <opaque_access_token>` (no cookies) |
| `X-Jalrakshak-Request` | **Every write** (`POST`, `PUT`, `PATCH`, `DELETE`), including login and public registration | `1` |
| `X-Jalrakshak-Job` | All job-scoped operator/staff calls (`/jobs/current`, `/summary`, `/history`, `/export`, `/screen`, `/screen-csv`, `/screen-csv/upload`, `/analyst`, job-scoped `/operator/requests`) | Active job ID (e.g., `demo-default-water-screening`) |

## Implemented Route Inventory

### Auth & Health
- `POST /api/v1/mobile/login` → Bearer token (`expires_in: 28800`) + `user`
- `POST /api/v1/logout` → Revokes current Bearer token (204)
- `GET /api/v1/session` → Current user profile
- `GET /health` → Model readiness (`regression`, `classification`, `anomaly`, `cluster`) + `limitation`
- `POST /api/v1/register/village` → Public community registration (`pending` status)

### Community Reporter (`village`)
- `POST /api/v1/village/complaints`
- `GET /api/v1/village/complaints`
- `GET /api/v1/village/complaints/{id}`

Complaint category and optional GPS coordinates are appended cleanly to the documented `observations` field to preserve exact backend schema compatibility without adding undocumented JSON keys.

### Field Operator / Staff (`operator`, `admin`)
- `GET /api/v1/operator/jobs` (graceful fallback to `GET /api/v1/jobs`)
- `GET /api/v1/jobs/current`, `/api/v1/jobs/summary`, `/api/v1/jobs/history`
- `POST /api/v1/screen` → Ridge pH regression (Member 1), Random Forest classification, Isolation Forest anomaly + Phase 3 IQR deviations, K-Means (`k=2`) clustering
- `POST /api/v1/screen-csv/upload` (multipart `file` part; graceful fallback to raw `POST /api/v1/screen-csv`)
- `POST /api/v1/analyst` (`sample`, `question`, `disagreement`, `batch`, `lab_report`, optional `use_gemini`)
- `GET /api/v1/operator/requests`, `POST /api/v1/operator/requests`

### Administrator (`admin`)
- `GET /api/v1/admin/overview`
- `GET /api/v1/admin/registrations?status=pending`, `POST /api/v1/admin/registrations/{user_id}/review`
- `GET /api/v1/admin/users`, `POST /api/v1/admin/operators`, `PATCH /api/v1/admin/users/{user_id}`
- `GET /api/v1/admin/complaints`, `POST /api/v1/admin/complaints/{id}/review`, `POST /api/v1/admin/complaints/{id}/create-job`
- `GET /api/v1/admin/jobs`, `POST /api/v1/admin/jobs`, `POST`/`DELETE /api/v1/admin/assignments`
- `GET /api/v1/admin/operator-requests`, `POST /api/v1/admin/operator-requests/{id}/respond`
- `POST /api/v1/admin/jobs/{id}/publish-summary`

## Error Handling

- `401` clears Keystore token and redirects to Sign In with a session-expired banner (no automatic retry).
- `403` surfaces role/job/header permission failure without retrying.
- `409` notifies the operator to screen measurements in the active job before invoking the AI Analyst.
- `413` / `415` / `422` parse both `{"detail":"..."}` and array validation entries (`field`/`message` and FastAPI `loc`/`msg`).
- `429` / `503` / timeouts display clear retryable feedback.

## Branch Compatibility Note

At the time this Android app was developed:
- `origin/main` exposes the cookie-based `jalrakshak.public_app:app` server.
- `origin/feature/mobile-api` publishes `MOBILE_API_CONTRACT.md` describing the Bearer-auth mobile endpoints, community/operator/admin workflows, and multipart CSV upload.

When connected to the updated `feature/mobile-api` backend implementation, all routes above operate directly. Against an older server missing specific mobile routes, the client surfaces clear HTTP `404`/`405` messages without crashing.
