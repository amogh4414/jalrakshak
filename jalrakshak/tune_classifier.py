"""Tune the dataset-label classifier and write a side-by-side v1 artifact bundle."""
import argparse
import json
from pathlib import Path
import shutil
from time import perf_counter

import joblib
import numpy as np
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.discriminant_analysis import QuadraticDiscriminantAnalysis
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import auc, average_precision_score, brier_score_loss, precision_recall_curve
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold
from sklearn.preprocessing import PolynomialFeatures
from sklearn.svm import SVC

from .member2_screening import REVIEW_BUDGET, class_zero_scores, metrics, review_cutoff
from .schema import FEATURES, LIMITATION
from .training import ARTIFACTS, DATA, SEED, digest, load_partitions, pipeline, write_json

FOLDS = 5
MIN_RECALL_GAIN = 0.01
MAX_PRECISION_LOSS = 0.02


def search_spaces():
    weights = [None, "balanced", {0: 1.25, 1: 1.0}]
    tree = {"impute__add_indicator": [False, True], "model__n_estimators": [96, 144, 200],
            "model__min_samples_leaf": [3, 5, 8, 12], "model__max_depth": [8, 12, None],
            "model__max_features": ["sqrt", 0.7, 1.0], "model__class_weight": weights}
    linear = pipeline(LogisticRegression(max_iter=1000), scale=True)
    linear.steps.insert(2, ("interactions", "passthrough"))
    return {
        "logistic": (linear, {
            "impute__add_indicator": [False, True], "model__C": [0.003, 0.01, 0.03, 0.1, 0.3, 1.0],
            "model__class_weight": weights,
            "interactions": ["passthrough", PolynomialFeatures(2, include_bias=False)],
        }),
        "rbf_svm": (pipeline(SVC(cache_size=96), scale=True), {
            "impute__add_indicator": [False, True], "model__C": [0.25, 1, 3, 10, 30],
            "model__gamma": ["scale", 0.015, 0.04, 0.08, 0.15], "model__class_weight": weights,
        }),
        "quadratic_discriminant": (pipeline(QuadraticDiscriminantAnalysis(), scale=True), {
            "model__reg_param": [0.001, 0.01, 0.03, 0.1, 0.18, 0.25, 0.4, 0.6],
        }),
        "random_forest": (pipeline(RandomForestClassifier(random_state=SEED, n_jobs=1)), tree),
        "extra_trees": (pipeline(ExtraTreesClassifier(random_state=SEED, n_jobs=1)), tree),
        "hist_gradient_boosting": (pipeline(HistGradientBoostingClassifier(
            random_state=SEED, early_stopping=False)), {
            "impute": ["passthrough", "default"],
            "model__learning_rate": [0.025, 0.05, 0.075, 0.1],
            "model__max_iter": [70, 110, 150], "model__max_leaf_nodes": [7, 15, 23],
            "model__min_samples_leaf": [12, 20, 32], "model__l2_regularization": [0, 0.1, 1.0, 5.0],
            "model__class_weight": weights,
        }),
    }


def class_zero_ap(model, features, labels):
    scores = (class_zero_scores(model, features) if hasattr(model, "predict_proba")
              else -model.decision_function(features))
    return average_precision_score(labels == 0, scores)


def serial_params(parameters):
    return {key: value.get_params(deep=False) if hasattr(value, "get_params") else value
            for key, value in parameters.items()}


def evaluate(model, frame, cutoff):
    scores = class_zero_scores(model, frame[list(FEATURES)])
    precision, recall, _ = precision_recall_curve(frame.Potability == 0, scores)
    return {**metrics(frame.Potability, scores, cutoff), "pr_auc_class_0": auc(recall, precision),
            "brier_score_class_0": brier_score_loss(frame.Potability == 0, scores)}


def profile(model, frame):
    rows = [frame.iloc[[index]][list(FEATURES)] for index in range(min(60, len(frame)))]
    model.predict_proba(rows[0])
    timings = []
    for row in rows:
        started = perf_counter()
        model.predict_proba(row)
        timings.append((perf_counter() - started) * 1000)
    return {"n": len(rows), "single_row_p50_ms": float(np.median(timings)),
            "single_row_p95_ms": float(np.quantile(timings, 0.95))}


def ranking(candidate):
    return candidate["per_class"]["0"]["recall"], candidate["average_precision_class_0"]


