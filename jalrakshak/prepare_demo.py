"""Rebuild private, row-level demo assets from the audited CSV and frozen models."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import member3_data
from .member2_screening import class_zero_scores
from .schema import FEATURES, PH_FEATURES
from .training import ARTIFACTS, DATA, REPORTS, ROOT, digest, load_partitions

URL = ("https://raw.githubusercontent.com/jefftrojan/water-quality-analysis/"
       "f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv")
PRESETS = [
    ("dual", "Dual flagged", "Both classifier and anomaly flagged", "WQ-2750"),
    ("cls_only", "Classifier only", "High class-0 score, typical pattern", "WQ-1738"),
    ("ano_only", "Anomaly only", "Unusual measurement pattern, low class-0 score", "WQ-2097"),
    ("below", "Below cutoffs", "Neither model triggered a review flag", "WQ-0315"),
    ("missing", "Missing sulfate", "Illustrates verification of missing measurements", "WQ-0015"),
]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def prepare_split(download):
    audit = read(REPORTS / "dataset_audit.json")
    raw = DATA / "water_potability.csv"
    if not raw.exists() and download:
        with urlopen(URL, timeout=45) as response:
            data = response.read(2_000_000)
        if hashlib.sha256(data).hexdigest() != audit["sha256"]:
            raise ValueError("Unexpected CSV checksum. No data was installed.")
        raw.write_bytes(data)
    if not raw.exists() or digest(raw) != audit["sha256"]:
        raise ValueError("Supply the audited CSV as described in data/README.md or use --download.")
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        member3_data.prepare(raw, audit["download_source"], data_dir=folder, reports_dir=folder)
        clean = folder / "cleaned.csv"
        if digest(clean) != audit["split_sha256"]:
            raise ValueError("Re-created partition does not match the frozen split.")
        (DATA / "cleaned.csv").write_bytes(clean.read_bytes())
    return audit


def generate(audit):
    names = ("regression", "classification", "anomaly", "cluster")
    reports = {key: read(REPORTS / f"{key}.json") for key in names}
    meta = {key: read(ARTIFACTS / f"{key}.json") for key in names}
    hashes = read(REPORTS / "phase3/holdout.json")["model_hashes_verified"]
    for name in names:
        if meta[name]["split_id"] != audit["split_sha256"] or digest(ARTIFACTS / f"{name}.joblib") != hashes[name]:
            raise ValueError(f"{name} does not match the published frozen release.")
    models = {key: joblib.load(ARTIFACTS / f"{key}.joblib") for key in names}
    train, _, test = load_partitions()
    x = test[list(FEATURES)]
    scores = class_zero_scores(models["classification"], x)
    flags = scores >= meta["classification"]["threshold"]
    anomaly = -models["anomaly"].score_samples(x)
    unusual = anomaly >= meta["anomaly"]["cutoff"]
    groups = models["cluster"].predict(x)
    pred = test[["row_id", *FEATURES, "Potability"]].assign(
        classification_score=scores, classification_flag=flags, predicted_dataset_label=np.where(flags, 0, 1),
        anomaly_score=anomaly, anomaly_flag=unusual)
    pred.to_csv(REPORTS / "screening_predictions.csv", index=False)
    pred[flags != unusual].to_csv(REPORTS / "heldout_disagreements.csv", index=False)
    pred.loc[pred.row_id.isin(["WQ-0047", "WQ-0113"]), ["row_id", *FEATURES]].rename(
        columns={"row_id": "sample_id"}).to_csv(REPORTS / "demo_samples.csv", index=False)
    observed = test.dropna(subset=["ph"])
    reg = observed[["row_id", "ph"]].rename(columns={"ph": "observed_ph"})
    for name in ("median", "ridge", "random_forest"):
        model = models["regression"] if name == reports["regression"]["selected"] else joblib.load(
            ARTIFACTS / "comparators" / f"regression-{name}.joblib")
        reg[name] = model.predict(observed[list(PH_FEATURES)])
    reg.to_csv(REPORTS / "regression_predictions.csv", index=False)
    samples = [
        {"id": row.row_id, "f": [None if pd.isna(v) else round(float(v), 3) for v in x.iloc[i]],
         "y": int(row.Potability), "cs": round(float(scores[i]), 4), "cf": bool(flags[i]),
         "pl": int(not flags[i]), "as": round(float(anomaly[i]), 4), "af": bool(unusual[i]), "cl": int(groups[i])}
        for i, row in enumerate(test.itertuples())]
    by_id = {s["id"]: s for s in samples}
    snapshot = {**reports, "samples": samples, "meta": {
        **{k: audit[k] for k in ("split_sha256", "limitation", "raw_rows", "clean_rows",
                                 "missing", "label_counts", "split_counts")},
        "generated_from": "Frozen models and held-out rows", "features": list(FEATURES),
        "training_stats": train[list(FEATURES)].describe().to_dict(),
        "training_ranges": meta["cluster"]["training_ranges"],
        "validation_beats_median": meta["regression"]["validation_beats_median"]},
        "presets": [{"key": k, "label": label, "note": note, "sample": by_id[idx]} for k, label, note, idx in PRESETS],
        "reg_preds": reg[["row_id", "observed_ph", "ridge", "random_forest", "median"]].round(3).values.tolist()}
    (ROOT / "frontend/evaluation_snapshot.json").write_text(json.dumps(snapshot, allow_nan=False), encoding="utf-8")
    print(f"Verified split and generated {len(samples)} held-out records and {len(reg)} measured-pH comparisons.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Fetch the pinned public mirror if the local CSV is missing")
    with threadpool_limits(limits=1):
        generate(prepare_split(parser.parse_args().download))
