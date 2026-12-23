# Member 1 — Code Explanation

This document walks through both Python files in `Member_1/src/`:

1. [`src/member1_regression.py`](../../jalrakshak/member1_regression.py) — the training, model-selection, and evaluation script used to build the frozen pH regression artifact.
2. [`src/run_member1.py`](src/run_member1.py) — the standalone submission runner that loads the frozen artifact and prints verified metrics without retraining.

It also notes the exact shared helpers imported from `jalrakshak/schema.py` and `training.py`.

---

## 1. Training Script: `src/member1_regression.py`

### 1.1 Module Imports & Why Each Exists

```python
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from .schema import PH_FEATURES
from .training import REPORTS, SEED, load_partitions, pipeline, save_comparators, save_component
```

| Import | Role in `member1_regression.py` |
| --- | --- |
| `pandas` (`pd`) | Builds the per-row holdout predictions DataFrame (`row_id`, `observed_ph`, model predictions) and exports `regression_predictions.csv`. |
| `DummyRegressor` | Trivial constant baseline predicting the training median pH; proves whether real models beat "always guess the typical value". |
| `Ridge` | Linear regression with L2 regularization (`alpha=1.0` default); the final selected model. |
| `RandomForestRegressor` | Nonlinear ensemble baseline checking whether tree splits uncover relationships missed by a linear model. |
| `mean_absolute_error`, `mean_squared_error`, `r2_score` | Standard regression metrics (RMSE computed via `mean_squared_error(...) ** 0.5`). |
| `PH_FEATURES` (from `.schema`) | Tuple of 8 predictor names (`FEATURES[1:]`), guaranteeing `ph` and `Potability` are excluded. |
| `REPORTS` (from `.training`) | Output directory for evaluation JSONs and prediction CSVs (falls back to `evaluation/`). |
| `SEED` (from `.training`) | Global random seed (`42`) for reproducible Random Forest training. |
| `load_partitions()` | Loads frozen `data/cleaned.csv` with `float_precision="round_trip"` and returns `(train, validation, test)` copies. |
| `pipeline()` | Wraps any estimator in a scikit-learn `Pipeline` with train-only `SimpleImputer(strategy="median")` and optional `StandardScaler()`. |
| `save_component()` | Writes `<name>.joblib` (`compress=3`), `<name>.json` manifest (with SHA-256 `split_id`, training ranges, `sklearn_version`), and evaluation report JSON (`allow_nan=False`). |
| `save_comparators()` | Saves non-selected pipelines under `artifacts/comparators/regression-<name>.joblib` for auditability. |

---

### 1.2 Shared Helper Snapshot (`training.py` & `schema.py`)

```python
FEATURES = (
    "ph", "Hardness", "Solids", "Chloramines", "Sulfate", "Conductivity",
    "Organic_carbon", "Trihalomethanes", "Turbidity",
)
PH_FEATURES = FEATURES[1:]
```

```python
SEED = 42

def pipeline(estimator, *, scale=False):
    steps = [("impute", SimpleImputer(strategy="median"))]
    if scale:
        steps.append(("scale", StandardScaler()))
    return Pipeline([*steps, ("model", estimator)])
```

Why this matters: because imputation and scaling live **inside** the `Pipeline`, calling `model.fit(train[features], train.ph)` computes medians, means, and standard deviations strictly from `train`, and calling `model.predict(validation[features])` or `predict(test[features])` applies those exact frozen statistics without refitting.

---

### 1.3 Block-by-Block Walkthrough of `member1_regression.py`

#### Block A — `metrics(actual, predicted)` (lines 52–59)
```python
def metrics(actual, predicted):
    return {
        "n": len(actual),
        "mae": mean_absolute_error(actual, predicted),
        "rmse": mean_squared_error(actual, predicted) ** 0.5,
        "r2": r2_score(actual, predicted),
    }
```
- **Why it exists:** Centralizes metric computation so every split, model, and predictor-availability subgroup is scored identically.
- **Detail:** Raises MSE to `0.5` instead of importing `root_mean_squared_error`, keeping RMSE in native **pH units** (explicitly matched across sklearn versions). Also records sample count `n` so downstream readers immediately know which subset was scored.

#### Block B — Loading Partitions & Dropping Missing Targets (lines 63–65)
```python
train, validation, test = (part.dropna(subset=["ph"]) for part in load_partitions())
features = list(PH_FEATURES)
```
- **Why it exists:** Prevents **target imputation leakage and fabricated evaluation scores**. If missing `ph` rows (`287` train, `96` validation, `108` test) were imputed with the median, the model would be trained and rewarded for predicting an invented number.
- Resulting observed counts: **train = 1,678**, **validation = 559**, **test = 548**.

#### Block C — Model Definitions & Exact Hyperparameters (lines 69–74)
```python
models = {
    "median": pipeline(DummyRegressor(strategy="median")),
    "ridge": pipeline(Ridge(), scale=True),  # default alpha=1.0 (L2 penalty)
    "random_forest": pipeline(RandomForestRegressor(
        n_estimators=160, min_samples_leaf=8, random_state=SEED, n_jobs=2)),
}
```

| Key | Pipeline Steps | Exact Hyperparameters |
| --- | --- | --- |
| `"median"` | `SimpleImputer(strategy="median")` → `DummyRegressor` | `strategy="median"`, `scale=False` |
| `"ridge"` | `SimpleImputer(strategy="median")` → `StandardScaler()` → `Ridge` | `alpha=1.0` (sklearn default), `fit_intercept=True`, `scale=True` |
| `"random_forest"` | `SimpleImputer(strategy="median")` → `RandomForestRegressor` | `n_estimators=160`, `min_samples_leaf=8`, `random_state=42`, `n_jobs=2`, `scale=False` |

