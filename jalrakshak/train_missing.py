"""Train and gate missing-measurement regressors on masked frozen samples."""
import argparse
from itertools import combinations
from pathlib import Path
import math

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold, RandomizedSearchCV, train_test_split
from sklearn.preprocessing import PolynomialFeatures

from .member1_regression import metrics
from .schema import FEATURES, LIMITATION
from .training import ARTIFACTS, DATA, SEED, digest, load_partitions, pipeline, write_json

COVERAGE = 0.90
MIN_CASES = 100
MIN_MAE_GAIN = 0.10
MAX_INTERVAL_IQR = 2.0
MAX_MISSING = 2


def key_for(fields):
    return ",".join(field for field in FEATURES if field in fields)


def predictors(target):
    return [field for field in FEATURES if field != target]


def physical(values, target):
    return np.clip(values, 0, 14 if target == "ph" else np.inf)


def masked(frame, target, missing):
    x = frame[predictors(target)].copy()
    for field in missing:
        if field != target:
            x[field] = np.nan
    return x


def masked_cv_mae(estimator, x, y):
    base = np.abs(estimator.predict(x) - y).mean()
    extra_missing = x.copy()
    # Distribute artificial outages across columns without duplicating validation rows.
    for index, field in enumerate(x.columns):
        rows = np.arange(index, len(x), len(x.columns))
        extra_missing.iloc[rows, extra_missing.columns.get_loc(field)] = np.nan
    return -float((base + np.abs(estimator.predict(extra_missing) - y).mean()) / 2)


def fit_target(train, target, workers):
    frame = train.dropna(subset=[target])
    squared = pipeline(Ridge(), scale=True)
    squared.steps.insert(2, ("interactions", PolynomialFeatures(2, include_bias=False)))
    spaces = {
        "ridge": (pipeline(Ridge(), scale=True), {"model__alpha": [0.1, 1, 10, 50, 150, 500]}),
        "quadratic_ridge": (squared, {"model__alpha": [1, 10, 30, 100, 300, 1000]}),
        "extra_trees": (pipeline(ExtraTreesRegressor(n_estimators=60, n_jobs=1, random_state=SEED)), {
            "model__min_samples_leaf": [8, 18, 35], "model__max_depth": [5, 9, None], "model__max_features": [0.7, 1.0],
        }),
        "hist_gradient_boosting": (pipeline(HistGradientBoostingRegressor(
            random_state=SEED, early_stopping=False)), {
            "model__learning_rate": [0.03, 0.06, 0.1], "model__max_iter": [40, 70, 110],
            "model__max_leaf_nodes": [5, 9, 15], "model__min_samples_leaf": [15, 30, 50],
        }),
    }
    cv = KFold(5, shuffle=True, random_state=SEED)
    comparison, models = {}, {}
    for label, (model, params) in spaces.items():
        search = RandomizedSearchCV(model, params, n_iter=6, cv=cv, n_jobs=workers, random_state=SEED,
                                    scoring=masked_cv_mae, error_score="raise")
        search.fit(frame[predictors(target)], frame[target])
        models[label] = search.best_estimator_
        comparison[label] = {"cv_masked_mae": -float(search.best_score_), "parameters": search.best_params_}
    selected = min(comparison, key=lambda label: comparison[label]["cv_masked_mae"])
    return models[selected], {"selected": selected, "train_observed": len(frame), "comparisons": comparison}


def compare(frame, model, target, missing, median, radius=None):
    observed = frame[target].to_numpy()
    predicted = physical(model.predict(masked(frame, target, missing)), target)
    base = metrics(observed, np.full(len(observed), median))
    candidate = metrics(observed, predicted)
    result = {"median": base, "model": candidate,
              "relative_mae_gain": 1 - candidate["mae"] / base["mae"] if base["mae"] else 0.0}
    if radius is not None:
        result["interval_coverage"] = float((np.abs(observed - predicted) <= radius).mean())
    return result


