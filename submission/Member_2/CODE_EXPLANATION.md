# Member 2 — Code Explanation

This document walks through the three Python source files inside `Member_2/src/` plus the shared helpers they import from `jalrakshak/`. All names, imports, constants, and formulas match the source code verbatim.

---

## Architecture Overview

```mermaid
flowchart LR
    CSV["Frozen split\n(data/cleaned.csv)"] --> M2["member2_screening.py"]
    M2 --> CLF["classification.joblib\n(SimpleImputer + RF)"]
    M2 --> ANO["anomaly.joblib\n(SimpleImputer + IF)"]
    M2 --> CMP["comparators/\nprior & logistic"]
    M2 --> REP["evaluation/\nclassification.json, anomaly.json\nheldout_disagreements.csv"]
    CLF --> P3["phase3_finalize.py"]
    ANO --> P3
    P3 --> HOLDOUT["evaluation/phase3/holdout.json"]
    P3 --> ANOJSON["artifacts/anomaly.json\n(+ deviation_reference)"]
    CLF --> RUN["run_member2.py\n--demo --metrics"]
    ANO --> RUN
    ANOJSON --> API["member4_api.py\n(top-3 IQR offsets)"]
```

---

## 1. `src/member2_screening.py`

Trains and evaluates the supervised classification models and the strictly independent unsupervised anomaly detector, calibrates both thresholds on the **validation** split only, scores the **test** holdout once, and exports artifacts and disagreement records.

### Exact Imports

```python
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score, balanced_accuracy_score, classification_report, confusion_matrix, roc_auc_score,
)

from .schema import FEATURES
from .training import REPORTS, SEED, load_partitions, pipeline, save_comparators, save_component
```

> **Note:** `Member_2/src/member2_screening.py` is the documented copy of `jalrakshak/member2_screening.py` with inline comments. Because it uses relative imports (`.schema`, `.training`), execute retraining from `Member_4/backend` via `python -m jalrakshak.member2_screening`.

### Budget Constants

```python
REVIEW_BUDGET = 0.40
ANOMALY_BUDGET = 0.10
```

- `REVIEW_BUDGET = 0.40`: Maximum fraction of validation rows allowed to be flagged as `Potability == 0` for follow-up lab review (`int(655 * 0.40) = 262` rows).
- `ANOMALY_BUDGET = 0.10`: Nominal upper-tail fraction of validation rows flagged by Isolation Forest (90th percentile cutoff).

Both budgets were fixed **before** inspecting the holdout test split.

### Helper Functions

#### `class_zero_scores(model, features)`

```python
def class_zero_scores(model, features):
    """Extract predicted score for class 0 (the follow-up event class)."""
    return model.predict_proba(features)[:, list(model.classes_).index(0)]
```

Instead of assuming column `0` corresponds to class `0`, it dynamically looks up `list(model.classes_).index(0)`. In JalRakshak, `Potability == 0` (non-potable dataset label) is the **follow-up review event class**.

#### `metrics(actual, scores, threshold)`

```python
def metrics(actual, scores, threshold):
    """Evaluate binary classification decisions at a fixed score threshold."""
    predicted = np.where(scores >= threshold, 0, 1)
    return {
        "n": len(actual),
        "average_precision_class_0": average_precision_score(actual == 0, scores),
        "roc_auc_class_0": roc_auc_score(actual == 0, scores),
        "balanced_accuracy": balanced_accuracy_score(actual, predicted),
        "confusion_matrix_labels_0_1": confusion_matrix(actual, predicted, labels=[0, 1]).tolist(),
        "per_class": classification_report(actual, predicted, labels=[0, 1], output_dict=True, zero_division=0),
        "flag_fraction": float((predicted == 0).mean()),
    }
```

Key design details:
- Decision rule: `scores >= threshold` predicts class `0` (flagged for review); otherwise predicts class `1`.
- Confusion matrix rows/columns use explicit `labels=[0, 1]`, so layout is `[[TP, FN], [FP, TN]]` with class `0` as the positive event.
- `average_precision_class_0` and `roc_auc_class_0` are threshold-free ranking metrics computed on `actual == 0` against continuous `scores`.
- `zero_division=0` prevents warnings when the prior-only baseline flags zero rows (`flag_fraction = 0.0`).

#### `review_cutoff(scores)`

```python
def review_cutoff(scores):
    """Use the most permissive threshold that stays within the validation cap, including ties."""
    unique, counts = np.unique(scores, return_counts=True)
    flagged = counts[::-1].cumsum()
    eligible = unique[::-1][flagged <= int(len(scores) * REVIEW_BUDGET)]
    if eligible.size:
        return float(eligible[-1])
    return float(np.nextafter(unique[-1], np.inf))
```