- **Why `scale=True` only on Ridge:** Ridge's L2 penalty shrinks raw coefficients; without scaling, huge-magnitude features like `Solids` would be penalized differently than small-magnitude features like `Turbidity`. Tree splits are invariant to monotonic rescaling.
- **Why `min_samples_leaf=8` on Random Forest:** Stops individual trees from memorizing noisy single-sample water readings (even so, Random Forest still slightly overfits validation relative to Ridge and the median baseline).

#### Block D — Train-Only Fitting & Validation Scoring (lines 77–80)
```python
validation_metrics = {}
for name, model in models.items():
    model.fit(train[features], train.ph)
    validation_metrics[name] = metrics(validation.ph, model.predict(validation[features]))
```
- Fits each pipeline once strictly on `train[features]` and `train.ph`.
- Evaluates on `validation[features]` and `validation.ph` — never touching `test` during model fitting or selection.

#### Block E — Validation-Only Model Selection (line 83)
```python
selected = min(("ridge", "random_forest"), key=lambda name: validation_metrics[name]["mae"])
```
- Picks between the two real regressors strictly by **lowest validation MAE**.
- Note: `"median"` is excluded from `min(...)` so a real regressor is compared cleanly, and then `beats_baseline` (line 95) explicitly records whether the winner actually outperformed the median baseline on validation:
  ```python
  beats_baseline = validation_metrics[selected]["mae"] < validation_metrics["median"]["mae"]
  ```
- On validation, `ridge` (`1.2151`) beats both `random_forest` (`1.2379`) and `median` (`1.2249`), so `selected = "ridge"` and `validation_beats_median = True`.

#### Block F — Single Holdout Evaluation & Prediction Logging (lines 86–92)
```python
prediction = pd.DataFrame({"row_id": test.row_id, "observed_ph": test.ph})
complete = test[features].notna().all(axis=1)
test_metrics = {}
for name, model in models.items():
    prediction[name] = model.predict(test[features])
    test_metrics[name] = metrics(test.ph, prediction[name])
```
- Scores the frozen holdout test split (`n=548`) once for each model.
- Computes boolean mask `complete`: `True` when all 8 predictors are observed (`n=399`), `False` when at least one predictor (`Sulfate` and/or `Trihalomethanes`) is missing and must be median-imputed (`n=149`).

#### Block G — Saving Artifacts, Manifest, Comparators & CSV (lines 98–112)
- Calls `save_component("regression", models[selected], features, {...}, selected=selected, unit="pH", target="ph", validation_beats_median=beats_baseline, validation_r2=validation_metrics[selected]["r2"])`.
  - Saves `artifacts/regression.joblib` (compressed with `compress=3`).
  - Saves `artifacts/regression.json` manifest (including `split_id` SHA-256 and per-feature `training_ranges`).
  - Saves evaluation JSON (`Member_1/evaluation/regression.json` / `evaluation/regression.json`) including `test_selected_by_predictor_availability` guarded by `if mask.sum() >= 2` so `r2_score` is never called on 0 or 1 rows.
- Calls `save_comparators("regression", models, selected)` to preserve `regression-median.joblib` and `regression-random_forest.joblib`.
- Exports `regression_predictions.csv` for plotting (`regression_actual_vs_predicted.png`) and row-level auditing.

---

## 2. Standalone Runner: `src/run_member1.py`

### 2.1 Imports

```python
import argparse
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
```

Plus after adding `Member_4/backend` to `sys.path`:

```python
from jalrakshak.schema import LIMITATION, PH_FEATURES
```

### 2.2 Relative Path Resolution (lines 19–22)

```python
SUBMISSION_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = SUBMISSION_ROOT / "Member_4" / "backend"
SHARED_DIR = SUBMISSION_ROOT / "Shared_Resources"
sys.path.insert(0, str(BACKEND_DIR))
```

- `Path(__file__)` is `<root>/Member_1/src/run_member1.py`.
- `.parents[2]` cleanly resolves `<root>` (`JalRakshak_Final_Submission/`) on Windows, macOS, or Linux without hardcoded paths.

### 2.3 Functions

| Function | Behavior |
| --- | --- |
| `show_metrics()` | Reads `Member_1/evaluation/regression.json`, prints selected model, `train_measured_target_n`, formatted `[VALIDATION]` and `[TEST]` tables (`MAE`, `RMSE`, `R2` to 4 decimal places), and `LIMITATION`. |
| `run_demo()` | Loads `artifacts/regression.joblib` and manifest `regression.json`, builds a single-row `pandas.DataFrame` with exact `PH_FEATURES` column order and `dtype=float` for an illustrative sample, runs `model.predict(frame)[0]`, and prints the estimated pH (`7.1026 pH`) plus the weak-signal note and `LIMITATION`. |
| `__main__` CLI | Parses `--demo` and `--metrics` using `argparse`. If `--demo` is passed, runs `run_demo()`. If `--metrics` is passed **or neither flag is passed**, runs `show_metrics()`. |

### 2.4 Why `run_demo()` Uses a Named DataFrame

```python
frame = pd.DataFrame([[example[c] for c in PH_FEATURES]], columns=list(PH_FEATURES), dtype=float)
```

- Guarantees **exact column order** matching `PH_FEATURES` (8 columns, `ph` excluded).
- Prevents scikit-learn's missing-feature-name warnings during `SimpleImputer` / `StandardScaler` transforms.
- Coerces values to `float` so missing values (if ever passed) remain `NaN` and flow smoothly through `SimpleImputer`.
