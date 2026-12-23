"""Exercise missing-measurement policy without changing production data."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from jalrakshak.member4_api import create_app, load_models, screen
from jalrakshak.missing_measurements import INSUFFICIENT, pattern_key
from jalrakshak.public_app import create_public_app
from jalrakshak.schema import FEATURES
from jalrakshak.training import ARTIFACTS, load_partitions
from jalrakshak.workspace import Store
from test_platform import ORIGIN, PASSWORD, WRITE


class MissingScreeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        row = load_partitions()[1].dropna(subset=list(FEATURES)).iloc[0]
        cls.sample = {field: float(row[field]) for field in FEATURES}
        cls.sample["sample_id"] = "unmeasured"

    def test_abstention_and_csv_share_provenance(self):
        with TestClient(create_app()) as client:
            route = "/api/v1/screen?missing_policy=validated"
            measured = client.post(route, json=self.sample).json()
            self.assertEqual(measured["measurement_evidence"]["status"], "measured")
            self.assertEqual(measured["classification"]["status"], "ok")
            missing = {**self.sample, "ph": None, "Conductivity": None}
            result = client.post(route, json=missing).json()
            self.assertEqual(result["summary"]["action"], INSUFFICIENT)
            self.assertEqual(result["classification"]["status"], "unavailable")
            self.assertEqual(result["anomaly"]["status"], "unavailable")
            self.assertEqual(result["measurement_evidence"]["unavailable"], ["ph", "Conductivity"])
            self.assertNotIn("ph", result["measurement_evidence"]["measured"])
            self.assertEqual(client.post("/api/v1/screen", json=missing).status_code, 422)
            csv = client.post("/api/v1/screen-csv?missing_policy=validated",
                              content="sample_id,Hardness\nshort,190\n", headers={"Content-Type": "text/csv"})
            self.assertEqual(csv.status_code, 200, csv.text)
            self.assertEqual(csv.json()["rows"][0]["result"]["summary"]["action"], INSUFFICIENT)

    def test_approved_pattern_fills_only_model_input(self):
        models = load_models(ARTIFACTS)
        measured = dict(self.sample)
        measured.pop("sample_id")
        fields = ["ph", "Conductivity"]
        raw = {**measured, **dict.fromkeys(fields)}
        estimators = {}
        for target in fields:
            def predict(row, field=target):
                other = next(item for item in fields if item != field)
                self.assertTrue(row[other].isna().all())
                return [measured[field]]
            estimators[target] = SimpleNamespace(predict=predict)
        manifest = {
            "coverage": 0.9, "approved": {pattern_key(fields): {"ph": 0.5, "Conductivity": 20}},
            "training_ranges": models["classification"][1]["training_ranges"],
        }
        expected = screen(models, "sample", measured, [])
        result = screen(models, "sample", raw, fields, (estimators, manifest))
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["measurement_evidence"]["status"], "estimated")
        self.assertEqual(result["measurement_evidence"]["estimated"]["ph"]["lower"], measured["ph"] - 0.5)
        self.assertEqual(result["classification"]["score"], expected["classification"]["score"])
        self.assertEqual(result["anomaly"]["score"], expected["anomaly"]["score"])
        self.assertEqual(result["summary"]["priority"], "verify_measurements")
        self.assertIsNone(raw["ph"])
        self.assertIsNone(result["regression"]["observed"])

    def test_report_snapshot_preserves_unmeasured_values(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.sqlite"
            store = Store(path)
            store.initialize()
            store.add_user("admin", PASSWORD, "admin")
            store.add_user("operator", PASSWORD, "operator")
            app = create_public_app(path)
            with TestClient(app, base_url=ORIGIN) as client:
                self.assertEqual(client.post("/api/v1/login", headers=WRITE,
                                             json={"user_id": "admin", "password": PASSWORD}).status_code, 200)
                job = client.post("/api/v1/admin/jobs", headers=WRITE, json={"name": "Missing audit"}).json()["id"]
                self.assertEqual(client.post("/api/v1/admin/assignments", headers=WRITE,
                                             json={"user_id": "operator", "job_id": job}).status_code, 204)
                login = client.post("/api/v1/mobile/login", headers=WRITE,
                                    json={"user_id": "operator", "password": PASSWORD}).json()
                team = {**WRITE, "X-Jalrakshak-Job": job, "Authorization": "Bearer " + login["access_token"]}
                row = client.post("/api/v1/screen?missing_policy=validated", headers=team,
                                  json={**self.sample, "ph": None, "Sulfate": None})
                self.assertEqual(row.status_code, 200, row.text)
                created = client.post("/api/v1/operator/report", headers=team, json={"location": "Local fixture"})
                self.assertEqual(created.status_code, 200, created.text)
                snapshot = created.json()["evidence"]["samples"][0]
                self.assertIsNone(snapshot["measurements"]["ph"])
                self.assertIsNone(snapshot["measurements"]["Sulfate"])
                self.assertEqual(snapshot["screening"]["measurement_evidence"]["message"], INSUFFICIENT)
