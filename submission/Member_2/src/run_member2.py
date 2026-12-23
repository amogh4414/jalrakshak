"""
Standalone runner for Member 2 (Classification & Anomaly Detection).

Usage (from submission root):
    python submission/Member_2/src/run_member2.py --demo      # Run saved RF & IF artifacts on an example
    python submission/Member_2/src/run_member2.py --metrics   # Print verified holdout metrics & disagreements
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
    cls_r = json.loads((EVAL_DIR / "classification.json").read_text(encoding="utf-8"))
    ano_r = json.loads((EVAL_DIR / "anomaly.json").read_text(encoding="utf-8"))
    sel = cls_r["selected"]
    t_rf = cls_r["test"][sel]
    pc0 = t_rf["per_class"]["0"]
    print(f"Classifier: {sel} | threshold={cls_r['thresholds'][sel]:.6f} (val review cap={cls_r['validation_review_budget']:.0%})")
    print(f"  Holdout (n={t_rf['n']}): class-0 P={pc0['precision']:.4f} R={pc0['recall']:.4f} F1={pc0['f1-score']:.4f} AP={t_rf['average_precision_class_0']:.4f} ROC-AUC={t_rf['roc_auc_class_0']:.4f}")
    print(f"  Confusion matrix [[TP, FN], [FP, TN]] (0=event): {t_rf['confusion_matrix_labels_0_1']}")
    print(f"\nAnomaly Detector: IsolationForest | cutoff={ano_r['cutoff']:.6f} (10% val budget)")
    print(f"  Holdout flagged: {ano_r['test_flagged']} / {ano_r['test_n']} ({ano_r['test_flag_fraction']:.1%})")
    print(f"  Disagreements: cls-only={ano_r['classification_without_anomaly']}, ano-only={ano_r['anomaly_without_classification']}")
    print("\nLimitation:", LIMITATION)


def run_demo():
    rf = joblib.load(SHARED_DIR / "artifacts" / "classification.joblib")
    rf_meta = json.loads((SHARED_DIR / "artifacts" / "classification.json").read_text(encoding="utf-8"))
    ifo = joblib.load(SHARED_DIR / "artifacts" / "anomaly.joblib")
    if_meta = json.loads((SHARED_DIR / "artifacts" / "anomaly.json").read_text(encoding="utf-8"))
    # Clearly labelled illustrative EXAMPLE (not real citizen data):
    example = {
        "ph": 7.73, "Hardness": 252.3, "Solids": 36477.7, "Chloramines": 8.39,
        "Sulfate": 426.5, "Conductivity": 339.4, "Organic_carbon": 17.49,
        "Trihalomethanes": 60.48, "Turbidity": 3.72,
    }
    frame = pd.DataFrame([[example[c] for c in FEATURES]], columns=list(FEATURES), dtype=float)
    cls_score = float(rf.predict_proba(frame)[0, list(rf.classes_).index(0)])
    cls_flag = cls_score >= rf_meta["threshold"]
    ano_score = float(-ifo.score_samples(frame)[0])
    ano_flag = ano_score >= if_meta["cutoff"]
    print("Illustrative example input:", example)
    print(f"Classifier class-0 score: {cls_score:.4f} (thr {rf_meta['threshold']:.4f}) -> flag={cls_flag}")
    print(f"Anomaly score:            {ano_score:.4f} (cut {if_meta['cutoff']:.4f}) -> flag={ano_flag}")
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
