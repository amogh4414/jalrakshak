"""Member 3 reproducible EDA, data-quality audit, and clustering diagnostics.

Reads the frozen split (data/cleaned.csv) and incumbent clustering artifacts without
modifying either. All exploratory statistics and diagnostic model comparisons run on
train/validation only; test is used solely for leakage/boundary and missingness audits.
Outputs aggregate JSON only (no raw row-level exports).
"""
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    adjusted_rand_score,
    average_precision_score,
    balanced_accuracy_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    roc_auc_score,
    silhouette_score,
)
from sklearn.mixture import GaussianMixture
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, RobustScaler, StandardScaler

from .schema import FEATURES, LIMITATION, NULLABLE
from .training import ARTIFACTS, DATA, REPORTS, SEED, digest, load_partitions, write_json

OUTPUT = REPORTS / "member3_eda.json"
SOURCE_UNITS = {
    "ph": {"unit": "pH (unitless, 0-14)", "unit_status": "standard"},
    "Hardness": {"unit": "mg/L", "unit_status": "reported"},
    "Solids": {"unit": "source ppm", "unit_status": "ambiguous_source_scale"},
    "Chloramines": {"unit": "source scale", "unit_status": "ambiguous_ppm_vs_mgL"},
    "Sulfate": {"unit": "mg/L", "unit_status": "reported"},
    "Conductivity": {"unit": "uS/cm", "unit_status": "reported"},
    "Organic_carbon": {"unit": "source scale", "unit_status": "ambiguous_ppm_vs_mgL"},
    "Trihalomethanes": {"unit": "source scale", "unit_status": "ambiguous_verify_convention"},
    "Turbidity": {"unit": "NTU", "unit_status": "reported"},
}
STABILITY_SEEDS = tuple(range(SEED, SEED + 10))


def _round(value, digits=6):
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return None
    return round(float(value), digits)


def verify_split_integrity():
    audit = json.loads((REPORTS / "dataset_audit.json").read_text(encoding="utf-8"))
    cleaned_path = DATA / "cleaned.csv"
    actual_split_id = digest(cleaned_path)
    if actual_split_id != audit["split_sha256"]:
        raise RuntimeError(
            f"Frozen split mismatch: expected {audit['split_sha256']}, got {actual_split_id}"
        )
    raw_path = DATA / "water_potability.csv"
    raw_sha_match = digest(raw_path) == audit["sha256"] if raw_path.exists() else None
    return {
        "split_sha256": actual_split_id,
        "matches_dataset_audit": True,
        "raw_csv_sha256_matches": raw_sha_match,
        "expected_split_counts": audit["split_counts"],
    }


def missingness_audit(train, val, test):
    features = list(FEATURES)
    by_split = {}
    for name, frame in (("train", train), ("validation", val), ("test", test)):
        n = len(frame)
        per_feature = {
            col: {"count": int(frame[col].isna().sum()), "fraction": _round(frame[col].isna().mean(), 5)}
            for col in features
            if frame[col].isna().any() or col in NULLABLE
        }
        miss_per_row = frame[features].isna().sum(axis=1).value_counts().sort_index()
        patterns = (
            frame[list(sorted(NULLABLE))]
            .isna()
            .apply(lambda row: "+".join([c for c in sorted(NULLABLE) if row[c]]) or "complete", axis=1)
            .value_counts()
        )
        by_split[name] = {
            "n": n,
            "rows_with_any_missing": int((frame[features].isna().any(axis=1)).sum()),
            "fraction_any_missing": _round(frame[features].isna().any(axis=1).mean(), 5),
            "per_feature": per_feature,
            "missing_count_distribution": {str(k): int(v) for k, v in miss_per_row.items()},
            "nullable_patterns": {str(k): int(v) for k, v in patterns.items()},
        }

    # Train-only missingness-vs-label check (detects potential collection shortcut)
    by_label = {}
    for col in sorted(NULLABLE):
        c0 = train.loc[train.Potability == 0, col].isna().mean()
        c1 = train.loc[train.Potability == 1, col].isna().mean()
        by_label[col] = {
            "class_0_missing_rate": _round(c0, 5),
            "class_1_missing_rate": _round(c1, 5),
            "diff_class0_minus_class1": _round(c0 - c1, 5),
        }

    # Missingness-only shortcut classifier (train -> validation)
    null_cols = sorted(NULLABLE)
    x_tr = train[null_cols].isna().astype(float)
    x_va = val[null_cols].isna().astype(float)
    clf = LogisticRegression(random_state=SEED).fit(x_tr, train.Potability)
    c0_idx = list(clf.classes_).index(0)
    va_scores = clf.predict_proba(x_va)[:, c0_idx]
    va_pred = clf.predict(x_va)
    shortcut = {
        "features": null_cols,
        "validation_roc_auc_class_0": _round(roc_auc_score(val.Potability == 0, va_scores), 5),
        "validation_ap_class_0": _round(average_precision_score(val.Potability == 0, va_scores), 5),
        "validation_balanced_accuracy": _round(balanced_accuracy_score(val.Potability, va_pred), 5),
        "interpretation": (
            "Near-chance (~0.50 ROC-AUC) indicates missingness alone carries little shortcut signal."
        ),
    }
    return {"by_split": by_split, "train_missingness_by_label": by_label, "missingness_only_classifier": shortcut}


