# Member 3 — Unsupervised Water-Profile Clustering, Shared Preprocessing & Disagreement Analysis

> For the GitHub layout, run commands from the [repository root](../../README.md). The shared code lives in [jalrakshak](../../jalrakshak/), metrics in [evaluation](../../evaluation/) and trained pipelines in [artifacts](../../artifacts/). The source walk-throughs use the original submission filenames.

> **Evidence boundary:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

Member 3 owns three core pillars of the **JalRakshak** water-quality screening prototype:

1. **Shared Data Audit & Frozen Stratified Split (`src/member3_data.py`):** Validates the raw `water_potability.csv` dataset (`3,276` rows × `10` columns), enforces schema and physical plausibility rules, checks for duplicate/conflicting records, and generates the single deterministic 60/20/20 stratified train/validation/test split (`seed=42`) shared across all four members. Includes the **cross-platform CRLF `split_id` parity fix** (`lineterminator="\r\n"`) from branch `member-3-clustering-work` (commit `26320d8`), guaranteeing identical SHA-256 `split_id` on Windows, macOS, and Linux.
2. **Unsupervised Water-Profile Clustering (`src/member3_clustering.py` & `src/member3_eda.py`):** Fits train-only median-imputed, `StandardScaler`-normalized **K-Means** (`k-means++`, `n_init=15`, `seed=42`) on the 9 physicochemical features **without ever using `Potability` labels**. Selects `k=2` on validation (`silhouette = 0.0743`, `alternate_seed_ari = 0.7649`, holdout `silhouette = 0.0747`) and benchmarks extended diagnostics (Calinski-Harabasz, Davies-Bouldin, inertia, 10-seed ARI, `RobustScaler`, `log1p(Solids)`, GMM, DBSCAN, and `Solids` ablation).
3. **Held-Out Classification vs Anomaly Disagreement Analysis (`src/run_member3.py`):** Summarizes where Member 1's supervised classifier (`RandomForestClassifier`, `flag=249`) and Member 2's unsupervised anomaly detector (`IsolationForest`, `flag=71`) agree (`14` rows) or disagree (`292` rows: `235` classifier-only, `57` anomaly-only) on the `656`-row held-out test set.

---

## Key Headline Results

| Metric | Value | Source |
|---|---|---|
| Raw / clean dataset rows | `3,276` / `3,276` (`0` duplicates, `0` conflicts) | `evaluation/dataset_audit.json` |
| Frozen split counts (`seed=42`) | Train `1,965` / Val `655` / Test `656` | `evaluation/dataset_audit.json` |
| Frozen `split_id` (SHA-256, CRLF) | `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad` | `evaluation/dataset_audit.json` |
| Missingness-only shortcut AUC (val) | `0.47977` (`~0.480`, near chance) | `evaluation/member3_eda.json` |
| Retained clustering model | Scaled K-Means, `k = 2` (`init="k-means++"`, `n_init=15`) | `evaluation/cluster.json` |
| Validation / Holdout silhouette | `0.0743` (`0.07428`) / `0.0747` (`0.07474`) | `evaluation/cluster.json` |
| PCA variance (`PC1 + PC2`) | `26.45%` (`13.93% + 12.52%`) | `evaluation/member3_eda.json` |
| Disagreement IDs (test `n=656`) | `292` (`235` classifier-only, `57` anomaly-only; `14` both, `350` neither) | `evaluation/phase3/holdout.json` |

---

## Directory Structure & Files

| File | Role |
|---|---|
| `src/__init__.py` | Marks `Member_3/src` as a Python package marker |
| `src/member3_data.py` | Shared data audit, plausibility checks, deduplication, stratified split, **CRLF `lineterminator="\r\n"` fix** (`26320d8`) |
| `src/member3_clustering.py` | Scaled K-Means sweep (`k=2..6`), min 5% size filter, alternate-seed ARI, IQR-scaled original-unit profile labeling |
| `src/member3_eda.py` | Read-only reproducible EDA, near-duplicate leakage audit, missingness shortcut test, 10-seed ARI, scaling/GMM/`Solids`-ablation diagnostics |
| `src/run_member3.py` | Standalone demo & metrics CLI reading saved `artifacts/cluster.joblib` and evaluation JSONs |
| `src/test_member3.py` | `unittest` verification suite covering split integrity, invalid-input rejection, unsupervised pipeline invariants, manifest contract, CSV parity, and no row-level leakage in `member3_eda.json` |
| `evaluation/dataset_audit.json` | Dataset checksum, missingness, label counts, split counts, `split_sha256`, training descriptive stats |
| `evaluation/cluster.json` | Selected `k=2`, validation sweep (`k=2..6`), test silhouette/counts, training cluster profiles & reference medians |
| `evaluation/member3_eda.json` | Complete aggregate EDA, shortcut test, near-duplicate NN distances, PCA variance, 10-seed stability, scaling/GMM/ablation diagnostics |
| `EXTENDED_EDA_REPORT.md` | Original concise EDA & clustering diagnostics summary |
| `README.md` | This overview document |
| `CODE_EXPLANATION.md` | Line-by-line walkthrough of all Member 3 Python modules |
| `PREPROCESSING_EXPLANATION.md` | Audit, missingness, outlier preservation, scaling rationale, stratified split, and CRLF parity fix |
| `MODEL_RESULTS.md` | Full quantitative tables, Phase 3 comparisons (`RobustScaler`, `DBSCAN`, `GMM`), cluster profiles, disagreement table, and embedded charts |
| `VIVA_QUESTIONS.md` | 28 concrete JalRakshak-specific viva Q&A |

