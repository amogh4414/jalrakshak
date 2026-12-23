"""SQLite store and local account provisioning for JalRakshak multi-role platform."""
import argparse
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .investigations import SCHEMA, conflict, public_progress, public_work
from .schema import LIMITATION
from .training import ROOT

SESSION_SECONDS = 8 * 3600
USER_ID = re.compile(r"[a-z0-9][a-z0-9_.-]{2,47}\Z")
ROLES = ("admin", "operator", "village")
USER_STATUSES = ("active", "pending", "rejected", "disabled")
COMPLAINT_STATUSES = (
    "submitted", "under_review", "approved", "rejected",
    "assigned", "screening_complete", "summary_published",
)
REQUEST_CATEGORIES = (
    "additional_investigation", "additional_lab_testing",
    "resource_requirement", "clarification", "other",
)
REQUEST_STATUSES = ("open", "in_review", "approved", "rejected", "resolved")
JOB_STATUSES = ("open", "in_progress", "reviewed", "closed")

DEMO_JOB_ID = "demo-default-water-screening"
DEMO_JOB_NAME = "Default Demo Job (Preloaded)"


def default_path():
    return Path(os.environ.get("JALRAKSHAK_DB", ROOT / ".private" / "workspace.sqlite")).resolve()


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, dklen=32, maxmem=64 * 1024**2)


def token_digest(token):
    return hashlib.sha256(token.encode()).digest()


def canonical(measurements):
    # Normalize signed zero so an equivalent numeric input can find saved evidence.
    return json.dumps(
        {k: (0.0 if v == 0 else float(v)) if v is not None else None for k, v in measurements.items()},
        sort_keys=True,
        allow_nan=False,
    )


def _today_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _new_code(prefix):
    return f"{prefix}-{secrets.token_hex(4).upper()}"


def _ensure_columns(conn, table, additions):
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for name, sql_def in additions:
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {sql_def}")