def validate_patterns(train, validation, test, models):
    calibration, gate = train_test_split(validation.dropna(subset=list(FEATURES)), test_size=0.5, random_state=SEED)
    complete_test = test.dropna(subset=list(FEATURES))
    patterns = {}
    for size in range(1, MAX_MISSING + 1):
        for missing in combinations(FEATURES, size):
            details = {}
            for target in missing:
                model = models[target]
                median = float(train[target].median())
                iqr = float(train[target].quantile(0.75) - train[target].quantile(0.25))
                residuals = np.abs(calibration[target].to_numpy()
                                   - physical(model.predict(masked(calibration, target, missing)), target))
                index = min(len(residuals), math.ceil((len(residuals) + 1) * COVERAGE)) - 1
                radius = float(np.sort(residuals)[index])
                val = compare(gate, model, target, missing, median, radius)
                passed_validation = (min(len(calibration), len(gate)) >= MIN_CASES and iqr > 0
                                     and 2 * radius <= MAX_INTERVAL_IQR * iqr
                                     and val["relative_mae_gain"] >= MIN_MAE_GAIN
                                     and val["interval_coverage"] >= COVERAGE - 0.05)
                # Independently test the frozen prediction rule and predeclared validation gate.
                holdout = compare(complete_test, model, target, missing, median, radius)
                passed_holdout = (len(complete_test) >= MIN_CASES and holdout["relative_mae_gain"] >= MIN_MAE_GAIN
                                  and holdout["interval_coverage"] >= COVERAGE - 0.05)
                details[target] = {"calibration_n": len(calibration), "interval_radius": radius, "training_iqr": iqr,
                                   "validation": val, "test": holdout, "passed_validation": passed_validation,
                                   "passed_holdout": passed_holdout}
            patterns[key_for(missing)] = {"targets": details,
                                          "approved": all(row["passed_validation"] and row["passed_holdout"]
                                                          for row in details.values())}
    return patterns


def downstream(models, patterns, test):
    """Document holdout sensitivity to research fills without using it to fit or tune."""
    from .member2_screening import class_zero_scores, metrics as class_metrics

    complete = test.dropna(subset=list(FEATURES))
    x = complete[list(FEATURES)]
    classifier = joblib.load(ARTIFACTS / "classification.joblib")
    anomaly = joblib.load(ARTIFACTS / "anomaly.joblib")
    import json
    thresholds = {
        component: json.loads((ARTIFACTS / f"{component}.json").read_text(encoding="utf-8"))
        for component in ("classification", "anomaly")
    }
    cutoff = thresholds["classification"]["threshold"]
    anomaly_cutoff = thresholds["anomaly"]["cutoff"]
    actual_scores = class_zero_scores(classifier, x)
    actual_flags = -anomaly.score_samples(x) >= anomaly_cutoff
    result = {}
    for name, entry in patterns.items():
        missing = name.split(",")
        bare, filled = x.copy(), x.copy()
        for target in missing:
            bare[target] = np.nan
            filled[target] = physical(models[target].predict(masked(complete, target, missing)), target)
        comparison = {}
        for label, inputs in (("median_imputation", bare), ("research_estimates", filled)):
            scores = class_zero_scores(classifier, inputs)
            classification = class_metrics(complete.Potability, scores, cutoff)
            comparison[label] = {
                "class_0_recall": classification["per_class"]["0"]["recall"],
                "class_0_average_precision": classification["average_precision_class_0"],
                "classifier_decision_agreement_with_measured": float(((scores >= cutoff) == (actual_scores >= cutoff)).mean()),
                "anomaly_flag_agreement_with_measured": float(((-anomaly.score_samples(inputs) >= anomaly_cutoff) == actual_flags).mean()),
            }
        result[name] = {"approved": entry["approved"], "n": len(complete), "comparison": comparison}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--output", type=Path, default=ARTIFACTS / "missing-estimation")
    args = parser.parse_args()
    if args.output.exists() or args.jobs < 1:
        parser.error("Use a new output folder and at least one worker.")
    train, validation, test = load_partitions()
    models, tuning = {}, {}
    for target in FEATURES:
        models[target], tuning[target] = fit_target(train, target, args.jobs)
        print(f"{target}: {tuning[target]['selected']}", flush=True)
    patterns = validate_patterns(train, validation, test, models)
    approval = {key: {target: info["interval_radius"] for target, info in value["targets"].items()}
                for key, value in patterns.items() if value["approved"]}
    args.output.mkdir(parents=True, exist_ok=False)
    for target, model in models.items():
        joblib.dump(model, args.output / f"{target}.joblib", compress=3)
    metadata = {"split_id": digest(DATA / "cleaned.csv"), "features": FEATURES, "seed": SEED,
                "coverage": COVERAGE, "max_missing": MAX_MISSING, "approved": approval, "sklearn_version": sklearn.__version__,
                "training_ranges": {key: [float(train[key].min()), float(train[key].max())] for key in FEATURES},
                "limitation": LIMITATION}
    write_json(args.output / "manifest.json", metadata)
    write_json(args.output / "evaluation.json", {
        **metadata, "minimum_cases": MIN_CASES, "minimum_relative_mae_gain": MIN_MAE_GAIN,
        "max_interval_iqr": MAX_INTERVAL_IQR, "tuning": tuning, "patterns": patterns,
        "downstream_holdout_sensitivity": downstream(models, patterns, test),
    })
    print(f"Approved {len(approval)}/{len(patterns)} missing patterns.", flush=True)


if __name__ == "__main__":
    main()