def clears_validation_gate(candidate, incumbent):
    return (candidate["per_class"]["0"]["recall"] >= incumbent["per_class"]["0"]["recall"] + MIN_RECALL_GAIN
            and candidate["per_class"]["0"]["precision"] >= incumbent["per_class"]["0"]["precision"] - MAX_PRECISION_LOSS
            and candidate["average_precision_class_0"] >= incumbent["average_precision_class_0"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=16, help="Random combinations per algorithm (default 16)")
    parser.add_argument("--jobs", type=int, default=2, help="Parallel CV jobs (default 2)")
    parser.add_argument("--output", type=Path, default=ARTIFACTS / "tuned-classifier", help="New artifact directory")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or args.iterations < 1 or args.jobs < 1:
        parser.error("Use a new output directory, at least one iteration, and at least one worker.")

    train, validation, test = load_partitions()
    split_id = digest(DATA / "cleaned.csv")
    manifest = json.loads((ARTIFACTS / "classification.json").read_text(encoding="utf-8"))
    if manifest["split_id"] != split_id or manifest["sklearn_version"] != sklearn.__version__:
        raise ValueError("The incumbent and training data must use the same frozen split and sklearn version.")
    incumbent = joblib.load(ARTIFACTS / "classification.joblib")
    if "model__n_jobs" in incumbent.get_params():
        incumbent.set_params(model__n_jobs=1)
    baseline_validation = evaluate(incumbent, validation, manifest["threshold"])
    cv = StratifiedKFold(n_splits=FOLDS, shuffle=True, random_state=SEED)
    fitted, cutoffs, validation_by_model, tuning, uncalibrated = {}, {}, {}, {}, {}
    started = perf_counter()
    for name, (estimator, parameters) in search_spaces().items():
        if name == "hist_gradient_boosting":
            parameters["impute"] = ["passthrough", estimator.named_steps["impute"]]
        search = RandomizedSearchCV(
            estimator, parameters, n_iter=min(args.iterations, 8) if name == "quadratic_discriminant" else args.iterations,
            scoring=class_zero_ap, cv=cv, n_jobs=args.jobs, random_state=SEED, error_score="raise",
            return_train_score=True,
        )
        search.fit(train[list(FEATURES)], train.Potability)
        raw_model = search.best_estimator_
        model = CalibratedClassifierCV(raw_model, method="sigmoid", cv=cv, ensemble=False, n_jobs=args.jobs)
        model.fit(train[list(FEATURES)], train.Potability)
        if hasattr(raw_model, "predict_proba"):
            raw_scores = class_zero_scores(raw_model, validation[list(FEATURES)])
            uncalibrated[name] = brier_score_loss(validation.Potability == 0, raw_scores)
        scores = class_zero_scores(model, validation[list(FEATURES)])
        cutoff = review_cutoff(scores)
        fitted[name], cutoffs[name] = model, cutoff
        validation_by_model[name] = evaluate(model, validation, cutoff)
        tuning[name] = {
            "iterations": len(search.cv_results_["params"]),
            "parameters": serial_params(search.best_params_),
            "cv_average_precision_class_0": float(search.best_score_),
            "cv_std": float(search.cv_results_["std_test_score"][search.best_index_]),
            "mean_train_average_precision_class_0": float(search.cv_results_["mean_train_score"][search.best_index_]),
        }
        print(f"{name}: CV AP {search.best_score_:.4f}; validation recall/AP {ranking(validation_by_model[name])}",
              flush=True)

    eligible = [name for name, candidate in validation_by_model.items() if clears_validation_gate(candidate, baseline_validation)]
    finalists = eligible or list(fitted)
    selected = max(finalists, key=lambda name: (*ranking(validation_by_model[name]),
                                                 tuning[name]["cv_average_precision_class_0"]))
    # The candidate and cutoff are fixed before any holdout scoring.
    candidate = fitted[selected]
    cutoff = cutoffs[selected]
    before, after = evaluate(incumbent, test, manifest["threshold"]), evaluate(candidate, test, cutoff)
    test_missing = test[list(FEATURES)].isna().sum(axis=1)
    subgroups = {}
    for label, mask in (("all_observed", test_missing == 0), ("one_missing", test_missing == 1),
                        ("api_supported_inputs", test_missing <= 1)):
        if test.loc[mask, "Potability"].nunique() == 2:
            subgroups[label] = {"incumbent": evaluate(incumbent, test.loc[mask], manifest["threshold"]),
                                "optimized": evaluate(candidate, test.loc[mask], cutoff)}
    before_latency, after_latency = profile(incumbent, validation), profile(candidate, validation)
    output.mkdir(parents=True, exist_ok=False)
    for component in ("regression", "anomaly", "cluster"):
        for suffix in (".joblib", ".json"):
            shutil.copyfile(ARTIFACTS / f"{component}{suffix}", output / f"{component}{suffix}")
    optimized_file = output / "classification.joblib"
    joblib.dump(candidate, optimized_file, compress=3)
    write_json(output / "classification.json", {
        **manifest, "selected": selected, "threshold": cutoff, "tuning": tuning[selected],
    })
    write_json(output / "classification_evaluation.json", {
        "limitation": LIMITATION, "selected": selected, "validation_review_budget": REVIEW_BUDGET,
        "thresholds": {selected: cutoff}, "validation": {selected: validation_by_model[selected]},
        "test": {selected: after},
    })
    report = {
        "limitation": LIMITATION, "split_id": split_id, "seed": SEED, "cv_folds": FOLDS,
        "cv_objective": "average precision for dataset class 0",
        "calibration": {"method": "sigmoid", "folds": FOLDS, "ensemble": False,
                        "validation_brier_before": uncalibrated},
        "validation_selection": "highest class-0 recall at fixed validation flag cap; AP breaks ties",
        "validation_gate": {"recall_gain_at_least": MIN_RECALL_GAIN, "precision_loss_at_most": MAX_PRECISION_LOSS,
                            "average_precision_must_not_decline": True},
        "passed_validation_gate": bool(eligible), "holdout_previously_used_in_project": True,
        "selected": selected, "selected_threshold": cutoff, "incumbent_threshold": manifest["threshold"],
        "tuning": tuning, "validation_incumbent": baseline_validation, "validation_candidates": validation_by_model,
        "test_incumbent": before, "test_optimized": after, "test_subgroups": subgroups,
        "inference_latency": {"incumbent": before_latency, "optimized": after_latency},
        "artifact_bytes": {"incumbent": (ARTIFACTS / "classification.joblib").stat().st_size,
                           "optimized": optimized_file.stat().st_size},
        "elapsed_seconds": perf_counter() - started,
    }
    write_json(output / "comparison.json", report)
    print(f"Saved {selected} candidate to {output}; validation gate passed: {bool(eligible)}", flush=True)


if __name__ == "__main__":
    main()
