"""Verify the retained models on the fixed holdout and persist training-only context."""
import json

import joblib
import pandas as pd

from .member1_regression import metrics as regression_metrics
from .member2_screening import class_zero_scores, metrics as classification_metrics
from .phase3_validate import OUTPUT, cluster_metrics
from .schema import FEATURES, LIMITATION, PH_FEATURES
from .training import ARTIFACTS, DATA, REPORTS, digest, load_partitions, write_json


def main():
    validation = json.loads((OUTPUT / "validation.json").read_text(encoding="utf-8"))
    if any(validation[name]["selected"] != "incumbent" for name in ("classification", "regression")):
        raise RuntimeError("This finalizer verifies retained artifacts only.")
    if validation["split_id"] != digest(DATA / "cleaned.csv"):
        raise RuntimeError("Frozen split differs from validation.")
    models, metadata = {}, {}
    for name, checksum in validation["incumbent_hashes"].items():
        path = ARTIFACTS / f"{name}.joblib"
        manifest = ARTIFACTS / f"{name}.json"
        metadata[name] = json.loads(manifest.read_text(encoding="utf-8"))
        if digest(path) != checksum or metadata[name]["split_id"] != validation["split_id"]:
            raise RuntimeError(f"Frozen model or split differs for {name}.")
        models[name] = joblib.load(path)

    train, _, test = load_partitions()
    features = list(FEATURES)
    observed = train[features]
    quantiles = observed.quantile([0.25, 0.50, 0.75])
    reference = {
        feature: {"q1": float(quantiles.at[0.25, feature]), "median": float(quantiles.at[0.5, feature]),
                  "q3": float(quantiles.at[0.75, feature]), "n_observed": int(observed[feature].count())}
        for feature in features
    }
    if metadata["classification"]["threshold"] != validation["classification"]["selected_threshold"]:
        raise RuntimeError("Production threshold differs from the frozen policy.")
    test_x = test[features]
    scores = class_zero_scores(models["classification"], test_x)
    anomaly_scores = -models["anomaly"].score_samples(test_x)
    classifier_flag = scores >= metadata["classification"]["threshold"]
    anomaly_flag = anomaly_scores >= metadata["anomaly"]["cutoff"]
    disagreement = test[["row_id", "Potability"]].assign(
        classification_score=scores, anomaly_score=anomaly_scores,
        classification_flag=classifier_flag, anomaly_flag=anomaly_flag)
    # Reconcile the whole holdout, including the two previously published sample IDs.
    baseline = pd.read_csv(REPORTS / "heldout_disagreements.csv")
    observed_disagreement = disagreement.loc[classifier_flag != anomaly_flag]
    if set(observed_disagreement.row_id) != set(baseline.row_id):
        raise RuntimeError("Retained artifacts no longer reproduce the published disagreement set.")

    measured = test.dropna(subset=["ph"])
    predicted_ph = models["regression"].predict(measured[list(PH_FEATURES)])
    cluster = models["cluster"]
    clusters = cluster_metrics(cluster[:-1].transform(test_x), cluster.predict(test_x))
    evidence = {
        "limitation": LIMITATION, "split_id": validation["split_id"],
        "model_hashes_verified": validation["incumbent_hashes"],
        "evaluation_protocol": "Retained configurations only. Phase 2 previously reported this holdout; "
                               "Phase 3 selected configurations using training and validation.",
        "classification": classification_metrics(test.Potability, scores, metadata["classification"]["threshold"]),
        "regression": regression_metrics(measured.ph, predicted_ph), "cluster": clusters,
        "anomaly": {"n": len(test), "flagged": int(anomaly_flag.sum()),
                    "classification_without_anomaly": int((classifier_flag & ~anomaly_flag).sum()),
                    "anomaly_without_classification": int((~classifier_flag & anomaly_flag).sum())},
        "unchanged_disagreement_ids": len(observed_disagreement),
        "demo_cases": observed_disagreement[observed_disagreement.row_id.isin(
            ["WQ-0047", "WQ-0113"])].to_dict(orient="records"),
    }
    write_json(OUTPUT / "holdout.json", evidence)
    write_json(ARTIFACTS / "anomaly.json", {**metadata["anomaly"], "deviation_reference": reference})


if __name__ == "__main__":
    main()
