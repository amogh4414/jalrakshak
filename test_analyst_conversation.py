"""Conversational Analyst regression tests with genuine CSV model inference."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from jalrakshak.public_app import create_public_app
from jalrakshak.training import REPORTS
from jalrakshak.workspace import Store
from test_platform import ORIGIN, PASSWORD, WRITE


class AnalystConversationTests(unittest.TestCase):
    def test_general_csv_context_and_saved_sample_isolation(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(
            os.environ, {"GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""}
        ):
            path = Path(folder) / "chat.sqlite"
            store = Store(path)
            store.initialize()
            for name, role in (("admin", "admin"), ("operator", "operator"), ("outside", "operator")):
                store.add_user(name, PASSWORD, role)
            with TestClient(create_public_app(path), base_url=ORIGIN) as client:
                def login(user):
                    reply = client.post("/api/v1/mobile/login", headers=WRITE,
                                        json={"user_id": user, "password": PASSWORD})
                    self.assertEqual(reply.status_code, 200, reply.text)
                    return {**WRITE, "Authorization": "Bearer " + reply.json()["access_token"]}

                admin, operator, outside = (login(name) for name in ("admin", "operator", "outside"))
                job = client.post("/api/v1/admin/jobs", headers=admin, json={"name": "CSV investigation"}).json()["id"]
                assignment = {"job_id": job, "user_id": "operator"}
                self.assertEqual(client.post("/api/v1/admin/assignments", headers=admin, json=assignment).status_code, 204)
                route = "/api/v1/analyst"
                for question, section in (("Hi", "greeting"), ("What can you do?", "capabilities"),
                                          ("Compare the four ML models.", "models"),
                                          ("Tell me about water quality.", "water_quality")):
                    response = client.post(route, headers=operator, json={"mode": "question", "question": question})
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertIn(section, {item["id"] for item in response.json()["sections"]})
                    self.assertEqual(response.json()["sample_ids"], [])
                scoped = {**operator, "X-Jalrakshak-Job": job}
                empty = client.post(route, headers=scoped, json={"mode": "investigation"}).json()
                self.assertEqual(empty["sections"][0]["id"], "no_screened_samples")
                upload = client.post("/api/v1/screen-csv/upload", headers=scoped, files={
                    "file": ("samples.csv", (REPORTS / "demo_samples.csv").read_bytes())
                })
                self.assertEqual(upload.status_code, 200, upload.text)
                row = upload.json()["rows"][0]
                self.assertTrue(all(row["result"][name]["status"] == "ok"
                                    for name in ("regression", "classification", "anomaly", "cluster")))
                conversation = (
                    "Explain my screening results.", "Why were these samples flagged?",
                    "What should the operator do next?", "Summarize this investigation for the administrator.",
                    "Analyse my investigation and tell me what to do next",
                )
                for index, question in enumerate(conversation):
                    # Admin is assigned as creator. Alternate sessions to stay within the existing rate limit.
                    headers = scoped if index < 3 else {**admin, "X-Jalrakshak-Job": job}
                    response = client.post(route, headers=headers, json={"mode": "question", "question": question})
                    self.assertEqual(response.status_code, 200, response.text)
                    body = response.json()
                    self.assertGreaterEqual(len(body["sample_ids"]), 2)
                    self.assertEqual(body["fallback_reason"], "gemini_not_configured")
                    self.assertTrue({"batch", "followup", "admin_review"} <= {item["id"] for item in body["sections"]})
                sample = {"mode": "sample", "sample_id": row["sample_id"]}
                self.assertEqual(client.post(route, headers={**outside, "X-Jalrakshak-Job": job},
                                             json=sample).status_code, 403)
                fetched = client.post(route, headers={**admin, "X-Jalrakshak-Job": job}, json=sample)
                self.assertEqual(fetched.status_code, 200, fetched.text)
                self.assertEqual(fetched.json()["sample_ids"], [row["sample_id"]])
                self.assertEqual(client.post(route, headers={**admin, "X-Jalrakshak-Job": job},
                                             json={**sample, "sample_id": "unknown"}).status_code, 404)
