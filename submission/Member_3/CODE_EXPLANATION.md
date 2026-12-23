# Member 3 — Code Explanation

> **Evidence boundary:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

This document walks through all Python modules owned by Member 3 under `Member_3/src/`:

1. [`src/member3_data.py`](../../jalrakshak/member3_data.py) — Shared data audit & frozen stratified split generator
2. [`src/member3_clustering.py`](../../jalrakshak/member3_clustering.py) — Unsupervised K-Means training, selection, and profiling
3. [`src/member3_eda.py`](../../jalrakshak/member3_eda.py) — Read-only EDA, leakage audit, and extended clustering diagnostics
4. [`src/run_member3.py`](src/run_member3.py) — Standalone demo & metrics CLI
5. [`src/test_member3.py`](../../members/member-3-clustering/test_member3.py) — Focused verification test suite

Shared constants (`FEATURES`, `NULLABLE`, `LIMITATION`) and helpers (`SEED = 42`, `pipeline()`, `load_partitions()`, `digest()`, `save_component()`, `save_comparators()`, `write_json()`) are imported from `jalrakshak.schema` and `jalrakshak.training` (packaged under `jalrakshak/`).

---

## 1. `src/member3_data.py` — Shared Data Audit & Split Generator

**Goal:** Guarantee that all four members train, validate, and test on the exact same cleaned, audited, deterministically partitioned CSV.

### Key Steps inside `prepare(path, source)`

1. **Deterministic CSV loading:**
   ```python
   frame = pd.read_csv(path, float_precision="round_trip")
   ```
   Using `float_precision="round_trip"` prevents tiny IEEE-754 decimal parsing differences across OS/libc versions.

2. **Schema & target validation:**
   - Checks exact column order: `[*FEATURES, "Potability"]` (the 9 canonical physicochemical features followed by `Potability`). Raises `ValueError` on any mismatch or reorder.
   - Coerces every column with `pd.to_numeric(..., errors="raise")`.
   - Enforces `set(frame.Potability.unique()) == {0, 1}` — guarantees binary labels with zero nulls.

3. **Physical plausibility checks:**
   ```python
   if np.isinf(measurements).any().any() or (measurements < 0).any().any() or (frame.ph > 14).any():
       raise ValueError("Nonfinite or unsupported measurements found. Review before splitting.")
   ```
   Rejects `±inf`, negative physical measurements, and `pH > 14` **before** splitting.

4. **Stable identifiers & deduplication/conflict removal:**
   - Inserts `row_id` as `WQ-0001` .. `WQ-3276` *before* shuffling or splitting so every row has a permanent audit ID.
   - Removes exact duplicate rows across all 10 columns via `drop_duplicates(subset=expected)`.
   - Finds any remaining rows with identical 9-feature measurement vectors (`clean.duplicated(subset=list(FEATURES), keep=False)`). Because exact duplicates were already removed, any remaining repeated feature vector must carry **conflicting `Potability` labels**; all such rows are dropped.
   - Result on audited dataset: `duplicates_removed = 0`, `conflicting_rows_removed = 0`, `raw_rows = clean_rows = 3,276`.

5. **Two-stage stratified 60/20/20 split (`SEED = 42`):**
   ```python
   train, rest = train_test_split(clean, test_size=0.4, stratify=clean.Potability, random_state=SEED)
   validation, test = train_test_split(rest, test_size=0.5, stratify=rest.Potability, random_state=SEED)
   ```
   Preserves the ~61% class-0 / ~39% class-1 ratio across `train` (`1,965`), `validation` (`655`), and `test` (`656`).

6. **Cross-platform CRLF parity fix (`member-3-clustering-work`, commit `26320d8`):**
   ```python
   clean.to_csv(DATA / "cleaned.csv", index=False, lineterminator="\r\n")
   ```
   The original code omitted `lineterminator="\r\n"`, silently relying on Windows CRLF defaults. On macOS/Linux, `to_csv()` wrote LF (`\n`), producing a different SHA-256 (`b08aba0c...`) even though every cell value was identical. Explicitly setting `lineterminator="\r\n"` locks the frozen `split_id` across all platforms to:
   `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`.

7. **Audit report (`dataset_audit.json`):** Writes `sha256` of raw CSV, `split_sha256`, missing counts, label counts, duplicate/conflict removal counts, split counts, `seed`, and `train[FEATURES].describe()`.

---

## 2. `src/member3_clustering.py` — Unsupervised K-Means Clustering

**Goal:** Discover descriptive water-profile groups from the 9 measurement features alone (`Potability` and `row_id` never enter fitting, scaling, imputation, or selection).

