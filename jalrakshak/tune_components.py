"""Leakage-aware regression, anomaly and profile experiments on the frozen split."""
import argparse
import itertools
import json
from pathlib import Path

import joblib
import numpy as np
from scipy.stats import spearmanr
from sklearn.base import clone
from sklearn.cluster import AgglomerativeClustering, DBSCAN, KMeans
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, IsolationForest
from sklearn.linear_model import Ridge
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_score
from sklearn.mixture import GaussianMixture
from sklearn.model_selection import KFold, RandomizedSearchCV
from sklearn.neighbors import LocalOutlierFactor, NearestNeighbors
from sklearn.preprocessing import PolynomialFeatures

from .member1_regression import metrics as regression_metrics
from .member2_screening import class_zero_scores
from .schema import FEATURES, LIMITATION, PH_FEATURES
from .training import ARTIFACTS, DATA, SEED, digest, load_partitions, pipeline, write_json

SEEDS = (SEED + 1, SEED + 2, SEED + 3)
ANOMALY_CAP = 0.10


def incumbent(component):
    metadata = json.loads((ARTIFACTS / f"{component}.json").read_text(encoding="utf-8"))
    if metadata["split_id"] != digest(DATA / "cleaned.csv"):
        raise ValueError(f"{component} does not use the frozen split.")
    return joblib.load(ARTIFACTS / f"{component}.joblib"), metadata


def save(output, component, fitted, metadata, result):
    joblib.dump(fitted, output / f"{component}.joblib", compress=3)
    write_json(output / f"{component}.json", metadata)
    write_json(output / f"{component}_comparison.json", result)


def regression(parts, output, jobs):
    train, validation, test = (part.dropna(subset=["ph"]) for part in parts)
    features = list(PH_FEATURES)
    old, metadata = incumbent("regression")
    median = pipeline(DummyRegressor(strategy="median")).fit(train[features], train.ph)
    quadratic = pipeline(Ridge(), scale=True)
    quadratic.steps.insert(2, ("quadratic", PolynomialFeatures(2, include_bias=False)))
    spaces = {
        "ridge": (pipeline(Ridge(), scale=True), {"model__alpha": [0.1, 1, 10, 30, 100, 300, 1000],
                                                 "impute__add_indicator": [False, True]}),
        "quadratic_ridge": (quadratic, {"model__alpha": [1, 10, 30, 100, 300, 1000],
                                       "impute__add_indicator": [False, True]}),
        "extra_trees": (pipeline(ExtraTreesRegressor(n_estimators=120, random_state=SEED, n_jobs=1)), {
            "model__max_features": [0.55, 0.8, 1.0], "model__min_samples_leaf": [5, 10, 20, 40],
            "model__max_depth": [5, 8, None], "impute__add_indicator": [False, True],
        }),
        "hist_gradient_boosting": (pipeline(HistGradientBoostingRegressor(random_state=SEED, early_stopping=False)), {
            "model__learning_rate": [0.025, 0.05, 0.1], "model__max_iter": [45, 90, 135],
            "model__max_leaf_nodes": [5, 9, 15], "model__l2_regularization": [0.1, 1, 6],
            "model__min_samples_leaf": [16, 30, 50],
        }),
    }
    results, models = {}, {}
    cv = KFold(5, shuffle=True, random_state=SEED)

    def evaluate(model, frame):
        return regression_metrics(frame.ph, model.predict(frame[features]))

    for name, (model, params) in spaces.items():
        search = RandomizedSearchCV(model, params, n_iter=12, cv=cv, n_jobs=jobs, random_state=SEED,
                                    scoring="neg_mean_absolute_error", error_score="raise")
        search.fit(train[features], train.ph)
        models[name] = search.best_estimator_
        results[name] = {"cv_mae": -float(search.best_score_), "parameters": search.best_params_,
                         "validation": evaluate(models[name], validation)}
    selected = min(results, key=lambda name: (results[name]["validation"]["mae"], results[name]["validation"]["rmse"]))
    old_validation = evaluate(old, validation)
    best = models[selected]
    candidate_validation = results[selected]["validation"]
    passes = (candidate_validation["mae"] <= 0.98 * old_validation["mae"]
              and candidate_validation["rmse"] <= old_validation["rmse"])
    holdout = {name: evaluate(model, test) for name, model in (("incumbent", old), ("median", median), ("candidate", best))}
    result = {"selected": selected, "validation_gate_2pct_mae_gain_without_rmse_loss": passes,
              "validation_incumbent": old_validation, "validation_median": evaluate(median, validation),
              "validation_candidates": results, "test": holdout,
              "train_measured_n": len(train), "features": features}
    save(output, "regression", best, {
        **metadata, "selected": selected, "validation_r2": candidate_validation["r2"],
        "validation_beats_median": candidate_validation["mae"] < result["validation_median"]["mae"],
    }, result)
    print(f"Regression: {selected}, holdout {holdout}, validation gate passed: {passes}", flush=True)