def near_duplicate_audit(train, val, test):
    features = list(FEATURES)
    prep = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    x_tr = prep.fit_transform(train[features])
    x_va = prep.transform(val[features])
    x_te = prep.transform(test[features])

    def summarize(distances):
        thresholds = (0.0, 0.25, 0.50, 0.75, 1.0)
        return {
            "min": _round(distances.min(), 5),
            "p01": _round(np.quantile(distances, 0.01), 5),
            "p05": _round(np.quantile(distances, 0.05), 5),
            "median": _round(np.median(distances), 5),
            "counts_le_threshold": {str(t): int((distances <= t).sum()) for t in thresholds},
        }

    nn_tr = NearestNeighbors(n_neighbors=2).fit(x_tr)
    d_within, _ = nn_tr.kneighbors(x_tr)
    d_val, _ = nn_tr.kneighbors(x_va, n_neighbors=1)
    d_test, _ = nn_tr.kneighbors(x_te, n_neighbors=1)

    return {
        "space": "train-fitted median-imputed StandardScaler Euclidean distance (9 features)",
        "train_exact_feature_duplicates": int(train.duplicated(subset=features).sum()),
        "all_split_exact_feature_duplicates": int(
            pd.concat([train, val, test]).duplicated(subset=features).sum()
        ),
        "nearest_neighbor_to_train": {
            "train_to_other_train": summarize(d_within[:, 1]),
            "validation_to_train": summarize(d_val[:, 0]),
            "test_to_train": summarize(d_test[:, 0]),
        },
    }