class Store:
    def __init__(self, path):
        self.path = Path(path).resolve()
        if self.path.is_relative_to((ROOT / "frontend").resolve()):
            raise ValueError("The application database must be outside the static directory.")

    @contextmanager
    def db(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    salt BLOB NOT NULL,
                    password BLOB NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('admin','operator','village')),
                    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','pending','rejected','disabled')),
                    display_name TEXT,
                    village_name TEXT,
                    location TEXT,
                    contact TEXT,
                    review_reason TEXT,
                    reviewed_by TEXT,
                    reviewed_at INTEGER,
                    created INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    digest BLOB PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id),
                    expires INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','in_progress','reviewed','closed')),
                    complaint_id TEXT,
                    created_by TEXT,
                    created INTEGER NOT NULL DEFAULT 0,
                    admin_summary TEXT,
                    summary_reviewed_by TEXT,
                    summary_reviewed_at INTEGER,
                    summary_published INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS assignments (
                    job TEXT NOT NULL REFERENCES jobs(id),
                    user_id TEXT NOT NULL REFERENCES users(id),
                    PRIMARY KEY (job, user_id)
                );
                CREATE TABLE IF NOT EXISTS samples (
                    id INTEGER PRIMARY KEY,
                    job TEXT NOT NULL REFERENCES jobs(id),
                    user_id TEXT NOT NULL REFERENCES users(id),
                    raw TEXT NOT NULL,
                    display_id TEXT,
                    result TEXT NOT NULL,
                    created INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS sample_lookup ON samples(job, display_id, raw, id);
                CREATE TABLE IF NOT EXISTS analyst_history (
                    id INTEGER PRIMARY KEY,
                    job TEXT NOT NULL REFERENCES jobs(id),
                    user_id TEXT NOT NULL REFERENCES users(id),
                    question TEXT,
                    result TEXT NOT NULL,
                    created INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS analyst_lookup ON analyst_history(job, id);
                CREATE TABLE IF NOT EXISTS complaints (
                    id TEXT PRIMARY KEY,
                    village_user_id TEXT NOT NULL REFERENCES users(id),
                    village_name TEXT NOT NULL,
                    location_details TEXT NOT NULL,
                    affected_area TEXT NOT NULL,
                    description TEXT NOT NULL,
                    observations TEXT,
                    submission_date TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN (
                        'submitted','under_review','approved','rejected',
                        'assigned','screening_complete','summary_published'
                    )),
                    review_reason TEXT,
                    reviewed_by TEXT,
                    reviewed_at INTEGER,
                    job_id TEXT REFERENCES jobs(id),
                    created INTEGER NOT NULL,
                    updated INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS complaint_owner ON complaints(village_user_id, created);
                CREATE INDEX IF NOT EXISTS complaint_status ON complaints(status, created);
                CREATE TABLE IF NOT EXISTS operator_requests (
                    id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL REFERENCES jobs(id),
                    operator_id TEXT NOT NULL REFERENCES users(id),
                    category TEXT NOT NULL CHECK (category IN (
                        'additional_investigation','additional_lab_testing',
                        'resource_requirement','clarification','other'
                    )),
                    title TEXT NOT NULL,
                    details TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('open','in_review','approved','rejected','resolved')),
                    admin_response TEXT,
                    responded_by TEXT,
                    responded_at INTEGER,
                    created INTEGER NOT NULL,
                    updated INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS opreq_job ON operator_requests(job_id, created);
                CREATE INDEX IF NOT EXISTS opreq_status ON operator_requests(status, created);
            """)

            # Safe idempotent migration for pre-existing legacy databases.
            user_sql = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='users'"
            ).fetchone()["sql"]
            if "'village'" not in user_sql:
                conn.execute("PRAGMA foreign_keys = OFF")
                try:
                    conn.executescript("""
                        CREATE TABLE users_new (
                            id TEXT PRIMARY KEY,
                            salt BLOB NOT NULL,
                            password BLOB NOT NULL,
                            role TEXT NOT NULL CHECK (role IN ('admin','operator','village')),
                            status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','pending','rejected','disabled')),
                            display_name TEXT,
                            village_name TEXT,
                            location TEXT,
                            contact TEXT,
                            review_reason TEXT,
                            reviewed_by TEXT,
                            reviewed_at INTEGER,
                            created INTEGER NOT NULL DEFAULT 0
                        );
                        INSERT INTO users_new(id, salt, password, role, status)
                            SELECT id, salt, password, role, 'active' FROM users;
                        DROP TABLE users;
                        ALTER TABLE users_new RENAME TO users;
                    """)
                finally:
                    conn.execute("PRAGMA foreign_keys = ON")
            else:
                _ensure_columns(conn, "users", [
                    ("status", "TEXT NOT NULL DEFAULT 'active'"),
                    ("display_name", "TEXT"),
                    ("village_name", "TEXT"),
                    ("location", "TEXT"),
                    ("contact", "TEXT"),
                    ("review_reason", "TEXT"),
                    ("reviewed_by", "TEXT"),
                    ("reviewed_at", "INTEGER"),
                    ("created", "INTEGER NOT NULL DEFAULT 0"),
                ])

            _ensure_columns(conn, "jobs", [
                ("is_demo", "INTEGER NOT NULL DEFAULT 0"),
                ("status", "TEXT NOT NULL DEFAULT 'open'"),
                ("complaint_id", "TEXT"),
                ("created_by", "TEXT"),
                ("created", "INTEGER NOT NULL DEFAULT 0"),
                ("admin_summary", "TEXT"),
                ("summary_reviewed_by", "TEXT"),
                ("summary_reviewed_at", "INTEGER"),
                ("summary_published", "INTEGER NOT NULL DEFAULT 0"),
            ])

            # Ensure the clearly labelled Default Demo Job exists without touching operational jobs.
            conn.execute(
                """INSERT OR IGNORE INTO jobs(id, name, is_demo, status, created_by, created)
                   VALUES (?, ?, 1, 'open', 'system', ?)""",
                (DEMO_JOB_ID, DEMO_JOB_NAME, int(time.time())),
            )
            # Assign existing active administrators to the Default Demo Job.
            admins = conn.execute("SELECT id FROM users WHERE role='admin' AND status='active'").fetchall()
            conn.executemany(
                "INSERT OR IGNORE INTO assignments(job, user_id) VALUES (?, ?)",
                [(DEMO_JOB_ID, row["id"]) for row in admins],
            )

        with self.db() as conn:
            conn.executescript(SCHEMA)

    def ensure_demo_samples(self, sample_pairs):
        """Seed the Default Demo Job ONCE. Never touches operational jobs."""
        if not sample_pairs:
            return False
        now = int(time.time())
        with self.db() as conn:
            count = conn.execute("SELECT COUNT(*) AS n FROM samples WHERE job=?", (DEMO_JOB_ID,)).fetchone()["n"]
            if count > 0:
                return False
            conn.execute(
                """INSERT OR IGNORE INTO jobs(id, name, is_demo, status, created_by, created)
                   VALUES (?, ?, 1, 'open', 'system', ?)""",
                (DEMO_JOB_ID, DEMO_JOB_NAME, now),
            )
            # Pick an admin owner if available, otherwise record against system marker?
            # Because samples.user_id references users(id), only seed when an admin/operator user exists.
            owner = conn.execute(
                "SELECT id FROM users WHERE role IN ('admin','operator') ORDER BY role='admin' DESC, created ASC LIMIT 1"
            ).fetchone()
            if owner is None:
                return False
            conn.executemany(
                "INSERT INTO samples(job, user_id, raw, display_id, result, created) VALUES (?,?,?,?,?,?)",
                [
                    (DEMO_JOB_ID, owner["id"], canonical(raw), result["sample_id"],
                     json.dumps(result, allow_nan=False), now)
                    for raw, result in sample_pairs
                ],
            )
            return True

    # ==================== USERS, AUTH & REGISTRATIONS ====================

    def _public_user(self, row):
        return {
            "id": row["id"],
            "role": row["role"],
            "status": row["status"],
            "display_name": row["display_name"],
            "village_name": row["village_name"],
            "location": row["location"],
            "contact": row["contact"],
            "review_reason": row["review_reason"],
            "reviewed_by": row["reviewed_by"],
            "reviewed_at": row["reviewed_at"],
            "created": row["created"],
        }

    def add_user(self, user_id, password, role, status="active", display_name=None,
                 village_name=None, location=None, contact=None, assign_demo=False):
        if not USER_ID.fullmatch(user_id) or not 12 <= len(password) <= 128 or role not in ROLES or status not in USER_STATUSES:
            raise ValueError("Use a lowercase 3-48 character user ID, a 12-128 character password, and a valid role/status.")
        salt = secrets.token_bytes(16)
        derived = password_hash(password, salt)
        now = int(time.time())
        with self.db() as conn:
            conn.execute(
                """INSERT INTO users(id, salt, password, role, status, display_name, village_name,
                                     location, contact, created)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (user_id, salt, derived, role, status, display_name, village_name, location, contact, now),
            )
            if role == "admin" and status == "active":
                conn.execute("INSERT OR IGNORE INTO assignments(job, user_id) VALUES (?, ?)", (DEMO_JOB_ID, user_id))
            elif role == "operator" and status == "active" and assign_demo:
                conn.execute("INSERT OR IGNORE INTO assignments(job, user_id) VALUES (?, ?)", (DEMO_JOB_ID, user_id))
            row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
            return self._public_user(row)

    def login_with_status(self, user_id, password, old_token, *, mobile=False):
        """Returns (token, status_code, message). Checks password before revealing account status."""
        with self.db() as conn:
            row = conn.execute("SELECT salt, password, status FROM users WHERE id=?", (user_id,)).fetchone()
        derived = password_hash(password, row["salt"] if row else bytes(16))
        valid = hmac.compare_digest(derived, row["password"] if row else bytes(32))
        if not row or not valid:
            return None, 401, "Invalid user ID or password."
        if row["status"] == "pending":
            return None, 403, "Account registration is pending administrator verification."
        if row["status"] == "rejected":
            return None, 403, "Account registration was rejected by an administrator."
        if row["status"] == "disabled":
            return None, 403, "Account is disabled. Contact an administrator."
        token = ("m1_" if mobile else "") + secrets.token_urlsafe(32)
        now = int(time.time())
        with self.db() as conn:
            conn.execute("DELETE FROM sessions WHERE expires<=? OR digest=?", (now, token_digest(old_token)))
            conn.execute("INSERT INTO sessions VALUES (?,?,?)", (token_digest(token), user_id, now + SESSION_SECONDS))
        return token, 200, None

    def login(self, user_id, password, old_token):
        token, code, _ = self.login_with_status(user_id, password, old_token)
        return token if code == 200 else None

    def identity(self, token):
        if not token or len(token) > 100:
            return None
        with self.db() as conn:
            row = conn.execute(
                """SELECT users.id, users.role, users.status, users.display_name,
                          users.village_name, users.location
                   FROM sessions JOIN users ON users.id=sessions.user_id
                   WHERE digest=? AND expires>? AND users.status='active'""",
                (token_digest(token), int(time.time())),
            ).fetchone()
            return dict(row) if row else None

    def logout(self, token):
        with self.db() as conn:
            conn.execute("DELETE FROM sessions WHERE digest=?", (token_digest(token),))

    def list_users(self, role=None, status=None):
        clauses, params = [], []
        if role:
            clauses.append("role=?")
            params.append(role)
        if status:
            clauses.append("status=?")
            params.append(status)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with self.db() as conn:
            rows = conn.execute(f"SELECT * FROM users{where} ORDER BY created DESC, id ASC", params).fetchall()
            return [self._public_user(row) for row in rows]

    def review_registration(self, user_id, admin_id, decision, reason=None):
        if decision not in ("approve", "reject"):
            raise ValueError("Decision must be approve or reject.")
        new_status = "active" if decision == "approve" else "rejected"
        now = int(time.time())
        with self.db() as conn:
            row = conn.execute("SELECT * FROM users WHERE id=? AND role='village'", (user_id,)).fetchone()
            if not row:
                return None, "Village registration not found."
            if row["status"] not in ("pending", "rejected") and decision == "approve":
                return None, "Account is already active or disabled."
            conn.execute(
                """UPDATE users SET status=?, review_reason=?, reviewed_by=?, reviewed_at=? WHERE id=?""",
                (new_status, reason, admin_id, now, user_id),
            )
            if new_status != "active":
                conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
            updated = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
            return self._public_user(updated), None

    def set_user_status(self, user_id, new_status):
        if new_status not in ("active", "disabled"):
            raise ValueError("Status must be active or disabled.")
        with self.db() as conn:
            row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
            if not row:
                return None
            conn.execute("UPDATE users SET status=? WHERE id=?", (new_status, user_id))
            if new_status == "disabled":
                conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
            return self._public_user(conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())

    # ==================== JOBS, ISOLATION & SUMMARIES ====================

    def _job_row_to_dict(self, conn, row, include_unpublished=True):
        sample_count = conn.execute("SELECT COUNT(*) AS n FROM samples WHERE job=?", (row["id"],)).fetchone()["n"]
        analyst_count = conn.execute("SELECT COUNT(*) AS n FROM analyst_history WHERE job=?", (row["id"],)).fetchone()["n"]
        published = bool(row["summary_published"])
        return {
            "id": row["id"],
            "name": row["name"],
            "is_demo": bool(row["is_demo"]),
            "data_scope": "demo" if row["is_demo"] else "operational",
            "status": row["status"],
            "complaint_id": row["complaint_id"],
            "created_by": row["created_by"],
            "created": row["created"],
            "sample_count": sample_count,
            "analyst_count": analyst_count,
            "summary_published": published,
            "admin_summary": row["admin_summary"] if (include_unpublished or published) else None,
            "summary_reviewed_by": row["summary_reviewed_by"] if (include_unpublished or published) else None,
            "summary_reviewed_at": row["summary_reviewed_at"] if (include_unpublished or published) else None,
        }

    def job(self, job_id, user_id):
        with self.db() as conn:
            row = conn.execute(
                """SELECT jobs.* FROM assignments
                   JOIN jobs ON jobs.id=assignments.job
                   WHERE assignments.job=? AND assignments.user_id=?""",
                (job_id, user_id),
            ).fetchone()
            return self._job_row_to_dict(conn, row) if row else None

    def list_jobs_for_user(self, user_id):
        with self.db() as conn:
            rows = conn.execute(
                """SELECT jobs.* FROM assignments
                   JOIN jobs ON jobs.id=assignments.job
                   WHERE assignments.user_id=?
                   ORDER BY jobs.is_demo ASC, jobs.created DESC, jobs.id ASC""",
                (user_id,),
            ).fetchall()
            return [self._job_row_to_dict(conn, row) for row in rows]

    def list_all_jobs(self):
        with self.db() as conn:
            rows = conn.execute("SELECT * FROM jobs ORDER BY is_demo ASC, created DESC, id ASC").fetchall()
            out = []
            for row in rows:
                d = self._job_row_to_dict(conn, row)
                assigned = conn.execute(
                    """SELECT users.id, users.role, users.display_name
                       FROM assignments JOIN users ON users.id=assignments.user_id
                       WHERE assignments.job=? ORDER BY users.role, users.id""",
                    (row["id"],),
                ).fetchall()
                d["assigned_users"] = [dict(u) for u in assigned]
                d["open_requests"] = conn.execute(
                    "SELECT COUNT(*) AS n FROM operator_requests WHERE job_id=? AND status IN ('open','in_review')",
                    (row["id"],),
                ).fetchone()["n"]
                out.append(d)
            return out

    def get_job_detail_admin(self, job_id):
        with self.db() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                return None
            detail = self._job_row_to_dict(conn, row)
            assigned = conn.execute(
                """SELECT users.id, users.role, users.display_name, users.status
                   FROM assignments JOIN users ON users.id=assignments.user_id
                   WHERE assignments.job=? ORDER BY users.role, users.id""",
                (job_id,),
            ).fetchall()
            detail["assigned_users"] = [dict(u) for u in assigned]
            detail["summary"] = self._compute_job_summary(conn, row)
            reqs = conn.execute(
                "SELECT * FROM operator_requests WHERE job_id=? ORDER BY created DESC", (job_id,)
            ).fetchall()
            detail["operator_requests"] = [dict(r) for r in reqs]
            return detail

    def create_job(self, name, creator, complaint_id=None):
        """Creates a strictly BLANK operational job (is_demo=0, 0 samples, 0 history)."""
        job_id = secrets.token_urlsafe(18)
        now = int(time.time())
        with self.db() as conn:
            conn.execute(
                """INSERT INTO jobs(id, name, is_demo, status, complaint_id, created_by, created)
                   VALUES (?, ?, 0, 'open', ?, ?, ?)""",
                (job_id, name, complaint_id, creator, now),
            )
            conn.execute("INSERT INTO assignments(job, user_id) VALUES (?, ?)", (job_id, creator))
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            return self._job_row_to_dict(conn, row)

    def assign(self, job_id, user_id):
        with self.db() as conn:
            user = conn.execute("SELECT id, role, status FROM users WHERE id=?", (user_id,)).fetchone()
            if not user:
                raise LookupError("Job or user does not exist.")
            if user["role"] == "village":
                raise PermissionError("Village accounts cannot be assigned to screening jobs.")
            if user["status"] != "active":
                raise ValueError("Only active accounts can be assigned to jobs.")
            job_row = conn.execute("SELECT id, complaint_id FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not job_row:
                raise LookupError("Job or user does not exist.")
            conn.execute("INSERT OR IGNORE INTO assignments(job, user_id) VALUES (?, ?)", (job_id, user_id))
            if job_row["complaint_id"] and user["role"] == "operator":
                conn.execute(
                    """UPDATE complaints SET status='assigned', updated=?
                       WHERE id=? AND status='approved'""",
                    (int(time.time()), job_row["complaint_id"]),
                )

    def unassign(self, job_id, user_id):
        with self.db() as conn:
            conn.execute("DELETE FROM assignments WHERE job=? AND user_id=?", (job_id, user_id))

    def _compute_job_summary(self, conn, job_row):
        rows = conn.execute("SELECT result, created FROM samples WHERE job=? ORDER BY id ASC", (job_row["id"],)).fetchall()
        analyst_count = conn.execute("SELECT COUNT(*) AS n FROM analyst_history WHERE job=?", (job_row["id"],)).fetchone()["n"]
        open_reqs = conn.execute(
            "SELECT COUNT(*) AS n FROM operator_requests WHERE job_id=? AND status IN ('open','in_review')",
            (job_row["id"],),
        ).fetchone()["n"]
        total_reqs = conn.execute(
            "SELECT COUNT(*) AS n FROM operator_requests WHERE job_id=?",
            (job_row["id"],),
        ).fetchone()["n"]
        priorities = Counter()
        clusters = Counter()
        dual = cls_only = ano_only = below = 0
        last_at = None
        for row in rows:
            res = json.loads(row["result"])
            last_at = row["created"]
            p = res.get("summary", {}).get("priority")
            if p:
                priorities[p] += 1
            cl = res.get("cluster", {})
            if cl.get("status") == "ok" and cl.get("id") is not None:
                clusters[str(cl["id"])] += 1
            c_ok = res.get("classification", {}).get("status") == "ok"
            a_ok = res.get("anomaly", {}).get("status") == "ok"
            if c_ok and a_ok:
                cf = res["classification"]["dataset_label"] == 0
                af = bool(res["anomaly"]["flag"])
                if cf and af:
                    dual += 1
                elif cf:
                    cls_only += 1
                elif af:
                    ano_only += 1
                else:
                    below += 1
        return {
            "scope": "job",
            "job_id": job_row["id"],
            "job_name": job_row["name"],
            "is_demo": bool(job_row["is_demo"]),
            "data_scope": "demo" if job_row["is_demo"] else "operational",
            "sample_count": len(rows),
            "flagged_count": dual + cls_only + ano_only,
            "dual_flagged_count": dual,
            "classifier_only_count": cls_only,
            "anomaly_only_count": ano_only,
            "below_cutoffs_count": below,
            "disagreement_count": cls_only + ano_only,
            "priority_counts": dict(priorities),
            "cluster_counts": dict(clusters),
            "analyst_count": analyst_count,
            "operator_request_count": total_reqs,
            "open_operator_requests": open_reqs,
            "last_screened_at": last_at,
            "limitation": LIMITATION,
        }

    def job_summary(self, job_id):
        with self.db() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            return self._compute_job_summary(conn, row) if row else None

    def publish_job_summary(self, job_id, admin_id, summary_text, publish=True):
        with self.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM investigation_reports WHERE job_id=?", (job_id,)).fetchone():
                conflict("Publish this investigation through the approved report decision.")
            return self.write_job_summary(conn, job_id, admin_id, summary_text, publish)

    def write_job_summary(self, conn, job_id, admin_id, summary_text, publish):
        now = int(time.time())
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            return None
        new_job_status = "reviewed" if publish else row["status"]
        conn.execute(
            """UPDATE jobs
               SET admin_summary=?, summary_reviewed_by=?, summary_reviewed_at=?,
                   summary_published=?, status=?
               WHERE id=?""",
            (summary_text, admin_id, now, 1 if publish else 0, new_job_status, job_id),
        )
        if row["complaint_id"]:
            c_status = "summary_published" if publish else "screening_complete"
            conn.execute(
                "UPDATE complaints SET status=?, updated=? WHERE id=?",
                (c_status, now, row["complaint_id"]),
            )
        updated = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return self._job_row_to_dict(conn, updated)

    def save_samples(self, job, user_id, pairs):
        if not pairs:
            return
        now = int(time.time())
        with self.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT status FROM jobs WHERE id=?", (job,)).fetchone()[0] == "closed":
                conflict("The investigation is closed.")
            conn.executemany(
                "INSERT INTO samples(job, user_id, raw, display_id, result, created) VALUES (?,?,?,?,?,?)",
                [
                    (job, user_id, canonical(raw), result["sample_id"],
                     json.dumps(result, allow_nan=False), now)
                    for raw, result in pairs
                ],
            )
            # Mark blank linked job as in_progress once real samples arrive.
            conn.execute(
                "UPDATE jobs SET status='in_progress' WHERE id=? AND status='open' AND is_demo=0",
                (job,),
            )

    def saved_samples(self, job, samples):
        with self.db() as conn:
            results = []
            for raw, display_id in samples:
                row = conn.execute(
                    """SELECT result FROM samples
                       WHERE job=? AND display_id IS ? AND raw=?
                       ORDER BY id DESC LIMIT 1""",
                    (job, display_id, canonical(raw)),
                ).fetchone()
                if row is None:
                    return None
                results.append((raw, json.loads(row["result"])))
            return results

    def sample_for_analyst(self, job_id, sample_id):
        with self.db() as conn:
            row = conn.execute(
                """SELECT raw,result FROM samples WHERE job=? AND display_id=?
                   ORDER BY id DESC LIMIT 1""", (job_id, sample_id),
            ).fetchone()
            return (json.loads(row["raw"]), json.loads(row["result"])) if row else None

    def analyst_context(self, job, include_samples=True):
        with self.db() as conn:
            conn.execute("BEGIN")
            rows = conn.execute(
                "SELECT raw,result FROM samples WHERE job=? ORDER BY id DESC LIMIT 100", (job,)
            ).fetchall() if include_samples else []
            total = conn.execute("SELECT COUNT(*) FROM samples WHERE job=?", (job,)).fetchone()[0]
            linked = conn.execute("SELECT complaint_id,status,is_demo FROM jobs WHERE id=?", (job,)).fetchone()
            requests = conn.execute(
                "SELECT category,status,COUNT(*) FROM operator_requests WHERE job_id=? GROUP BY category,status", (job,)
            ).fetchall()
            return [(json.loads(row["raw"]), json.loads(row["result"])) for row in reversed(rows)], {
                "job_sample_count": total, "job_status": linked["status"], "is_demo": bool(linked["is_demo"]),
                "has_linked_complaint": linked["complaint_id"] is not None,
                "operator_requests": [{"category": row[0], "status": row[1], "count": row[2]} for row in requests],
            }

    def save_analyst(self, job, user_id, question, response):
        with self.db() as conn:
            conn.execute(
                "INSERT INTO analyst_history(job, user_id, question, result, created) VALUES (?,?,?,?,?)",
                (job, user_id, question, json.dumps(response, allow_nan=False), int(time.time())),
            )

    def history(self, job, sample_after=0, analyst_after=0):
        with self.db() as conn:
            response = {"job_id": job}
            for name, table, columns, after in (
                ("samples", "samples", "id,user_id,raw,result,created", sample_after),
                ("analyst", "analyst_history", "id,user_id,question,result,created", analyst_after),
            ):
                rows = conn.execute(
                    f"SELECT {columns} FROM {table} WHERE job=? AND id>? ORDER BY id LIMIT 501",
                    (job, after),
                ).fetchall()
                response[name] = [{**dict(row), "result": json.loads(row["result"])} for row in rows[:500]]
                if name == "samples":
                    for row in response[name]:
                        row["measurements"] = json.loads(row.pop("raw"))
                response[f"{name}_next"] = rows[499]["id"] if len(rows) > 500 else None
            return response

    # ==================== VILLAGE COMPLAINTS ====================

    def _complaint_dict(self, conn, row, for_village=False):
        out = {
            "id": row["id"],
            "village_user_id": row["village_user_id"],
            "village_name": row["village_name"],
            "location_details": row["location_details"],
            "affected_area": row["affected_area"],
            "description": row["description"],
            "observations": row["observations"],
            "submission_date": row["submission_date"],
            "status": row["status"],
            "review_reason": row["review_reason"] if not for_village or row["status"] == "rejected" else None,
            "reviewed_by": None if for_village else row["reviewed_by"],
            "reviewed_at": row["reviewed_at"],
            "job_id": None if for_village else row["job_id"],
            "created": row["created"],
            "updated": row["updated"],
            "limitation": LIMITATION,
        }
        published_summary = None
        if for_village:
            out["progress_updates"] = ["concern_received"]
            out["workflow_status"] = {"approved": "complaint_verified", "rejected": "complaint_rejected"}.get(
                row["status"], "concern_received"
            )
            out["corrective_work"] = public_work(conn, row["id"])
        if row["job_id"]:
            job_row = conn.execute("SELECT * FROM jobs WHERE id=?", (row["job_id"],)).fetchone()
            if job_row:
                if for_village:
                    out["progress_updates"] = public_progress(conn, row, job_row)
                    work = out["corrective_work"]
                    out["workflow_status"] = (
                        "complaint_resolved" if job_row["status"] == "closed"
                        else work["status"] if work else out["progress_updates"][-1]
                    )
                if job_row["summary_published"]:
                    published_summary = {
                        "text": job_row["admin_summary"],
                        "reviewed_by": None if for_village else job_row["summary_reviewed_by"],
                        "reviewed_at": job_row["summary_reviewed_at"],
                        "limitation": LIMITATION,
                    }
                if not for_village:
                    out["job"] = self._job_row_to_dict(conn, job_row)
        out["published_summary"] = published_summary
        return out

    def create_complaint(self, village_user_id, village_name, location_details, affected_area,
                         description, observations=None, submission_date=None):
        cid = _new_code("CMP")
        now = int(time.time())
        sub_date = submission_date or _today_iso()
        with self.db() as conn:
            conn.execute(
                """INSERT INTO complaints(
                       id, village_user_id, village_name, location_details, affected_area,
                       description, observations, submission_date, status, created, updated
                   ) VALUES (?,?,?,?,?,?,?,?, 'submitted', ?, ?)""",
                (cid, village_user_id, village_name, location_details, affected_area,
                 description, observations, sub_date, now, now),
            )
            row = conn.execute("SELECT * FROM complaints WHERE id=?", (cid,)).fetchone()
            return self._complaint_dict(conn, row, for_village=True)

    def list_complaints_for_village(self, village_user_id):
        with self.db() as conn:
            conn.execute("BEGIN")
            rows = conn.execute(
                "SELECT * FROM complaints WHERE village_user_id=? ORDER BY created DESC",
                (village_user_id,),
            ).fetchall()
            return [self._complaint_dict(conn, row, for_village=True) for row in rows]

    def get_complaint_for_village(self, complaint_id, village_user_id):
        with self.db() as conn:
            conn.execute("BEGIN")
            row = conn.execute(
                "SELECT * FROM complaints WHERE id=? AND village_user_id=?",
                (complaint_id, village_user_id),
            ).fetchone()
            return self._complaint_dict(conn, row, for_village=True) if row else None

    def list_complaints_admin(self, status=None):
        with self.db() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM complaints WHERE status=? ORDER BY created DESC", (status,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM complaints ORDER BY created DESC").fetchall()
            return [self._complaint_dict(conn, row, for_village=False) for row in rows]

    def get_complaint_admin(self, complaint_id):
        with self.db() as conn:
            row = conn.execute("SELECT * FROM complaints WHERE id=?", (complaint_id,)).fetchone()
            return self._complaint_dict(conn, row, for_village=False) if row else None

    def review_complaint(self, complaint_id, admin_id, decision, reason=None):
        status_map = {"approve": "approved", "reject": "rejected", "under_review": "under_review"}
        if decision not in status_map:
            raise ValueError("Decision must be approve, reject, or under_review.")
        now = int(time.time())
        with self.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM complaints WHERE id=?", (complaint_id,)).fetchone()
            if not row:
                return None, "Complaint not found."
            if row["status"] not in ("submitted", "under_review"):
                return None, f"Cannot review a complaint in status '{row['status']}'."
            conn.execute(
                """UPDATE complaints
                   SET status=?, review_reason=?, reviewed_by=?, reviewed_at=?, updated=?
                   WHERE id=?""",
                (status_map[decision], reason, admin_id, now, now, complaint_id),
            )
            updated = conn.execute("SELECT * FROM complaints WHERE id=?", (complaint_id,)).fetchone()
            return self._complaint_dict(conn, updated, for_village=False), None

    def create_job_from_complaint(self, complaint_id, admin_id, job_name=None, operator_id=None):
        """Creates a strictly BLANK operational job linked to an approved complaint."""
        now = int(time.time())
        with self.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            comp = conn.execute("SELECT * FROM complaints WHERE id=?", (complaint_id,)).fetchone()
            if not comp:
                return None, None, 404, "Complaint not found."
            if comp["status"] != "approved":
                return None, None, 409, "Only approved complaints can generate a screening job."
            if comp["job_id"]:
                return None, None, 409, "A screening job already exists for this complaint."
            if operator_id:
                op = conn.execute("SELECT id, role, status FROM users WHERE id=?", (operator_id,)).fetchone()
                if not op:
                    return None, None, 404, "Operator user ID does not exist."
                if op["role"] != "operator" or op["status"] != "active":
                    return None, None, 422, "Assigned user must be an active operator."
            job_id = secrets.token_urlsafe(18)
            final_name = (job_name or f"{comp['village_name']} — {comp['id']}")[:100]
            conn.execute(
                """INSERT INTO jobs(id, name, is_demo, status, complaint_id, created_by, created)
                   VALUES (?, ?, 0, 'open', ?, ?, ?)""",
                (job_id, final_name, complaint_id, admin_id, now),
            )
            conn.execute("INSERT INTO assignments(job, user_id) VALUES (?, ?)", (job_id, admin_id))
            if operator_id:
                conn.execute("INSERT OR IGNORE INTO assignments(job, user_id) VALUES (?, ?)", (job_id, operator_id))
            new_status = "assigned" if operator_id else "approved"
            conn.execute(
                "UPDATE complaints SET job_id=?, status=?, updated=? WHERE id=?",
                (job_id, new_status, now, complaint_id),
            )
            job_row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            comp_row = conn.execute("SELECT * FROM complaints WHERE id=?", (complaint_id,)).fetchone()
            return (
                self._job_row_to_dict(conn, job_row),
                self._complaint_dict(conn, comp_row, for_village=False),
                201,
                None,
            )

    def get_operator_jobs(self, user_id):
        """Returns assigned jobs with safe linked complaint context for the operator."""
        with self.db() as conn:
            rows = conn.execute(
                """SELECT jobs.* FROM assignments
                   JOIN jobs ON jobs.id=assignments.job
                   WHERE assignments.user_id=?
                   ORDER BY jobs.is_demo ASC, jobs.created DESC, jobs.id ASC""",
                (user_id,),
            ).fetchall()
            out = []
            for row in rows:
                d = self._job_row_to_dict(conn, row)
                if row["complaint_id"]:
                    c = conn.execute(
                        """SELECT id, village_name, location_details, affected_area,
                                  description, observations, submission_date, status
                           FROM complaints WHERE id=?""",
                        (row["complaint_id"],),
                    ).fetchone()
                    d["complaint"] = dict(c) if c else None
                else:
                    d["complaint"] = None
                out.append(d)
            return out

    # ==================== OPERATOR REQUESTS ====================

    def create_operator_request(self, job_id, operator_id, category, title, details):
        if category not in REQUEST_CATEGORIES:
            raise ValueError("Invalid operator request category.")
        rid = _new_code("REQ")
        now = int(time.time())
        with self.db() as conn:
            conn.execute(
                """INSERT INTO operator_requests(
                       id, job_id, operator_id, category, title, details, status, created, updated
                   ) VALUES (?,?,?,?,?,?, 'open', ?, ?)""",
                (rid, job_id, operator_id, category, title, details, now, now),
            )
            row = conn.execute("SELECT * FROM operator_requests WHERE id=?", (rid,)).fetchone()
            return dict(row)

    def list_operator_requests_for_operator(self, operator_id, job_id=None):
        with self.db() as conn:
            if job_id:
                rows = conn.execute(
                    """SELECT * FROM operator_requests WHERE job_id=? ORDER BY created DESC""",
                    (job_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT * FROM operator_requests WHERE operator_id=? ORDER BY created DESC""",
                    (operator_id,),
                ).fetchall()
            return [dict(r) for r in rows]

    def list_operator_requests_admin(self, status=None, job_id=None):
        clauses, params = [], []
        if status:
            clauses.append("r.status=?")
            params.append(status)
        if job_id:
            clauses.append("r.job_id=?")
            params.append(job_id)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with self.db() as conn:
            rows = conn.execute(
                f"""SELECT r.*, j.name AS job_name, j.is_demo AS job_is_demo
                    FROM operator_requests r
                    JOIN jobs j ON j.id=r.job_id
                    {where}
                    ORDER BY r.created DESC""",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def respond_operator_request(self, request_id, admin_id, status, response_text):
        if status not in REQUEST_STATUSES:
            raise ValueError("Invalid request status.")
        now = int(time.time())
        with self.db() as conn:
            row = conn.execute("SELECT * FROM operator_requests WHERE id=?", (request_id,)).fetchone()
            if not row:
                return None
            conn.execute(
                """UPDATE operator_requests
                   SET status=?, admin_response=?, responded_by=?, responded_at=?, updated=?
                   WHERE id=?""",
                (status, response_text, admin_id, now, now, request_id),
            )
            return dict(conn.execute("SELECT * FROM operator_requests WHERE id=?", (request_id,)).fetchone())

    # ==================== ADMIN OVERVIEW ====================

    def admin_overview(self):
        with self.db() as conn:
            def scalar(sql, params=()):
                return conn.execute(sql, params).fetchone()[0]

            comp_by_status = {
                row["status"]: row["n"]
                for row in conn.execute("SELECT status, COUNT(*) AS n FROM complaints GROUP BY status").fetchall()
            }
            req_by_status = {
                row["status"]: row["n"]
                for row in conn.execute("SELECT status, COUNT(*) AS n FROM operator_requests GROUP BY status").fetchall()
            }
            return {
                "scope": "platform_operational",
                "pending_village_registrations": scalar("SELECT COUNT(*) FROM users WHERE role='village' AND status='pending'"),
                "approved_villages": scalar("SELECT COUNT(*) FROM users WHERE role='village' AND status='active'"),
                "rejected_villages": scalar("SELECT COUNT(*) FROM users WHERE role='village' AND status='rejected'"),
                "active_operators": scalar("SELECT COUNT(*) FROM users WHERE role='operator' AND status='active'"),
                "disabled_operators": scalar("SELECT COUNT(*) FROM users WHERE role='operator' AND status='disabled'"),
                "operational_jobs": scalar("SELECT COUNT(*) FROM jobs WHERE is_demo=0"),
                "demo_jobs": scalar("SELECT COUNT(*) FROM jobs WHERE is_demo=1"),
                "operational_samples": scalar(
                    "SELECT COUNT(*) FROM samples JOIN jobs ON jobs.id=samples.job WHERE jobs.is_demo=0"
                ),
                "demo_samples": scalar(
                    "SELECT COUNT(*) FROM samples JOIN jobs ON jobs.id=samples.job WHERE jobs.is_demo=1"
                ),
                "complaints_by_status": comp_by_status,
                "operator_requests_by_status": req_by_status,
                "limitation": LIMITATION,
            }


def main():
    parser = argparse.ArgumentParser(description="Provision a JalRakshak account from a hidden password prompt.")
    parser.add_argument("user_id")
    parser.add_argument("role", choices=list(ROLES))
    parser.add_argument("--name", default=None, help="Optional display name")
    parser.add_argument("--village", default=None, help="Optional village name (for village role)")
    args = parser.parse_args()
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Confirm password: "):
        parser.exit(1, "Passwords differ.\n")
    store = Store(default_path())
    try:
        store.initialize()
        store.add_user(args.user_id, password, args.role, status="active",
                       display_name=args.name, village_name=args.village)
    except (ValueError, sqlite3.IntegrityError) as error:
        parser.exit(1, f"Account not created: {error}\n")
    print(f"Created active {args.role} account {args.user_id}.")


if __name__ == "__main__":
    main()