def anomaly_cutoff(scores):
    unique, counts = np.unique(scores, return_counts=True)
    eligible = unique[::-1][counts[::-1].cumsum() <= int(len(scores) * ANOMALY_CAP)]
    return float(eligible[-1] if eligible.size else np.nextafter(unique[-1], np.inf))


def perturbations(train):
    return [train.sample(frac=0.8, random_state=seed) for seed in SEEDS]


def anomaly_stability(model, train, validation, reference_scores):
    reference = reference_scores >= anomaly_cutoff(reference_scores)
    jaccard, rank = [], []
    for seed, subset in zip(SEEDS, perturbations(train)):
        alternate = clone(model)
        if "model__random_state" in alternate.get_params():
            alternate.set_params(model__random_state=seed)
        alternate.fit(subset)
        scores = -alternate.score_samples(validation)
        flags = scores >= anomaly_cutoff(scores)
        jaccard.append(float((reference & flags).sum() / max(1, (reference | flags).sum())))
        rank.append(float(spearmanr(scores, reference_scores).statistic))
    return {"flag_jaccard": float(np.mean(jaccard)), "rank_correlation": float(np.mean(rank))}


def disagreement(class_flags, anomaly_flags):
    return {"both": int((class_flags & anomaly_flags).sum()),
            "classifier_only": int((class_flags & ~anomaly_flags).sum()),
            "anomaly_only": int((~class_flags & anomaly_flags).sum()),
            "neither": int((~class_flags & ~anomaly_flags).sum()),
            "anomaly_flag_fraction": float(anomaly_flags.mean())}