### Pipeline Construction (Train-Only, Zero Leakage)

`pipeline(KMeans(...), scale=True)` from `jalrakshak.training` builds a scikit-learn `Pipeline`:

1. `("impute", SimpleImputer(strategy="median"))` — imputes missing `ph`, `Sulfate`, and `Trihalomethanes` using **training medians only**.
2. `("scale", StandardScaler())` — zero-means and unit-variances all 9 features using **training means and standard deviations only**.
3. `("model", KMeans(n_clusters=k, random_state=SEED, n_init=15))` — uses scikit-learn defaults **`init="k-means++"`** and **Euclidean distance** in the standardized 9D space, running **15 independent centroid initializations** (`n_init=15`) and keeping the lowest within-cluster sum of squares (inertia).

> **Why `model[:-1].transform(data)` matters:** Inside `evaluate(model, data)`, silhouette scores are computed strictly on `transformed = model[:-1].transform(data)` — i.e., validation/test rows projected through the **train-fitted imputer and scaler**, never refitting on evaluation data.

### Candidate Sweep, Constraints & Selection Rule (`main()`)

```python
for k in range(2, 7):
    model = pipeline(KMeans(n_clusters=k, random_state=SEED, n_init=15), scale=True).fit(train_x)
    alternate = pipeline(KMeans(n_clusters=k, random_state=SEED + 1, n_init=15), scale=True).fit(train_x)
    result, labels = evaluate(model, validation_x)
    result["alternate_seed_ari"] = adjusted_rand_score(labels, alternate.predict(validation_x))
    models[k], validation_metrics[k] = model, result
```

- **Cluster count sweep:** Evaluates `k = 2, 3, 4, 5, 6` on validation (`n = 655`).
- **Stability check (`alternate_seed_ari`):** Refits an identical pipeline with `random_state = SEED + 1` (`43`) and computes the **Adjusted Rand Index (ARI)** between `seed=42` and `seed=43` cluster assignments on validation. ARI = `1.0` means identical partitions up to label permutation; `0.0` means random agreement.
- **Minimum 5% cluster-size rule:**
  ```python
  eligible = [k for k, metric in validation_metrics.items()
              if metric["silhouette"] is not None and min(metric["counts"]) >= 0.05 * len(validation_x)]
  ```
  Excludes degenerate solutions that peel off tiny outlier clusters (`< 32.75` validation samples). All `k=2..6` pass this rule (`min count = 94` at `k=6`).
- **Model selection key:**
  ```python
  selected = max(eligible, key=lambda k: (
      validation_metrics[k]["silhouette"], validation_metrics[k]["alternate_seed_ari"], -k))
  ```
  Picks the highest validation silhouette, breaking ties by higher `alternate_seed_ari`, then smaller `k`. This selects **`k = 2`** (`silhouette = 0.07428`, `ARI = 0.76488`).
- **Holdout evaluation:** Only after `selected = 2` is frozen is `evaluate(model, test_x)` called once (`silhouette = 0.07474`, counts `[295, 361]`).

### IQR-Scaled Profile Labeling (Original Physical Units)

To explain each cluster to non-ML operators without leaking labels or distorting scales:

```python
reference = train_x.median()
scale = (train_x.quantile(0.75) - train_x.quantile(0.25)).replace(0, 1)
...
observed = train_x.loc[train_labels == cluster]
medians = observed.median()
effect = (medians - reference) / scale
top = effect.abs().nlargest(3).index.tolist()
first = top[0]
direction = "Higher" if effect[first] >= 0 else "Lower"
```

- Computes the shift of each cluster's **original-unit training median** relative to the global training median, normalized by the feature's training **IQR** (`.replace(0, 1)` guards against division by zero).
- Takes the top 3 features by `|IQR-scaled shift|` (`["Solids", "Sulfate", "ph"]` for both clusters).
- Maps technical column names to plain-English descriptive phrases (`"Solids"` → `"dissolved solids"`), producing:
  - Cluster `0`: `"Higher dissolved solids profile"` (`Solids` shift `+0.5238 IQR`)
  - Cluster `1`: `"Lower dissolved solids profile"` (`Solids` shift `-0.3466 IQR`)
- Saves outputs via `save_component("cluster", ...)` (writes `cluster.joblib`, `cluster.json` manifest, `evaluation/cluster.json`), `save_comparators()` (saves `cluster-3..6.joblib`), and `cluster_predictions.csv` (`row_id`, `cluster_id` for the 656 test rows).

---

## 3. `src/member3_eda.py` — Read-Only EDA & Extended Diagnostics

