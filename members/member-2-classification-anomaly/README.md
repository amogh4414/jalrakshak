# Member 2 — Classification and Anomaly Detection

**Branch:** `member-2-classification-anomaly`  
**Owned script:** [`jalrakshak/member2_screening.py`](../../jalrakshak/member2_screening.py)  
**Shared dependencies:** [`jalrakshak/schema.py`](../../jalrakshak/schema.py), [`jalrakshak/training.py`](../../jalrakshak/training.py)

## Assigned Task

Own, independently validate, and (if justified on the frozen validation partition) improve both screening detectors:
1. **Dataset-label classifier** targeting class `0` (follow-up event class) under a fixed validation review budget (`REVIEW_BUDGET = 0.40`).
2. **Independent anomaly detector** (`IsolationForest`) fitted solely on the nine physicochemical measurement columns — zero labels, classifier scores, or classifier thresholds may enter it.

## Required Inputs and Expected Outputs

- **Training/evaluation inputs:** `data/cleaned.csv` (generate via [`data/README.md`](../../data/README.md)); `train`: 1,965, `validation`: 655, `test`: 656.
- **Feature order (`FEATURES`, 9 columns, excludes `Potability` and `row_id`):**
  `ph`, `Hardness`, `Solids`, `Chloramines`, `Sulfate`, `Conductivity`, `Organic_carbon`, `Trihalomethanes`, `Turbidity`
- **Expected API output blocks:**
  - `classification`: `status`, `reason`, `artifact_version`, `dataset_label` (`0` or `1`), `score` (class-0 score), `threshold`.
  - `anomaly`: `status`, `reason`, `artifact_version`, `score` (higher = more unusual), `cutoff`, `flag` (boolean), `deviations` (optional Phase 3 list of up to 3 observed training-IQR offsets on flagged samples, `[]` when unflagged).

## Model Artifact Names

- **Classifier pipeline:** `artifacts/classification.joblib` (~1.6 MB, `RandomForestClassifier`)
- **Classifier manifest:** `artifacts/classification.json` (`component: "classification"`, `version: "1"`, `threshold`, `event_class: 0`, `split_id`, `training_ranges`, `sklearn_version`)
- **Anomaly pipeline:** `artifacts/anomaly.joblib` (~548 KB, `IsolationForest`)
- **Anomaly manifest:** `artifacts/anomaly.json` (`component: "anomaly"`, `version: "1"`, `cutoff`, `score_direction: "higher_is_more_unusual"`, `deviation_reference`, `split_id`, `training_ranges`, `sklearn_version`)
- **Comparators:** `artifacts/comparators/classification-prior.joblib`, `artifacts/comparators/classification-logistic.joblib`
- **Evaluation outputs:** `evaluation/classification.json`, `evaluation/anomaly.json` (tracked); `evaluation/screening_predictions.csv`, `evaluation/heldout_disagreements.csv` (gitignored, regenerated locally)

> **Important:** Re-running `python -m jalrakshak.member2_screening` overwrites `artifacts/anomaly.json` without `deviation_reference`. Run `python -m jalrakshak.phase3_finalize` (after validating unchanged hashes) to restore `deviation_reference` for the Phase 3 IQR explanation contract.

## Relevant Evaluation Metrics

Baseline retained in Phase 3 (see [`evaluation/classification.json`](../../evaluation/classification.json), [`evaluation/anomaly.json`](../../evaluation/anomaly.json), and [`PHASE3_RESULTS.md`](../../PHASE3_RESULTS.md)):

- **Classifier (`RandomForest`, threshold `0.6553`, 40% val review cap):**
  - Validation: class-0 precision `0.740`, recall `0.485`, F1 `0.586`, AP `0.741` (Logistic Regression AP `0.603`)
  - Test (`n=656`): class-0 precision `0.735`, recall `0.458`, F1 `0.564`, AP `0.731`, ROC-AUC `0.666`, balanced accuracy `0.600` (flagged `38.0%`)
- **Anomaly detector (`IsolationForest`, cutoff `0.4884`, 10% val budget):**
  - Test (`n=656`): `71` flagged (`10.8%`), `235` classifier-only flags, `57` anomaly-only flags (`292` disagreements)
  - Demo disagreement cases: `WQ-0047` (classifier-only), `WQ-0113` (anomaly-only)
  - Limitation: No anomaly ground truth exists; flag rates describe rarity behavior only.

## Execution Instructions

```powershell
# Ensure data/cleaned.csv exists (see data/README.md)
python -m pip install -r requirements.txt
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'

# Re-run training and evaluation
python -m jalrakshak.member2_screening

# If updating anomaly.json manifest, verify/preserve deviation_reference
python -m jalrakshak.phase3_validate
python -m jalrakshak.phase3_finalize

# Run full contract test suite
python -m unittest -v test_mvp
```

## Integration Contract

- Follow [`API_CONTRACT.md`](../../API_CONTRACT.md) (`schema_version: "1"`).
- Keep the classifier and anomaly detector strictly independent during training and inference.
- Never label outputs as `"safe"` or present scores as health-risk probabilities.
- Keep `anomaly.deviations` descriptive (training median/IQR offsets), distinct from feature attribution.
- Commit your work on `member-2-classification-anomaly` under your own Git identity and open a PR to `main` after tests pass.
- Downstream integration: `jalrakshak/analyst_api.py` and `test_analyst.py` consume live `classification`, `anomaly`, and `anomaly.deviations` evidence to explain single-sample disagreements and batch results. In `public_app.py`, Analyst requests look up previously screened job records rather than rerunning inference.
