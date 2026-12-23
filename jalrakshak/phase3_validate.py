"""Bounded model comparison. Selection and visual analysis never score the test partition."""
import importlib.util
import json

import joblib
import numpy as np
from sklearn.cluster import DBSCAN, KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import (
    ExtraTreesRegressor, GradientBoostingRegressor, HistGradientBoostingClassifier, RandomForestClassifier,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

from .member1_regression import metrics as regression_metrics
from .member2_screening import class_zero_scores, metrics as classification_metrics
from .schema import FEATURES, LIMITATION, PH_FEATURES
from .training import ARTIFACTS, DATA, REPORTS, ROOT, SEED, digest, load_partitions, pipeline, write_json

OUTPUT = REPORTS / "phase3"
BUDGETS = (0.30, 0.40, 0.50, 0.60)
CLASS_GAIN = 0.01
PRECISION_LOSS_LIMIT = 0.02
REGRESSION_GAIN = 0.02


def score_at_budget(actual, scores, budget):
    unique, counts = np.unique(scores, return_counts=True)
    usable = unique[::-1][counts[::-1].cumsum() <= int(len(scores) * budget)]
    cutoff = float(usable[-1] if len(usable) else np.nextafter(scores.max(), np.inf))
    return summarize_classification(actual, scores, cutoff)


def summarize_classification(actual, scores, cutoff):
    result = classification_metrics(actual, scores, cutoff)
    return {"cutoff": cutoff, "review_fraction": result["flag_fraction"],
            "average_precision": result["average_precision_class_0"],
            **{key: result["per_class"]["0"][key] for key in ("precision", "recall", "f1-score")}}


def compare_classification(train, val):
    train_x, val_x = (part[list(FEATURES)] for part in (train, val))
    existing = joblib.load(ARTIFACTS / "classification.joblib")
    existing_meta = json.loads((ARTIFACTS / "classification.json").read_text(encoding="utf-8"))
    models = {"incumbent": existing, "logistic_phase2": joblib.load(ARTIFACTS / "comparators/classification-logistic.joblib")}
    alternatives = {
        "logistic_balanced": pipeline(LogisticRegression(max_iter=500, class_weight="balanced"), scale=True),
        "forest_balanced": pipeline(RandomForestClassifier(n_estimators=240, min_samples_leaf=5,
                                                            class_weight="balanced", random_state=SEED, n_jobs=1)),
        "forest_class0_weighted": pipeline(RandomForestClassifier(n_estimators=240, min_samples_leaf=5,
                                                                  class_weight={0: 1.5, 1: 1.0}, random_state=SEED, n_jobs=1)),
        "hist_gradient_boosting": pipeline(HistGradientBoostingClassifier(
            max_iter=120, max_leaf_nodes=15, min_samples_leaf=25, l2_regularization=1, random_state=SEED)),
        "hist_gradient_boosting_balanced": pipeline(HistGradientBoostingClassifier(
            max_iter=120, max_leaf_nodes=15, min_samples_leaf=25, l2_regularization=1,
            class_weight="balanced", random_state=SEED)),
    }
    models.update({key: model.fit(train_x, train.Potability) for key, model in alternatives.items()})
    scores = {name: class_zero_scores(model, val_x) for name, model in models.items()}
    report = {name: {str(budget): score_at_budget(val.Potability, values, budget)
                     for budget in BUDGETS} for name, values in scores.items()}
    report["incumbent"]["0.4"] = summarize_classification(
        val.Potability, scores["incumbent"], existing_meta["threshold"])
    baseline = report["incumbent"]["0.4"]
    eligible = []
    for name in alternatives:
        candidate = report[name]["0.4"]
        if (candidate["recall"] >= baseline["recall"] + CLASS_GAIN
                and candidate["precision"] >= baseline["precision"] - PRECISION_LOSS_LIMIT
                and candidate["average_precision"] >= baseline["average_precision"]):
            eligible.append(name)
    selected = max(eligible, key=lambda name: (report[name]["0.4"]["recall"],
                                                report[name]["0.4"]["average_precision"])) if eligible else "incumbent"
    return {
        "selected": selected, "selected_threshold": report[selected]["0.4"]["cutoff"],
        "selection_rule": "At 40% validation cap: gain at least 1 percentage point recall, lose at most 2 "
                          "points precision, and do not lower average precision.",
        "train_label_counts": {str(key): int(value) for key, value in train.Potability.value_counts().items()},
        "external_boosting_available": {name: bool(importlib.util.find_spec(name))
                                        for name in ("lightgbm", "xgboost", "catboost")},
        "comparison": report,
    }, models[selected]


def compare_regression(train, val):
    train = train.dropna(subset=["ph"])
    val = val.dropna(subset=["ph"])
    inputs = list(PH_FEATURES)
    models = {
        "incumbent": joblib.load(ARTIFACTS / "regression.joblib"),
        "median_phase2": joblib.load(ARTIFACTS / "comparators/regression-median.joblib"),
        "forest_phase2": joblib.load(ARTIFACTS / "comparators/regression-random_forest.joblib"),
    }
    candidates = {
        "gradient_boosting": pipeline(GradientBoostingRegressor(
            n_estimators=120, learning_rate=0.04, max_depth=2, min_samples_leaf=20, random_state=SEED)),
        "extra_trees": pipeline(ExtraTreesRegressor(
            n_estimators=160, min_samples_leaf=12, random_state=SEED, n_jobs=2)),
    }
    models.update({key: model.fit(train[inputs], train.ph) for key, model in candidates.items()})
    report = {key: regression_metrics(val.ph, model.predict(val[inputs])) for key, model in models.items()}
    best = min(candidates, key=lambda key: report[key]["mae"])
    baseline = report["incumbent"]
    selected = (best if report[best]["mae"] <= baseline["mae"] * (1 - REGRESSION_GAIN)
                and report[best]["rmse"] <= baseline["rmse"] else "incumbent")
    return {"selected": selected, "selection_rule": "At least 2% lower validation MAE with no higher RMSE.",
            "comparison": report}, models[selected]


def cluster_metrics(coords, labels, *, ignore_noise=False):
    mask = labels != -1 if ignore_noise else np.ones(len(labels), dtype=bool)
    label, counts = np.unique(labels, return_counts=True)
    kept = labels[mask]
    score = float(silhouette_score(coords[mask], kept)) if 1 < len(np.unique(kept)) < len(kept) else None
    return {"counts": dict(zip(map(str, label), map(int, counts))), "coverage": float(mask.mean()),
            "standard_space_silhouette": score}


def plot_profiles(coords, incumbent_labels, robust_labels, pca):
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.6), sharex=True, sharey=True, layout="constrained")
    for axis, (label, title) in zip(axes, ((incumbent_labels, "Production K-Means"),
                                          (robust_labels, "Robust-scaled K-Means"))):
        for group in np.unique(label):
            points = coords[label == group]
            axis.scatter(points[:, 0], points[:, 1], s=14, alpha=0.50, label=f"Profile {group + 1}")
        axis.set_title(title)
        axis.set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]:.1%})")
        axis.legend(loc="upper right", fontsize=8)
        axis.grid(alpha=0.15)
    axes[0].set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]:.1%})")
    fig.suptitle("Validation water profiles · train-fitted PCA")
    fig.supxlabel("Screening prototype only. Profile membership cannot certify drinking water.", fontsize=9)
    fig.savefig(ROOT / "frontend" / "validation_profiles.png", dpi=150)
    plt.close(fig)


