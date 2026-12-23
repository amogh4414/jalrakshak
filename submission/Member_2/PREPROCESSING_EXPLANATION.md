# Member 2 — Preprocessing Explanation

Every preprocessing step in Member 2 is designed to prevent **data leakage**, preserve **statistical honesty**, and respect the mathematical assumptions of each model family. All statistics are derived strictly from the training split (`n = 1,965`).

---

## 1. Dataset Provenance & Integrity Audit

From `evaluation/dataset_audit.json` and `jalrakshak/member3_data.py`:

- **Source CSV:** `water_potability.csv` (from `https://github.com/jefftrojan/water-quality-analysis/blob/f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv`)
- **Raw CSV SHA-256:** `904004bde729bfe3d2e195f46343bceead09e32a0eb95bb8184e7e20e029b2bf`
- **Row counts:** `3,276` raw rows → `3,276` clean rows (`0` exact duplicates removed, `0` conflicting-label rows removed)
- **Target (`Potability`) counts (full dataset):**
  - Class `0` (non-potable dataset label, follow-up review event): **`1,998` (`61.0%`)**
  - Class `1` (potable dataset label): **`1,278` (`39.0%`)**
- **Integrity checks enforced before splitting:**
  - Exact column match: 9 numeric features + `Potability`
  - Numeric coercion via `pd.to_numeric(..., errors="raise")`
  - `Potability` contains only `{0, 1}` with zero nulls
  - No infinite values, no negative measurements, and no `ph > 14`

---

## 2. Frozen 60 / 20 / 20 Stratified Split

Implemented in `member3_data.py` using two calls to scikit-learn's `train_test_split` with `SEED = 42`:

```python
train, rest = train_test_split(clean, test_size=0.4, stratify=clean.Potability, random_state=SEED)
validation, test = train_test_split(rest, test_size=0.5, stratify=rest.Potability, random_state=SEED)
```

| Split | Rows | Share | Class `0` | Class `1` | Role in Member 2 |
|---|---:|---:|---:|---:|---|
| **`train`** | `1,965` | `60.0%` | `1,198` (`61.0%`) | `767` (`39.0%`) | Fit imputers, scalers, RF, LR, prior baseline, IF, and `deviation_reference` quartiles |
| **`validation`** | `655` | `20.0%` | `400` (`61.1%`) | `255` (`38.9%`) | Select winning classifier; calibrate `REVIEW_BUDGET = 0.40` & `ANOMALY_BUDGET = 0.10` cutoffs; Phase 3 comparisons |
| **`test` (holdout)** | `656` | `20.0%` | `400` (`61.0%`) | `256` (`39.0%`) | Evaluated once for final reporting & verified by SHA-256 in `phase3_finalize.py` |

- **Why stratified?** Guarantees the ~61% / 39% class balance is nearly identical across all three splits so recall/precision comparisons and AP baselines are fair.
- **Frozen split hash (`split_id` / `split_sha256`):** `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad` — shared across all 4 JalRakshak members so every model compares apples-to-apples on the exact same rows.
- **`float_precision="round_trip"`** is used when reading CSVs so floating-point values never drift across save/reload cycles.

---

## 3. Train-Only Median Imputation (`ph`, `Sulfate`, `Trihalomethanes`)

Only 3 of the 9 physicochemical features contain missing values in the raw dataset:

| Feature | Missing (Full Dataset, `n = 3,276`) | Missing Rate | Observed in Train (`n = 1,965`) | Train Q1 | Train Median (Imputed Value) | Train Q3 | Train Min – Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`ph`** | `491` | `15.0%` | `1,678` | `6.092` | **`7.032`** | `8.090` | `0.227 – 13.541` |
| **`Sulfate`** | `781` | `23.8%` | `1,498` | `307.553` | **`333.068`** | `360.654` | `129.000 – 481.031` |
| **`Trihalomethanes`** | `162` | `4.9%` | `1,866` | `55.526` | **`66.672`** | `77.009` | `8.176 – 120.030` |
| `Hardness` | `0` | `0.0%` | `1,965` | `176.896` | `197.460` | `216.762` | `47.432 – 323.124` |
| `Solids` | `0` | `0.0%` | `1,965` | `15,335.511` | `20,784.568` | `27,071.119` | `320.943 – 61,227.196` |
| `Chloramines` | `0` | `0.0%` | `1,965` | `6.114` | `7.108` | `8.106` | `1.684 – 13.044` |
| `Conductivity` | `0` | `0.0%` | `1,965` | `366.371` | `424.461` | `484.843` | `181.484 – 708.226` |
| `Organic_carbon` | `0` | `0.0%` | `1,965` | `12.092` | `14.175` | `16.403` | `4.372 – 27.007` |
| `Turbidity` | `0` | `0.0%` | `1,965` | `3.422` | `3.966` | `4.510` | `1.492 – 6.739` |

### Key Imputation Choices

