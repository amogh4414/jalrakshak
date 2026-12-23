"""SQLite store and local account provisioning for the public deployment."""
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
from contextlib import contextmanager
from pathlib import Path

from .training import ROOT

SESSION_SECONDS = 8 * 3600
USER_ID = re.compile(r"[a-z0-9][a-z0-9_.-]{2,47}\Z")


def default_path():
    return Path(os.environ.get("JALRAKSHAK_DB", ROOT / ".private" / "workspace.sqlite")).resolve()


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, dklen=32, maxmem=64 * 1024**2)


def token_digest(token):
    return hashlib.sha256(token.encode()).digest()


def canonical(measurements):
    # Normalize signed zero so an equivalent numeric input can find saved evidence.
    return json.dumps({k: (0.0 if v == 0 else float(v)) if v is not None else None
                       for k, v in measurements.items()}, sort_keys=True, allow_nan=False)


class Store:
    def __init__(self, path):
        self.path = Path(path).resolve()
        if self.path.is_relative_to((ROOT / "frontend").resolve()):
            raise ValueError("The application database must be outside the static directory.")

    @contextmanager
    def db(self):
        conn = sqlite3.connect(self.path, timeout=5)
        conn.row_factory = sqlite3.Row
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
                    id TEXT PRIMARY KEY, salt BLOB NOT NULL, password BLOB NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('admin','operator'))
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    digest BLOB PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
                    expires INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, name TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS assignments (
                    job TEXT NOT NULL REFERENCES jobs(id), user_id TEXT NOT NULL REFERENCES users(id),
                    PRIMARY KEY (job,user_id)
                );
                CREATE TABLE IF NOT EXISTS samples (
                    id INTEGER PRIMARY KEY, job TEXT NOT NULL REFERENCES jobs(id),
                    user_id TEXT NOT NULL REFERENCES users(id), raw TEXT NOT NULL,
                    display_id TEXT, result TEXT NOT NULL, created INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS sample_lookup ON samples(job, display_id, raw, id);
                CREATE TABLE IF NOT EXISTS analyst_history (
                    id INTEGER PRIMARY KEY, job TEXT NOT NULL REFERENCES jobs(id),
                    user_id TEXT NOT NULL REFERENCES users(id), question TEXT, result TEXT NOT NULL,
                    created INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS analyst_lookup ON analyst_history(job,id);
            """)

    def add_user(self, user_id, password, role):
        if not USER_ID.fullmatch(user_id) or not 12 <= len(password) <= 128 or role not in ("admin", "operator"):
            raise ValueError("Use a lowercase 3–48 character user ID and a 12–128 character password.")
        salt = secrets.token_bytes(16)
        derived = password_hash(password, salt)
        with self.db() as conn:
            conn.execute("INSERT INTO users VALUES (?,?,?,?)", (user_id, salt, derived, role))

    def login(self, user_id, password, old_token):
        with self.db() as conn:
            row = conn.execute("SELECT salt,password FROM users WHERE id=?", (user_id,)).fetchone()
        derived = password_hash(password, row["salt"] if row else bytes(16))
        valid = hmac.compare_digest(derived, row["password"] if row else bytes(32))
        if not row or not valid:
            return None
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with self.db() as conn:
            conn.execute("DELETE FROM sessions WHERE expires<=? OR digest=?", (now, token_digest(old_token)))
            conn.execute("INSERT INTO sessions VALUES (?,?,?)", (token_digest(token), user_id, now + SESSION_SECONDS))
        return token

    def identity(self, token):
        if not token or len(token) > 100:
            return None
        with self.db() as conn:
            row = conn.execute("""SELECT users.id,users.role FROM sessions
                JOIN users ON users.id=sessions.user_id WHERE digest=? AND expires>?""",
                (token_digest(token), int(time.time()))).fetchone()
            return dict(row) if row else None

    def logout(self, token):
        with self.db() as conn:
            conn.execute("DELETE FROM sessions WHERE digest=?", (token_digest(token),))

    def job(self, job_id, user_id):
        with self.db() as conn:
            row = conn.execute("""SELECT jobs.id,jobs.name FROM assignments JOIN jobs ON jobs.id=assignments.job
                WHERE job=? AND user_id=?""", (job_id, user_id)).fetchone()
            return dict(row) if row else None

    def create_job(self, name, creator):
        job_id = secrets.token_urlsafe(18)
        with self.db() as conn:
            conn.execute("INSERT INTO jobs VALUES (?,?)", (job_id, name))
            conn.execute("INSERT INTO assignments VALUES (?,?)", (job_id, creator))
        return {"id": job_id, "name": name}

    def assign(self, job, user_id):
        with self.db() as conn:
            conn.execute("INSERT OR IGNORE INTO assignments VALUES (?,?)", (job, user_id))

    def save_samples(self, job, user_id, pairs):
        now = int(time.time())
        with self.db() as conn:
            conn.executemany("INSERT INTO samples(job,user_id,raw,display_id,result,created) VALUES (?,?,?,?,?,?)",
                             [(job, user_id, canonical(raw), result["sample_id"],
                               json.dumps(result, allow_nan=False), now) for raw, result in pairs])

    def saved_samples(self, job, samples):
        with self.db() as conn:
            results = []
            for raw, display_id in samples:
                row = conn.execute("""SELECT result FROM samples WHERE job=? AND display_id IS ? AND raw=?
                    ORDER BY id DESC LIMIT 1""", (job, display_id, canonical(raw))).fetchone()
                if row is None:
                    return None
                results.append((raw, json.loads(row["result"])))
            return results

    def save_analyst(self, job, user_id, question, response):
        with self.db() as conn:
            conn.execute("INSERT INTO analyst_history(job,user_id,question,result,created) VALUES (?,?,?,?,?)",
                         (job, user_id, question, json.dumps(response, allow_nan=False), int(time.time())))

    def history(self, job, sample_after=0, analyst_after=0):
        with self.db() as conn:
            response = {}
            for name, table, columns, after in (
                ("samples", "samples", "id,user_id,raw,result,created", sample_after),
                ("analyst", "analyst_history", "id,user_id,question,result,created", analyst_after),
            ):
                rows = conn.execute(f"SELECT {columns} FROM {table} WHERE job=? AND id>? ORDER BY id LIMIT 501",
                                    (job, after)).fetchall()
                response[name] = [{**dict(row), "result": json.loads(row["result"])} for row in rows[:500]]
                if name == "samples":
                    for row in response[name]:
                        row["measurements"] = json.loads(row.pop("raw"))
                response[f"{name}_next"] = rows[499]["id"] if len(rows) > 500 else None
            return response


def main():
    parser = argparse.ArgumentParser(description="Provision a JalRakshak account from a hidden password prompt.")
    parser.add_argument("user_id")
    parser.add_argument("role", choices=["admin", "operator"])
    args = parser.parse_args()
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Confirm password: "):
        parser.exit(1, "Passwords differ.\n")
    store = Store(default_path())
    try:
        store.initialize()
        store.add_user(args.user_id, password, args.role)
    except (ValueError, sqlite3.IntegrityError) as error:
        parser.exit(1, f"Account not created: {error}\n")
    print(f"Created {args.role} account {args.user_id}.")


if __name__ == "__main__":
    main()