def compare_clusters(train, val):
    train_x, val_x = (part[list(FEATURES)] for part in (train, val))
    incumbent = joblib.load(ARTIFACTS / "cluster.joblib")
    standard_train, standard_val = (incumbent[:-1].transform(part) for part in (train_x, val_x))
    incumbent_labels = incumbent.predict(val_x)
    result = {"incumbent": cluster_metrics(standard_val, incumbent_labels), "robust_kmeans": {}, "dbscan": {}}
    robust_transform = make_pipeline(SimpleImputer(strategy="median"), RobustScaler()).fit(train_x)
    robust_train, robust_val = (robust_transform.transform(part) for part in (train_x, val_x))
    robust_predictions = {}
    for k in (2, 3, 4):
        model = KMeans(n_clusters=k, random_state=SEED, n_init=15).fit(robust_train)
        labels = model.predict(robust_val)
        alternate = KMeans(n_clusters=k, random_state=SEED + 1, n_init=15).fit(robust_train)
        result["robust_kmeans"][str(k)] = {
            **cluster_metrics(standard_val, labels), "robust_space_silhouette": float(silhouette_score(robust_val, labels)),
            "alternate_seed_ari": adjusted_rand_score(labels, alternate.predict(robust_val)),
        }
        robust_predictions[k] = labels
    best_robust_k = max(robust_predictions, key=lambda k: result["robust_kmeans"][str(k)]["standard_space_silhouette"])
    neighbors = NearestNeighbors(n_neighbors=10).fit(standard_train)
    distances, _ = neighbors.kneighbors(standard_train)
    for quantile in (0.25, 0.50, 0.75, 0.90):
        eps = float(np.quantile(distances[:, -1], quantile))
        dbscan = DBSCAN(eps=eps, min_samples=10).fit(standard_train)
        closest = NearestNeighbors(n_neighbors=1).fit(dbscan.components_)
        distance, indices = closest.kneighbors(standard_val)
        core_labels = dbscan.labels_[dbscan.core_sample_indices_]
        labels = np.where(distance[:, 0] <= eps, core_labels[indices[:, 0]], -1)
        result["dbscan"][str(quantile)] = {"eps": eps, **cluster_metrics(standard_val, labels, ignore_noise=True)}
    pca = PCA(n_components=2, random_state=SEED).fit(standard_train)
    plot_profiles(pca.transform(standard_val), incumbent_labels, robust_predictions[best_robust_k], pca)
    result.update({"pca_explained_variance_ratio": pca.explained_variance_ratio_.tolist(),
                   "visualized_robust_k": best_robust_k,
                   "dbscan_assignment": "Nearest training core point within eps; otherwise noise.",
                   "comparison_space": "All reported standard-space silhouettes use the incumbent train-fitted geometry."})
    return result


def main():
    if (OUTPUT / "validation.json").exists():
        raise SystemExit("A frozen Phase 3 validation report already exists.")
    train, val, _ = load_partitions()
    classification, classifier = compare_classification(train, val)
    regression, regressor = compare_regression(train, val)
    clusters = compare_clusters(train, val)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, report, model in (("classification", classification, classifier), ("regression", regression, regressor)):
        if report["selected"] != "incumbent":
            joblib.dump(model, OUTPUT / f"selected_{name}.joblib", compress=3)
    write_json(OUTPUT / "validation.json", {
        "limitation": LIMITATION, "split_id": digest(DATA / "cleaned.csv"),
        "incumbent_hashes": {name: digest(ARTIFACTS / f"{name}.joblib")
                             for name in ("classification", "regression", "cluster", "anomaly")},
        "classification": classification, "regression": regression, "cluster": clusters,
    })


if __name__ == "__main__":
    main()
