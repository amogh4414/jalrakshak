"""
Standalone runner for Member 3 (Data Audit, Clustering & Disagreement Summary).

Usage (from submission root):
    python submission/Member_3/src/run_member3.py --demo      # Assign saved K-Means profile to example
    python submission/Member_3/src/run_member3.py --metrics   # Show verified cluster, audit & disagreement stats
"""
import argparse
import json
import sys
from pathlib import Path

import joblib
import pandas as pd

SUBMISSION_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(SUBMISSION_ROOT))

from jalrakshak.schema import FEATURES, LIMITATION

SHARED_DIR = SUBMISSION_ROOT
EVAL_DIR = SUBMISSION_ROOT / "evaluation"


def show_metrics():
    audit = json.loads((EVAL_DIR / "dataset_audit.json").read_text(encoding="utf-8"))
    clu = json.loads((EVAL_DIR / "cluster.json").read_text(encoding="utf-8"))
    hold = json.loads((SHARED_DIR / "evaluation" / "phase3" / "holdout.json").read_text(encoding="utf-8"))
    print(f"Dataset audit: raw={audit['raw_rows']}, clean={audit['clean_rows']}, splits={audit['split_counts']}")
    print(f"Frozen split_id: {audit['split_sha256']}")
    print(f"\nClustering: selected_k={clu['selected_k']} | holdout silhouette={clu['test']['silhouette']:.4f} | counts={clu['test']['counts']}")
    for k in ("2", "3", "4", "5", "6"):
        m = clu["validation"][k]
        print(f"  k={k}: val_sil={m['silhouette']:.4f}  ARI={m['alternate_seed_ari']:.4f}  counts={m['counts']}")
    # Derive exact 2x2 disagreement table from holdout.json (verified against screening_predictions.csv)
    cm = hold["classification"]["confusion_matrix_labels_0_1"]
    cls_total = cm[0][0] + cm[1][0]
    ano_total = hold["anomaly"]["flagged"]
    cls_only = hold["anomaly"]["classification_without_anomaly"]
    ano_only = hold["anomaly"]["anomaly_without_classification"]
    both = cls_total - cls_only
    neither = hold["anomaly"]["n"] - (cls_only + ano_only + both)
    print(f"\nHeld-out Classification vs Anomaly Disagreement (n={hold['anomaly']['n']}):")
    print(f"  Classifier only: {cls_only} | Anomaly only: {ano_only} | Both: {both} | Neither: {neither}")
    print(f"  Total classifier flags: {cls_total} | Total anomaly flags: {ano_total}")
    print("\nLimitation:", LIMITATION)


def run_demo():
    km = joblib.load(SHARED_DIR / "artifacts" / "cluster.joblib")
    meta = json.loads((SHARED_DIR / "artifacts" / "cluster.json").read_text(encoding="utf-8"))
    example = {
        "ph": 7.1, "Hardness": 195.0, "Solids": 26500.0, "Chloramines": 7.0,
        "Sulfate": 320.0, "Conductivity": 430.0, "Organic_carbon": 14.0,
        "Trihalomethanes": 66.0, "Turbidity": 4.0,
    }
    frame = pd.DataFrame([[example[c] for c in FEATURES]], columns=list(FEATURES), dtype=float)
    cid = int(km.predict(frame)[0])
    prof = meta["profiles"][str(cid)]
    print("Illustrative example input:", example)
    print(f"Assigned cluster {cid}: {prof['label']} (train n={prof['training_count']})")
    print("Salient medians:", {k: round(prof["medians"][k], 2) for k in prof["salient_features"]})
    print("Limitation:", LIMITATION)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    p.add_argument("--metrics", action="store_true")
    args = p.parse_args()
    if args.demo:
        run_demo()
    if args.metrics or not args.demo:
        show_metrics()
