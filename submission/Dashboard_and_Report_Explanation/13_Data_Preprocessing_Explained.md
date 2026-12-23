# 13 — Data Preprocessing Pipeline Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

Verified directly from `Muse/jalrakshak/member3_data.py`, `training.py`, `member1_regression.py`, `member2_screening.py`, `member3_clustering.py`, `phase3_finalize.py`, `member4_api.py`, and `evaluation/dataset_audit.json`.

---

## 1. Raw Dataset & Provenance
- **File:** `data/water_potability.csv`
- **Source URL:** `https://github.com/jefftrojan/water-quality-analysis/blob/f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv`
- **SHA-256:** `904004bde729bfe3d2e195f46343bceead09e32a0eb95bb8184e7e20e029b2bf`
- **Dimensions:** **`3,276` rows × `10` columns** (`9` numeric physicochemical features + binary `Potability` label).
- **Class balance:** `Potability = 0` → `1,998` (`60.99%`), `Potability = 1` → `1,278` (`39.01%`).
- **Reading precision:** `pd.read_csv(path, float_precision="round_trip")` avoids float-parsing drift.

---

## 2. Missing Values Audit (`dataset_audit.json` & Split Verification)

| Feature | Total Missing (Raw `3,276`) | % Missing | Train (`1,965`) | Val (`655`) | Test (`656`) | Allowed Blank in Live API? |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| **`Sulfate`** | **`781`** | `23.84%` | `467` | `168` | `146` | **Yes** (`NULLABLE`) |
| **`ph`** | **`491`** | `14.99%` | `287` | `96` | `108` | **Yes** (`NULLABLE`) |
| **`Trihalomethanes`** | **`162`** | `4.95%` | `99` | `25` | `38` | **Yes** (`NULLABLE`) |
| `Hardness`, `Solids`, `Chloramines`, `Conductivity`, `Organic_carbon`, `Turbidity` | `0` | `0.00%` | `0` | `0` | `0` | **No** (required) |
| `Potability` | `0` | `0.00%` | `0` | `0` | `0` | *(target, never an input)* |

*(Live API rule: at most **1** of `{ph, Sulfate, Trihalomethanes}` may be `null` per request.)*

---

## 3. Duplicates, Conflicting Labels, & Invalid Measurements
From `Muse/jalrakshak/member3_data.py:18-28`:
- **Schema check:** Column order must match `[*FEATURES, "Potability"]`.
- **Numeric coercion:** `frame.apply(pd.to_numeric, errors="raise")`.
- **Label check:** `set(Potability.unique()) == {0, 1}` (no nulls, binary only).
- **Physical plausibility:** Rejects `inf`, `< 0` on any feature, or `ph > 14`. Verified on raw CSV: **`0` negatives**, **`0` rows with `ph > 14`**.
- **Row IDs:** Assigned `WQ-0001` through `WQ-3276` (1-based) **before** deduplication/splitting.
- **Exact duplicate removal:** `drop_duplicates(subset=expected)` → **`0` removed**.
- **Conflicting-label removal:** `duplicated(subset=FEATURES, keep=False)` drops *both* copies if identical measurements have conflicting labels → **`0` removed**.
- **Clean rows retained:** **`3,276`** (`100%`).

---

## 4. Train / Validation / Test Separation (Leakage Prevention)
- **Stratified 60 / 20 / 20 split (`SEED = 42`):**
  - `train`: `1,965` | `validation`: `655` | `test`: `656`
- **Split integrity hash (`split_id`):** SHA-256 of `data/cleaned.csv` = **`44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`**.
- **Runtime guard (`member4_api.py:52-54`):** API **refuses to load** models if their `split_id` values disagree!
- **Note on CRLF cross-platform parity:** Member 3's submission copy (`Member_3/src/member3_data.py`) adds `lineterminator="\r\n"` so macOS/Linux produce the exact same SHA-256 as Windows.

---

## 5. Model-Specific Transformations (`training.py:31-35`)

```python
def pipeline(estimator, *, scale=False):
    steps = [("impute", SimpleImputer(strategy="median"))]
    if scale:
        steps.append(("scale", StandardScaler()))
    return Pipeline([*steps, ("model", estimator)])
```

