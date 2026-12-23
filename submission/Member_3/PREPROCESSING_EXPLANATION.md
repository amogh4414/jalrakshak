# Member 3 — Preprocessing & Data Audit Explanation

> **Evidence boundary:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

All data preparation in JalRakshak flows through Member 3's shared audit pipeline (`src/member3_data.py`), followed by component-specific train-only preprocessing inside scikit-learn `Pipeline` objects. This document explains every step and why it is necessary for K-Means clustering and cross-member fairness.

---

## 1. Shared Raw Data Audit (`dataset_audit.json`)

| Check | Result | Notes |
|---|---|---|
| Source URL | `jefftrojan/water-quality-analysis` (`water_potability.csv`) | Commit `f871f41ee6dabb8b7a1b219842461c8f82bdab28` |
| Raw CSV SHA-256 | `904004bde729bfe3d2e195f46343bceead09e32a0eb95bb8184e7e20e029b2bf` | Verified in `member3_eda.py` |
| Schema check | Exact 10 columns (`9` features + `Potability`) | `errors="raise"` numeric parsing |
| Target check | Binary `{0, 1}`, zero nulls | `1,998` class `0` (`60.99%`), `1,278` class `1` (`39.01%`) |
| Plausibility checks | Zero `±inf`, zero negative values, all `ph ∈ [0, 14]` | Enforced before splitting |
| Raw / Clean rows | `3,276` / `3,276` | No rows lost |
| Exact duplicates removed | `0` | Checked across all 10 columns |
| Conflicting feature rows removed | `0` | Checked across 9 features (`keep=False`) |

### Unresolved Source Unit Ambiguity (Preserved As-Is)

No speculative unit conversions were applied because four source columns have ambiguous scale conventions in the upstream dataset:
- **Standard/Reported:** `ph` (unitless 0–14), `Hardness` (mg/L), `Sulfate` (mg/L), `Conductivity` (μS/cm), `Turbidity` (NTU).
- **Ambiguous (flagged, not converted):** `Solids` (source ppm), `Chloramines` (ppm vs mg/L), `Organic_carbon` (ppm vs mg/L), `Trihalomethanes` (verify convention).

---

## 2. Duplicate & Near-Duplicate Leakage Audit

Even when exact duplicates are zero, near-identical water samples split across train and test could inflate validation/holdout scores. Member 3 checked nearest-neighbor Euclidean distances in train-fitted median-imputed `StandardScaler` 9-feature space:

| Comparison | Min Dist | p01 | p05 | Median | Pairs `≤ 0.25` | Pairs `≤ 0.50` | Pairs `≤ 0.75` | Pairs `≤ 1.00` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Train → other train | `0.64875` | `0.76619` | `0.91250` | `1.37642` | `0` | `0` | `12` | `214` |
| Validation → train | `0.64493` | `0.73641` | `0.89323` | `1.36455` | `0` | `0` | `9` | `81` |
| Test → train | `0.52624` | `0.71027` | `0.89904` | `1.37837` | `0` | `0` | `10` | `69` |

- **Exact feature duplicates** (within train or across all splits): **`0`**.
- **Near-duplicate spillover (`≤ 0.50` standardized distance):** **`0`** across validation and test.

---

## 3. Missingness Audit & Collection-Shortcut Test

Only **3 of the 9 features** contain missing values (`Hardness`, `Solids`, `Chloramines`, `Conductivity`, `Organic_carbon`, and `Turbidity` are 100% observed):

| Feature | Total Missing (raw `n=3,276`) | Train (`n=1,965`) | Validation (`n=655`) | Test (`n=656`) |
|---|---:|---:|---:|---:|
| `Sulfate` | `781` (`23.84%`) | `467` (`23.77%`) | `168` (`25.65%`) | `146` (`22.26%`) |
| `ph` | `491` (`14.99%`) | `287` (`14.61%`) | `96` (`14.66%`) | `108` (`16.46%`) |
| `Trihalomethanes` | `162` (`4.94%`) | `99` (`5.04%`) | `25` (`3.82%`) | `38` (`5.79%`) |
| **Any feature missing** | `1,265` (`38.61%`) | `756` (`38.47%`) | `252` (`38.47%`) | `257` (`39.18%`) |

