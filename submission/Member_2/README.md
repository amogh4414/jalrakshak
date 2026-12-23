# Member 2 — Potability Classification & Independent Anomaly Detection

> For the GitHub layout, run commands from the [repository root](../../README.md). The shared code lives in [jalrakshak](../../jalrakshak/), metrics in [evaluation](../../evaluation/) and trained pipelines in [artifacts](../../artifacts/). The source walk-throughs use the original submission filenames.

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

Member 2 owns the two **strictly independent** screening signals in JalRakshak over the 9 physicochemical water-quality measurements (`ph`, `Hardness`, `Solids`, `Chloramines`, `Sulfate`, `Conductivity`, `Organic_carbon`, `Trihalomethanes`, `Turbidity`):

1. **Supervised Classifier (`RandomForestClassifier`)** — Estimates similarity to historical dataset rows labeled `Potability == 0` (the non-potable follow-up event class). Selected over a prior-only baseline (`DummyClassifier`) and scaled `LogisticRegression`, using a validation-calibrated **40% review budget** (`REVIEW_BUDGET = 0.40`, cutoff `0.655287`).
2. **Unsupervised Anomaly Detector (`IsolationForest`)** — Fitted **only** on the 9 numeric measurements with strict zero-label isolation (never seeing `Potability`, classifier probabilities, or classifier thresholds). Flags geometrically rare multivariate combinations using a validation **10% anomaly budget** (`ANOMALY_BUDGET = 0.10`, cutoff `0.488370`, higher = more unusual).

Running both models independently lets operators inspect **disagreements** (292 of 656 holdout rows): cases where the classifier flags a sample without unusual chemistry (e.g., `WQ-0047`), and cases where Isolation Forest flags rare chemistry that the classifier does not prioritize (e.g., `WQ-0113`).

---

## Directory Layout

```text
Member_2/
├── README.md                                       # This guide
├── CODE_EXPLANATION.md                             # Line-by-line walkthrough of all 3 scripts
├── PREPROCESSING_EXPLANATION.md                    # Split, imputation, scaling & outlier decisions
├── MODEL_RESULTS.md                                # Validation/holdout metrics, Phase 3 comparisons & charts
├── VIVA_QUESTIONS.md                               # 28 JalRakshak-specific viva Q&A
├── evaluation/
│   ├── classification.json                         # Validation, holdout & availability-slice metrics
│   ├── anomaly.json                                # Cutoff, validation/holdout flag rates & disagreement counts
│   ├── classification_confusion_matrix.png         # Holdout confusion matrix (n=656, thr=0.655)
│   ├── classification_feature_importance.png       # RF Mean Decrease in Gini Impurity across 9 features
│   ├── anomaly_score_distribution.png              # Holdout -score_samples histogram with 0.4884 cutoff
│   └── anomaly_pca_visualization.png               # Train-fitted PCA (26.5% var) highlighting 71 flags & WQ-0113
└── src/
    ├── __init__.py                                 # Package marker
    ├── member2_screening.py                        # Training, calibration, holdout eval & disagreement export
    ├── phase3_finalize.py                          # SHA-256 verification, 292-ID parity check & deviation_reference
    └── run_member2.py                              # Standalone demo & metrics CLI runner
```

---

## Quick Start (Exact Run Commands)

Run from the submission root (`JalRakshak_Final_Submission/`):

```powershell
# Run both the illustrative demo inference and verified holdout metrics
python submission/Member_2/src/run_member2.py --demo --metrics

# Run only the saved-artifact demo example
python submission/Member_2/src/run_member2.py --demo

# Print only the verified holdout metrics and disagreement summary
python submission/Member_2/src/run_member2.py --metrics
```

Verified output from `python submission/Member_2/src/run_member2.py --demo --metrics`:

```text
Illustrative example input: {'ph': 7.73, 'Hardness': 252.3, 'Solids': 36477.7, 'Chloramines': 8.39, 'Sulfate': 426.5, 'Conductivity': 339.4, 'Organic_carbon': 17.49, 'Trihalomethanes': 60.48, 'Turbidity': 3.72}
Classifier class-0 score: 0.5357 (thr 0.6553) -> flag=False
Anomaly score:            0.4901 (cut 0.4884) -> flag=True
Limitation: Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.
Classifier: random_forest | threshold=0.655287 (val review cap=40%)
  Holdout (n=656): class-0 P=0.7349 R=0.4575 F1=0.5639 AP=0.7307 ROC-AUC=0.6665
  Confusion matrix [[TP, FN], [FP, TN]] (0=event): [[183, 217], [66, 190]]

Anomaly Detector: IsolationForest | cutoff=0.488370 (10% val budget)
  Holdout flagged: 71 / 656 (10.8%)
  Disagreements: cls-only=235, ano-only=57

Limitation: Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.
```

> **Note:** The `--demo` input is a clearly labelled illustrative example, not real citizen water data.

---

## Shared Model Artifacts

To avoid duplicating binary models across member folders, all frozen artifacts live once under `artifacts/` (with `scikit-learn==1.9.1`, `numpy==2.4.6`, `pandas==3.0.3`, `joblib==1.6.0`):