def distribution_and_outlier_eda(train):
    features = list(FEATURES)
    stats = {}
    label_shifts = {}
    for col in features:
        series = train[col].dropna()
        q1, med, q3 = series.quantile([0.25, 0.50, 0.75])
        iqr = float(q3 - q1)
        lo_15, hi_15 = float(q1 - 1.5 * iqr), float(q3 + 1.5 * iqr)
        lo_30, hi_30 = float(q1 - 3.0 * iqr), float(q3 + 3.0 * iqr)
        n_15 = int(((series < lo_15) | (series > hi_15)).sum())
        n_30 = int(((series < lo_30) | (series > hi_30)).sum())
        stats[col] = {
            **SOURCE_UNITS[col],
            "n_observed": int(series.count()),
            "n_missing": int(train[col].isna().sum()),
            "mean": _round(series.mean(), 4),
            "std": _round(series.std(), 4),
            "min": _round(series.min(), 4),
            "q1": _round(q1, 4),
            "median": _round(med, 4),
            "q3": _round(q3, 4),
            "max": _round(series.max(), 4),
            "iqr": _round(iqr, 4),
            "skewness": _round(series.skew(), 4),
            "excess_kurtosis": _round(series.kurt(), 4),
            "tukey_1_5_iqr_outliers": n_15,
            "tukey_1_5_iqr_outlier_pct": _round(100.0 * n_15 / len(series), 2),
            "extreme_3_0_iqr_outliers": n_30,
        }
        s0 = train.loc[train.Potability == 0, col].dropna()
        s1 = train.loc[train.Potability == 1, col].dropna()
        pooled_sd = float(np.sqrt(((len(s0) - 1) * s0.var() + (len(s1) - 1) * s1.var()) / (len(s0) + len(s1) - 2)))
        cohens_d = (float(s0.mean() - s1.mean()) / pooled_sd) if pooled_sd > 0 else 0.0
        label_shifts[col] = {
            "class_0_median": _round(s0.median(), 4),
            "class_1_median": _round(s1.median(), 4),
            "class_0_mean": _round(s0.mean(), 4),
            "class_1_mean": _round(s1.mean(), 4),
            "cohens_d_0_minus_1": _round(cohens_d, 4),
        }

    # Feature correlations (train only)
    cols = [*features, "Potability"]
    pearson = train[cols].corr(method="pearson")
    spearman = train[cols].corr(method="spearman")

    pair_corrs = []
    for i, a in enumerate(features):
        for b in features[i + 1 :]:
            pair_corrs.append(
                {
                    "a": a,
                    "b": b,
                    "pearson": _round(pearson.at[a, b], 4),
                    "spearman": _round(spearman.at[a, b], 4),
                }
            )
    top_pairs = sorted(pair_corrs, key=lambda item: abs(item["spearman"]), reverse=True)[:8]

    ph_corrs = sorted(
        [
            {"feature": col, "pearson": _round(pearson.at[col, "ph"], 4), "spearman": _round(spearman.at[col, "ph"], 4)}
            for col in features
            if col != "ph"
        ],
        key=lambda item: abs(item["spearman"]),
        reverse=True,
    )
    label_corrs = sorted(
        [
            {
                "feature": col,
                "pearson": _round(pearson.at[col, "Potability"], 4),
                "spearman": _round(spearman.at[col, "Potability"], 4),
            }
            for col in features
        ],
        key=lambda item: abs(item["spearman"]),
        reverse=True,
    )
    return {
        "train_feature_summary": stats,
        "train_label_stratified_shifts": label_shifts,
        "strongest_feature_pairs_spearman": top_pairs,
        "correlations_with_ph": ph_corrs,
        "correlations_with_potability": label_corrs,
        "label_counts_train": {str(k): int(v) for k, v in train.Potability.value_counts().sort_index().items()},
    }


def _cluster_indices(coords, labels):
    unique, counts = np.unique(labels, return_counts=True)
    if 1 < len(unique) < len(labels):
        sil = float(silhouette_score(coords, labels))
        ch = float(calinski_harabasz_score(coords, labels))
        db = float(davies_bouldin_score(coords, labels))
    else:
        sil = ch = db = None
    return {
        "counts": {str(int(k)): int(v) for k, v in zip(unique, counts)},
        "min_cluster_fraction": _round(float(counts.min() / len(labels)), 5),
        "silhouette": _round(sil, 5),
        "calinski_harabasz": _round(ch, 3),
        "davies_bouldin": _round(db, 5),
    }