Why this is tie-safe:
1. Groups identical scores using `np.unique(scores, return_counts=True)` sorted ascending.
2. Reverses arrays (`[::-1]`) and computes cumulative counts from the highest score downward.
3. Keeps only thresholds where flagging all samples `>= t` (including tied samples) stays `<= int(len(scores) * REVIEW_BUDGET)` (`262` on validation `n=655`).
4. Picks `eligible[-1]`, the **lowest (most permissive)** score cutoff that obeys the cap.
5. **Edge-case fallback (`DummyClassifier` prior):** When all validation rows share the exact same score (`0.6096692111959289`, exceeding the 40% cap as a single tied block), `eligible` is empty. Returning `np.nextafter(unique[-1], np.inf)` places the threshold one IEEE-754 ULP above that constant score so **0 rows** are flagged instead of illegally flagging 100%.

### Model Comparison & Selection in `main()`

```python
models = {
    "prior": pipeline(DummyClassifier(strategy="prior")),
    "logistic": pipeline(LogisticRegression(max_iter=500), scale=True),
    "random_forest": pipeline(RandomForestClassifier(
        n_estimators=240, min_samples_leaf=5, random_state=SEED, n_jobs=2)),
}
```

- All three estimators use `pipeline(...)` from `training.py`, which always starts with `SimpleImputer(strategy="median")` fitted on `train` only.
- Only `logistic` passes `scale=True`, inserting `StandardScaler()` between imputation and `LogisticRegression`.
- `random_forest` leaves `class_weight` at its scikit-learn default (`None`). `min_samples_leaf=5` regularizes deep leaves to reduce overfitting on noisy physicochemical labels.
- Winner selection compares `("logistic", "random_forest")` on validation only:

```python
selected = max(("logistic", "random_forest"), key=lambda name: (
    validation_metrics[name]["per_class"]["0"]["recall"],
    validation_metrics[name]["average_precision_class_0"],
))
```

Highest class-0 **recall** under the 40% validation cap wins; **Average Precision** breaks ties. `random_forest` won decisively (`recall 0.485` vs `0.4075`; `AP 0.7411` vs `0.6033`).

### Zero-Label Isolation Forest

```python
detector = pipeline(IsolationForest(n_estimators=180, random_state=SEED, n_jobs=2))
detector.fit(train[features])
validation_anomaly = -detector.score_samples(validation[features])
cutoff = float(np.quantile(validation_anomaly, 1 - ANOMALY_BUDGET, method="higher"))
```

- **Strict zero-label isolation:** `detector.fit(train[features])` passes **only** the 9 measurement columns — never `Potability`, never classifier predictions, never classifier thresholds.
- **`contamination='auto'`:** Left at the scikit-learn default because the operational flag cutoff is calibrated explicitly on validation (`ANOMALY_BUDGET = 0.10`) rather than relying on an internal offset.
- **Sign flip (`-detector.score_samples(...)`):** In scikit-learn, `IsolationForest.score_samples(X)` returns negative anomaly scores where **lower** values mean more anomalous (values closer to `-1.0`). Negating converts it to positive scores in `(0, 1]` where **higher = more unusual** (`score_direction = "higher_is_more_unusual"`).
- **`method="higher"`:** Selects the smallest observed score at or above the 90th percentile so validation does not silently exceed the nominal cap due to interpolation. On validation (`n=655`), this yields `cutoff = 0.488370142331003` (`10.08%` flagged, 66 rows).

### Exports & Disagreement Audit

- Saves winner to `artifacts/classification.joblib` + `artifacts/classification.json` and metrics (including `test_selected_by_predictor_availability` splitting `all_observed` vs `at_least_one_missing`) to `evaluation/classification.json`.
- Saves non-selected models (`prior`, `logistic`) via `save_comparators("classification", models, selected)`.
- Saves anomaly detector to `artifacts/anomaly.joblib` + `artifacts/anomaly.json` and summary to `evaluation/anomaly.json` (including `classification_without_anomaly` and `anomaly_without_classification`).
- Exports per-row holdout CSVs: `screening_predictions.csv` (all 656 rows) and `heldout_disagreements.csv` (rows where `predicted_zero != anomaly_flag`, 292 rows).

---

## 2. `src/phase3_finalize.py`

A **verification and metadata-enrichment script** — it performs **zero training**. It ensures that the retained Phase 2 artifacts match the SHA-256 hashes audited during Phase 3 validation, reproduces the exact 292 published disagreement IDs, writes `evaluation/phase3/holdout.json`, and attaches `deviation_reference` to `artifacts/anomaly.json`.

### Exact Imports

```python
import json

import joblib
import pandas as pd

from .member1_regression import metrics as regression_metrics
from .member2_screening import class_zero_scores, metrics as classification_metrics
from .phase3_validate import OUTPUT, cluster_metrics
from .schema import FEATURES, LIMITATION, PH_FEATURES
from .training import ARTIFACTS, DATA, REPORTS, digest, load_partitions, write_json
```

### Step-by-Step Execution

