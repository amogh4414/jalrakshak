# Database Explanation — SQLite Schema, Transactions & Sessions

Complete reference for JalRakshak's SQLite persistence layer defined in [`backend/jalrakshak/workspace.py`](../../jalrakshak/workspace.py) and [`backend/jalrakshak/investigations.py`](../../jalrakshak/investigations.py).

Default database path: `JALRAKSHAK_DB` env var, falling back to `<backend_root>/.private/workspace.sqlite`. `Store.__init__()` explicitly rejects any path inside `frontend/` so the database can never be served statically.

---

## 1. SQLite Configuration, WAL Mode & Idempotent Migrations

Every connection opened by `Store.db()` applies:
- `sqlite3.connect(self.path, timeout=10)`
- `conn.row_factory = sqlite3.Row`
- `PRAGMA busy_timeout = 5000` (prevents transient `SQLITE_BUSY` errors under concurrent readers/writers)
- `PRAGMA foreign_keys = ON` (enforces referential integrity on every connection)

On startup (`Store.initialize()`):
1. Sets `PRAGMA journal_mode = WAL` (Write-Ahead Logging: concurrent reads never block writes).
2. Creates the 8 core tables + indexes with `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`.
3. **Legacy `users` rebuild migration:** Inspects `sqlite_master` SQL for table `users`. If `'village'` is absent (pre-multi-role DB), temporarily sets `PRAGMA foreign_keys = OFF`, creates `users_new` with the expanded role/status `CHECK` constraints, copies existing rows with `status='active'`, drops `users`, renames `users_new` → `users`, and restores `PRAGMA foreign_keys = ON` inside `finally`.
4. **Additive column migrations (`_ensure_columns()`):** Inspects `PRAGMA table_info(<table>)` and adds missing columns on `users` and `jobs` via `ALTER TABLE ... ADD COLUMN` idempotently.
5. **Default Demo Job bootstrap:** Inserts `demo-default-water-screening` (`is_demo=1`) with `INSERT OR IGNORE` and assigns all active `admin` accounts.
6. Runs `investigations.SCHEMA` wrapped in `BEGIN IMMEDIATE; ... COMMIT;` to create the 5 investigation workflow tables and index idempotently.

---

## 2. Complete 13-Table Schema

### Core Platform Tables (`workspace.py` — 8 tables)

#### `users`
| Column | Type / Constraints | Notes |
|---|---|---|
| `id` | `TEXT PRIMARY KEY` | Lowercase regex `[a-z0-9][a-z0-9_.-]{2,47}` |
| `salt` | `BLOB NOT NULL` | 16-byte random salt (`secrets.token_bytes(16)`) |
| `password` | `BLOB NOT NULL` | 32-byte `scrypt(n=2**15, r=8, p=3)` digest |
| `role` | `TEXT NOT NULL CHECK (IN 'admin','operator','village')` | |
| `status` | `TEXT NOT NULL DEFAULT 'active' CHECK (IN 'active','pending','rejected','disabled')` | Public village signups start `'pending'` |
| `display_name`, `village_name`, `location`, `contact` | `TEXT` | Optional profile metadata |
| `review_reason`, `reviewed_by`, `reviewed_at` | `TEXT`, `TEXT`, `INTEGER` | Admin verification audit |
| `created` | `INTEGER NOT NULL DEFAULT 0` | Unix seconds |

#### `sessions`
| Column | Type / Constraints | Notes |
|---|---|---|
| `digest` | `BLOB PRIMARY KEY` | `SHA-256(token)` — raw token never stored |
| `user_id` | `TEXT NOT NULL REFERENCES users(id)` | |
| `expires` | `INTEGER NOT NULL` | `now + 28800` (8 hours) |

#### `jobs`
| Column | Type / Constraints | Notes |
|---|---|---|
| `id` | `TEXT PRIMARY KEY` | `demo-default-water-screening` or `secrets.token_urlsafe(18)` |
| `name` | `TEXT NOT NULL` | |
| `is_demo` | `INTEGER NOT NULL DEFAULT 0` | `1` only for Default Demo Job |
| `status` | `TEXT NOT NULL DEFAULT 'open' CHECK (IN 'open','in_progress','reviewed','closed')` | |
| `complaint_id` | `TEXT` | Links to `complaints.id` (`CMP-XXXXXXXX`) when created from a complaint |
| `created_by` | `TEXT` | Creator user ID or `'system'` |
| `created` | `INTEGER NOT NULL DEFAULT 0` | Unix seconds |
| `admin_summary` | `TEXT` | Reviewed public-safe summary text |
| `summary_reviewed_by`, `summary_reviewed_at` | `TEXT`, `INTEGER` | Admin attribution |
| `summary_published` | `INTEGER NOT NULL DEFAULT 0` | Gate for village visibility |