def anomaly(parts, output, classifier_bundle):
    train, validation, test = (part[list(FEATURES)] for part in parts)
    old, metadata = incumbent("anomaly")
    classifier, class_meta = incumbent("classification")
    configurations = {}
    for trees, samples, columns in itertools.product((96, 180, 256), (128, 256, 512), (0.67, 1.0)):
        configurations[f"iforest_{trees}_{samples}_{columns}"] = pipeline(IsolationForest(
            n_estimators=trees, max_samples=samples, max_features=columns, contamination="auto",
            random_state=SEED, n_jobs=1))
    for neighbors in (15, 30, 60):
        configurations[f"lof_{neighbors}"] = pipeline(LocalOutlierFactor(n_neighbors=neighbors, novelty=True), scale=True)
    results = {}
    for name, model in configurations.items():
        model.fit(train)
        scores = -model.score_samples(validation)
        results[name] = {**anomaly_stability(model, train, validation, scores),
                         "cutoff": anomaly_cutoff(scores), "parameters": model.named_steps["model"].get_params()}
    selected = max(results, key=lambda name: (results[name]["flag_jaccard"], results[name]["rank_correlation"]))
    candidate = configurations[selected]
    cutoff = results[selected]["cutoff"]
    # Contamination only offsets decision_function; this application thresholds raw score_samples.
    iforest_name = max((name for name in results if name.startswith("iforest_")),
                       key=lambda name: results[name]["flag_jaccard"])
    raw_iforest = configurations[iforest_name]
    mapped = clone(raw_iforest).set_params(model__contamination=ANOMALY_CAP).fit(train)
    offset_check = bool(np.array_equal(raw_iforest.score_samples(validation), mapped.score_samples(validation)))
    old_validation = anomaly_stability(old, train, validation, -old.score_samples(validation))
    class_valid = class_zero_scores(classifier, validation) >= class_meta["threshold"]
    class_test = class_zero_scores(classifier, test) >= class_meta["threshold"]
    best_iforest_cutoff = results[iforest_name]["cutoff"]
    result = {
        "selected": selected, "cutoff": cutoff, "validation_flag_cap": ANOMALY_CAP,
        "best_isolation_forest": iforest_name,
        "best_isolation_forest_validation": disagreement(class_valid, -raw_iforest.score_samples(validation) >= best_iforest_cutoff),
        "best_isolation_forest_test": disagreement(class_test, -raw_iforest.score_samples(test) >= best_iforest_cutoff),
        "incumbent_validation_stability": old_validation, "validation_candidates": results,
        "contamination_auto_and_numeric_have_identical_raw_scores": offset_check,
        "validation": {"incumbent": disagreement(class_valid, -old.score_samples(validation) >= metadata["cutoff"]),
                       "candidate": disagreement(class_valid, -candidate.score_samples(validation) >= cutoff)},
        "test": {"incumbent": disagreement(class_test, -old.score_samples(test) >= metadata["cutoff"]),
                 "candidate": disagreement(class_test, -candidate.score_samples(test) >= cutoff)},
        "evaluation_limit": "No verified anomalies. Stability and disagreement do not measure accuracy.",
    }
    if classifier_bundle:
        classifier_meta = json.loads((classifier_bundle / "classification.json").read_text(encoding="utf-8"))
        if classifier_meta["split_id"] != metadata["split_id"]:
            raise ValueError("Optimized classifier uses a different split.")
        tuned_classifier = joblib.load(classifier_bundle / "classification.joblib")
        tuned_flags = class_zero_scores(tuned_classifier, test) >= classifier_meta["threshold"]
        result["test_with_tuned_classifier"] = {
            "incumbent_detector": disagreement(tuned_flags, -old.score_samples(test) >= metadata["cutoff"]),
            "candidate_detector": disagreement(tuned_flags, -candidate.score_samples(test) >= cutoff),
        }
    joblib.dump(raw_iforest, output / "isolation_forest.joblib", compress=3)
    write_json(output / "isolation_forest.json", {**metadata, "selected": iforest_name, "cutoff": best_iforest_cutoff})
    save(output, "anomaly", candidate, {**metadata, "selected": selected, "cutoff": cutoff}, result)
    print(f"Anomaly: {selected}, holdout disagreement {result['test']}", flush=True)


def cluster_assign(fitted, data, reference):
    estimator = fitted.named_steps["model"]
    if hasattr(estimator, "predict"):
        return fitted.predict(data)
    train_scaled = fitted[:-1].transform(reference)
    new_scaled = fitted[:-1].transform(data)
    if isinstance(estimator, DBSCAN):
        core = estimator.core_sample_indices_
        if not len(core):
            return np.full(len(data), -1)
        distances, indices = NearestNeighbors(n_neighbors=1).fit(train_scaled[core]).kneighbors(new_scaled)
        return np.where(distances[:, 0] <= estimator.eps, estimator.labels_[core[indices[:, 0]]], -1)
    labels = np.unique(estimator.labels_)
    centers = [train_scaled[estimator.labels_ == label].mean(axis=0) for label in labels]
    return labels[NearestNeighbors(n_neighbors=1).fit(centers).kneighbors(new_scaled, return_distance=False)[:, 0]]


def cluster_quality(geometry, labels):
    assigned = labels >= 0
    labels = labels[assigned]
    counts = dict(zip(*np.unique(labels, return_counts=True)))
    valid = 1 < len(counts) < len(labels)
    return {"coverage": float(assigned.mean()), "counts": {str(k): int(v) for k, v in counts.items()},
            "silhouette": float(silhouette_score(geometry[assigned], labels)) if valid else None,
            "davies_bouldin": float(davies_bouldin_score(geometry[assigned], labels)) if valid else None}


def profiles(train, assignments):
    medians = train.median()
    spread = (train.quantile(0.75) - train.quantile(0.25)).replace(0, 1)
    profiles_by_id = {}
    for label in np.unique(assignments):
        rows = train.loc[assignments == label]
        observed = rows.median()
        effect = (observed - medians) / spread
        top = effect.abs().nlargest(3).index.tolist()
        first = top[0]
        direction = "Higher" if effect[first] >= 0 else "Lower"
        display = {"ph": "pH", "Organic_carbon": "organic carbon", "Solids": "dissolved solids"}.get(first, first.lower())
        profiles_by_id[str(label)] = {
            "label": f"{direction} {display} profile", "training_count": len(rows), "medians": observed.to_dict(),
            "observed_counts": rows.count().to_dict(), "salient_features": top,
        }
    return profiles_by_id, medians.to_dict()


