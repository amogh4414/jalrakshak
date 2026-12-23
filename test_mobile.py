"""Shared browser/native state, permissions, token lifecycle and multipart inference."""
import secrets
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from jalrakshak.public_app import create_public_app
from jalrakshak.training import REPORTS
from jalrakshak.workspace import Store, token_digest


class MobileTests(unittest.TestCase):
    def test_native_and_browser_share_authorized_workflows(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mobile.sqlite"
            store = Store(path)
            store.initialize()
            password = secrets.token_urlsafe(18)
            for name, role in [("admin", "admin"), ("village-b", "village"),
                               *[(f"operator-{i}", "operator") for i in range(5)]]:
                store.add_user(name, password, role)
            common = {"X-Jalrakshak-Request": "1"}
            with TestClient(create_public_app(path), base_url="https://mobile.example") as client:
                def post(route, data, headers=common):
                    return client.post("/api/v1/" + route, headers=headers, json=data)

                def mobile(user):
                    response = post("mobile/login", {"user_id": user, "password": password})
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertNotIn("set-cookie", response.headers)
                    session = response.json()
                    self.assertEqual(session["expires_in"], 28800)
                    return {**common, "Authorization": "Bearer " + session["access_token"]}

                registration = {"user_id": "village-a", "password": password, "village_name": "North ward"}
                self.assertEqual(post("register/village", registration).status_code, 201)
                self.assertEqual(post("mobile/login", {"user_id":"village-a","password":password}).status_code, 403)
                self.assertEqual(post("login", {"user_id":"admin","password":password}).status_code, 200)
                self.assertEqual(post("admin/registrations/village-a/review", {"decision":"approve"}).status_code, 200)
                village = mobile("village-a")
                other = mobile("village-b")
                complaint = post("village/complaints", {"location_details":"School street", "affected_area":"North",
                                 "description":"Residents reported cloudy water at the local tap."}, village)
                self.assertEqual(complaint.status_code, 201, complaint.text)
                cid = complaint.json()["id"]
                self.assertEqual(client.get(f"/api/v1/village/complaints/{cid}", headers=other).status_code, 404)
                self.assertEqual(client.get(f"/api/v1/admin/complaints/{cid}").status_code, 200)
                self.assertEqual(post(f"admin/complaints/{cid}/review", {"decision":"approve"}).status_code, 200)
                linked = post(f"admin/complaints/{cid}/create-job", {"operator_user_id":"operator-0"})
                self.assertEqual(linked.status_code, 201, linked.text)
                job = linked.json()["job"]["id"]
                scoped = {"X-Jalrakshak-Job": job}
                self.assertEqual(client.get("/api/v1/jobs/summary", headers=scoped).json()["sample_count"], 0)
                users = [mobile(f"operator-{i}") for i in range(5)]
                csv_bytes = (REPORTS / "demo_samples.csv").read_bytes()
                for denied in (village, users[1], {**users[0], "X-Jalrakshak-Job": "missing"}):
                    self.assertEqual(client.post("/api/v1/screen-csv/upload", headers={**scoped, **denied},
                                                 files={"file": ("demo.csv", csv_bytes)}).status_code, 403)
                uploaded = client.post("/api/v1/screen-csv/upload", headers={**users[0], **scoped},
                                       files={"file": ("demo.csv", csv_bytes)})
                self.assertEqual(uploaded.status_code, 200, uploaded.text)
                row = uploaded.json()["rows"][0]
                sample = {**row["measurements"], "sample_id": row["sample_id"]}
                self.assertTrue(all(row["result"][name]["status"] == "ok"
                                    for name in ("regression", "classification", "anomaly", "cluster")))
                self.assertEqual(post("analyst", {"mode":"sample","sample":sample,"use_gemini":False},
                                      {**users[0], **scoped}).status_code, 200)
                self.assertTrue(client.get("/api/v1/jobs/history", headers=scoped).json()["analyst"])
                for i in range(1,5):
                    self.assertEqual(post("admin/assignments", {"job_id":job,"user_id":f"operator-{i}"}).status_code, 204)
                with ThreadPoolExecutor(max_workers=5) as pool:
                    results = list(pool.map(lambda headers: post("screen", sample, {**headers, **scoped}), users))
                self.assertTrue(all(result.status_code == 200 for result in results))
                self.assertEqual(client.get("/api/v1/jobs/summary", headers=scoped).json()["sample_count"], 7)
                self.assertEqual(post(f"admin/jobs/{job}/publish-summary",
                                      {"summary_text":"Confirm the reported change through laboratory screening."}).status_code, 200)
                self.assertTrue(client.get(f"/api/v1/village/complaints/{cid}", headers=village).json()["published_summary"])
                self.assertEqual(client.get("/api/v1/openapi.json", headers=users[0]).status_code, 200)
                self.assertEqual(post("logout", {}, users[0]).status_code, 204)
                self.assertEqual(client.get("/api/v1/session", headers=users[0]).status_code, 401)
                with store.db() as conn:
                    conn.execute("UPDATE sessions SET expires=0 WHERE digest=?",
                                 (token_digest(users[1]["Authorization"].split()[1]),))
                self.assertEqual(client.get("/api/v1/session", headers=users[1]).status_code, 401)
                self.assertEqual(client.patch("/api/v1/admin/users/operator-2", headers=common,
                                              json={"status":"disabled"}).status_code, 200)
                self.assertEqual(client.get("/api/v1/session", headers=users[2]).status_code, 401)
                self.assertEqual(client.get("/api/v1/session").json()["role"], "admin")