def clustering_diagnostics(train, val, test):
    features = list(FEATURES)
    x_tr, x_va, x_te = (part[features] for part in (train, val, test))

    incumbent = joblib.load(ARTIFACTS / "cluster.joblib")
    incumbent_meta = json.loads((ARTIFACTS / "cluster.json").read_text(encoding="utf-8"))
    prep_std = incumbent[:-1]
    z_tr = prep_std.transform(x_tr)
    z_va = prep_std.transform(x_va)
    z_te = prep_std.transform(x_te)

    # 1. Extended metrics + 10-seed stability across k=2..6 on validation
    k_sweep = {}
    for k in range(2, 7):
        model_path = ARTIFACTS / "cluster.joblib" if k == incumbent_meta["selected_k"] else ARTIFACTS / f"comparators/cluster-{k}.joblib"
        model = joblib.load(model_path)
        val_labels = model.predict(x_va)
        indices = _cluster_indices(z_va, val_labels)
        inertia = float(model.named_steps["model"].inertia_)

        # Multi-seed stability against seed 42
        base_km = KMeans(n_clusters=k, random_state=STABILITY_SEEDS[0], n_init=15).fit(z_tr)
        base_pred = base_km.predict(z_va)
        aris = []
        for s in STABILITY_SEEDS[1:]:
            alt = KMeans(n_clusters=k, random_state=s, n_init=15).fit(z_tr)
            aris.append(float(adjusted_rand_score(base_pred, alt.predict(z_va))))
        k_sweep[str(k)] = {
            **indices,
            "train_inertia": _round(inertia, 2),
            "multi_seed_ari_mean": _round(np.mean(aris), 5),
            "multi_seed_ari_min": _round(np.min(aris), 5),
            "multi_seed_ari_max": _round(np.max(aris), 5),
            "multi_seed_ari_std": _round(np.std(aris), 5),
            "n_seeds_compared": len(aris),
        }

    # 2. Alternative scaling & algorithm comparison (train-fitted, evaluated on validation)
    solids_idx = features.index("Solids")

    def log1p_solids(arr):
        out = arr.copy()
        out[:, solids_idx] = np.log1p(np.clip(out[:, solids_idx], 0.0, None))
        return out

    alternatives = {}
    for label, transformer in (
        ("standard", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])),
        ("robust", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", RobustScaler())])),
        (
            "log1p_solids_standard",
            Pipeline(
                [
                    ("impute", SimpleImputer(strategy="median")),
                    ("log_solids", FunctionTransformer(log1p_solids, validate=False)),
                    ("scale", StandardScaler()),
                ]
            ),
        ),
    ):
        t_tr = transformer.fit_transform(x_tr)
        t_va = transformer.transform(x_va)
        alternatives[f"kmeans_{label}_k2"] = _run_alt_kmeans(t_tr, t_va, z_va, k=2)
        alternatives[f"kmeans_{label}_k3"] = _run_alt_kmeans(t_tr, t_va, z_va, k=3)

    # Gaussian Mixture (soft clustering comparison in standard space)
    for k in (2, 3):
        gmm = GaussianMixture(n_components=k, random_state=SEED, n_init=5, reg_covar=1e-5).fit(z_tr)
        gmm_val = gmm.predict(z_va)
        alternatives[f"gmm_standard_k{k}"] = {
            **_cluster_indices(z_va, gmm_val),
            "own_space_silhouette": _round(silhouette_score(z_va, gmm_val), 5),
            "validation_bic": _round(gmm.bic(z_va), 2),
        }

    # 3. Feature ablation: remove Solids to test whether one feature drives k=2 separation
    no_solids = [f for f in features if f != "Solids"]
    prep_ns = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    ns_tr = prep_ns.fit_transform(x_tr[no_solids])
    ns_va = prep_ns.transform(x_va[no_solids])
    km_ns = KMeans(n_clusters=2, random_state=SEED, n_init=15).fit(ns_tr)
    inc_val_labels = incumbent.predict(x_va)
    ns_val_labels = km_ns.predict(ns_va)
    ablation = {
        "dropped_feature": "Solids",
        "remaining_features": len(no_solids),
        "ablation_own_space_silhouette": _round(silhouette_score(ns_va, ns_val_labels), 5),
        "ablation_standard_space_silhouette": _round(silhouette_score(z_va, ns_val_labels), 5),
        "ari_vs_incumbent_k2": _round(adjusted_rand_score(inc_val_labels, ns_val_labels), 5),
    }

    # 4. Post-hoc incumbent k=2 profile, missingness balance, drift, and label independence checks
    tr_labels = incumbent.predict(x_tr)
    te_labels = incumbent.predict(x_te)
    ref_medians = x_tr.median()
    ref_iqr = (x_tr.quantile(0.75) - x_tr.quantile(0.25)).replace(0, 1.0)
    means = x_tr.mean()
    stds = x_tr.std().replace(0, 1.0)

    profiles = {}
    for cid in sorted(np.unique(tr_labels)):
        mask_tr = tr_labels == cid
        mask_va = inc_val_labels == cid
        mask_te = te_labels == cid
        sub_tr = x_tr.loc[mask_tr]
        effect_iqr = ((sub_tr.median() - ref_medians) / ref_iqr).sort_values(key=abs, ascending=False)
        effect_z = (sub_tr.mean() - means) / stds
        profiles[str(int(cid))] = {
            "label": incumbent_meta["profiles"][str(int(cid))]["label"],
            "counts": {
                "train": int(mask_tr.sum()),
                "validation": int(mask_va.sum()),
                "test": int(mask_te.sum()),
            },
            "fractions": {
                "train": _round(mask_tr.mean(), 4),
                "validation": _round(mask_va.mean(), 4),
                "test": _round(mask_te.mean(), 4),
            },
            "missingness_rates_train": {
                col: _round(sub_tr[col].isna().mean(), 4) for col in sorted(NULLABLE)
            },
            "post_hoc_potability_class0_rate": {
                "train": _round((train.loc[mask_tr, "Potability"] == 0).mean(), 4),
                "validation": _round((val.loc[mask_va, "Potability"] == 0).mean(), 4),
            },
            "feature_effect_sizes_train": {
                col: {
                    "median": _round(sub_tr[col].median(), 4),
                    "ref_median": _round(ref_medians[col], 4),
                    "iqr_shift": _round(effect_iqr[col], 4),
                    "z_mean_shift": _round(effect_z[col], 4),
                }
                for col in effect_iqr.index
            },
        }

    pca = PCA(n_components=min(9, len(features)), random_state=SEED).fit(z_tr)
    pca_variance = [_round(v, 5) for v in pca.explained_variance_ratio_]

    return {
        "incumbent_k": incumbent_meta["selected_k"],
        "incumbent_test_silhouette": _round(silhouette_score(z_te, te_labels), 5),
        "pca_explained_variance_ratio_all_components": pca_variance,
        "pca_cumulative_2pc": _round(sum(pca_variance[:2]), 5),
        "pca_cumulative_5pc": _round(sum(pca_variance[:5]), 5),
        "k_sweep_validation": k_sweep,
        "alternatives_validation": alternatives,
        "solids_ablation_validation": ablation,
        "incumbent_profiles_post_hoc": profiles,
        "scientific_note": (
            "Potability class-0 rates are post-hoc diagnostics only; labels never enter clustering. "
            "Silhouettes across different scaling geometries are not directly comparable."
        ),
    }


