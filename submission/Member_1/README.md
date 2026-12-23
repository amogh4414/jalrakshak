# Member 1 — Water-Parameter Regression (pH Estimation)

> For the GitHub layout, run commands from the [repository root](../../README.md). The shared code lives in [jalrakshak](../../jalrakshak/), metrics in [evaluation](../../evaluation/) and trained pipelines in [artifacts](../../artifacts/). The source walk-throughs use the original submission filenames.

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

Member 1 builds, evaluates, and documents JalRakshak's **pH regression component**. Using the other eight physicochemical measurements (`PH_FEATURES`), the model produces a **weak cross-check estimate of `ph`** alongside a median baseline and tree-based comparators. After validation comparison across Phase 2 and Phase 3, **Ridge Regression** (`alpha=1.0` with train-only median imputation and standardization) is retained as the selected model because it achieves the lowest validation MAE (`1.2151` pH) and RMSE (`1.5535` pH) — though its holdout explanatory power remains very weak (`R² = 0.0066`, `MAE = 1.2360` vs. median baseline `1.2368`).

---

## Folder Contents

| Path | Description |
| --- | --- |
| `README.md` | Quickstart, file map, exact run commands, expected output, and troubleshooting |
| `CODE_EXPLANATION.md` | Line-by-line walkthrough of `src/member1_regression.py` and `src/run_member1.py`, imports, and hyperparameters |
| `PREPROCESSING_EXPLANATION.md` | Dataset split, `PH_FEATURES` vs. `FEATURES`, dropping missing `ph` targets, train-only preprocessing, scaling math, and leakage guards |
| `MODEL_RESULTS.md` | Verified validation, holdout, Phase 3 comparison, and predictor-availability tables with embedded evaluation charts |
| `VIVA_QUESTIONS.md` | 25 JalRakshak-specific technical viva Q&As covering theory, math, code, evaluation, and limitations |
| `src/member1_regression.py` | Phase 2 training and evaluation script comparing Median, Ridge, and Random Forest regressors |
| `src/run_member1.py` | Standalone inference & metrics runner using relative paths to the frozen Phase 3 artifact |
| `src/__init__.py` | Package marker for `Member_1/src` |
| `evaluation/regression.json` | Frozen validation, holdout, and predictor-availability metrics JSON |
| `evaluation/regression_actual_vs_predicted.png` | Scatter plot of observed vs. Ridge-predicted pH on the 548 holdout rows |
| `evaluation/regression_baseline_comparison.png` | Side-by-side MAE and RMSE bar charts across Median, Ridge, and Random Forest |

Related shared files (one level up):
- `../artifacts/regression.joblib` — frozen selected Ridge pipeline
- `../artifacts/regression.json` — model manifest (features, sklearn version `1.9.1`, `split_id`, training ranges)
- `../artifacts/comparators/regression-median.joblib` & `regression-random_forest.joblib` — non-selected comparators
- `../Shared_Resources/PHASE3_RESULTS.md` — Phase 3 comparison summary including Gradient Boosting and Extra Trees
- `../jalrakshak/schema.py` & `training.py` — shared feature schema and train-only pipeline helpers

---

## How to Run (from `JalRakshak_Final_Submission/` Root)

Run all commands from the submission root directory using **relative paths**:

```bash
# Run both the illustrative inference demo AND print verified metrics
python submission/Member_1/src/run_member1.py --demo --metrics

# Demo inference only (loads artifacts/regression.joblib)
python submission/Member_1/src/run_member1.py --demo

# Metrics report only (reads Member_1/evaluation/regression.json)
python submission/Member_1/src/run_member1.py --metrics

# Default (no flags): prints verified metrics
python submission/Member_1/src/run_member1.py
```

`run_member1.py` does **not** retrain or overwrite the frozen artifact. It resolves `artifacts/` and `` via `Path(__file__).resolve().parents[2]`, so no hardcoded local paths are needed.

