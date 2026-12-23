"""Shared paths and pipeline helpers. The API never calls training."""
import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .schema import LIMITATION

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ARTIFACTS = ROOT / "artifacts"
REPORTS = ROOT / "evaluation"
SEED = 42


def write_json(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pipeline(estimator, *, scale=False):
    steps = [("impute", SimpleImputer(strategy="median"))]
    if scale:
        steps.append(("scale", StandardScaler()))
    return Pipeline([*steps, ("model", estimator)])


def load_partitions():
    frame = pd.read_csv(DATA / "cleaned.csv", float_precision="round_trip")
    return tuple(frame.loc[frame.split == name].copy() for name in ("train", "validation", "test"))


def save_component(name, fitted, features, report, **metadata):
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    train, _, _ = load_partitions()
    ranges = {key: [float(train[key].min()), float(train[key].max())] for key in features}
    manifest = {
        "component": name, "version": "1", "features": list(features),
        "sklearn_version": sklearn.__version__, "split_id": digest(DATA / "cleaned.csv"),
        "training_ranges": ranges, "limitation": LIMITATION, **metadata,
    }
    joblib.dump(fitted, ARTIFACTS / f"{name}.joblib", compress=3)
    write_json(ARTIFACTS / f"{name}.json", manifest)
    write_json(REPORTS / f"{name}.json", {"limitation": LIMITATION, **report})


def save_comparators(component, models, selected):
    directory = ARTIFACTS / "comparators"
    directory.mkdir(parents=True, exist_ok=True)
    for name, model in models.items():
        if name != selected:
            joblib.dump(model, directory / f"{component}-{name}.joblib", compress=3)