def _run_alt_kmeans(t_tr, t_va, std_va, k):
    km = KMeans(n_clusters=k, random_state=SEED, n_init=15).fit(t_tr)
    labels = km.predict(t_va)
    alt = KMeans(n_clusters=k, random_state=SEED + 1, n_init=15).fit(t_tr)
    own_sil = float(silhouette_score(t_va, labels)) if len(np.unique(labels)) > 1 else None
    std_metrics = _cluster_indices(std_va, labels)
    return {
        **std_metrics,
        "own_space_silhouette": _round(own_sil, 5),
        "alternate_seed_ari": _round(adjusted_rand_score(labels, alt.predict(t_va)), 5),
    }


def main():
    integrity = verify_split_integrity()
    train, val, test = load_partitions()
    report = {
        "limitation": LIMITATION,
        "component": "member3_eda_and_clustering_diagnostics",
        "split_integrity": integrity,
        "missingness": missingness_audit(train, val, test),
        "near_duplicates": near_duplicate_audit(train, val, test),
        "distributions_and_correlations": distribution_and_outlier_eda(train),
        "clustering_diagnostics": clustering_diagnostics(train, val, test),
    }
    write_json(OUTPUT, report)
    print(f"Wrote Member 3 EDA & clustering diagnostics to {OUTPUT}")


if __name__ == "__main__":
    main()