> **Note on `src/member1_regression.py`:** That script is the original package training module (`from .schema import PH_FEATURES`, `from .training import ...`) and expects `data/cleaned.csv` produced by Member 3's data pipeline. It is preserved inside `Member_1/src/` for code auditability; the raw/cleaned CSV is not bundled inside `Shared_Resources/data/` in this submission package, so use `run_member1.py` to verify the frozen artifact and metrics.

### Required Python Stack

From `../Shared_Resources/requirements.txt`:

- `numpy==2.4.6`
- `pandas==3.0.3`
- `scikit-learn==1.9.1`
- `joblib==1.6.0`

---

## Expected Output

Running `python submission/Member_1/src/run_member1.py --demo --metrics` produces:

```text
Loaded artifact: Shared_Resources\artifacts\regression.joblib
Selected model: ridge | sklearn: 1.9.1
Example input (8 predictors, ph excluded): {'Hardness': 195.0, 'Solids': 21000.0, 'Chloramines': 7.0, 'Sulfate': 330.0, 'Conductivity': 420.0, 'Organic_carbon': 14.0, 'Trihalomethanes': 66.0, 'Turbidity': 3.9}
Predicted pH estimate: 7.1026 pH (weak context only; R²=0.007 on holdout)
Limitation: Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.
Selected model: ridge
Train measured targets: 1678

[VALIDATION]
  median          n=559  MAE=1.2249  RMSE=1.5677  R2=-0.0000
  ridge           n=559  MAE=1.2151  RMSE=1.5535  R2=0.0180
  random_forest   n=559  MAE=1.2379  RMSE=1.5971  R2=-0.0380

[TEST]
  median          n=548  MAE=1.2368  RMSE=1.6154  R2=-0.0009
  ridge           n=548  MAE=1.2360  RMSE=1.6093  R2=0.0066
  random_forest   n=548  MAE=1.2369  RMSE=1.6294  R2=-0.0184

Limitation: Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.
```

---

## Evaluation Charts

- [Observed vs. Predicted pH (Holdout, n=548)](evaluation/regression_actual_vs_predicted.png) — shows why Ridge predictions stay compressed tightly near the training median (`7.03` pH).
- [Baseline Comparison — MAE & RMSE](evaluation/regression_baseline_comparison.png) — compares Median, Ridge (selected), and Random Forest on both validation (`n=559`) and holdout test (`n=548`).

See [MODEL_RESULTS.md](MODEL_RESULTS.md) for full tables, Phase 3 comparisons (Extra Trees and Gradient Boosting), and the predictor-availability breakdown.

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `can't open file 'Member_1/src/run_member1.py'` | Command run from inside `Member_1/` instead of submission root | `cd` back to `JalRakshak_Final_Submission/` and rerun `python submission/Member_1/src/run_member1.py --demo --metrics` |
| `ModuleNotFoundError: No module named 'jalrakshak'` | `Member_4/backend` folder missing or moved relative to `Member_1/` | Keep the original `JalRakshak_Final_Submission/` directory layout intact so `parents[2] / "Member_4" / "backend"` resolves |
| `ModuleNotFoundError: No module named 'joblib'` / `'sklearn'` / `'pandas'` | Dependencies not installed in active Python interpreter | Install from `Shared_Resources/requirements.txt` (`pip install -r Shared_Resources/requirements.txt`) |
| `InconsistentVersionWarning` when loading `regression.joblib` | Local `scikit-learn` differs from frozen `1.9.1` | Use a Python environment with `scikit-learn==1.9.1` to match `artifacts/regression.json` |
| `ImportError: attempted relative import with no known parent package` | Running `python Member_1/src/member1_regression.py` directly | `member1_regression.py` is the archived `jalrakshak` package module (`from .schema import ...`), not a standalone CLI; run `python submission/Member_1/src/run_member1.py` instead |
| `FileNotFoundError: .../data/cleaned.csv` | Attempting to retrain without the frozen CSV | `cleaned.csv` is not packaged inside `Shared_Resources/data/`; use `run_member1.py` to inspect the frozen artifact and metrics |
