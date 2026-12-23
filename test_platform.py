"""End-to-end tests for JalRakshak multi-role complaint, request, and job-isolation platform."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from jalrakshak.public_app import create_public_app
from jalrakshak.training import REPORTS
from jalrakshak.workspace import DEMO_JOB_ID, Store
from test_mvp import request_for

WRITE = {"X-Jalrakshak-Request": "1"}
ORIGIN = "https://jalrakshak.test"
PASSWORD = "platform-test-password-99"


class PlatformTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "platform.sqlite"
        self.store = Store(self.path)
        self.store.initialize()
        self.store.add_user("admin", PASSWORD, "admin", display_name="Lead Admin")
        self.app = create_public_app(self.path)
        row = pd.read_csv(REPORTS / "demo_samples.csv", float_precision="round_trip").iloc[0]
        self.sample = request_for(row.rename({"sample_id": "row_id"}))

    def login(self, client, user_id, password=PASSWORD):
        return client.post("/api/v1/login", json={"user_id": user_id, "password": password}, headers=WRITE)

    def test_job_isolation_demo_job_and_global_vs_job_metrics(self):
        with TestClient(self.app, base_url=ORIGIN) as admin:
            self.assertEqual(self.login(admin, "admin").status_code, 200)

            # Default Demo Job is clearly labelled and seeded with real ML inference outputs.
            demo_hdr = {"X-Jalrakshak-Job": DEMO_JOB_ID}
            demo_current = admin.get("/api/v1/jobs/current", headers=demo_hdr).json()
            self.assertTrue(demo_current["is_demo"])
            self.assertEqual(demo_current["data_scope"], "demo")
            self.assertGreaterEqual(demo_current["sample_count"], 2)

            # Two newly created operational jobs MUST start strictly empty.
            job_a = admin.post("/api/v1/admin/jobs", headers=WRITE, json={"name": "Zone A Audit"}).json()
            job_b = admin.post("/api/v1/admin/jobs", headers=WRITE, json={"name": "Zone B Audit"}).json()
            for j in (job_a, job_b):
                self.assertFalse(j["is_demo"])
                self.assertEqual(j["data_scope"], "operational")
                self.assertEqual(j["sample_count"], 0)
                self.assertEqual(j["analyst_count"], 0)
                summary = admin.get("/api/v1/jobs/summary", headers={"X-Jalrakshak-Job": j["id"]}).json()
                self.assertEqual(summary["scope"], "job")
                self.assertEqual(summary["sample_count"], 0)
                self.assertEqual(summary["flagged_count"], 0)
                self.assertEqual(summary["disagreement_count"], 0)

            # Screening in Job A does NOT pollute Job B or vice versa.
            hdr_a = {**WRITE, "X-Jalrakshak-Job": job_a["id"]}
            hdr_b = {**WRITE, "X-Jalrakshak-Job": job_b["id"]}
            self.assertEqual(admin.post("/api/v1/screen", headers=hdr_a, json=self.sample).status_code, 200)
            self.assertEqual(
                admin.post("/api/v1/analyst", headers=hdr_a, json={"mode": "sample", "sample": self.sample, "use_gemini": False}).status_code,
                200,
            )

            sum_a = admin.get("/api/v1/jobs/summary", headers=hdr_a).json()
            sum_b = admin.get("/api/v1/jobs/summary", headers=hdr_b).json()
            self.assertEqual(sum_a["sample_count"], 1)
            self.assertEqual(sum_a["analyst_count"], 1)
            self.assertEqual(sum_b["sample_count"], 0)
            self.assertEqual(sum_b["analyst_count"], 0)
            self.assertEqual(admin.get("/api/v1/jobs/history", headers=hdr_b).json()["samples"], [])

            # Global evaluation metrics remain explicitly separated from job statistics.
            glob = admin.get("/api/v1/evaluation/metrics").json()
            self.assertEqual(glob["scope"], "global_model_evaluation")
            self.assertIn("metrics", glob)

    def test_village_registration_approval_rejection_and_operator_lifecycle(self):
        with TestClient(self.app, base_url=ORIGIN) as anon:
            # Public self-registration creates pending village accounts only.
            r1 = anon.post("/api/v1/register/village", headers=WRITE, json={
                "user_id": "village-one", "password": PASSWORD,
                "village_name": "Kaveri East", "display_name": "Meera S", "location": "Ward 3",
            })
            self.assertEqual(r1.status_code, 201, r1.text)
            self.assertEqual(r1.json()["user"]["role"], "village")
            self.assertEqual(r1.json()["user"]["status"], "pending")

            r2 = anon.post("/api/v1/register/village", headers=WRITE, json={
                "user_id": "village-two", "password": PASSWORD,
                "village_name": "Riverbend", "display_name": "Arun K",
            })
            self.assertEqual(r2.status_code, 201)

            # Duplicate ID rejected.
            self.assertEqual(anon.post("/api/v1/register/village", headers=WRITE, json={
                "user_id": "village-one", "password": PASSWORD, "village_name": "Dup",
            }).status_code, 409)

            # Pending login returns 403 only with right password; wrong password returns 401.
            self.assertEqual(self.login(anon, "village-one", "wrong-password-123").status_code, 401)
            self.assertEqual(self.login(anon, "village-one").status_code, 403)

        with TestClient(self.app, base_url=ORIGIN) as admin:
            self.assertEqual(self.login(admin, "admin").status_code, 200)
            pending = admin.get("/api/v1/admin/registrations?status=pending").json()["registrations"]
            self.assertEqual({u["id"] for u in pending}, {"village-one", "village-two"})

            # Reject requires reason.
            self.assertEqual(admin.post("/api/v1/admin/registrations/village-two/review", headers=WRITE,
                                        json={"decision": "reject"}).status_code, 422)
            self.assertEqual(admin.post("/api/v1/admin/registrations/village-two/review", headers=WRITE,
                                        json={"decision": "reject", "reason": "Unverified location"}).status_code, 200)
            self.assertEqual(admin.post("/api/v1/admin/registrations/village-one/review", headers=WRITE,
                                        json={"decision": "approve", "reason": "Verified gram panchayat"}).status_code, 200)

            # Admin creates operator account.
            op_res = admin.post("/api/v1/admin/operators", headers=WRITE, json={
                "user_id": "op-north", "password": PASSWORD, "display_name": "North Lab Tech",
            })
            self.assertEqual(op_res.status_code, 201)
            self.assertEqual(op_res.json()["role"], "operator")

            # Village account cannot be assigned to a screening job.
            j = admin.post("/api/v1/admin/jobs", headers=WRITE, json={"name": "Role Check Job"}).json()
            self.assertEqual(admin.post("/api/v1/admin/assignments", headers=WRITE,
                                        json={"job_id": j["id"], "user_id": "village-one"}).status_code, 422)

            # Admin cannot disable self.
            self.assertEqual(admin.patch("/api/v1/admin/users/admin", headers=WRITE,
                                         json={"status": "disabled"}).status_code, 409)

        with TestClient(self.app, base_url=ORIGIN) as rej:
            self.assertEqual(self.login(rej, "village-two").status_code, 403)

        with TestClient(self.app, base_url=ORIGIN) as op:
            self.assertEqual(self.login(op, "op-north").status_code, 200)
            self.assertEqual(op.get("/api/v1/session").status_code, 200)
            # Admin disables operator -> session immediately invalidated!
            with TestClient(self.app, base_url=ORIGIN) as admin2:
                self.login(admin2, "admin")
                self.assertEqual(admin2.patch("/api/v1/admin/users/op-north", headers=WRITE,
                                              json={"status": "disabled"}).status_code, 200)
            self.assertEqual(op.get("/api/v1/session").status_code, 401)
            self.assertEqual(self.login(op, "op-north").status_code, 403)

    def test_complaints_job_workflow_published_summary_and_operator_requests(self):
        with TestClient(self.app, base_url=ORIGIN) as admin:
            self.login(admin, "admin")
            for uid, vname in (("v-alpha", "Alpha Village"), ("v-beta", "Beta Village")):
                self.store.add_user(uid, PASSWORD, "village", "active", village_name=vname)
            self.store.add_user("op-one", PASSWORD, "operator", "active", display_name="Operator One")
            self.store.add_user("op-two", PASSWORD, "operator", "active", display_name="Operator Two")

        # Village Alpha submits two complaints; Village Beta cannot see them.
        with TestClient(self.app, base_url=ORIGIN) as va:
            self.login(va, "v-alpha")
            # Strict RBAC: village blocked from admin, operator, screening, jobs, evaluation.
            for path in ("/api/v1/admin/overview", "/api/v1/operator/jobs", "/api/v1/jobs", "/api/v1/evaluation/metrics"):
                self.assertEqual(va.get(path).status_code, 403)
            self.assertEqual(va.post("/api/v1/screen", headers=WRITE, json=self.sample).status_code, 403)

            c1 = va.post("/api/v1/village/complaints", headers=WRITE, json={
                "location_details": "East handpump near school",
                "affected_area": "35 households",
                "description": "Cloudy brownish tap water after heavy rainfall.",
                "observations": "Strong metallic odor reported in morning.",
                "submission_date": "2026-12-23",
            })
            self.assertEqual(c1.status_code, 201, c1.text)
            cid1 = c1.json()["id"]
            self.assertTrue(cid1.startswith("CMP-"))
            self.assertIsNone(c1.json()["published_summary"])

            c2 = va.post("/api/v1/village/complaints", headers=WRITE, json={
                "location_details": "South lane borewell",
                "affected_area": "10 households",
                "description": "Duplicate entry for testing rejection.",
            }).json()
            cid2 = c2["id"]

        with TestClient(self.app, base_url=ORIGIN) as vb:
            self.login(vb, "v-beta")
            self.assertEqual(vb.get("/api/v1/village/complaints").json()["complaints"], [])
            self.assertEqual(vb.get(f"/api/v1/village/complaints/{cid1}").status_code, 404)

        # Admin approves cid1, rejects cid2, creates BLANK job linked to cid1 assigned to op-one.
        with TestClient(self.app, base_url=ORIGIN) as admin:
            self.login(admin, "admin")
            self.assertEqual(admin.post(f"/api/v1/admin/complaints/{cid2}/review", headers=WRITE,
                                        json={"decision": "reject", "reason": "Duplicate report"}).status_code, 200)
            self.assertEqual(admin.post(f"/api/v1/admin/complaints/{cid2}/create-job", headers=WRITE,
                                        json={}).status_code, 409)
            self.assertEqual(admin.post(f"/api/v1/admin/complaints/{cid1}/review", headers=WRITE,
                                        json={"decision": "approve", "reason": "Field verification authorized"}).status_code, 200)
            created = admin.post(f"/api/v1/admin/complaints/{cid1}/create-job", headers=WRITE,
                                 json={"name": "Alpha School Handpump", "operator_user_id": "op-one"})
            self.assertEqual(created.status_code, 201, created.text)
            job = created.json()["job"]
            self.assertFalse(job["is_demo"])
            self.assertEqual(job["sample_count"], 0)
            self.assertEqual(created.json()["complaint"]["status"], "assigned")

        # Operator One sees job + complaint context, screens a sample, raises a request.
        with TestClient(self.app, base_url=ORIGIN) as op1:
            self.login(op1, "op-one")
            my_jobs = op1.get("/api/v1/operator/jobs").json()["jobs"]
            self.assertEqual(len(my_jobs), 1)
            self.assertEqual(my_jobs[0]["complaint"]["id"], cid1)
            hdr = {**WRITE, "X-Jalrakshak-Job": job["id"]}
            self.assertEqual(op1.post("/api/v1/screen", headers=hdr, json=self.sample).status_code, 200)

            req = op1.post("/api/v1/operator/requests", headers=hdr, json={
                "category": "additional_lab_testing",
                "title": "Confirm microbiology at accredited lab",
                "details": "Screening anomaly flagged; request E. coli and nitrate lab confirmation.",
            })
            self.assertEqual(req.status_code, 201, req.text)
            rid = req.json()["id"]
            self.assertEqual(req.json()["status"], "open")

        # Operator Two is NOT assigned -> cannot access job or raise request.
        with TestClient(self.app, base_url=ORIGIN) as op2:
            self.login(op2, "op-two")
            self.assertEqual(op2.post("/api/v1/operator/requests",
                                      headers={**WRITE, "X-Jalrakshak-Job": job["id"]},
                                      json={"category": "other", "title": "Nope", "details": "Unauthorized attempt"}).status_code, 403)

        # Before admin review/publish, Village Alpha still sees NO raw ML scores or unpublished summary.
        with TestClient(self.app, base_url=ORIGIN) as va:
            self.login(va, "v-alpha")
            detail_before = va.get(f"/api/v1/village/complaints/{cid1}").json()
            self.assertIsNone(detail_before["published_summary"])
            self.assertIsNone(detail_before["job_id"])

        # Admin responds to operator request AND publishes reviewed summary.
        with TestClient(self.app, base_url=ORIGIN) as admin:
            self.login(admin, "admin")
            resp = admin.post(f"/api/v1/admin/operator-requests/{rid}/respond", headers=WRITE,
                              json={"status": "approved", "response": "Approved; district lab notified."})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json()["status"], "approved")

            pub = admin.post(f"/api/v1/admin/jobs/{job['id']}/publish-summary", headers=WRITE, json={
                "summary_text": "Initial screening completed. Follow-up accredited laboratory testing is scheduled.",
                "publish": True,
            })
            self.assertEqual(pub.status_code, 200)
            self.assertTrue(pub.json()["summary_published"])

            ov = admin.get("/api/v1/admin/overview").json()
            self.assertEqual(ov["operational_jobs"], 1)
            self.assertEqual(ov["operational_samples"], 1)
            self.assertGreaterEqual(ov["demo_samples"], 2)

        # Village Alpha now receives ONLY the admin-reviewed summary + mandatory limitation.
        with TestClient(self.app, base_url=ORIGIN) as va:
            self.login(va, "v-alpha")
            detail_after = va.get(f"/api/v1/village/complaints/{cid1}").json()
            self.assertEqual(detail_after["status"], "summary_published")
            self.assertIn("Initial screening completed", detail_after["published_summary"]["text"])
            self.assertIn("cannot certify drinking water", detail_after["published_summary"]["limitation"])

    def test_cors_allows_muse_port_8081_only(self):
        with TestClient(self.app, base_url=ORIGIN) as client:
            preflight = client.options("/api/v1/login", headers={
                "Origin": "http://localhost:8081",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type,X-Jalrakshak-Request",
            })
            self.assertEqual(preflight.status_code, 200)
            self.assertEqual(preflight.headers.get("access-control-allow-origin"), "http://localhost:8081")
            self.assertEqual(preflight.headers.get("access-control-allow-credentials"), "true")

            unauth = client.get("/api/v1/session", headers={"Origin": "http://127.0.0.1:8081"})
            self.assertEqual(unauth.status_code, 401)
            self.assertEqual(unauth.headers.get("access-control-allow-origin"), "http://127.0.0.1:8081")

            blocked = client.options("/api/v1/login", headers={
                "Origin": "https://evil.example",
                "Access-Control-Request-Method": "POST",
            })
            self.assertNotIn("access-control-allow-origin", blocked.headers)

    def test_legacy_sqlite_migration_preserves_existing_data(self):
        legacy_path = Path(self.temp.name) / "legacy.sqlite"
        conn = sqlite3.connect(legacy_path)
        conn.executescript("""
            CREATE TABLE users (
                id TEXT PRIMARY KEY, salt BLOB NOT NULL, password BLOB NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('admin','operator'))
            );
            CREATE TABLE sessions (digest BLOB PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), expires INTEGER NOT NULL);
            CREATE TABLE jobs (id TEXT PRIMARY KEY, name TEXT NOT NULL);
            CREATE TABLE assignments (job TEXT NOT NULL REFERENCES jobs(id), user_id TEXT NOT NULL REFERENCES users(id), PRIMARY KEY (job,user_id));
            CREATE TABLE samples (id INTEGER PRIMARY KEY, job TEXT NOT NULL REFERENCES jobs(id), user_id TEXT NOT NULL REFERENCES users(id), raw TEXT NOT NULL, display_id TEXT, result TEXT NOT NULL, created INTEGER NOT NULL);
            CREATE TABLE analyst_history (id INTEGER PRIMARY KEY, job TEXT NOT NULL REFERENCES jobs(id), user_id TEXT NOT NULL REFERENCES users(id), question TEXT, result TEXT NOT NULL, created INTEGER NOT NULL);
            INSERT INTO users VALUES ('legacy-admin', X'00000000000000000000000000000000', X'0000000000000000000000000000000000000000000000000000000000000000', 'admin');
            INSERT INTO jobs VALUES ('legacy-job-00000000000001', 'Existing Legit Job');
            INSERT INTO assignments VALUES ('legacy-job-00000000000001', 'legacy-admin');
        """)
        conn.commit()
        conn.close()

        migrated = Store(legacy_path)
        migrated.initialize()
        job = migrated.job("legacy-job-00000000000001", "legacy-admin")
        self.assertIsNotNone(job)
        self.assertEqual(job["name"], "Existing Legit Job")
        self.assertFalse(job["is_demo"])
        self.assertIsNotNone(migrated.job(DEMO_JOB_ID, "legacy-admin"))
        # Village role now accepted after migration.
        created_v = migrated.add_user("new-village", PASSWORD, "village", "pending", village_name="New Village")
        self.assertEqual(created_v["role"], "village")


if __name__ == "__main__":
    unittest.main()
