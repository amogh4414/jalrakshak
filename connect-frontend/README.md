# JalRakshak Connect — Community Portal (port 8082)

Public-facing community complaint portal. Vanilla HTML/CSS/JS, no
dependencies. Shares the existing FastAPI backend (port 8000), authentication
and database with JalRakshak Operations (port 8081). The Antigravity frontend
and the earlier Muse frontend are untouched.

## Run

Use the already-running existing backend on port 8000; do not restart it or launch another backend. Then:

```powershell
Set-Location -LiteralPath '.\connect'
python server.py
```

Open <http://127.0.0.1:8082/>. `server.py` serves static files and proxies
`/api/*` and `/health` to `127.0.0.1:8000`, preserving cookies and the
`X-Jalrakshak-Request` header (same-origin, compatible with secure session
cookies and VS Code HTTPS port forwarding). Override with `PORT`, `HOST`,
`JALRAKSHAK_BACKEND_HOST`, `JALRAKSHAK_BACKEND_PORT`.

## Who it serves

- **Community Reporters / Residents** (internal backend role `village`,
  preserved unchanged). Visible UI uses Community Reporter / Resident /
  Community / Locality terminology; community type (Village, Town, Ward,
  Municipality, Locality) is encoded into the existing `village_name` /
  `location_details` text fields, so no API migration is needed.
- Administrators and operators who sign in here are directed to Operations
  on port 8081. No public operator/admin registration.

## API used (existing contract, unchanged)

- `POST /api/v1/register/village` — `{user_id, password (12–128),
  village_name, display_name, location, contact}` → pending verification.
- `POST /api/v1/login`, `GET /api/v1/session`, `POST /api/v1/logout`
  (cookie session; writes send `X-Jalrakshak-Request: 1`).
- `POST /api/v1/village/complaints` — `{village_name, location_details,
  affected_area, description, observations, submission_date}`.
- `GET /api/v1/village/complaints` and `GET /api/v1/village/complaints/{id}`
  — own complaints only, enforced by the backend.

Complaint statuses shown: `submitted`, `under_review`, `approved`,
`rejected` (with `review_reason`), `assigned`, `screening_complete`,
`summary_published`. The timeline maps exactly to these states — no invented
percentages or stages. Only `published_summary` is shown to residents, and
only when the status is `summary_published`; internal model scores, job IDs
and operator information are never rendered.

## Experience

- Editorial civic landing page with river imagery, two primary actions
  (Report a Water Concern / Track Your Complaint), scroll reveals and
  reduced-motion support.
- Guided 4-step complaint form: community/locality → district, location and
  water source → observed changes (chips, no scientific measurements) →
  description and review. Optional geolocation only after explicit consent;
  manual location always available.
- Registration with clear pending-verification explanation and timeline.
- Tracking list and detail with animated status timeline, published-summary
  panel, and loading / empty / error / unauthorized states.
- Screening-only limitation notice throughout; never claims drinking-water
  certification.
- Responsive mobile-first layouts (360 / 390 / 1024 / 1440 px), accessible
  contrast and 44px+ touch targets.

## Gaps / notes

- Backend must implement the endpoints above per the shared contract; this
  portal renders honest error states if they are unavailable.
- Google Fonts load from CDN with system serif/sans fallbacks offline.
- Hero image: `assets/hero-river.webp` (shared with the Muse frontend).

## Regional language, location and photo evidence

- Language selector (globe, native script names) supports English, ಕನ್ನಡ,
  हिन्दी, தமிழ், తెలుగు, മലയാളം, मराठी, ગુજરાતી, বাংলা, ଓଡ଼ିଆ and
  ਪੰਜਾਬੀ. Manual choice persists in `localStorage`
  (`jr-connect-language`, source `manual`) and always overrides detection.
  Browser language is the initial signal when no manual choice exists.
- First visit shows an optional location prompt. Only after explicit consent
  does the browser request geolocation and call BigDataCloud's client
  reverse-geocoding API to suggest a regional language by state. Denial,
  ambiguity or failure falls back to browser language/English. Dismissal is
  remembered. The report form's **Detect My Location** fills editable
  locality/district/state/address fields; manual entry always works and GPS
  never blocks submission.
- User-submitted complaint text and administrator-published findings are
  rendered verbatim (never machine-translated). `published_summary` may be a
  string or `{text, reviewed_by, reviewed_at, limitation}`; the UI renders
  `text`.
- Optional photo evidence (JPEG/PNG/WebP, 5 MB) supports camera capture,
  gallery/file selection and drag-and-drop, with preview/remove/replace and
  validation. Images are decoded and re-encoded on a canvas (max 1920px)
  before upload, stripping EXIF/GPS metadata. Photos are never sent as
  base64 inside complaint JSON.

### Backend dependency: complaint attachments (not yet supported)

The current API contract has no complaint attachment endpoint. After a
complaint is created with a photo, Connect attempts the proposed endpoint
below and, on 404/405/failure, clearly tells the reporter the complaint was
submitted but the photo was **not** saved, offering download of the prepared
photo and retry. It never claims upload success without a 2xx response.

Required backend endpoint:

```http
POST /api/v1/village/complaints/{complaint_id}/attachments
Content-Type: multipart/form-data; field name: file
Cookie: __Host-jal_session=...
X-Jalrakshak-Request: 1
→ 201 {id, complaint_id, filename, content_type, size_bytes, created}
```

Security/access requirements for the backend agent:

- Authenticate the session; only the complaint-owning reporter may attach.
- Validate magic bytes (not just extension/Content-Type), allow only
  JPEG/PNG/WebP, enforce 5 MB, strip/re-encode metadata server-side too.
- Store outside the web root with random IDs; never trust client filenames.
- Download endpoint must authorize: owning reporter, assigned operator, or
  admin only. No public/guessable URLs; `Cache-Control: no-store`.
- Rate-limit uploads, scan/reject polyglot files, audit attachment access.
- Coordinate before changing the shared backend on port 8000 (Android
  integration depends on it); do not restart it for this frontend feature.
