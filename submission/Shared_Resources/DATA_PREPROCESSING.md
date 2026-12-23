# Comprehensive Data Preprocessing Documentation — JalRakshak

> **Evidence boundary:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.
>
> Every claim, count, statistic, and hyperparameter in this document is verified directly from `Member_3/src/member3_data.py`, `Member_4/backend/jalrakshak/training.py`, `Member_4/backend/jalrakshak/schema.py`, `Shared_Resources/evaluation/dataset_audit.json`, `Shared_Resources/evaluation/member3_eda.json`, and the saved `.joblib` pipelines in `Shared_Resources/artifacts/`. No unperformed preprocessing step is claimed.

---

## 1. Dataset Source & Verified Licensing Information

- **Dataset:** *Water Quality / Water Potability*, attributed to **Aditya Kadiwal** ([Kaggle](https://www.kaggle.com/datasets/adityakadiwal/water-potability)).
- **Exact source audited:** Pinned GitHub mirror [`jefftrojan/water-quality-analysis` (`water_potability.csv`)](https://github.com/jefftrojan/water-quality-analysis/blob/f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv), cross-checked against a second mirror ([`MainakRepositor/Datasets`](https://github.com/MainakRepositor/Datasets/blob/master/water_potability.csv)) matching Git blob ID `c1b0aa938198f6976c0216c14fec19c7a4c966e2`.
- **Raw SHA-256:** `904004bde729bfe3d2e195f46343bceead09e32a0eb95bb8184e7e20e029b2bf`.
- **Licensing status:** Archived Kaggle version 3 metadata cites **CC0: Public Domain**, but the current live Kaggle license page could not be independently retrieved and verified. **Therefore, raw CSVs (`water_potability.csv`, `cleaned.csv`), row-level exports, and `frontend/evaluation_snapshot.json` are NOT redistributed inside this submission package.** See [`DATASET_ACQUISITION.md`](DATASET_ACQUISITION.md).
- **Methodological limitation:** No sampling location, date, water-source type, microbiological assay, or label-adjudication protocol is documented in the retrieved source.

## 2. Original Dataset Dimensions

- **Input:** `data/water_potability.csv`
- **Rows:** `3,276`
- **Columns:** `10` (`9` numeric physicochemical features + `1` binary target `Potability`)

## 3. Feature Names & Documented Units

See [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md) for full details. Unresolved source units are preserved verbatim with **zero unit conversion**.

| Canonical Key | Unit / Convention | Role |
|---|---|---|
| `ph` | pH (unitless, 0–14 input rule) | Regression **target** (Member 1); predictor for Members 2 & 3 |
| `Hardness` | mg/L | Predictor (all 4 models) |
| `Solids` | source ppm (TDS) | Predictor (all 4 models) |
| `Chloramines` | source scale (ppm/mg/L unconfirmed) | Predictor (all 4 models) |
| `Sulfate` | mg/L | Predictor (all 4 models) |
| `Conductivity` | µS/cm | Predictor (all 4 models) |
| `Organic_carbon` | source scale (ppm/mg/L unconfirmed) | Predictor (all 4 models) |
| `Trihalomethanes` | source scale (convention unverified) | Predictor (all 4 models) |
| `Turbidity` | NTU | Predictor (all 4 models) |
| `Potability` | binary `{0, 1}` | Classification **target** only (never a feature) |

## 4. Target Variable

- **Classification (Member 2):** `Potability` (`0` = dataset non-potable label, `1,998` rows / `61.0%`; `1` = dataset potable label, `1,278` rows / `39.0%`). Class `0` is explicitly configured as the follow-up **event class** (`event_class: 0`).
- **Regression (Member 1):** `ph` (continuous observed measurement; missing in `491` rows).
- **Anomaly Detection (Member 2) & Clustering (Member 3):** **Unsupervised** — no target variable enters training or inference.

## 5. Data Types

Verified via `pd.read_csv(..., float_precision="round_trip")`:
- All 9 physicochemical features: `float64`
- `Potability`: `int64`
- After `member3_data.py`: `row_id` (`str`, e.g. `WQ-0001`), `split` (`str`: `"train"`, `"validation"`, `"test"`)

## 6. Missing-Value Counts

Verified across all `3,276` raw rows (see `Member_3/evaluation/missing_values_bar.png`):

| Feature | Raw Missing | % of Raw | Train Missing (`n=1,965`) | Val Missing (`n=655`) | Test Missing (`n=656`) |
|---|---:|---:|---:|---:|---:|
| `ph` | **491** | 15.0% | 287 (14.6%) | 96 (14.7%) | 108 (16.5%) |
| `Sulfate` | **781** | 23.8% | 467 (23.8%) | 168 (25.6%) | 146 (22.3%) |
| `Trihalomethanes` | **162** | 4.9% | 99 (5.0%) | 25 (3.8%) | 38 (5.8%) |
| All other 6 features & `Potability` | 0 | 0.0% | 0 | 0 | 0 |

- **Collection-shortcut audit (Member 3 `member3_eda.py`):** A missingness-only `LogisticRegression` trained on train → validation scored ROC-AUC **`0.480`**, AP **`0.601`**, balanced accuracy **`0.500`** — confirming missingness itself does not leak the target label.

## 7. Duplicate-Record Handling

- **What was done:** `member3_data.py` checks `drop_duplicates(subset=expected)` (exact rows) and `duplicated(subset=FEATURES, keep=False)` (conflicting labels for identical measurements).
- **Why:** Prevent train/test leakage from repeated records or contradictory labels.
- **Before → after:** `3,276` raw rows → `0` exact duplicates removed → `0` conflicting rows removed → **`3,276` clean rows**.
- **Near-duplicate audit (Member 3 `member3_eda.py`):** Minimum train-standardized Euclidean distance across splits: val→train `0.645`, test→train `0.526` (`0` pairs `<= 0.50`).

## 8. Invalid-Value Handling

- **What was done:** `member3_data.py` enforces numeric coercion (`errors="raise"`), binary non-null `Potability ∈ {0, 1}`, finite values (`~np.isinf`), nonnegative measurements (`>= 0`), and `ph <= 14`.
- **Actual counts found in raw data:** `0` non-finite, `0` negative values, `0` `ph > 14`.
- **Output:** `3,276` rows passed without removal.

## 9. Outlier Handling

- **What was done:** **Physically plausible extreme values were intentionally preserved — NOT clipped, Winsorized, or dropped.**
- **Why:** Anomaly detection (`IsolationForest`) specifically looks for rare extreme measurement combinations, and the API flags out-of-range inputs as extrapolation warnings rather than altering data silently.
- **Evidence (Member 3 `member3_eda.py`, train split):** Tukey `1.5×IQR` outlier rates are modest (`0.25%`–`2.65%`), with only **2 extreme `3.0×IQR` values** (`Hardness`: 1, `Sulfate`: 1). All features have `|skewness| <= 0.22` except `Solids` (`+0.616`).
- **Limitation:** Note that the dataset includes `ph = 0.0` and `ph = 14.0` (boundary values inside `[0, 14]`), which may represent extreme readings or synthetic/noisy records; provenance cannot confirm.

## 10. Missing-Value Imputation or Removal

- **Regression target (`ph`):** Rows with missing `ph` are **dropped** before training and scoring (`dropna(subset=["ph"])`): train `1,965 → 1,678`, val `655 → 559`, test `656 → 548`. Target values are **never** imputed.
- **Input predictors (`ph`, `Sulfate`, `Trihalomethanes`):** Imputed inside each sklearn `Pipeline` using `SimpleImputer(strategy="median")` **fitted exclusively on the training partition**.
- **Methodological limitation (honestly documented):** Median imputation collapses missing values to a single point, reducing variance and potentially distorting multivariate anomaly geometry when a sample is missing `Sulfate` or `ph`. Live API mitigates this partially by restricting requests to **at most one missing nullable field** and emitting a `data_quality_flags` warning.

## 11. Feature Selection

- **No automated feature dropping or wrapper selection was applied.**
- **Member 1 (Regression):** `PH_FEATURES` = 8 features (`Hardness`, `Solids`, `Chloramines`, `Sulfate`, `Conductivity`, `Organic_carbon`, `Trihalomethanes`, `Turbidity`). `ph` (target) and `Potability` (label) are strictly excluded.
- **Members 2 & 3:** `FEATURES` = all 9 physicochemical measurements. `row_id`, `split`, and `Potability` never enter feature matrices.

## 12. Feature Scaling

- **Why:** Distance-based (`KMeans`) and L2-penalized linear (`Ridge`, `LogisticRegression`) models are scale-sensitive; `Solids` spans ~`321–61,227` while `Turbidity` spans ~`1.45–6.74`.
- **Where applied (`StandardScaler`, train-only, after median imputation):**
  - `Ridge` regression (Member 1)
  - `LogisticRegression` comparator (Member 2)
  - `KMeans` clustering (Member 3)
- **Where NOT applied (scale-invariant tree splits):**
  - `RandomForestRegressor` comparator (Member 1)
  - `RandomForestClassifier` (Member 2)
  - `IsolationForest` (Member 2)

## 13. Training & Testing Separation

- **Two-stage split (`member3_data.py`):**
  1. `train_test_split(clean, test_size=0.4, stratify=clean.Potability, random_state=42)` → `1,965` train (`60.0%`), `1,311` remaining (`40.0%`).
  2. `train_test_split(rest, test_size=0.5, stratify=rest.Potability, random_state=42)` → `655` validation (`20.0%`), `656` test (`20.0%`).
- **Frozen `split_id` (SHA-256 of `data/cleaned.csv` with CRLF):** `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`.
- **Limitation:** No site/date/group IDs exist, so neither grouped nor temporal splitting is possible. Prospective external validation is still required.

## 14. Random Seeds

- Global `SEED = 42` in `jalrakshak/training.py`, used for `train_test_split`, `RandomForestRegressor`, `RandomForestClassifier`, `IsolationForest`, `KMeans`, and `PCA`.
- Alternate clustering stability check uses `SEED + 1 = 43` (and 10-seed sweep in `member3_eda.py`).

## 15. Stratification

- Stratified by `Potability` across both stages:
  - Train (`n=1,965`): `1,198` class `0` (`60.97%`), `767` class `1` (`39.03%`).
  - Validation (`n=655`): `400` class `0` (`61.07%`), `255` class `1` (`38.93%`).
  - Test (`n=656`): `400` class `0` (`60.98%`), `256` class `1` (`39.02%`).

## 16. Class Imbalance Handling

- **Incumbent classifier (`RandomForestClassifier`):** `class_weight=None` (no resampling, no SMOTE, no synthetic oversampling).
- **Threshold calibration instead:** Operating cutoff (`0.6553`) is set on validation to cap flagged review volume at `REVIEW_BUDGET = 0.40` (40%).
- **Phase 3 sensitivity check:** `Balanced Random Forest` (`class_weight="balanced"`) and `Class-0-weighted RF` (`{0: 1.5, 1: 1.0}`) were evaluated on validation; neither met all retention criteria (see `PHASE3_RESULTS.md`).

## 17. Prevention of Data Leakage

1. **Duplicate/conflict check before splitting** (zero overlap confirmed).
2. **All learned transformers fitted on `train` only**, verified automatically by `test_mvp.py::test_training_only_transformers`.
3. **Target exclusion:** `ph` excluded from `PH_FEATURES`; `Potability` excluded from all feature matrices.
4. **Independent unsupervised detectors:** `IsolationForest` and `KMeans` never receive `Potability`, classifier scores, or thresholds.
5. **Single frozen split:** `member4_api.load_models()` refuses mixed `split_id` bundles at startup.
6. **Validation-only model/threshold selection:** Test set opened once for Phase 2 reporting and hash-verified unchanged in Phase 3.

## 18. Model-Specific Preprocessing Comparison Table

| Dimension | Member 1 — Ridge Regression | Member 2 — RF Classifier | Member 2 — Isolation Forest | Member 3 — K-Means (`k=2`) |
|---|---|---|---|---|
| Learning type | Supervised regression | Supervised binary classification | Unsupervised anomaly detection | Unsupervised clustering |
| Input features | `PH_FEATURES` (8, excludes `ph`) | `FEATURES` (9) | `FEATURES` (9) | `FEATURES` (9) |
| Target used in fit | Observed `ph` (non-null only) | `Potability` (`event_class=0`) | None (strictly unsupervised) | None (strictly unsupervised) |
| Train rows | `1,678` | `1,965` | `1,965` | `1,965` |
| Val / Test rows | `559` / `548` | `655` / `656` | `655` / `656` | `655` / `656` |
| Imputation | `SimpleImputer(median)` train-only | `SimpleImputer(median)` train-only | `SimpleImputer(median)` train-only | `SimpleImputer(median)` train-only |
| Scaling | `StandardScaler` train-only | None | None | `StandardScaler` train-only |
| Outlier removal | None (preserved) | None (preserved) | None (preserved) | None (preserved) |
| Class weighting | N/A | `class_weight=None` | N/A | N/A |
| Validation-tuned cutoff | N/A (selected by lowest val MAE) | Threshold `0.6553` (40% cap) | Cutoff `0.4884` (10% budget) | `k=2` (max sil, min 5% size) |

## 19. Final Dataset Dimensions & Before-After Summary

| Stage | Total Rows | Columns | Class 0 / Class 1 | Measured `ph` Rows |
|---|---:|---:|---|---:|
| Raw CSV (`water_potability.csv`) | 3,276 | 10 | 1,998 / 1,278 | 2,785 |
| After audit & dedup (`cleaned.csv`) | 3,276 | 12 (`+row_id, +split`) | 1,998 / 1,278 | 2,785 |
| Train partition | 1,965 | 9 features | 1,198 / 767 | 1,678 |
| Validation partition | 655 | 9 features | 400 / 255 | 559 |
| Test (holdout) partition | 656 | 9 features | 400 / 256 | 548 |

### Raw Feature Summary Statistics (Non-Null Values)

| Feature | Count | Mean | Std | Min | 25% | Median | 75% | Max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `ph` | 2,785 | 7.081 | 1.594 | 0.000 | 6.093 | 7.037 | 8.062 | 14.000 |
| `Hardness` | 3,276 | 196.369 | 32.880 | 47.432 | 176.851 | 196.968 | 216.667 | 323.124 |
| `Solids` | 3,276 | 22,014.093 | 8,768.571 | 320.943 | 15,666.690 | 20,927.834 | 27,332.762 | 61,227.196 |
| `Chloramines` | 3,276 | 7.122 | 1.583 | 0.352 | 6.127 | 7.130 | 8.115 | 13.127 |
| `Sulfate` | 2,495 | 333.776 | 41.417 | 129.000 | 307.699 | 333.074 | 359.950 | 481.031 |
| `Conductivity` | 3,276 | 426.205 | 80.824 | 181.484 | 365.734 | 421.885 | 481.792 | 753.343 |
| `Organic_carbon` | 3,276 | 14.285 | 3.308 | 2.200 | 12.066 | 14.218 | 16.558 | 28.300 |
| `Trihalomethanes` | 3,114 | 66.396 | 16.175 | 0.738 | 55.845 | 66.622 | 77.337 | 124.000 |
| `Turbidity` | 3,276 | 3.967 | 0.780 | 1.450 | 3.440 | 3.955 | 4.500 | 6.739 |

## 20. Preprocessing Used During Live Inference

In `Member_4/backend/jalrakshak/member4_api.py`:
1. `validate(payload)` enforces exact case-sensitive keys, rejects unknown fields (including `Potability`), enforces finite nonnegative numbers (`0 <= ph <= 14`), and permits **at most 1 null** strictly from `NULLABLE = {"ph", "Sulfate", "Trihalomethanes"}`.
2. **No unit conversion is performed.** Inputs are packed directly into a 1-row `float` `DataFrame` in exact manifest feature order (`PH_FEATURES` or `FEATURES`).
3. Each loaded sklearn `Pipeline` applies its **persisted train-fitted `SimpleImputer` (and `StandardScaler` for Ridge/K-Means)** identically to training — zero refitting ever occurs (`n_jobs` forced to `1` for deterministic single-sample vs CSV parity).
4. Any value outside `meta["training_ranges"]` adds an extrapolation notice to `summary.data_quality_flags` and escalates `summary.priority` to `"verify_measurements"`.
5. On flagged anomalies, `detect()` computes up to 3 largest univariate IQR offsets (`(observed - median) / IQR`) using `deviation_reference` stored in `artifacts/anomaly.json`.
