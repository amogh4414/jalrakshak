"""
Standalone runner for Member 1 (pH Regression) inside JalRakshak_Final_Submission.

Usage (from submission root):
    python submission/Member_1/src/run_member1.py --demo      # Load saved Ridge artifact & run example inference
    python submission/Member_1/src/run_member1.py --metrics   # Print verified holdout/validation metrics

Notice:
    This runner uses relative paths into artifacts/ and
    the project root so it works anywhere without hardcoded local paths.
    It does NOT retrain or overwrite the frozen Phase 3 artifact.
"""
import argparse
import json
import sys
from pathlib import Path

import joblib
import pandas as pd

SUBMISSION_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = SUBMISSION_ROOT
SHARED_DIR = SUBMISSION_ROOT
sys.path.insert(0, str(BACKEND_DIR))

from jalrakshak.schema import LIMITATION, PH_FEATURES


def show_metrics():
    report = json.loads((SUBMISSION_ROOT / "evaluation" / "regression.json").read_text(encoding="utf-8"))
    print("Selected model:", report["selected"])
    print("Train measured targets:", report["train_measured_target_n"])
    for split in ("validation", "test"):
        print(f"\n[{split.upper()}]")
        for name, vals in report[split].items():
            print(f"  {name:14s}  n={vals['n']}  MAE={vals['mae']:.4f}  RMSE={vals['rmse']:.4f}  R2={vals['r2']:.4f}")
    print("\nLimitation:", LIMITATION)


def run_demo():
    artifact = SHARED_DIR / "artifacts" / "regression.joblib"
    manifest = json.loads((SHARED_DIR / "artifacts" / "regression.json").read_text(encoding="utf-8"))
    model = joblib.load(artifact)
    # Clearly labelled illustrative EXAMPLE (not a live citizen record or certification):
    example = {
        "Hardness": 195.0, "Solids": 21000.0, "Chloramines": 7.0,
        "Sulfate": 330.0, "Conductivity": 420.0, "Organic_carbon": 14.0,
        "Trihalomethanes": 66.0, "Turbidity": 3.9,
    }
    frame = pd.DataFrame([[example[c] for c in PH_FEATURES]], columns=list(PH_FEATURES), dtype=float)
    pred_ph = float(model.predict(frame)[0])
    print("Loaded artifact:", artifact.relative_to(SUBMISSION_ROOT))
    print("Selected model:", manifest["selected"], "| sklearn:", manifest["sklearn_version"])
    print("Example input (8 predictors, ph excluded):", example)
    print(f"Predicted pH estimate: {pred_ph:.4f} pH (weak context only; R²=0.007 on holdout)")
    print("Limitation:", LIMITATION)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="Run saved Ridge artifact on an illustrative example")
    parser.add_argument("--metrics", action="store_true", help="Display verified regression evaluation metrics")
    args = parser.parse_args()
    if args.demo:
        run_demo()
    if args.metrics or not args.demo:
        show_metrics()
