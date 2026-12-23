"""Optional CGWB comparison. Always use the original, measured inputs."""
import json
import logging

import joblib
import pandas as pd
import sklearn

from .training import digest

FIELDS = ("Conductivity", "Hardness", "Sulfate")
MODEL_ID = "cgwb-karnataka-2019-20-k2-v1"


def load_regional(directory):
    path = directory / "cgwb-profiles" / "mineralization.joblib"
    if not path.exists():
        return None
    try:
        meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        if (meta["model_id"] != MODEL_ID or tuple(meta["features"]) != FIELDS
                or meta["sklearn_version"] != sklearn.__version__ or digest(path) != meta["model_sha256"]):
            raise ValueError("Incompatible regional artifact.")
        model = joblib.load(path)
        if (tuple(model.feature_names_in_) != FIELDS or model["model"].n_clusters != 2
                or set(meta["profiles"]) != {"0", "1"} or set(meta["training_ranges"]) != set(FIELDS)
                or not isinstance(meta["evaluation"]["weighted_silhouette"], (int, float))):
            raise ValueError("Incompatible regional profile.")
        return model, meta
    except Exception:
        logging.getLogger(__name__).warning("Regional groundwater comparison disabled due to invalid artifact.")
        return None


def regional_profile(bundle, sample):
    unavailable = {"status": "unavailable", "model_id": MODEL_ID}
    if bundle is None:
        return {**unavailable, "reason": "Regional comparison model unavailable."}
    model, meta = bundle
    if any(sample.get(key) is None for key in FIELDS):
        return {**unavailable, "reason": "Requires measured conductivity, total hardness and sulfate."}
    try:
        for key, bounds in meta["training_ranges"].items():
            if not bounds["min"] <= sample[key] <= bounds["max"]:
                return {**unavailable, "reason": f"{key} is outside the regional training range."}
        inputs = {key: sample[key] for key in FIELDS}
        label = str(model.predict(pd.DataFrame([inputs], columns=FIELDS, dtype=float))[0])
        profile = meta["profiles"][label]
        return {"status": "ok", "model_id": MODEL_ID, "label": profile["label"],
                "measured": inputs, "training_medians": profile["medians"], "limitation": meta["scope"]}
    except (KeyError, TypeError, ValueError, OverflowError, FloatingPointError):
        return {**unavailable, "reason": "Regional comparison could not be calculated."}