1. **Gatekeeping checks:** Reads `evaluation/phase3/validation.json`, confirms `classification` and `regression` both selected `"incumbent"`, and verifies `digest(DATA / "cleaned.csv") == validation["split_id"]`.
2. **SHA-256 integrity check:** Loops over `validation["incumbent_hashes"]` (`classification`, `regression`, `cluster`, `anomaly`). For each component, verifies both `digest(path) == checksum` and `metadata[name]["split_id"] == validation["split_id"]` before calling `joblib.load(path)`.
3. **Training-only `deviation_reference` computation:**
   ```python
   observed = train[features]
   quantiles = observed.quantile([0.25, 0.50, 0.75])
   reference = {
       feature: {"q1": float(quantiles.at[0.25, feature]), "median": float(quantiles.at[0.5, feature]),
                 "q3": float(quantiles.at[0.75, feature]), "n_observed": int(observed[feature].count())}
       for feature in features
   }
   ```
   Quartiles are computed on raw **observed** training values (excluding NaNs — e.g. `ph` has `n_observed=1678`, `Sulfate` has `1498`, `Trihalomethanes` has `1866`, and the remaining 6 features have `1965`).
4. **Threshold check:** Verifies `metadata["classification"]["threshold"] == validation["classification"]["selected_threshold"]` (`0.655286688822873`).
5. **Disagreement parity assertion:** Re-scores holdout, compares `set(observed_disagreement.row_id)` against `set(baseline.row_id)` from `heldout_disagreements.csv`, and raises `RuntimeError` on any mismatch. Confirms all **292** IDs match, including `WQ-0047` and `WQ-0113`.
6. **Writes final outputs:**
   - Writes `evaluation/phase3/holdout.json` with verified hashes, all 4 component metrics, and `demo_cases`.
   - Updates `artifacts/anomaly.json`:
     ```python
     write_json(ARTIFACTS / "anomaly.json", {**metadata["anomaly"], "deviation_reference": reference})
     ```

### How `deviation_reference` Is Consumed (`member4_api.py`)

In `jalrakshak/member4_api.py`, `detect()` reads `deviation_reference` only when `flag` is `True`:

```python
iqr = reference["q3"] - reference["q1"]
if observed is None or iqr <= 0:
    continue
offset = (observed - reference["median"]) / iqr
```

It sorts observed finite offsets by `abs(offset_in_iqrs)` descending and returns the top 3 (`deviations[:3]`). These are **descriptive univariate IQR offsets**, not SHAP values or causal attributions for Isolation Forest splits.

---

## 3. `src/run_member2.py`

A lightweight, self-contained CLI runner for reviewers/examiners that loads the **already-saved** artifacts and reports without needing `data/cleaned.csv` or retraining.

### Exact Imports

```python
import argparse
import json
import sys
from pathlib import Path

import joblib
import pandas as pd

SUBMISSION_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SUBMISSION_ROOT / "Member_4" / "backend"))

from jalrakshak.schema import FEATURES, LIMITATION
```

### Functions & CLI Flags

- `SHARED_DIR = SUBMISSION_ROOT / "Shared_Resources"` and `EVAL_DIR = SUBMISSION_ROOT / "Member_2" / "evaluation"`.
- `show_metrics()` — Reads `Member_2/evaluation/classification.json` and `Member_2/evaluation/anomaly.json`, prints the selected model (`random_forest`), threshold, holdout class-0 `P`, `R`, `F1`, `AP`, `ROC-AUC`, confusion matrix `[[TP, FN], [FP, TN]]`, anomaly cutoff, holdout flagged count/fraction, disagreement counts (`cls-only`, `ano-only`), and `LIMITATION`.
- `run_demo()` — Loads `classification.joblib`, `classification.json`, `anomaly.joblib`, and `anomaly.json` from `artifacts/`. Builds a single 9-column `pd.DataFrame` from the illustrative example dict, runs `rf.predict_proba(frame)[0, list(rf.classes_).index(0)]` and `-ifo.score_samples(frame)[0]`, compares against `threshold` and `cutoff`, and prints flags plus `LIMITATION`.
- CLI flags (`argparse.ArgumentParser()`):
  - `--demo`: runs `run_demo()`
  - `--metrics`: runs `show_metrics()`
  - If neither flag is passed, defaults to `show_metrics()`.

---

## Shared Helpers (`jalrakshak/`)

| Helper | Location | Role |
|---|---|---|
| `FEATURES` | `schema.py` | Immutable tuple of the 9 physicochemical column names in canonical order |
| `LIMITATION` | `schema.py` | Exact screening disclaimer embedded in every artifact JSON, report, and CLI output |
| `SEED = 42` | `training.py` | Global random seed shared across data splitting, RF, and IF |
| `pipeline(estimator, *, scale=False)` | `training.py` | Builds `Pipeline([("impute", SimpleImputer(strategy="median")), ... ("model", estimator)])`, optionally adding `StandardScaler()` |
| `load_partitions()` | `training.py` | Reads `data/cleaned.csv` with `float_precision="round_trip"` and returns `(train, validation, test)` |
| `digest(path)` | `training.py` | Computes SHA-256 hex digest of any file |
| `save_component(...)` | `training.py` | Writes `.joblib` (`compress=3`), artifact manifest `.json` (with `training_ranges`, `split_id`, `sklearn_version`), and evaluation report `.json` |
