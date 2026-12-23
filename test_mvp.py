"""Verify the frozen split, train-only preprocessing and saved API output parity."""
import csv
import io
import json
import logging
import math
import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import joblib
import pandas as pd
from fastapi.testclient import TestClient
from sklearn.pipeline import Pipeline

from jalrakshak import member4_api
from jalrakshak.member4_api import app, create_app
from jalrakshak.schema import FEATURES, LIMITATION, PH_FEATURES
from jalrakshak.training import ARTIFACTS, DATA, REPORTS, digest, load_partitions


def request_for(row):
    return {"sample_id": row.row_id, **{key: float(row[key]) if pd.notna(row[key]) else None for key in FEATURES}}


class MVPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train, cls.validation, cls.test = load_partitions()
        cls.sample = request_for(cls.test.dropna(subset=list(FEATURES)).iloc[0])

    def test_dataset_and_partitions(self):
        audit = json.loads((REPORTS / "dataset_audit.json").read_text(encoding="utf-8"))
        self.assertEqual(audit["sha256"], digest(DATA / "water_potability.csv"))
        combined = pd.concat((self.train, self.validation, self.test))
        self.assertFalse(combined.duplicated(subset=list(FEATURES)).any())
        self.assertTrue(combined.row_id.is_unique)
        self.assertEqual(len(combined), audit["clean_rows"])
        self.assertSetEqual(set(combined.split), {"train", "validation", "test"})

    def test_training_only_transformers(self):
        for component in ("regression", "classification", "anomaly", "cluster"):
            with self.subTest(component=component):
                model = joblib.load(ARTIFACTS / f"{component}.joblib")
                meta = json.loads((ARTIFACTS / f"{component}.json").read_text(encoding="utf-8"))
                self.assertEqual(meta["split_id"], digest(DATA / "cleaned.csv"))
                regression = component == "regression"
                clean = self.train.dropna(subset=["ph"]) if regression else self.train
                columns = list(PH_FEATURES if regression else FEATURES)
                self.assertEqual(list(model.feature_names_in_), columns)
                for fit_value, train_median in zip(model["impute"].statistics_, clean[columns].median()):
                    self.assertAlmostEqual(fit_value, train_median)
                if "scale" in model.named_steps:
                    imputed = model["impute"].transform(clean[columns])
                    for fit_value, train_mean in zip(model["scale"].mean_, imputed.mean(axis=0)):
                        self.assertAlmostEqual(fit_value, train_mean, places=7)

    def test_screening_api_against_saved_predictions(self):
        regression = pd.read_csv(REPORTS / "regression_predictions.csv").set_index("row_id")
        regression_report = json.loads((REPORTS / "regression.json").read_text(encoding="utf-8"))
        models = pd.read_csv(REPORTS / "screening_predictions.csv").set_index("row_id")
        clusters = pd.read_csv(REPORTS / "cluster_predictions.csv").set_index("row_id")
        disagreements = pd.read_csv(REPORTS / "heldout_disagreements.csv", float_precision="round_trip")
        self.assertSetEqual(set(disagreements.row_id), set(models.index[models.classification_flag != models.anomaly_flag]))
        self.assertTrue(set(disagreements.row_id).issubset(self.test.row_id))
        eligible = disagreements.dropna(subset=list(FEATURES))
        first_each = eligible.groupby("anomaly_flag").head(1)
        fixtures = [self.sample] + [request_for(row) for _, row in first_each.iterrows()]
        with TestClient(app) as client:
            self.assertEqual(client.get("/health").json()["status"], "ready")
            self.assertIn("cannot certify drinking water", client.get("/").text)
            for sample in fixtures:
                row_id = sample["sample_id"]
                response = client.post("/api/v1/screen", json=sample)
                self.assertEqual(response.status_code, 200, response.text)
                result = response.json()
                expected = models.loc[row_id]
                self.assertEqual(result["status"], "complete")
                self.assertEqual(result["summary"]["limitation"], LIMITATION)
                self.assertAlmostEqual(result["regression"]["estimate"], regression.loc[row_id, regression_report["selected"]])
                self.assertAlmostEqual(result["classification"]["score"], expected.classification_score)
                self.assertEqual(result["classification"]["dataset_label"], int(expected.predicted_dataset_label))
                self.assertAlmostEqual(result["anomaly"]["score"], expected.anomaly_score)
                self.assertEqual(result["anomaly"]["flag"], bool(expected.anomaly_flag))
                self.assertEqual(result["cluster"]["id"], int(clusters.loc[row_id, "cluster_id"]))
                self.assertTrue(result["cluster"]["comparisons"])

    def test_input_validation_and_missing_ph(self):
        with TestClient(app) as client:
            result = client.post("/api/v1/screen", json={**self.sample, "ph": None}).json()
            self.assertIsNone(result["regression"]["residual"])
            self.assertTrue(math.isfinite(result["regression"]["estimate"]))
            changed = client.post("/api/v1/screen", json={**self.sample, "ph": 7.0}).json()
            self.assertEqual(result["regression"]["estimate"], changed["regression"]["estimate"])
            self.assertTrue(result["summary"]["data_quality_flags"])
            for invalid in ({"ph": "7"}, {"ph": -1}, {"ph": 15}, {"Sulfate": -1},
                            {"ph": True}, {"ph": None, "Sulfate": None}, {"Potability": 1}, {"Hardness": None}):
                response = client.post("/api/v1/screen", json={**self.sample, **invalid})
                self.assertEqual(response.status_code, 422)
                self.assertIn("field", response.json()["detail"][0])
            self.assertEqual(client.post("/api/v1/screen", content="{").status_code, 422)
            self.assertEqual(client.post("/api/v1/screen", json=[]).status_code, 422)
            raw = json.dumps({**self.sample, "ph": float("nan")})
            self.assertEqual(client.post("/api/v1/screen", content=raw).status_code, 422)

    def test_comparison_pipelines_are_reusable(self):
        expected = {
            "regression": {"median", "ridge", "random_forest"},
            "classification": {"prior", "logistic", "random_forest"},
            "cluster": {2, 3, 4, 5, 6},
        }
        for component, names in expected.items():
            report = json.loads((REPORTS / f"{component}.json").read_text(encoding="utf-8"))
            selected = report.get("selected", report.get("selected_k"))
            for name in names - {selected}:
                with self.subTest(component=component, model=name):
                    model = joblib.load(ARTIFACTS / "comparators" / f"{component}-{name}.joblib")
                    columns = list(PH_FEATURES if component == "regression" else FEATURES)
                    prediction = model.predict(self.test[columns].iloc[:2])
                    self.assertEqual(len(prediction), 2)

    def test_degraded_artifacts(self):
        logging.disable(logging.CRITICAL)
        try:
            with tempfile.TemporaryDirectory(dir=REPORTS) as folder:
                directory = Path(folder)
                with TestClient(create_app(directory)) as client:
                    self.assertEqual(client.get("/health").json()["status"], "unavailable")
                    self.assertEqual(client.post("/api/v1/screen", json=self.sample).status_code, 503)
                for suffix in ("joblib", "json"):
                    name = f"regression.{suffix}"
                    shutil.copyfile(ARTIFACTS / name, directory / name)
                with TestClient(create_app(directory)) as client:
                    self.assertEqual(client.get("/health").json()["status"], "partial")
                    result = client.post("/api/v1/screen", json=self.sample).json()
                    self.assertEqual(result["regression"]["status"], "ok")
                    self.assertEqual(result["cluster"]["status"], "unavailable")
                    self.assertEqual(result["status"], "partial")
        finally:
            logging.disable(logging.NOTSET)

    def test_batch_csv_keeps_good_rows_and_explains_errors(self):
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=["sample_id", *FEATURES])
        writer.writeheader()
        quoted_sample = {**self.sample, "sample_id": "field, one"}
        writer.writerow(quoted_sample)
        writer.writerow({**self.sample, "ph": "invalid"})
        with TestClient(app) as client:
            single = client.post("/api/v1/screen", json=quoted_sample).json()
            response = client.post("/api/v1/screen-csv", content=buffer.getvalue(),
                                   headers={"Content-Type": "text/csv"})
            self.assertEqual(response.status_code, 200, response.text)
            first, second = response.json()["rows"]
            self.assertEqual(first["result"], single)
            self.assertEqual(first["sample_id"], quoted_sample["sample_id"])
            self.assertEqual(first["measurements"], {key: self.sample[key] for key in FEATURES})
            self.assertEqual(second["record"], 2)
            self.assertIsNone(second["result"])
            self.assertIsNone(second["measurements"])
            self.assertEqual(second["errors"][0]["field"], "ph")
            self.assertEqual(client.post("/api/v1/screen-csv", content="bad").status_code, 415)
            for status_code, content in ((422, "unknown\n42"), (413, "x" * (256 * 1024 + 1))):
                with self.subTest(status_code=status_code):
                    response = client.post("/api/v1/screen-csv", content=content,
                                           headers={"Content-Type": "text/csv"})
                    self.assertEqual(response.status_code, status_code)

    def test_phase3_anomaly_explanation_matches_training_reference(self):
        rows = self.test.set_index("row_id", drop=False)
        features = list(FEATURES)
        quartiles = self.train[features].quantile([0.25, 0.5, 0.75])
        flagged = request_for(rows.loc["WQ-0113"])
        with TestClient(app) as client:
            response = client.post("/api/v1/screen", json=flagged)
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertTrue(result["anomaly"]["flag"])
            self.assertEqual(result["classification"]["dataset_label"], 1)
            deviations = result["anomaly"]["deviations"]
            self.assertEqual(len(deviations), 3)
            offsets = {}
            for feature in features:
                q1, median, q3 = quartiles[feature]
                offsets[feature] = (flagged[feature] - median) / (q3 - q1)
            top = sorted(features, key=lambda key: abs(offsets[key]), reverse=True)[:3]
            self.assertEqual([entry["feature"] for entry in deviations], top)
            for entry in deviations:
                feature = entry["feature"]
                self.assertEqual(entry["observed"], flagged[feature])
                self.assertAlmostEqual(entry["training_median"], quartiles.at[0.5, feature])
                self.assertAlmostEqual(entry["offset_in_iqrs"], offsets[feature])
            opposite = client.post("/api/v1/screen", json=request_for(rows.loc["WQ-0047"])).json()
            self.assertEqual(opposite["classification"]["dataset_label"], 0)
            self.assertFalse(opposite["anomaly"]["flag"])
            self.assertEqual(opposite["anomaly"]["deviations"], [])
            self.assertEqual(client.get("/validation_profiles.png").headers["content-type"], "image/png")

    def test_concurrent_requests_reuse_one_startup_bundle_without_fitting(self):
        parallel = 8
        ready = Barrier(parallel)
        lan_app = create_app()

        def infer(index):
            ready.wait(timeout=10)
            return client.post("/api/v1/screen", json={**self.sample, "sample_id": f"client-{index}"})

        with patch.object(member4_api, "load_models", wraps=member4_api.load_models) as load:
            with patch.object(Pipeline, "fit", side_effect=AssertionError("Inference attempted to fit")) as fit:
                with TestClient(lan_app) as client:
                    models = {name: value[0] for name, value in lan_app.state.models.items()}
                    self.assertEqual(len(models), 4)
                    with ThreadPoolExecutor(max_workers=parallel) as pool:
                        responses = list(pool.map(infer, range(parallel)))
                    for index, response in enumerate(responses):
                        self.assertEqual(response.status_code, 200, response.text)
                        self.assertEqual(response.json()["sample_id"], f"client-{index}")
                        self.assertEqual(response.json()["status"], "complete")
                    for name, model in models.items():
                        self.assertIs(lan_app.state.models[name][0], model)
                load.assert_called_once_with(ARTIFACTS)
                fit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
