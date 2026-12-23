"""Compare descriptive profiles without changing screening decisions or frozen artifacts."""
import argparse
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_samples
from sklearn.mixture import GaussianMixture
from threadpoolctl import threadpool_limits

from .schema import FEATURES
from .training import ARTIFACTS, DATA, SEED, digest, load_partitions, pipeline, write_json
from .tune_components import cluster_quality, incumbent, profiles

REFITS = 12


def evaluate(geometry, labels):
    scores = cluster_quality(geometry, labels)
    if scores["silhouette"] is not None:
        values = silhouette_samples(geometry, labels)
        scores["group_silhouettes"] = {
            str(k): float(values[labels == k].mean()) for k in np.unique(labels)
        }
    return scores


def usable(scores, size):
    return (scores["coverage"] == 1 and scores["silhouette"] is not None
            and min(scores["counts"].values()) >= size * .05
            and min(scores["group_silhouettes"].values()) > 0)


def fit_profile(train, family, value, seed):
    if family.startswith("gmm_"):
        model = GaussianMixture(n_components=2, covariance_type=family[4:], reg_covar=value,
                                random_state=seed, n_init=5, max_iter=400)
    else:
        model = KMeans(n_clusters=2, n_init=15 if family == "incumbent" else 25, random_state=seed)
    fitted = pipeline(model, scale=True)
    if family == "pca":
        fitted.steps.insert(-1, ("components", PCA(n_components=value, svd_solver="full")))
    if family == "weighted":
        # Explore whether giving less common chemical profiles greater influence helps.
        z = fitted[:-1].fit_transform(train)
        return fitted.fit(train, model__sample_weight=np.mean(z ** 2, axis=1) ** value)
    return fitted.fit(train)


def improves(new, old, size):
    return (usable(new, size) and new["silhouette"] > old["silhouette"]
            and new["davies_bouldin"] < old["davies_bouldin"])


def optimize(output):
    train, validation, test = load_partitions()
    x, val = train[list(FEATURES)], validation[list(FEATURES)]
    original, metadata = incumbent("cluster")
    geometry = original[:-1].transform(val)
    trials = {"incumbent": [None], "pca": [1, 2, 4, 6, 8, 9], "weighted": [.5, 1, 1.5, 2]}
    for covariance in ("full", "diag", "tied", "spherical"):
        trials[f"gmm_{covariance}"] = [1e-4, .1, .4]
    scores, models = {}, {}
    for family, values in trials.items():
        for value in values:
            name = family if value is None else f"{family}_{value}"
            fitted = original if family == "incumbent" else fit_profile(x, family, value, SEED)
            labels = fitted.predict(val)
            metrics = evaluate(geometry, labels)
            scores[name] = metrics
            if not usable(metrics, len(val)) or (family.startswith("gmm_") and not fitted["model"].converged_):
                continue
            refit_ari = []
            for seed in range(SEED + 1, SEED + REFITS + 1):
                subset = x.sample(frac=.8, random_state=seed)
                alternate = fit_profile(subset, family, value, seed)
                refit_ari.append(float(adjusted_rand_score(labels, alternate.predict(val))))
            metrics.update(stability_ari=float(np.mean(refit_ari)), refit_ari=refit_ari)
            models[name] = fitted
    baseline = scores["incumbent"]
    eligible = [name for name in models if improves(scores[name], baseline, len(val))
                and scores[name]["stability_ari"] >= max(.60, baseline["stability_ari"])]
    selected = max(eligible, key=lambda name: scores[name]["silhouette"], default="incumbent")
    model = models[selected]
    # Freeze the winner before evaluating any test rows. No second-choice retry.
    test_x = test[list(FEATURES)]
    test_geometry = original[:-1].transform(test_x)
    test_scores = {key: evaluate(test_geometry, candidate.predict(test_x))
                   for key, candidate in [("incumbent", original), ("selected", model)]}
    passed = improves(test_scores["selected"], test_scores["incumbent"], len(test))
    profiles_by_id, medians = profiles(x, model.predict(x))
    joblib.dump(model, output / "cluster.joblib", compress=3)
    write_json(output / "cluster.json", {
        **metadata, "selected": selected, "sklearn_version": sklearn.__version__,
        "validation_silhouette": scores[selected]["silhouette"],
        "test_silhouette": test_scores["selected"]["silhouette"],
        "reference_medians": medians, "profiles": profiles_by_id,
    })
    test[["row_id"]].assign(cluster_id=model.predict(test_x)).to_csv(output / "cluster_predictions.csv", index=False)
    result = {"selected": selected, "seed": SEED, "split_id": digest(DATA / "cleaned.csv"),
              "original_model_sha256": digest(ARTIFACTS / "cluster.joblib"),
              "candidate_sha256": digest(output / "cluster.joblib"),
              "validation": scores, "test": test_scores, "passed": passed,
              "geometry": "All nine original train-standardized measurements. Full sample coverage."}
    write_json(output / "comparison.json", result)
    print(selected, "validation", scores[selected], "test", test_scores, "passed", passed, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ARTIFACTS / "profile-comparison")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    with threadpool_limits(limits=1):
        optimize(args.output)


if __name__ == "__main__":
    main()