| Artifact | Purpose | Key Metadata / SHA-256 |
|---|---|---|
| `artifacts/classification.joblib` | Fitted incumbent `Pipeline(SimpleImputer → RandomForestClassifier)` | `9564ec51a4b6872b09c93a0a441577587ab084555621e066882f2b8abf7a26aa` |
| `artifacts/classification.json` | Manifest: features, `split_id`, `training_ranges`, `threshold=0.655286688822873`, `event_class=0` | `selected: "random_forest"` |
| `artifacts/anomaly.joblib` | Fitted `Pipeline(SimpleImputer → IsolationForest)` | `7c13d66301fd907afdfa9114bbfab3c64e20d7cd71e9b494b32480b5ce65a50f` |
| `artifacts/anomaly.json` | Manifest: `cutoff=0.488370142331003`, `score_direction`, **and `deviation_reference`** | Restored by `phase3_finalize.py` |
| `artifacts/comparators/classification-prior.joblib` | Saved `DummyClassifier(strategy="prior")` comparator | Baseline |
| `artifacts/comparators/classification-logistic.joblib` | Saved scaled `LogisticRegression(max_iter=500)` comparator | Linear comparator |

All artifacts are pinned to frozen split `split_id`: `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`.

---

## Important Warning: `phase3_finalize.py` and `deviation_reference`

> **WARNING:** Re-running `member2_screening.py` calls `save_component("anomaly", ...)`, which **overwrites `artifacts/anomaly.json` without `deviation_reference`**.
>
> Without `deviation_reference`, the dashboard/API (`jalrakshak/member4_api.py`) cannot compute the descriptive top-3 IQR feature offsets (`(observed - median) / IQR`) shown on anomaly-flagged samples.
>
> Whenever `member2_screening.py` is re-run in a full backend workspace that includes the frozen dataset and Phase 3 validation output, **always run `phase3_finalize.py` afterward** to verify SHA-256 checksums, confirm all 292 disagreement IDs, write `evaluation/phase3/holdout.json`, and re-attach `deviation_reference` to `artifacts/anomaly.json`.

---

## Key Holdout Results at a Glance (`n = 656`)

| Signal | Metric | Value |
|---|---|---|
| **Random Forest Classifier** (`thr = 0.6553`) | Confusion Matrix `[[TP, FN], [FP, TN]]` (0 = event) | `[[183, 217], [66, 190]]` |
| | Class-0 Precision / Recall / F1 | `0.735` / `0.458` / `0.564` |
| | Average Precision (AP) / ROC-AUC | `0.731` / `0.666` |
| | Holdout Flagged (`predicted 0`) | `249 / 656` (`38.0%`) |
| **Isolation Forest** (`cutoff = 0.4884`) | Holdout Flagged (`-score_samples >= cutoff`) | `71 / 656` (`10.8%`) |
| **Cross-Model Disagreements** | Classifier-only / Anomaly-only / Total | `235` / `57` / `292` |

### Evaluation Charts

- [Classification Confusion Matrix (`evaluation/classification_confusion_matrix.png`)](evaluation/classification_confusion_matrix.png)
- [Random Forest Feature Importances (`evaluation/classification_feature_importance.png`)](evaluation/classification_feature_importance.png)
- [Anomaly Score Distribution (`evaluation/anomaly_score_distribution.png`)](evaluation/anomaly_score_distribution.png)
- [Anomaly PCA Visualization (`evaluation/anomaly_pca_visualization.png`)](evaluation/anomaly_pca_visualization.png)

For full tables and Phase 3 model comparisons, see [MODEL_RESULTS.md](MODEL_RESULTS.md).

---

## Troubleshooting

| Issue | Likely Cause | Fix |
|---|---|---|
| `FileNotFoundError` when running `run_member2.py` | Command was run from inside `Member_2/` instead of `JalRakshak_Final_Submission/` | Still fine for `run_member2.py` because it computes `SUBMISSION_ROOT = Path(__file__).resolve().parents[2]`, but always use `python submission/Member_2/src/run_member2.py --demo --metrics` from the submission root. |
| `ModuleNotFoundError: No module named 'jalrakshak'` | `Member_4/backend` is missing or moved | `run_member2.py` adds `SUBMISSION_ROOT / "Member_4" / "backend"` to `sys.path`. Ensure the full submission directory layout is intact. |
| `ImportError: attempted relative import with no known parent package` | Running `python Member_2/src/member2_screening.py` directly | `member2_screening.py` and `phase3_finalize.py` are package reference copies using relative imports (`.schema`, `.training`). Execute them as modules from `Member_4/backend`: `python -m jalrakshak.member2_screening` and `python -m jalrakshak.phase3_finalize`. |
| `FileNotFoundError: .../data/cleaned.csv` during retraining | Frozen raw/cleaned CSV is not bundled inside `Shared_Resources/` | Inference and metrics verification (`run_member2.py --demo --metrics`) require no CSV. To retrain, place the verified frozen `cleaned.csv` matching `split_id` `44a7bf61...` under `data/` (see [PREPROCESSING_EXPLANATION.md](PREPROCESSING_EXPLANATION.md)). |
| `RuntimeError: Frozen model or split differs for ...` in `phase3_finalize.py` | Re-trained model bytes changed SHA-256 hash relative to `evaluation/phase3/validation.json` | Expected if models were re-fitted. `phase3_finalize.py` only verifies the **retained** Phase 2/3 frozen artifacts; do not bypass checksum checks. |
| Missing `deviations` list on flagged samples in the API/dashboard | `member2_screening.py` overwrote `artifacts/anomaly.json` | Re-run `python -m jalrakshak.phase3_finalize` from `Member_4/backend` to restore `deviation_reference`. |
| `InconsistentVersionWarning` from scikit-learn | Local environment does not match pinned version | Install `Shared_Resources/requirements.txt` (`scikit-learn==1.9.1`, `numpy==2.4.6`, `pandas==3.0.3`, `joblib==1.6.0`). |