| Model | Features Used | Missing Target Handling | Imputer (Fit on `train` Only) | Scaler (Fit on `train` Only) | Reason |
| --- | --- | --- | --- | --- | --- |
| **Ridge Regression** | 8 (`PH_FEATURES`, **`ph` excluded**) | Drops `ph == NaN` (`1,678` train rows) | `SimpleImputer("median")` | **`StandardScaler()`** | L2 penalty requires comparable feature scales |
| **RF Classifier** | All 9 (`FEATURES`) | Uses all `1,965` train rows | `SimpleImputer("median")` | None | Trees are invariant to monotonic scaling |
| **Isolation Forest** | All 9 (`FEATURES`) | Unsupervised (`1,965` train rows, no labels) | `SimpleImputer("median")` | None | Axis-aligned splits ignore scaling |
| **K-Means (`k=2`)** | All 9 (`FEATURES`) | Unsupervised (`1,965` train rows, no labels) | `SimpleImputer("median")` | **`StandardScaler()`** | Euclidean distance would otherwise be dominated by `Solids` |

*(Comparators: `LogisticRegression` uses `StandardScaler()`; `DummyRegressor`, `DummyClassifier`, `RandomForestRegressor` do not.)*

---

## 6. Live Inference Transformations & Parity Guarantee
1. `validate()` enforces finite nonnegative floats, `ph <= 14`, and at most 1 blank among `{ph, Sulfate, Trihalomethanes}`.
2. `screen()` builds a 1-row `pd.DataFrame` with exact training column order (`np.nan` for blank) and calls each saved sklearn `Pipeline.predict()` / `predict_proba()` / `score_samples()`.
3. **Training medians & scaler stats are frozen inside the `.joblib` pipelines** — live data never refits them.
4. **Single-vs-CSV parity (`member4_api.py:48-49`):** `model.set_params(model__n_jobs=1)` enforces deterministic single-threaded accumulation so manual entry and batch CSV return **bit-identical scores**.
5. **Out-of-range check:** Each input is compared against `meta["training_ranges"]` (`[min, max]` of `train`, **excluding `NaN`**). Out-of-range values are **not clipped** — they still score and add a `data_quality_flag` (`verify_measurements`).

---

## 7. Training Medians & IQR Calculations (`deviation_reference`)
From `phase3_finalize.py:32-38`:
```python
observed = train[features]
quantiles = observed.quantile([0.25, 0.50, 0.75])
```
- Computed strictly on **observed (non-missing) `train` values** (before imputation! — so `Sulfate` uses `n = 1,498`, `ph` uses `n = 1,678`, `Trihalomethanes` uses `n = 1,866`, others use `n = 1,965`).
- Stored in `artifacts/anomaly.json` → `deviation_reference`.
- Used at inference **only when `anomaly.flag == True`** to compute `(obs - median) / (q3 - q1)`.

---

## 8. Methodological Weaknesses (State Honestly to Judges!)
1. **No outlier removal / capping:** Extreme `Solids` (up to `61,227`) or `ph` (`0.23–13.54`) remain in `train` (realistic anomalies preserved, though they affect `StandardScaler` mean/std).
2. **Median imputation ignores missingness signal & reduces variance:** Especially heavy for `Sulfate` (`23.8%` missing) and `ph` (`15.0%` missing).
3. **No missingness indicator features:** Adding binary `is_missing` flags was not deployed (note Member 3's EDA found missingness-only shortcut AUC on validation was `0.480` — near chance!).
4. **Source-unit ambiguity:** Several columns in the public CSV (`Solids`, `Chloramines`, `Organic_carbon`, `Trihalomethanes`) have undocumented/unusual magnitudes (UI honestly labels them `"source ppm"` / `"source scale"`).
5. **No temporal or geographic split:** Dataset has no timestamps or locations, so a random stratified split could overestimate performance on a brand-new village water source.
6. **Zero microbiological or toxic-metal parameters:** No *E. coli*, total coliforms, arsenic, lead, nitrate, or fluoride.