#### `assignments`
- `job TEXT NOT NULL REFERENCES jobs(id)`
- `user_id TEXT NOT NULL REFERENCES users(id)`
- `PRIMARY KEY (job, user_id)`

#### `samples`
- `id INTEGER PRIMARY KEY`
- `job TEXT NOT NULL REFERENCES jobs(id)`
- `user_id TEXT NOT NULL REFERENCES users(id)`
- `raw TEXT NOT NULL` (canonical sorted JSON with `-0.0` normalized to `0.0`)
- `display_id TEXT` (optional `sample_id`)
- `result TEXT NOT NULL` (full 4-model `screen()` JSON)
- `created INTEGER NOT NULL`
- Index: `sample_lookup ON samples(job, display_id, raw, id)`

#### `analyst_history`
- `id INTEGER PRIMARY KEY`
- `job TEXT NOT NULL REFERENCES jobs(id)`
- `user_id TEXT NOT NULL REFERENCES users(id)`
- `question TEXT` (Gemini key redacted before save)
- `result TEXT NOT NULL` (`AnalystResponse` JSON)
- `created INTEGER NOT NULL`
- Index: `analyst_lookup ON analyst_history(job, id)`

#### `complaints`
- `id TEXT PRIMARY KEY` (`CMP-XXXXXXXX`)
- `village_user_id TEXT NOT NULL REFERENCES users(id)`
- `village_name`, `location_details`, `affected_area`, `description` (`TEXT NOT NULL`)
- `observations TEXT`
- `submission_date TEXT NOT NULL` (`YYYY-MM-DD`)
- `status TEXT NOT NULL CHECK (IN 'submitted','under_review','approved','rejected','assigned','screening_complete','summary_published')`
- `review_reason`, `reviewed_by`, `reviewed_at`
- `job_id TEXT REFERENCES jobs(id)` (populated when admin creates blank investigation)
- `created INTEGER NOT NULL`, `updated INTEGER NOT NULL`
- Indexes: `complaint_owner ON complaints(village_user_id, created)`, `complaint_status ON complaints(status, created)`

#### `operator_requests`
- `id TEXT PRIMARY KEY` (`REQ-XXXXXXXX`)
- `job_id TEXT NOT NULL REFERENCES jobs(id)`
- `operator_id TEXT NOT NULL REFERENCES users(id)`
- `category TEXT NOT NULL CHECK (IN 'additional_investigation','additional_lab_testing','resource_requirement','clarification','other')`
- `title`, `details` (`TEXT NOT NULL`)
- `status TEXT NOT NULL CHECK (IN 'open','in_review','approved','rejected','resolved')`
- `admin_response`, `responded_by`, `responded_at`
- `created INTEGER NOT NULL`, `updated INTEGER NOT NULL`
- Indexes: `opreq_job ON operator_requests(job_id, created)`, `opreq_status ON operator_requests(status, created)`

---

### Investigation Workflow Tables (`investigations.py` — 5 tables)

#### `investigation_reports`
- `id TEXT PRIMARY KEY` (`uuid4().hex`)
- `job_id TEXT NOT NULL UNIQUE REFERENCES jobs(id)` (one report thread per job)
- `created INTEGER NOT NULL`

#### `investigation_report_versions`
- `report_id TEXT NOT NULL REFERENCES investigation_reports(id)`
- `version INTEGER NOT NULL` (1, 2, 3, ...)
- `operator_id TEXT NOT NULL REFERENCES users(id)`
- `status TEXT NOT NULL CHECK (IN 'draft','submitted','in_review','revision_required','additional_testing_requested','approved')`
- `evidence TEXT NOT NULL` (frozen JSON snapshot on `submit`)
- `observations TEXT NOT NULL`, `recommendations TEXT NOT NULL`
- `created INTEGER NOT NULL`, `submitted INTEGER`
- `PRIMARY KEY (report_id, version)`
- Index: `investigation_review_queue ON investigation_report_versions(status, submitted)`

