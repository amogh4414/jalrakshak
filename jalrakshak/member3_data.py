"""Audit the raw CSV and freeze one deduplicated data split for all members."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from .schema import FEATURES, LIMITATION
from .training import DATA, REPORTS, SEED, digest, write_json


def prepare(path, source, *, data_dir=None, reports_dir=None):
    data_dir = data_dir or DATA
    reports_dir = reports_dir or REPORTS
    frame = pd.read_csv(path, float_precision="round_trip")
    expected = [*FEATURES, "Potability"]
    if list(frame.columns) != expected:
        raise ValueError(f"Expected columns {expected}; received {list(frame.columns)}")
    frame = frame.apply(pd.to_numeric, errors="raise")
    if set(frame.Potability.unique()) != {0, 1}:
        raise ValueError("Potability must contain both binary labels and no nulls.")
    measurements = frame[list(FEATURES)]
    if np.isinf(measurements).any().any() or (measurements < 0).any().any() or (frame.ph > 14).any():
        raise ValueError("Nonfinite or unsupported measurements found. Review before splitting.")

    frame.insert(0, "row_id", [f"WQ-{i:04d}" for i in range(1, len(frame) + 1)])
    clean = frame.drop_duplicates(subset=expected).copy()
    repeated = clean.duplicated(subset=list(FEATURES), keep=False)
    # After identical rows are removed, any repeated measurement vector has conflicting labels.
    clean = clean.loc[~repeated].copy()
    train, rest = train_test_split(clean, test_size=0.4, stratify=clean.Potability, random_state=SEED)
    validation, test = train_test_split(rest, test_size=0.5, stratify=rest.Potability, random_state=SEED)
    for label, subset in (("train", train), ("validation", validation), ("test", test)):
        clean.loc[subset.index, "split"] = label

    data_dir.mkdir(parents=True, exist_ok=True)
    # Match the frozen CRLF line endings so split_sha256 is identical across Windows/macOS/Linux.
    clean.to_csv(data_dir / "cleaned.csv", index=False, lineterminator="\r\n")
    write_json(reports_dir / "dataset_audit.json", {
        "limitation": LIMITATION, "download_source": source, "sha256": digest(path),
        "columns": expected, "raw_rows": len(frame), "clean_rows": len(clean),
        "missing": {key: int(frame[key].isna().sum()) for key in expected},
        "label_counts": {str(key): int(value) for key, value in frame.Potability.value_counts().items()},
        "duplicates_removed": len(frame) - len(clean) - int(repeated.sum()),
        "conflicting_rows_removed": int(repeated.sum()),
        "split_counts": {key: int(value) for key, value in clean.split.value_counts().items()},
        "split_sha256": digest(data_dir / "cleaned.csv"), "seed": SEED,
        "training_statistics": train[list(FEATURES)].describe().to_dict(),
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("--source", required=True, help="Actual source URL for these bytes")
    args = parser.parse_args()
    prepare(args.csv, args.source)