def clustering(parts, output):
    train, validation, test = (part[list(FEATURES)] for part in parts)
    old, metadata = incumbent("cluster")
    geometry = old[:-1]
    validation_scaled = geometry.transform(validation)
    candidates = {"incumbent": old}
    for k in range(2, 6):
        candidates[f"kmeans_{k}"] = pipeline(KMeans(n_clusters=k, random_state=SEED, n_init=15), scale=True)
        for cov in ("diag", "full"):
            candidates[f"gmm_{cov}_{k}"] = pipeline(GaussianMixture(
                n_components=k, covariance_type=cov, random_state=SEED, n_init=3, reg_covar=1e-4, max_iter=400), scale=True)
        for linkage in ("ward", "average"):
            candidates[f"agglomerative_{linkage}_{k}"] = pipeline(
                AgglomerativeClustering(n_clusters=k, linkage=linkage), scale=True)
    for eps, neighbors in itertools.product((1.2, 1.6, 2.0, 2.4, 2.8), (8, 16)):
        candidates[f"dbscan_{eps}_{neighbors}"] = pipeline(DBSCAN(eps=eps, min_samples=neighbors), scale=True)
    results = {}
    subsets = perturbations(train)
    for name, model in candidates.items():
        if name != "incumbent":
            model.fit(train)
        label = cluster_assign(model, validation, train)
        metrics = cluster_quality(validation_scaled, label)
        aris = []
        for seed, subset in zip(SEEDS, subsets):
            alternate = clone(model)
            if "model__random_state" in alternate.get_params():
                alternate.set_params(model__random_state=seed)
            alternate.fit(subset)
            aris.append(adjusted_rand_score(label, cluster_assign(alternate, validation, subset)))
        results[name] = {**metrics, "stability_ari": float(np.mean(aris)),
                         "parameters": model.named_steps["model"].get_params()}
    def eligible(entry):
        return entry["silhouette"] is not None and entry["coverage"] >= 0.95 and min(entry["counts"].values()) >= 0.05 * len(validation)

    def rank(name):
        entry = results[name]
        return entry["silhouette"], -entry["davies_bouldin"], entry["stability_ari"]

    best = max((name for name in results if eligible(results[name])), key=rank)
    selected = max((name for name, model in candidates.items() if name != "incumbent"
                    and hasattr(model.named_steps["model"], "predict") and eligible(results[name])), key=rank)
    candidate, best_model = candidates[selected], candidates[best]
    test_geometry = geometry.transform(test)
    result = {"selected_api_compatible_candidate": selected, "best_validation_experiment": best,
              "validation": results, "test": {
                  "incumbent": cluster_quality(test_geometry, old.predict(test)),
                  "candidate": cluster_quality(test_geometry, candidate.predict(test)),
                  "best_experiment": cluster_quality(test_geometry, cluster_assign(best_model, test, train)),
              }, "stability": "Mean validation adjusted Rand index against three 80% training refits.",
              "geometry": "All distances use the same incumbent training-fitted median and standard scaler."}
    named_profiles, reference = profiles(train, candidate.predict(train))
    save(output, "cluster", candidate, {
        **metadata, "selected": selected, "profiles": named_profiles, "reference_medians": reference,
        "selected_k": len(named_profiles), "validation_silhouette": results[selected]["silhouette"],
    }, result)
    print(f"Cluster: best experiment {best}; API candidate {selected}; holdout {result['test']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ARTIFACTS / "tuned-components")
    parser.add_argument("--classifier-bundle", type=Path, help="Optional frozen classifier candidate for disagreement reporting")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    args.output.mkdir(parents=True, exist_ok=False)
    parts = load_partitions()
    regression(parts, args.output, args.jobs)
    anomaly(parts, args.output, args.classifier_bundle)
    clustering(parts, args.output)
    write_json(args.output / "protocol.json", {"split_id": digest(DATA / "cleaned.csv"), "seed": SEED,
                                               "supplemental_seeds": SEEDS, "limitation": LIMITATION})


if __name__ == "__main__":
    main()
