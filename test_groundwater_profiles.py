"""Check the CGWB source cohorts, score reproduction, API isolation and reports."""
import json
import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np
from fastapi.testclient import TestClient
from sklearn.metrics import silhouette_score

from jalrakshak.groundwater_profiles import DEFAULT_DIR, PANELS, load_groundwater, partitions
from jalrakshak.member4_api import create_app
from jalrakshak.missing_measurements import INSUFFICIENT
from jalrakshak.public_app import create_public_app
from jalrakshak.regional_profile import load_regional, regional_profile
from jalrakshak.training import ARTIFACTS, load_partitions
from jalrakshak.workspace import Store
from test_mvp import request_for
from test_platform import ORIGIN, PASSWORD, WRITE

QUERY = "?missing_policy=validated&groundwater_profile=karnataka"
SCREEN = "/api/v1/screen"
VALUES = {"Conductivity": 1690, "Hardness": 379, "Sulfate": 100}  # CGWB 2022-23, serial 10


class GroundwaterTests(unittest.TestCase):
    def test_forward_district_scores_and_preprocessing(self):
        early, late, audit = load_groundwater()
        self.assertEqual((len(early), len(late)), (818, 1220))
        self.assertEqual({q["serial"] for q in audit["quarantined"]}, {438, 535, 897, 902})
        self.assertNotIn("Potability", early)
        self.assertEqual(late.loc[late.serial == 10, list(VALUES)].iloc[0].to_dict(), VALUES)
        evaluation = json.loads((DEFAULT_DIR / "evaluation.json").read_text(encoding="utf-8"))
        self.assertEqual(audit, evaluation["source"])
        for panel, fields in PANELS.items():
            held = []
            values = []
            in_range = []
            for i, (train, val, test) in enumerate(partitions(early, late)):
                self.assertTrue(set(train.district).isdisjoint(val.district))
                self.assertTrue(set(test.district).isdisjoint(set(train.district) | set(val.district)))
                self.assertLess(train.campaign.max(), test.campaign.min())
                held.extend(test.serial)
                model = joblib.load(DEFAULT_DIR / panel / f"k2-fold-{i}.joblib")
                np.testing.assert_allclose(model["scale"].mean_, train[fields].mean())
                labels = model.predict(test[fields])
                score = silhouette_score(model[:-1].transform(test[fields]), labels)
                values.append((score, len(test)))
                inside = (test[fields].ge(train[fields].min()) & test[fields].le(train[fields].max())).all(axis=1)
                score = silhouette_score(model[:-1].transform(test.loc[inside, fields]), labels[inside])
                in_range.append((score, int(inside.sum())))
            self.assertEqual(sorted(held), sorted(late.serial))
            summary = evaluation["panels"][panel]["summary"]
            weighted = sum(s * n for s, n in values) / len(late)
            self.assertAlmostEqual(weighted, summary["cgwb_k2"]["weighted_silhouette"])
            self.assertGreater(weighted, summary["original_only"]["weighted_silhouette"])
            n_inside = sum(n for _, n in in_range)
            audited = summary["cgwb_k2"]["in_range"]
            self.assertEqual(n_inside, audited["scored_rows"])
            self.assertAlmostEqual(sum(s * n for s, n in in_range) / n_inside, audited["weighted_silhouette"])
        model, meta = load_regional(ARTIFACTS)
        np.testing.assert_allclose(model["scale"].mean_, early[list(VALUES)].mean())
        self.assertEqual(meta["evaluation"], evaluation["panels"]["mineralization"]["summary"]["cgwb_k2"])

    def test_opt_in_preserves_screening(self):
        with TestClient(create_app()) as client:
            sample = request_for(load_partitions()[1].dropna().iloc[0])
            for row in [sample, VALUES]:
                baseline = client.post(SCREEN + "?missing_policy=validated", json=row).json()
                compared = client.post(SCREEN + QUERY, json=row).json()
                result = compared.pop("groundwater_profile")
                self.assertEqual(baseline, compared)
                self.assertEqual(result["status"], "ok")
                self.assertEqual(result["measured"], {key: row[key] for key in VALUES})
            self.assertEqual(baseline["summary"]["action"], INSUFFICIENT)
            self.assertEqual(baseline["classification"]["status"], "unavailable")
            self.assertNotIn("groundwater_profile", client.post(SCREEN, json=sample).json())
            self.assertEqual(client.post(SCREEN + "?groundwater_profile=unknown", json=sample).status_code, 422)
            for row in [{**VALUES, "Sulfate": None}, {**VALUES, "Hardness": 3000}]:
                result = client.post(SCREEN + QUERY, json=row).json()["groundwater_profile"]
                self.assertEqual(result["status"], "unavailable")
                self.assertNotIn("label", result)
            self.assertEqual(regional_profile(None, VALUES)["status"], "unavailable")

    def test_csv_and_upload(self):
        body = "Conductivity,Hardness,Sulfate\n1690,379,100\n1690,379,\n"
        with TestClient(create_app()) as client:
            expected = client.post(SCREEN + QUERY, json=VALUES).json()["groundwater_profile"]
            for response in [
                client.post(SCREEN + "-csv" + QUERY, content=body, headers={"Content-Type": "text/csv"}),
                client.post(SCREEN + "-csv/upload" + QUERY, files={"file": ("samples.csv", body, "text/csv")}),
            ]:
                self.assertEqual(response.status_code, 200, response.text)
                a, b = response.json()["rows"]
                self.assertEqual(a["result"]["groundwater_profile"], expected)
                self.assertEqual(b["result"]["groundwater_profile"]["status"], "unavailable")
                self.assertIsNone(b["measurements"]["Sulfate"])

    def test_regional_result_is_job_scoped_and_snapshotted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "isolated.sqlite"
            store = Store(path)
            store.initialize()
            for role in ("admin", "operator"):
                store.add_user(role, PASSWORD, role)
            with TestClient(create_public_app(path), base_url=ORIGIN) as client:
                self.assertEqual(client.post(SCREEN + QUERY, headers=WRITE, json=VALUES).status_code, 401)
                client.post("/api/v1/login", headers=WRITE, json={"user_id": "admin", "password": PASSWORD})
                metrics = client.get("/api/v1/evaluation/metrics").json()
                self.assertEqual(metrics["groundwater_profile"]["scored_rows"], 1220)
                self.assertNotEqual(metrics["metrics"]["cluster"], metrics["groundwater_profile"]["weighted_silhouette"])
                job = client.post("/api/v1/admin/jobs", headers=WRITE, json={"name": "Regional audit"}).json()["id"]
                login = client.post("/api/v1/mobile/login", headers=WRITE,
                                    json={"user_id": "operator", "password": PASSWORD}).json()
                headers = {**WRITE, "X-Jalrakshak-Job": job, "Authorization": "Bearer " + login["access_token"]}
                self.assertEqual(client.post(SCREEN + QUERY, headers=headers, json=VALUES).status_code, 403)
                client.post("/api/v1/admin/assignments", headers=WRITE, json={"user_id": "operator", "job_id": job})
                result = client.post(SCREEN + QUERY, headers=headers, json=VALUES)
                self.assertEqual(result.status_code, 200, result.text)
                draft = client.post("/api/v1/operator/report", headers=headers, json={"location": "Karnataka"})
                self.assertEqual(draft.status_code, 200, draft.text)
                saved = draft.json()["evidence"]["samples"][0]["screening"]
                self.assertEqual(saved["groundwater_profile"], result.json()["groundwater_profile"])
                self.assertEqual(saved["summary"]["action"], INSUFFICIENT)