**Goal:** Audit data quality, verify absence of leakage/shortcuts, and benchmark alternative clustering choices **without modifying** `data/cleaned.csv` or `artifacts/cluster.joblib`. Outputs aggregate statistics only (`member3_eda.json`, no `row_id` exports).

| Function | What It Computes |
|---|---|
| `verify_split_integrity()` | Re-hashes `data/cleaned.csv` (and raw CSV if present) and asserts exact match with `dataset_audit.json["split_sha256"]`. |
| `missingness_audit()` | Per-split missing counts, missingness patterns, train missingness-by-label deltas, and a **missingness-only `LogisticRegression` shortcut test** (train → validation ROC-AUC `0.47977`). |
| `near_duplicate_audit()` | Fits median-impute + `StandardScaler` on train and runs `NearestNeighbors` to measure min/p01/p05/median Euclidean distances within train, val → train, and test → train (checking thresholds `0.0, 0.25, 0.50, 0.75, 1.0`). |
| `distribution_and_outlier_eda()` | Train-only quantiles, skewness, excess kurtosis, Tukey `1.5×IQR` and extreme `3.0×IQR` outlier counts, Cohen's `d` by `Potability`, Pearson & Spearman correlations (top feature pairs, vs `ph`, vs `Potability`), and ambiguous source unit annotations. |
| `clustering_diagnostics()` | (1) Extended metrics (Silhouette, Calinski-Harabasz, Davies-Bouldin, inertia) + **10-seed stability** (`seeds 42..51`, 9 comparisons vs seed 42) across `k=2..6`; (2) Alternative scalers (`RobustScaler`, `log1p(Solids)+StandardScaler`) and **Gaussian Mixture Models (`k=2, 3`)** with validation BIC; (3) **`Solids` ablation** (drops `Solids`, refits `k=2`, computes ARI `0.09468` vs incumbent); (4) Post-hoc incumbent `k=2` split balance, missingness balance, class-0 rate check, and full `IQR`/`z` effect sizes; (5) Full 9-component PCA explained variance ratio. |

---

## 4. `src/run_member3.py` — Standalone Demo & Metrics Runner

Designed so evaluators can inspect Member 3 inside `JalRakshak_Final_Submission/` without retraining:

- **`show_metrics()` (`--metrics`):**
  - Reads `Member_3/evaluation/dataset_audit.json`, `Member_3/evaluation/cluster.json`, and `evaluation/phase3/holdout.json`.
  - Prints split counts, `split_id`, selected `k=2`, holdout silhouette, `k=2..6` table, and derives the exact 2×2 classification-vs-anomaly disagreement counts directly from `holdout.json`:
    - `cls_total = cm[0][0] + cm[1][0]` (`183 + 66 = 249`)
    - `both = cls_total - cls_only` (`249 - 235 = 14`)
    - `neither = n - (cls_only + ano_only + both)` (`656 - 306 = 350`)
- **`run_demo()` (`--demo`):**
  - Loads `artifacts/cluster.joblib` and `cluster.json`.
  - Passes an illustrative sample (`Solids=26500.0`, `ph=7.1`, `Sulfate=320.0`, etc.) into `km.predict(frame)` and prints its assigned cluster ID, descriptive label, and salient feature medians alongside the mandatory `LIMITATION` disclaimer.

---

## 5. `src/test_member3.py` — Unit Verification Suite

Contains 6 `unittest` checks guaranteeing Member 3's engineering contracts:

1. `test_frozen_split_matches_manifest_and_audit` — confirms SHA-256 `split_id` parity, `1,965 / 655 / 656` counts, unique `row_id`, and zero exact feature duplicates across splits.
2. `test_member3_data_rejects_invalid_inputs` — confirms `prepare()` raises `ValueError` for missing columns, `ph = 15.0`, and `Sulfate = -1.0`.
3. `test_cluster_pipeline_is_unsupervised_and_train_only` — verifies `Potability` and `row_id` are excluded, checks fitted imputer medians and scaler means match training data only (`places=10` / `places=7`), and verifies manifest metadata.
4. `test_cluster_manifest_and_profiles_contract` — verifies descriptive labels never contain `"safe"` or `"potable"`, verifies `salient_features` length is 3, and tests inference with `Sulfate = np.nan`.
5. `test_cluster_predictions_csv_matches_model` — verifies every row in `cluster_predictions.csv` matches `cluster_model.predict(test)`.
6. `test_member3_eda_report_integrity` — verifies `LIMITATION`, split integrity flag, `NULLABLE` keys, `k=2..6` keys, and asserts no sample `row_id` (`WQ-0001`, `WQ-0047`, `WQ-0113`) leaks into the aggregate JSON.
