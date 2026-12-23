"""District-held-out, forward-in-time CGWB groundwater profile experiment."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
from threadpoolctl import threadpool_limits

from .optimize_profiles import evaluate, usable
from .training import ARTIFACTS, DATA, SEED, digest, load_partitions, pipeline, write_json

SOURCE = DATA / "external" / "cgwb_karnataka.csv"
FIELDS = ["ph", "Conductivity", "Hardness", "Sulfate"]
PANELS = {"chemistry": FIELDS, "mineralization": FIELDS[1:]}
# Group the successor district with its parent to keep both on the same side.
DISTRICTS = {
    "Ballari": "Bellary", "Vijayanagara": "Bellary", "Belagavi": "Belgaum",
    "Bengaluru Rural": "Bangalore Rural", "Bengaluru Urban": "Bangalore Urban",
    "Chamarajanagar a": "Chamarajanagar", "Chikballapura": "CHIKBALLAPURA",
    "Chikmagaluru": "Chikkamagalur", "Dakshina Kannada": "Dakshin Kannada",
    "Ramnagara": "RAMANAGARA", "Shivmoga": "Shimoga",
}
DEFAULT_DIR = ARTIFACTS / "cgwb-profiles"


def load_groundwater():
    raw = pd.read_csv(SOURCE)
    if raw.isna().any().any() or not np.isfinite(raw[FIELDS]).all().all():
        raise ValueError("Incomplete extract. Reconcile against both source tables before training.")
    if (raw[FIELDS] < 0).any().any() or (raw.ph > 14).any():
        raise ValueError("Invalid chemistry.")
    for campaign, count in [("2019-20", 818), ("2022-23", 1224)]:
        if sorted(raw.loc[raw.campaign == campaign, "serial"]) != list(range(1, count + 1)):
            raise ValueError(f"Unexpected source serials in {campaign}.")
    raw["district"] = raw.district.replace(DISTRICTS)
    raw["site_key"] = raw.site.str.lower().str.replace("[^a-z0-9]", "", regex=True)
    ambiguous = (raw.duplicated(["campaign", "district", "site_key"], keep=False)
                 | raw.duplicated(FIELDS, keep=False))
    frame = raw.loc[~ambiguous].copy()
    early = frame.loc[frame.campaign == "2019-20"]
    late = frame.loc[frame.campaign == "2022-23"]
    if len(raw) != 2042 or set(early.district) != set(late.district):
        raise ValueError("Unexpected campaign or unmatched district.")
    audit = {"source_sha256": digest(SOURCE), "source_rows": len(raw), "retained": len(frame),
             "missing": raw[FIELDS].isna().sum().to_dict(),
             "quarantined": raw.loc[ambiguous, ["campaign", "serial"]].to_dict("records"),
             "ranges": {name: group[FIELDS].agg(["min", "max"]).to_dict()
                        for name, group in raw.groupby("campaign")},
             "reported_sulfate_zeros": {name: int((group.Sulfate == 0).sum())
                                         for name, group in raw.groupby("campaign")}}
    return early, late, audit


def partitions(early, late):
    names = sorted(early.district.unique())
    blocks = np.array_split(np.random.default_rng(SEED).permutation(names), 5)
    for i, holdout in enumerate(blocks):
        val = blocks[(i + 1) % len(blocks)]
        yield (early[~early.district.isin([*val, *holdout])],
               early[early.district.isin(val)], late[late.district.isin(holdout)])


def fit(data, k, seed=SEED):
    return pipeline(KMeans(n_clusters=k, n_init=25, random_state=seed), scale=True).fit(data)


def select(train, validation, geometry):
    # Fixed coverage, positive per-group silhouettes and district-refit stability.
    results, choices = {}, {}
    for k in (2, 3, 4):
        model = fit(train, k)
        labels = model.predict(validation)
        entry = evaluate(geometry, labels)
        results[str(k)] = entry
        stability = []
        for seed in range(SEED + 1, SEED + 9):
            groups = train.index.unique().to_series().sample(frac=.8, random_state=seed)
            subset = train.loc[train.index.isin(groups)]
            stability.append(adjusted_rand_score(labels, fit(subset, k, seed).predict(validation)))
        entry["stability_ari"] = float(np.mean(stability))
        if usable(entry, len(validation)) and entry["stability_ari"] >= .60:
            choices[k] = model
    # A fixed k=2 reference remains measurable even when no k qualifies.
    selected = max(choices, key=lambda k: results[str(k)]["silhouette"], default=None)
    return choices.get(selected), {"selected_k": selected, "trials": results}


def summarize(folds, method, cohort="test"):
    entries = [fold[cohort][method] for fold in folds]
    valid = [entry for entry in entries if entry.get("silhouette") is not None]
    weights = [sum(entry["counts"].values()) for entry in valid]
    return {"scored_folds": len(valid), "scored_rows": sum(weights),
            "weighted_silhouette": float(np.average([e["silhouette"] for e in valid], weights=weights))
            if valid else None, "fold_silhouettes": [e.get("silhouette") for e in entries],
            "folds_passing_size_and_separation": sum(usable(e, sum(e["counts"].values())) for e in valid)}


def compare(early, late, original, fields, path):
    path.mkdir()
    folds = []
    for i, (train, val, test) in enumerate(partitions(early, late)):
        x = train.set_index("district")[fields]
        local = original[fields]
        pooled = pd.concat([local, x], ignore_index=True)
        fixed = fit(x, 2)
        geometry = fixed[:-1]
        candidate, selection = select(x, val[fields], geometry.transform(val[fields]))
        # Original rows retain their training-only median preprocessing.
        models = {"original_only": fit(local, 2), "pooled": fit(pooled, 2), "cgwb_k2": fixed}
        if candidate is not None:
            models["selected"] = candidate
        result = {"fold": i, "train_districts": sorted(train.district.unique()),
                  "validation_districts": sorted(val.district.unique()), "test_districts": sorted(test.district.unique()),
                  "rows": [len(x), len(val), len(test)], "validation": selection,
                  "test": {"selected": {}}, "in_range": {}}
        # Evaluate all methods in identical, earlier CGWB training geometry within each fold.
        test_geometry = geometry.transform(test[fields])
        # Measure operational coverage separately. Never filter the primary test score.
        inside = (test[fields].ge(x.min()) & test[fields].le(x.max())).all(axis=1).to_numpy()
        for name, fitted in models.items():
            labels = fitted.predict(test[fields])
            result["test"][name] = evaluate(test_geometry, labels)
            if name != "selected":
                result["in_range"][name] = evaluate(test_geometry[inside], labels[inside])
        joblib.dump(fixed, path / f"k2-fold-{i}.joblib", compress=3)
        if candidate is not None and selection["selected_k"] != 2:
            joblib.dump(candidate, path / f"selected-fold-{i}.joblib", compress=3)
        folds.append(result)
    summary = {method: summarize(folds, method) for method in folds[0]["test"]}
    for method in folds[0]["in_range"]:
        summary[method]["in_range"] = summarize(folds, method, "in_range")
    summary["cgwb_k2"]["weighted_validation_silhouette"] = float(np.average(
        [f["validation"]["trials"]["2"]["silhouette"] for f in folds],
        weights=[f["rows"][1] for f in folds]))
    return {"fields": fields, "folds": folds, "summary": summary}


def save_regional_model(early, output, evaluation):
    """Refit the fixed two-group mineralization reference on the earlier wave only."""
    panel = evaluation["panels"]["mineralization"]
    x = early[panel["fields"]]
    model = fit(x, 2)
    groups = x.groupby(model.predict(x))
    medians = groups.median()
    higher = medians.Conductivity.idxmax()
    if not (medians.loc[higher] > medians.loc[1 - higher]).all():
        raise ValueError("Training medians no longer support the mineralization labels.")
    model_path = output / "mineralization.joblib"
    joblib.dump(model, model_path, compress=3)
    write_json(output / "mineralization.json", {
        "model_id": "cgwb-karnataka-2019-20-k2-v1", "sklearn_version": sklearn.__version__,
        "source_sha256": evaluation["source"]["source_sha256"], "model_sha256": digest(model_path),
        "features": panel["fields"], "training_ranges": x.agg(["min", "max"]).to_dict(),
        "profiles": {str(k): {"label": ("Higher" if k == higher else "Lower") + " mineralization profile",
                              "medians": medians.loc[k].to_dict(), "training_count": int(count)}
                     for k, count in groups.size().items()},
        "evaluation": panel["summary"]["cgwb_k2"], "scope": evaluation["scope"],
    })


def train_models(output):
    early, late, audit = load_groundwater()
    original, _, _ = load_partitions()
    output.mkdir(parents=True, exist_ok=False)
    result = {"sklearn_version": sklearn.__version__, "seed": SEED, "source": audit,
              "original_split": digest(DATA / "cleaned.csv"), "panels": {},
              "scope": "Descriptive Karnataka groundwater chemistry only. No potability labels or safety inference."}
    for panel, fields in PANELS.items():
        result["panels"][panel] = compare(early, late, original, fields, output / panel)
        print(panel, json.dumps(result["panels"][panel]["summary"], indent=2), flush=True)
    write_json(output / "evaluation.json", result)
    save_regional_model(early, output, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_DIR)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        train_models(args.output)


if __name__ == "__main__":
    main()