#### `government_referrals`
- `id TEXT PRIMARY KEY` (`uuid4().hex`)
- `report_id TEXT NOT NULL UNIQUE`, `version INTEGER NOT NULL`
- `status TEXT NOT NULL CHECK (IN 'draft','prepared','awaiting_external_submission','submitted_through_verified_channel','acknowledged','action_pending','resolved')`
- `details TEXT NOT NULL` (JSON: `job_id`, `location`, `authority`, recipient/verification, `evidence_summary`, `decision`, `supporting_report`, `limitation`)
- `created INTEGER NOT NULL`
- `FOREIGN KEY (report_id, version) REFERENCES investigation_report_versions(report_id, version)`

#### `investigation_events`
- `id TEXT PRIMARY KEY` (`uuid4().hex`)
- `report_id TEXT NOT NULL`, `version INTEGER NOT NULL`
- `actor_id TEXT NOT NULL REFERENCES users(id)`
- `type TEXT NOT NULL` (e.g. `create_draft`, `submit`, `review`, `approve`, `return_for_revision`, `request_testing`, `recommend_intervention`, `publish`, `resolve`, `approve_corrective_work`, `no_corrective_work`, `work_assigned`, `work_in_progress`, `work_completed`, `work_completion_verified`, `work_resolved`, `prepare_referral`, referral statuses)
- `remarks`, `justification`, `priority`, `recommended_action` (`TEXT NOT NULL`)
- `created INTEGER NOT NULL`
- `UNIQUE (report_id, version, type)` (guarantees at most one event per action type per report version)
- `FOREIGN KEY (report_id, version) REFERENCES investigation_report_versions(report_id, version)`

#### `investigation_work_orders`
- `sequence INTEGER PRIMARY KEY` (formatted externally as `WRK-{sequence:06d}`, e.g. `WRK-000001`)
- `complaint_id TEXT NOT NULL UNIQUE REFERENCES complaints(id)` (at most one work order per complaint)
- `report_id TEXT NOT NULL UNIQUE`, `version INTEGER NOT NULL`
- `decision_id TEXT NOT NULL UNIQUE REFERENCES investigation_events(id)`
- `status TEXT NOT NULL CHECK (IN 'awaiting_assignment','assigned','in_progress','completed','completion_verified','resolved')`
- `details TEXT NOT NULL` (JSON: `work_description`, `recommended_action`, `responsible_authority`, `priority`, `target_completion_date`, `public_summary`, `administrative_remarks`)
- `completion_evidence TEXT`, `verification_details TEXT`
- `updated INTEGER NOT NULL`
- `FOREIGN KEY (report_id, version) REFERENCES investigation_report_versions(report_id, version)`

---

## 3. Entity Relationship & `CMP-...` → `WRK-XXXXXX` Lifecycle

```mermaid
erDiagram
    users ||--o{ sessions : owns
    users ||--o{ complaints : submits
    users ||--o{ assignments : assigned
    jobs ||--o{ assignments : has
    jobs ||--o{ samples : records
    jobs ||--o{ analyst_history : logs
    jobs ||--o{ operator_requests : receives
    complaints ||--o| jobs : "linked via job_id / complaint_id"
    jobs ||--o| investigation_reports : "1:1 unique job_id"
    investigation_reports ||--|{ investigation_report_versions : versions
    investigation_report_versions ||--o{ investigation_events : audits
    investigation_report_versions ||--o| government_referrals : escalates
    complaints ||--o| investigation_work_orders : "1:1 unique complaint_id"
    investigation_events ||--o| investigation_work_orders : "decision_id"
```

### Exact End-to-End Linkage & Atomic `BEGIN IMMEDIATE` Synchronization