- **Why inside `Pipeline`?** `pipeline()` in `training.py` wraps `SimpleImputer(strategy="median")` directly inside the estimator `Pipeline`. When `model.fit(train[features], ...)` runs, medians are computed **strictly from `train`**. Validation, holdout test, and live API inputs are transformed using those frozen training medians — preventing leakage.
- **Why median instead of mean?** Median is robust to skewed distributions (e.g., `Solids` ranges from `320.9` to `61,227.2` with mean `21,830.2` vs median `20,784.6`) and extreme values without shifting the imputed value toward outliers.
- **Why impute instead of dropping rows?** Dropping rows with any missing `ph`, `Sulfate`, or `Trihalomethanes` would discard `257 / 656` (`39.2%`) of holdout samples — and real field inputs often omit one or more lab parameters. Member 2 explicitly audits performance on both `all_observed` (`n=399`) and `at_least_one_missing` (`n=257`) slices in `classification.json`.
- **Effect on `IsolationForest` & `deviation_reference`:** Missing values imputed to the training median contribute a neutral central value rather than creating fake anomalies; meanwhile, `deviation_reference` quartiles in `phase3_finalize.py` are computed over **observed values only** (`n_observed`), and `member4_api.py` skips missing features when ranking top-3 IQR deviations.

---

## 4. `StandardScaler` Only for Logistic Regression

In `member2_screening.py`:

```python
models = {
    "prior": pipeline(DummyClassifier(strategy="prior")),
    "logistic": pipeline(LogisticRegression(max_iter=500), scale=True),
    "random_forest": pipeline(RandomForestClassifier(
        n_estimators=240, min_samples_leaf=5, random_state=SEED, n_jobs=2)),
}
detector = pipeline(IsolationForest(n_estimators=180, random_state=SEED, n_jobs=2))
```

- **`LogisticRegression` (`scale=True`):** Feature magnitudes span **four orders of magnitude** — `Turbidity` has `std = 0.79` while `Solids` has `std = 8,839.81`. Without `StandardScaler()` (fitted on `train` only), L2 regularization and gradient-based optimization (`lbfgs`, `max_iter=500`) would be heavily distorted by feature scale.
- **`RandomForestClassifier` (`scale=False`):** Decision trees make axis-aligned threshold splits on one feature at a time. Monotonic rescaling (like z-scoring) leaves split ordering and predictions mathematically invariant, so scaling adds complexity with zero benefit.
- **`IsolationForest` (`scale=False`):** Also tree-based (random axis-aligned partitions within each feature's `[min, max]` range), so feature scaling does not alter relative isolation path lengths.
- **`DummyClassifier` (`scale=False`):** Ignores feature values entirely and outputs the training class prior (`0.609669...`).

---

## 5. No `class_weight` Rebalancing in the Incumbent Random Forest

The incumbent `RandomForestClassifier` leaves `class_weight=None` for three concrete reasons:

1. **Direction of imbalance:** The target follow-up event class (`Potability == 0`) is already the **majority** class in training (`1,198 / 1,965 = 61.0%`), not a rare 1% minority.
2. **Thresholding replaces weighting for workload control:** Rather than distorting predicted probabilities and optimizing at an arbitrary `0.50` cutoff, Member 2 decouples ranking quality from the decision rule by calibrating a capacity-aware cutoff (`0.6553`) on validation (`REVIEW_BUDGET = 0.40`).
3. **Empirically verified in Phase 3:** `Shared_Resources/PHASE3_RESULTS.md` tested `class_weight="balanced"` (`forest_balanced`) and explicit class-0 weighting (`forest_class0_weighted`). At the 40% validation review cap, `forest_balanced` slightly lowered AP (`0.7392` vs `0.7411`), and `forest_class0_weighted` improved AP by `+0.0064` (`0.7475`) with only `+1` detected validation row (`0.4850` vs `0.4825`). Neither met the pre-registered replacement rule (at least `+1 pp` recall, `<= 2 pp` precision loss, no AP decline), so the unweighted incumbent was retained.

---

## 6. Why There Is No Outlier Pruning Before Isolation Forest

No rows were removed using IQR fences, z-score caps, or winsorization before fitting `IsolationForest`:

- **Outliers are the signal, not noise:** Removing statistically extreme observations before training an anomaly detector destroys the detector's reference understanding of rare tail behavior — and removing them from validation/test would hide the exact samples the operator needs flagged.
- **Data-quality validation already happened:** Unphysical values (negative measurements, infinities, `ph > 14`) were explicitly checked and rejected in `member3_data.py` (`0` violations found in this dataset). Remaining extreme values (e.g., `ph = 0.227`, `Solids = 61,227.2`) are valid-domain rows in the source CSV that represent unusual chemistry worth surfacing.
- **Preserves sample-space honesty:** Both the Random Forest and Isolation Forest operate on the exact same frozen `3,276`-row population with the same `split_id`, keeping disagreement comparisons (`WQ-0047`, `WQ-0113`, and all `292` rows) strictly aligned.

---

## 7. Preprocessing Matrix Summary

| Component | Imputation (Train-Only) | Scaling (Train-Only) | Class Weighting | Outlier Pruning | Labels Seen During Fit |
|---|---|---|---|---|---|
| `DummyClassifier` (`prior`) | `SimpleImputer(strategy="median")` | None | None | None | `Potability` |
| `LogisticRegression` | `SimpleImputer(strategy="median")` | `StandardScaler()` | None | None | `Potability` |
| **`RandomForestClassifier` (incumbent)** | `SimpleImputer(strategy="median")` | None | None | None | `Potability` |
| **`IsolationForest` (independent)** | `SimpleImputer(strategy="median")` | None | N/A | None | **None (0 labels)** |
