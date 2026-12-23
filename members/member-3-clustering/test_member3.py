"""Focused verification tests for Member 3 data, clustering, and EDA modules."""
import json
import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from jalrakshak import member3_data, member3_eda
from jalrakshak.schema import FEATURES, LIMITATION, NULLABLE
from jalrakshak.training import ARTIFACTS, DATA, REPORTS, digest, load_partitions


class Member3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train, cls.val, cls.test = load_partitions()
        cls.manifest = json.loads((ARTIFACTS / "cluster.json").read_text(encoding="utf-8"))
        cls.cluster_model = joblib.load(ARTIFACTS / "cluster.joblib")
        cls.cluster_eval = json.loads((REPORTS / "cluster.json").read_text(encoding="utf-8"))
        cls.eda_report = json.loads((REPORTS / "member3_eda.json").read_text(encoding="utf-8"))

    def test_frozen_split_matches_manifest_and_audit(self):
        audit = json.loads((REPORTS / "dataset_audit.json").read_text(encoding="utf-8"))
        actual_split_id = digest(DATA / "cleaned.csv")
        self.assertEqual(actual_split_id, audit["split_sha256"])
        self.assertEqual(actual_split_id, self.manifest["split_id"])
        self.assertEqual(len(self.train), 1965)
        self.assertEqual(len(self.val), 655)
        self.assertEqual(len(self.test), 656)
        # Ensure no row_id or exact feature vector overlaps across splits
        combined = pd.concat([self.train, self.val, self.test], ignore_index=True)
        self.assertTrue(combined.row_id.is_unique)
        self.assertFalse(combined.duplicated(subset=list(FEATURES)).any())

    def test_member3_data_rejects_invalid_inputs(self):
        valid = pd.DataFrame(
            [
                {**{f: 5.0 for f in FEATURES}, "Potability": 0},
                {**{f: 6.0 for f in FEATURES}, "Potability": 1},
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            bad_col = Path(tmp) / "bad_col.csv"
            valid.drop(columns=["Turbidity"]).to_csv(bad_col, index=False)
            with self.assertRaises(ValueError):
                member3_data.prepare(bad_col, "unit-test")

            bad_ph = valid.copy()
            bad_ph.loc[0, "ph"] = 15.0
            bad_ph_path = Path(tmp) / "bad_ph.csv"
            bad_ph.to_csv(bad_ph_path, index=False)
            with self.assertRaises(ValueError):
                member3_data.prepare(bad_ph_path, "unit-test")

            bad_neg = valid.copy()
            bad_neg.loc[0, "Sulfate"] = -1.0
            bad_neg_path = Path(tmp) / "bad_neg.csv"
            bad_neg.to_csv(bad_neg_path, index=False)
            with self.assertRaises(ValueError):
                member3_data.prepare(bad_neg_path, "unit-test")

    def test_cluster_pipeline_is_unsupervised_and_train_only(self):
        cols = list(FEATURES)
        self.assertNotIn("Potability", cols)
        self.assertNotIn("row_id", cols)
        self.assertEqual(list(self.cluster_model.feature_names_in_), cols)
        self.assertEqual(self.manifest["component"], "cluster")
        self.assertEqual(self.manifest["version"], "1")
        self.assertEqual(self.manifest["limitation"], LIMITATION)

        # Verify imputer medians and scaler means match train only
        for fitted_med, train_med in zip(self.cluster_model["impute"].statistics_, self.train[cols].median()):
            self.assertAlmostEqual(fitted_med, train_med, places=10)
        imputed_train = self.cluster_model["impute"].transform(self.train[cols])
        for fitted_mean, train_mean in zip(self.cluster_model["scale"].mean_, imputed_train.mean(axis=0)):
            self.assertAlmostEqual(fitted_mean, train_mean, places=7)

    def test_cluster_manifest_and_profiles_contract(self):
        k = self.manifest["selected_k"]
        self.assertEqual(k, self.cluster_eval["selected_k"])
        self.assertEqual(set(self.manifest["profiles"].keys()), {str(i) for i in range(k)})
        for cid, profile in self.manifest["profiles"].items():
            self.assertIn("label", profile)
            self.assertIn("medians", profile)
            self.assertEqual(len(profile["salient_features"]), 3)
            self.assertTrue(set(profile["salient_features"]).issubset(set(FEATURES)))
            # Labels must stay descriptive and never claim drinking-water safety
            self.assertNotIn("safe", profile["label"].lower())
            self.assertNotIn("potable", profile["label"].lower())

        # Handles missing nullable field at inference time without error
        sample = self.val.iloc[[0]][list(FEATURES)].copy()
        sample.iloc[0, list(FEATURES).index("Sulfate")] = np.nan
        pred = int(self.cluster_model.predict(sample)[0])
        self.assertIn(pred, range(k))

    def test_cluster_predictions_csv_matches_model(self):
        preds = pd.read_csv(REPORTS / "cluster_predictions.csv")
        self.assertEqual(list(preds.columns), ["row_id", "cluster_id"])
        self.assertEqual(len(preds), len(self.test))
        expected = self.cluster_model.predict(self.test[list(FEATURES)])
        merged = self.test[["row_id"]].assign(expected=expected).merge(preds, on="row_id", how="inner")
        self.assertEqual(len(merged), len(self.test))
        self.assertTrue((merged["expected"] == merged["cluster_id"]).all())

    def test_member3_eda_report_integrity(self):
        self.assertEqual(self.eda_report["limitation"], LIMITATION)
        self.assertTrue(self.eda_report["split_integrity"]["matches_dataset_audit"])
        self.assertEqual(
            set(self.eda_report["missingness"]["train_missingness_by_label"].keys()),
            NULLABLE,
        )
        self.assertEqual(
            set(self.eda_report["clustering_diagnostics"]["k_sweep_validation"].keys()),
            {"2", "3", "4", "5", "6"},
        )
        # Verify report contains aggregate summaries only (no row_id leakage)
        serialized = json.dumps(self.eda_report)
        self.assertNotIn("WQ-0001", serialized)
        self.assertNotIn("WQ-0047", serialized)
        self.assertNotIn("WQ-0113", serialized)


if __name__ == "__main__":
    unittest.main()
