"""Local HTTPS-origin tests. No Dev Tunnel is opened by this suite."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from jalrakshak.public_app import COOKIE, create_public_app
from jalrakshak.training import REPORTS
from jalrakshak.workspace import Store
from test_mvp import request_for

WRITE = {"X-Jalrakshak-Request": "1"}
ORIGIN = "https://jalrakshak.test"
PASSWORD = "temporary-fixture-only-42"


class PublicTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "test.sqlite"
        self.store = Store(self.path)
        self.store.initialize()
        for user in ("admin", "alice", "brian"):
            self.store.add_user(user, PASSWORD, "admin" if user == "admin" else "operator")
        self.app = create_public_app(self.path)
        row = pd.read_csv(REPORTS / "demo_samples.csv", float_precision="round_trip").iloc[0]
        self.sample = request_for(row.rename({"sample_id": "row_id"}))

    def login(self, client, user):
        response = client.post("/api/v1/login", json={"user_id": user, "password": PASSWORD}, headers=WRITE)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("Secure", response.headers["set-cookie"])
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=strict", response.headers["set-cookie"])
        return response.cookies.get(COOKIE)

    def test_no_session_csrf_logout_and_limits(self):
        with TestClient(self.app, base_url=ORIGIN) as client:
            self.assertEqual(client.get("/").status_code, 200)
            for path in ("/health", "/api/v1/jobs/history", "/api/v1/jobs/export", "/evaluation_snapshot.json"):
                self.assertEqual(client.get(path).status_code, 401)
            for path in ("screen", "screen-csv", "analyst", "admin/jobs"):
                self.assertEqual(client.post("/api/v1/" + path, headers=WRITE).status_code, 401)
            self.assertEqual(client.post("/api/v1/login", json={"user_id":"alice","password":PASSWORD}).status_code, 403)
            for _ in range(5):
                response = client.post("/api/v1/login", headers=WRITE,
                                       json={"user_id": "unknown", "password": "wrong"})
                self.assertEqual(response.status_code, 401)
            self.assertEqual(client.post("/api/v1/login", headers=WRITE,
                                         json={"user_id":"unknown","password":"wrong"}).status_code, 429)
            token = self.login(client, "alice")
            self.assertNotIn(PASSWORD.encode(), self.path.read_bytes())
            self.assertNotIn(token.encode(), self.path.read_bytes())
            self.assertEqual(client.post("/api/v1/logout", headers=WRITE).status_code, 204)
            self.assertIsNone(self.store.identity(token))
            self.assertEqual(client.get("/api/v1/session").status_code, 401)

    def test_role_job_isolation_persistence_and_existing_result_analyst(self):
        with TestClient(self.app, base_url=ORIGIN) as admin:
            self.login(admin, "admin")
            jobs = [admin.post("/api/v1/admin/jobs", headers=WRITE, json={"name": name}).json()["id"]
                    for name in ("North", "South")]
            self.assertNotEqual(*jobs)
            self.assertTrue(all(len(job) >= 24 for job in jobs))
            for job, user in zip(jobs, ("alice", "brian")):
                self.assertEqual(admin.post("/api/v1/admin/assignments", headers=WRITE,
                                            json={"job_id":job,"user_id":user}).status_code, 204)
            with TestClient(self.app, base_url=ORIGIN) as operator:
                self.login(operator, "alice")
                own = {**WRITE, "X-Jalrakshak-Job": jobs[0]}
                foreign = {**WRITE, "X-Jalrakshak-Job": jobs[1]}
                bad = {**WRITE, "X-Jalrakshak-Job": "unknown"}
                self.assertEqual(operator.post("/api/v1/admin/jobs", headers=own, json={"name":"Denied"}).status_code, 403)
                for denied in (foreign, bad, WRITE):
                    for path in ("jobs/current", "jobs/history", "jobs/export"):
                        self.assertEqual(operator.get("/api/v1/" + path, headers=denied).status_code, 403)
                    for path in ("screen", "screen-csv", "analyst"):
                        self.assertEqual(operator.post("/api/v1/" + path, headers=denied).status_code, 403)
                analyst = {"mode":"sample", "sample":self.sample, "use_gemini":False}
                self.assertEqual(operator.post("/api/v1/analyst", headers=own, json=analyst).status_code, 409)
                with ThreadPoolExecutor(max_workers=5) as pool:
                    results = list(pool.map(lambda _: operator.post("/api/v1/screen", headers=own, json=self.sample), range(5)))
                self.assertTrue(all(result.status_code == 200 for result in results))
                with patch.object(self.app.state.models["regression"][0], "predict",
                                  side_effect=AssertionError("Analyst reran inference")):
                    self.assertEqual(operator.post("/api/v1/analyst", headers=own, json=analyst).status_code, 200)
                csv = (REPORTS / "demo_samples.csv").read_bytes()
                self.assertEqual(operator.post("/api/v1/screen-csv", headers={**own, "Content-Type":"text/csv"},
                                               content=csv).status_code, 200)
                report = operator.get("/api/v1/jobs/export", headers=own).json()
                self.assertEqual(len(report["samples"]), 7)
                self.assertEqual(len(report["analyst"]), 1)
                self.assertEqual(report["job"]["id"], jobs[0])
                self.assertNotIn(jobs[1], json.dumps(report))
                for _ in range(6):
                    self.assertEqual(operator.post("/api/v1/analyst", headers=own, json={}).status_code, 422)
                self.assertEqual(operator.post("/api/v1/analyst", headers=own, json=analyst).status_code, 429)
            with TestClient(self.app, base_url=ORIGIN) as other:
                self.login(other, "brian")
                self.assertEqual(other.get("/api/v1/jobs/history", headers=foreign).json()["samples"], [])
                self.assertEqual(other.get("/api/v1/jobs/export", headers=own).status_code, 403)
                self.assertEqual(other.post("/api/v1/analyst", headers=foreign, json=analyst).status_code, 409)