1. **Complaint (`CMP-XXXXXXXX`):** Village representative submits a complaint (`complaints.status='submitted'`, `job_id=NULL`).
2. **Job creation & link:** Admin approves the complaint (`review_complaint` in `BEGIN IMMEDIATE`), then calls `create_job_from_complaint` (`BEGIN IMMEDIATE`), which creates a **blank** `jobs` row (`is_demo=0`, `complaint_id=CMP-...`), assigns admin (and optional operator), and updates `complaints.job_id=job_id` + `status='assigned'` atomically.
3. **Screening evidence:** Operator screens samples (`save_samples` in `BEGIN IMMEDIATE` verifies job is not `'closed'`, inserts `samples`, flips `jobs.status` from `'open'` → `'in_progress'`).
4. **Report versions:** Operator drafts (`investigation_reports` + `investigation_report_versions` v1, `'draft'`) and submits (`status='submitted'`, evidence JSON frozen, `submit` event written). If admin returns for revision or requests testing, operator creates v2 with refreshed evidence; v1 stays immutable.
5. **Admin approval:** Admin calls `decide(..., decision='approve')` inside `BEGIN IMMEDIATE` (verifies `version`, updates version status to `'approved'`, inserts `approve` event).
6. **Corrective-work decision & `WRK-XXXXXX` creation (ATOMIC):** Inside a **single `BEGIN IMMEDIATE` transaction** in `Investigations.corrective_work()`:
   - Re-checks `row["version"] == data["version"]` (`409` if stale).
   - Verifies the report is `approved`, not `resolved`, has no prior corrective-work decision, and has a linked `complaints` row.
   - Inserts the `investigation_events` row (`type='approve_corrective_work'` or `'no_corrective_work'`), returning `event_id`.
   - If `corrective_work_required`: inserts `investigation_work_orders` with `complaint_id=CMP-...`, `report_id`, `version`, `decision_id=event_id`, `status='awaiting_assignment'`, and SQLite assigns monotonic `sequence` → formatted as **`WRK-000001`**.
   - Calls `self._touch_complaint(conn, row["job_id"])` to bump `complaints.updated` in the **same transaction**.
   - Because SQLite serializes `BEGIN IMMEDIATE` writers, two concurrent admins cannot both create competing decisions or duplicate work orders (`UNIQUE(report_id, version, type)` + `UNIQUE(complaint_id)` + write lock).
7. **Live complaint tracking sync (no separate stale copy!):** When the citizen fetches `GET /api/v1/village/complaints/{id}` inside a read transaction (`BEGIN`), `_complaint_dict(for_village=True)` calls:
   - `public_progress(conn, complaint, job)` — derives the milestone list directly from `complaints.status`, `samples`, `investigation_events`, `jobs.summary_published`, and `jobs.status`.
   - `public_work(conn, complaint_id)` — reads `investigation_work_orders` (or `no_corrective_work` event) directly and formats `WRK-{sequence:06d}` + public summary.
   - Thus work approval/status and complaint tracking are **always atomically consistent** — zero dual-write drift is possible.
8. **Publication & Resolution (`BEGIN IMMEDIATE`):**
   - `publish` calls `store.write_job_summary(conn, ...)` inside the same transaction, updating `jobs.admin_summary`, `summary_published=1`, `jobs.status='reviewed'`, and `complaints.status='summary_published'` together.
   - `resolve` verifies any work order is `completion_verified` and any referral is `acknowledged`/`action_pending`, then atomically sets `government_referrals.status='resolved'`, `investigation_work_orders.status='resolved'` (+ `work_resolved` event), `jobs.status='closed'`, and updates `complaints.updated`.

---

## 4. Browser Cookie Sessions vs Android Bearer Tokens (`m1_...`)

Both share the **exact same `sessions` table** (only `SHA-256(token)` is stored, `expires = now + 28800`):

| Aspect | Browser Portal Session | Android Mobile Token |
|---|---|---|
| Login endpoint | `POST /api/v1/login` | `POST /api/v1/mobile/login` |
| Token format | `secrets.token_urlsafe(32)` (no prefix) | `"m1_" + secrets.token_urlsafe(32)` (46 chars total; regex `m1_[A-Za-z0-9_-]{43}`) |
| Transport | Cookie `__Host-jal_session` (`HttpOnly`, `Secure`, `SameSite=Strict`, `Path=/`) | Header `Authorization: Bearer m1_...` (no cookie set) |
| Prefix separation in MW | Middleware rejects any cookie starting with `"m1_"` | Middleware rejects any Bearer header not matching `m1_[A-Za-z0-9_-]{43}` |
| Client storage | Browser cookie jar (inaccessible to JS) | Android Keystore (`AES/GCM/NoPadding`) encrypted `SharedPreferences` |
| Logout | `DELETE FROM sessions WHERE digest=?` + `delete_cookie()` | `DELETE FROM sessions WHERE digest=?` (no cookie header touched) |
| Admin disable/reject | `DELETE FROM sessions WHERE user_id=?` revokes **both** cookie and Bearer sessions immediately | Same |