> **Artifact location:** Fitted `cluster.joblib` (`sha256: de616eefb9b1a719230330bb63b33e4c84cc20b645702d1d5dd88c2117285ff9`), `cluster.json` manifest, `cleaned.csv`, `cluster_predictions.csv`, and Phase 3 `validation.json`/`holdout.json` live once under `Shared_Resources/` to avoid duplicate copies.

---

## Exact Run Commands

Run from the submission root (`JalRakshak_Final_Submission/`):

```bash
# Run both the illustrative K-Means demo AND the verified metrics + disagreement summary
python submission/Member_3/src/run_member3.py --demo --metrics

# Run only the illustrative demo (assigns a sample row to its K-Means profile)
python submission/Member_3/src/run_member3.py --demo

# Run only the metrics & held-out disagreement table
python submission/Member_3/src/run_member3.py --metrics
```

From the original `jalrakshak` package repository root, the full training/EDA/test pipeline is reproduced with:

```bash
# 1. Regenerate frozen split and audit (cross-platform CRLF parity)
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 .venv/bin/python -m jalrakshak.member3_data \
  data/water_potability.csv \
  --source https://github.com/jefftrojan/water-quality-analysis/blob/f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv

# 2. Run read-only Member 3 EDA & clustering diagnostics
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 .venv/bin/python -m jalrakshak.member3_eda

# 3. Run Member 3 unit verification tests
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 .venv/bin/python -m unittest -v members/member-3-clustering/test_member3.py
```

---

## Visual Evaluation Charts (`evaluation/`)

All 8 generated charts are stored under `Member_3/evaluation/` and embedded with commentary in [MODEL_RESULTS.md](MODEL_RESULTS.md):

1. [clustering_pca_visualization.png](evaluation/clustering_pca_visualization.png) — 2D PCA projection (`PC1 + PC2 = 26.45%`) showing overlapping K-Means `k=2` water-profile clusters
2. [silhouette_evaluation.png](evaluation/silhouette_evaluation.png) — Validation silhouette & stability sweep across `k=2..6`
3. [validation_profiles.png](evaluation/validation_profiles.png) — Standardized cluster profile comparison across the 9 physicochemical features
4. [classification_anomaly_disagreement.png](evaluation/classification_anomaly_disagreement.png) — Held-out (`n=656`) overlap and disagreement between supervised classification and unsupervised anomaly detection
5. [missing_values_bar.png](evaluation/missing_values_bar.png) — Missing value counts for `Sulfate` (`781`), `ph` (`491`), and `Trihalomethanes` (`162`)
6. [potability_class_distribution.png](evaluation/potability_class_distribution.png) — Overall binary class imbalance (`1,998` class `0` vs `1,278` class `1`)
7. [feature_distributions.png](evaluation/feature_distributions.png) — Feature distributions and skewness across the 9 physicochemical measurements
8. [correlation_heatmap.png](evaluation/correlation_heatmap.png) — Pairwise correlations showing weak linear links among features and with `Potability`

---

## Cross-Platform Reproducibility Note

`member3_data.py` inside this folder incorporates Member 3's verified fix from branch `member-3-clustering-work` (commit `26320d8`), explicitly passing `lineterminator="\r\n"` to `DataFrame.to_csv()`. Previously, generating `data/cleaned.csv` on macOS/Linux wrote LF line endings (`sha256: b08aba0c...`), producing a false `split_id` mismatch against the frozen Windows-generated artifact (`44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`). Data values were identical byte-for-byte; adding `lineterminator="\r\n"` yields zero diff across platforms.
