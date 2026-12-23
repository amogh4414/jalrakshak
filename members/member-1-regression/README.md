# Member 1 — pH Regression

**Branch:** `member-1-regression`  
**Owned script:** [`jalrakshak/member1_regression.py`](../../jalrakshak/member1_regression.py)  
**Shared dependencies:** [`jalrakshak/schema.py`](../../jalrakshak/schema.py), [`jalrakshak/training.py`](../../jalrakshak/training.py)

## Assigned Task

Own, independently validate, and (if justified on the frozen validation partition) improve the **pH regression** component predicting measured `ph` solely from the other eight physicochemical measurements. Preserve honest reporting against the median baseline and avoid touching the test split during model selection.

## Required Inputs and Expected Outputs

- **Training/evaluation inputs:** `data/cleaned.csv` (generate via [`data/README.md`](../../data/README.md)), filtered to rows with observed `ph` (`train`: 1,678, `validation`: 559, `test`: 548).
- **Feature order (`PH_FEATURES`, strictly excludes `ph` and `Potability`):**
  `Hardness`, `Solids`, `Chloramines`, `Sulfate`, `Conductivity`, `Organic_carbon`, `Trihalomethanes`, `Turbidity`
- **Inference input:** Single sample `pd.DataFrame` with `PH_FEATURES` in exact order (numeric or `NaN` for at most one supported nullable predictor).
- **Expected API output block (`regression`):**
  `status`, `reason`, `artifact_version`, `target` (`"ph"`), `unit` (`"pH"`), `estimate`, `observed`, `residual` (`observed - estimate`, or `null` when `ph` is missing).

## Model Artifact Names

- **Selected pipeline:** `artifacts/regression.joblib` (~1.3 KB, currently `Ridge` with train-only median imputation and `StandardScaler`)
- **Manifest:** `artifacts/regression.json` (must record `component: "regression"`, `version: "1"`, `features`, `sklearn_version`, `split_id`, `training_ranges`, `selected`, `unit`, `target`, `validation_beats_median`, `validation_r2`, `limitation`)
- **Comparators:** `artifacts/comparators/regression-median.joblib`, `artifacts/comparators/regression-random_forest.joblib`
- **Evaluation outputs:** `evaluation/regression.json` (tracked), `evaluation/regression_predictions.csv` (gitignored, regenerated locally)

## Relevant Evaluation Metrics

Baseline retained in Phase 3 (see [`evaluation/regression.json`](../../evaluation/regression.json) and [`PHASE3_RESULTS.md`](../../PHASE3_RESULTS.md)):

| Model | Validation MAE | Validation RMSE | Validation R² | Test MAE | Test RMSE | Test R² |
|---|---:|---:|---:|---:|---:|---:|
| Median baseline | 1.225 | 1.568 | 0.000 | 1.237 | 1.615 | -0.001 |
| **Ridge (incumbent)** | **1.215** | **1.553** | **0.018** | **1.236** | **1.609** | **0.007** |
| Random Forest | 1.238 | 1.597 | -0.038 | 1.237 | 1.629 | -0.018 |

Phase 3 tested Extra Trees (val MAE `1.216`) and Gradient Boosting (val MAE `1.231`); neither cleared the selection bar (`>= 2%` validation MAE reduction with no RMSE increase). Treat pH estimates as weak context only.

## Execution Instructions

```powershell
# Ensure data/cleaned.csv exists (see data/README.md)
python -m pip install -r requirements.txt
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'

# Re-run training and evaluation
python -m jalrakshak.member1_regression

# Verify parity and schema compliance
python -m unittest -v test_mvp
```

## Integration Contract

- Follow [`API_CONTRACT.md`](../../API_CONTRACT.md) without renaming keys or changing `schema_version: "1"`.
- Keep `ph` and `Potability` completely excluded from `PH_FEATURES` (no target leakage).
- Keep all preprocessing (imputation, scaling) fitted on the training partition only, matching `split_id`: `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`.
- A missing observed `ph` must still return a finite `estimate` with `residual: null`.
- Commit your work on `member-1-regression` under your own Git identity and open a PR to `main` after `test_mvp` passes.
- Downstream integration: `jalrakshak/member4_api.py` serves `regression` outputs through both loopback and authenticated `public_app.py` routes, and `jalrakshak/analyst_api.py` reads `evaluation/regression.json` and live `regression` predictions for grounded explanations.