### Train Missingness by `Potability` Label

| Feature | Class `0` Missing | Class `1` Missing | Diff (`0 − 1`) |
|---|---:|---:|---:|
| `Sulfate` | `24.88%` (`0.24875`) | `22.03%` (`0.22034`) | `+2.84 pp` (`+0.02841`) |
| `Trihalomethanes` | `5.84%` (`0.05843`) | `3.78%` (`0.03781`) | `+2.06 pp` (`+0.02062`) |
| `ph` | `15.19%` (`0.15192`) | `13.69%` (`0.13690`) | `+1.50 pp` (`+0.01502`) |

### Missingness-Only Collection-Shortcut Test

To rule out lab-collection shortcuts (e.g., missingness flags leaking whether a sample is potable), `member3_eda.py` trained a `LogisticRegression(random_state=42)` using **only the 3 binary missingness indicators** (`Sulfate_isna`, `Trihalomethanes_isna`, `ph_isna`):

- **Validation ROC-AUC (class 0):** **`0.47977`** (`~0.480` — slightly below random chance `0.50`)
- **Validation Average Precision (class 0):** **`0.60148`** (virtually equal to the `~0.610` class-0 prevalence baseline)
- **Validation Balanced Accuracy:** **`0.50000`**

**Conclusion:** Missingness alone carries **no meaningful shortcut signal**. Median imputation inside each train-fitted `Pipeline` (`SimpleImputer(strategy="median")`) is appropriate and avoids dropping 38.5% of rows.

### Training Imputation Medians (`dataset_audit.json`)
`ph`: `7.0318`, `Sulfate`: `333.0677`, `Trihalomethanes`: `66.6716`. (Validation and test rows are imputed using *only* these training medians.)

---

## 4. Outlier Analysis & Intentional Preservation

Train-only distribution summary (`n = 1,965`):

