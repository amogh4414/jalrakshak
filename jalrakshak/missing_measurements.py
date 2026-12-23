"""Runtime gate for independently validated missing-measurement estimates."""
import json
from math import isfinite

import joblib
import pandas as pd
import sklearn

from .schema import FEATURES

INSUFFICIENT = "Insufficient data — laboratory testing required."


def pattern_key(fields):
    return ",".join(field for field in FEATURES if field in fields)


def load_estimators(directory, split_ids, max_missing=2):
    """Only load allowlisted target models matching the screening artifact split."""
    if not (directory / "manifest.json").is_file():
        return {}, {}
    try:
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if (tuple(manifest["features"]) != FEATURES or split_ids != {manifest["split_id"]}
                or manifest.get("sklearn_version") != sklearn.__version__
                or manifest["max_missing"] != max_missing):
            return {}, {}
        approved = manifest["approved"]
        if not isinstance(approved, dict):
            return {}, {}
        targets = set()
        for pattern, radii in approved.items():
            fields = pattern.split(",")
            if (pattern != pattern_key(fields) or not 1 <= len(fields) <= max_missing
                    or set(fields) != set(radii) or any(not isfinite(radius) or radius < 0 for radius in radii.values())):
                return {}, {}
            targets.update(fields)
        models = {target: joblib.load(directory / f"{target}.joblib") for target in targets}
        if any(tuple(model.feature_names_in_) != tuple(field for field in FEATURES if field != target)
               for target, model in models.items()):
            return {}, {}
        return models, manifest
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ImportError, EOFError):
        return {}, {}


def measurement_evidence(sample, missing, estimators, manifest):
    measured = {feature: value for feature, value in sample.items() if value is not None}
    evidence = {"policy": "validated", "status": "measured", "measured": measured,
                "estimated": {}, "unavailable": list(missing), "message": None}
    if not missing:
        return evidence
    validated = manifest.get("approved", {}).get(pattern_key(missing), {})
    ranges = manifest.get("training_ranges", {})
    if (not validated or any(feature not in ranges or not ranges[feature][0] <= value <= ranges[feature][1]
                             for feature, value in measured.items())):
        return {**evidence, "status": "insufficient", "message": INSUFFICIENT}

    estimates = {}
    for target in missing:
        values = {feature: sample[feature] for feature in FEATURES if feature != target}
        try:
            row = pd.DataFrame([values], dtype=float)
            prediction = float(estimators[target].predict(row)[0])
            if not isfinite(prediction):
                raise ValueError("Non-finite estimate")
            ceiling = 14 if target == "ph" else float("inf")
            value = min(ceiling, max(0.0, prediction))
            radius = validated[target]
            lower, upper = max(0.0, value - radius), min(ceiling, value + radius)
            if not all(isfinite(bound) for bound in (value, lower, upper)) or lower > upper:
                raise ValueError("Invalid prediction interval")
        except (KeyError, TypeError, ValueError, OverflowError, FloatingPointError):
            return {**evidence, "status": "insufficient", "message": INSUFFICIENT}
        estimates[target] = {"value": value, "lower": lower, "upper": upper,
                             "nominal_coverage": manifest["coverage"]}
    return {**evidence, "status": "estimated", "estimated": estimates, "unavailable": [],
            "message": "Screening uses estimated measurements. Verify estimates by laboratory testing."}