| Feature | Min | Median | Max | IQR | Skewness | `1.5×IQR` Outliers | Extreme `3.0×IQR` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ph` | `0.2275` | `7.0318` | `13.5412` | `1.9971` | `+0.0940` | `24` (`1.43%`) | `0` |
| `Hardness` | `47.4320` | `197.4605` | `323.1240` | `39.8661` | `-0.0022` | `52` (`2.65%`) | **`1`** |
| `Solids` | `320.9426` | `20,784.5679` | `61,227.1960` | `11,735.6072` | **`+0.6156`** | `25` (`1.27%`) | `0` |
| `Chloramines` | `1.6840` | `7.1082` | `13.0438` | `1.9920` | `+0.0243` | `46` (`2.34%`) | `0` |
| `Sulfate` | `129.0000` | `333.0677` | `481.0306` | `53.1010` | `-0.0929` | `28` (`1.87%`) | **`1`** |
| `Conductivity` | `181.4838` | `424.4612` | `708.2264` | `118.4726` | `+0.2246` | `5` (`0.25%`) | `0` |
| `Organic_carbon` | `4.3719` | `14.1753` | `27.0067` | `4.3106` | `+0.0547` | `18` (`0.92%`) | `0` |
| `Trihalomethanes` | `8.1759` | `66.6716` | `120.0301` | `21.4831` | `-0.0439` | `20` (`1.07%`) | `0` |
| `Turbidity` | `1.4922` | `3.9660` | `6.7390` | `1.0886` | `+0.0061` | `7` (`0.36%`) | `0` |

- Almost all features are near-symmetric (`|skewness| ≤ 0.2246`); only `Solids` shows moderate right skew (`+0.6156`).
- Only **`2` extreme `3.0×IQR` values** exist across all 9 features in training (`Hardness`: `1`, `Sulfate`: `1`).
- **Decision — Preserve all plausible extremes:** Because physically valid extreme readings represent the exact rare samples **Member 2's Isolation Forest** is designed to flag, we intentionally **do not clip or remove** Tukey outliers. (Alternative scalers `RobustScaler` and `log1p(Solids)` were benchmarked in diagnostics instead.)

---

## 5. Why Feature Scaling Is Essential for K-Means

K-Means minimizes squared **Euclidean distance** between points and centroids:

$$d(x, \mu)^2 = \sum_{j=1}^{9} (x_j - \mu_j)^2$$

Without scaling, raw feature variances differ by **> 100 million×**:

| Feature | Train Std | Train Range | Share of Unscaled Distance Variance |
|---|---:|---:|---|
| `Solids` | `8,839.81` | `60,906.25` | **`~99.99%`** (totally dominates) |
| `Conductivity` | `81.27` | `526.74` | `< 0.01%` |
| `Sulfate` | `42.11` | `352.03` | negligible |
| `Hardness` | `33.08` | `275.69` | negligible |
| `Trihalomethanes` | `16.12` | `111.85` | negligible |
| `Organic_carbon` | `3.22` | `22.63` | negligible |
| `Chloramines` | `1.62` | `11.36` | negligible |
| `ph` | `1.60` | `13.31` | negligible |
| `Turbidity` | `0.79` | `5.25` | practically zero |

**Without `StandardScaler`**, K-Means would degenerate into a 1D threshold cut on `Solids` alone, completely ignoring `ph`, `Turbidity`, `Chloramines`, and `Organic_carbon`. Applying train-fitted `StandardScaler` gives every feature mean `0` and standard deviation `1`, putting all 9 measurements on equal footing before Euclidean clustering.

> Note: Median imputation occurs **before** `StandardScaler` inside the `Pipeline`, and both transformers are fit strictly on `train` (`1,965` rows) — verified by `test_cluster_pipeline_is_unsupervised_and_train_only`.

---

## 6. Frozen Stratified Split (`seed=42`)

Two-stage stratified split in `member3_data.py`:
1. `train_test_split(clean, test_size=0.4, stratify=clean.Potability, random_state=42)` → `train` (`1,965`, `59.98%`) + `rest` (`1,311`, `40.02%`)
2. `train_test_split(rest, test_size=0.5, stratify=rest.Potability, random_state=42)` → `validation` (`655`, `19.99%`) + `test` (`656`, `20.02%`)

| Split | Rows | Class `0` (train/audit) | Class `1` | Role |
|---|---:|---:|---:|---|
| Train | `1,965` | `1,198` (`60.97%`) | `767` (`39.03%`) | Fit imputer, scaler, and all 4 models |
| Validation | `655` | `400` (`61.07%`) | `255` (`38.93%`) | Select `k`, thresholds, and Phase 3 comparisons |
| Test (holdout) | `656` | `400` (`60.98%`) | `256` (`39.02%`) | One-time final evaluation & disagreement audit |

---

## 7. Cross-Platform CRLF `split_id` Parity Fix

During cross-machine verification, running `member3_data.py` on macOS/Linux produced a different SHA-256 hash (`b08aba0c...`) for `data/cleaned.csv` than the frozen Windows-generated artifact (`44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`). Investigation showed **zero data differences** — only line endings differed (`LF` on POSIX vs `CRLF` on Windows).

- **Root cause:** `clean.to_csv(DATA / "cleaned.csv", index=False)` relied on platform default line endings (`os.linesep`).
- **Fix (`member-3-clustering-work`, commit `26320d8`):** Changed to `clean.to_csv(DATA / "cleaned.csv", index=False, lineterminator="\r\n")`.
- **Outcome:** Windows, macOS, and Linux now generate byte-for-byte identical `data/cleaned.csv` and identical `split_id` (`44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`), with zero diff in `dataset_audit.json`.
