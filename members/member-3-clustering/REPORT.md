# Member 3 — EDA, Data Quality & Water-Profile Clustering Report

> **Evidence boundary:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

All metrics below are generated reproducibly by [member3_eda.py](../../jalrakshak/member3_eda.py) and persisted in [evaluation/member3_eda.json](../../evaluation/member3_eda.json) (aggregate statistics only — no raw row-level exports).

---

## 1. Data Integrity & Cross-Platform Split Fix

- **Raw CSV verified:** `data/water_potability.csv` (`3,276` rows, `10` columns), SHA-256 `904004bde729bfe3d2e195f46343bceead09e32a0eb95bb8184e7e20e029b2bf`.
- **Frozen split preserved:** `data/cleaned.csv` (`1,965` train / `655` validation / `656` test, `seed=42`), SHA-256 `split_id`: `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`.
- **Cross-platform reproducibility fix:** Updated [member3_data.py](../../jalrakshak/member3_data.py) to pass `lineterminator="\r\n"` when exporting `data/cleaned.csv`. Previously, macOS/Linux produced LF line endings (`b08aba0c...`), causing a false `split_id` mismatch against the frozen Windows-generated artifacts. Data values were byte-for-byte identical; the fix produces zero diff in [dataset_audit.json](../../evaluation/dataset_audit.json).

### Duplicate & Near-Duplicate Leakage Audit
In train-fitted median-imputed standardized 9-feature Euclidean space:
- Exact feature duplicates within train or across all splits: **`0`**.
- Nearest-neighbor distance to training rows:
  - Train → other train: min `0.649`, p01 `0.766`, median `1.376` (`0` pairs `<= 0.50`).
  - Validation → train: min `0.645`, p01 `0.736`, median `1.365` (`0` pairs `<= 0.50`).
  - Test → train: min `0.526`, p01 `0.710`, median `1.378` (`0` pairs `<= 0.50`).

No exact or near-duplicate spillover crosses partition boundaries.

---

## 2. Missingness & Collection-Shortcut Audit

| Split | `n` | Any Missing | `Sulfate` | `ph` | `Trihalomethanes` |
|---|---:|---:|---:|---:|---:|
| Train | 1,965 | 38.5% (756) | 23.8% (467) | 14.6% (287) | 5.0% (99) |
| Validation | 655 | 38.5% (252) | 25.6% (168) | 14.7% (96) | 3.8% (25) |
| Test | 656 | 39.2% (257) | 22.3% (146) | 16.5% (108) | 5.8% (38) |

- **Missingness vs label (train only):** Differences between class `0` and class `1` are small: `Sulfate` `+2.84 pp`, `Trihalomethanes` `+2.06 pp`, `ph` `+1.50 pp`.
- **Missingness-only shortcut classifier (train → validation `LogisticRegression`):** ROC-AUC **`0.480`**, AP **`0.601`**, balanced accuracy **`0.500`**. Missingness alone carries no meaningful shortcut signal.

---

## 3. Train-Only EDA — Why Linear Models & Clustering Are Weak

- **Distributions & outliers (train only):** All 9 features are nearly symmetric (`|skewness| <= 0.22`) except `Solids` (moderate right skew `+0.616`). Tukey `1.5×IQR` outlier rates stay low (`0.25%`–`2.65%`), with only **2 extreme `3.0×IQR` values** (`Hardness`: 1, `Sulfate`: 1). Plausible extremes are intentionally **preserved** for Member 2's Isolation Forest.
- **Unresolved source units (no unit conversion applied):** `Solids` (source ppm), `Chloramines` (ppm vs mg/L), `Organic_carbon` (ppm vs mg/L), and `Trihalomethanes` (convention unverified).
- **Correlations (train only):**
  - Strongest feature pair overall: `Solids` ↔ `Sulfate` (Pearson `-0.214`, Spearman `-0.182`).
  - Strongest correlations with **`ph`**: `Solids` (Spearman `-0.106`), `Hardness` (`+0.098`), `Organic_carbon` (`+0.057`). This explains why Member 1's Ridge pH regressor achieves holdout **`R² = 0.007`**.
  - Correlations and standardized mean shifts with **`Potability`**: every feature has **`|r| <= 0.031`** and **`|Cohen's d| <= 0.063`** (`Solids` `-0.063`, `Chloramines` `-0.063`, `Turbidity` `+0.040`). This explains why Logistic Regression performs near chance (`AP = 0.605`) while Random Forest extracts nonlinear interaction signal (`AP = 0.731`).
- **Spherical feature geometry (train PCA):** All 9 principal components carry between `8.2%` and `13.9%` of variance (`PC1 + PC2 = 26.5%`, `PC1–PC5 = 60.6%`), confirming there are no sharp natural clusters.

---

## 4. Extended Clustering Diagnostics (Validation Only for Selection)

### `k = 2..6` Sweep (Standardized K-Means, 10-Seed Stability)

| `k` | Val Counts | Silhouette | Calinski-Harabasz | Davies-Bouldin | Train Inertia | Multi-Seed ARI Mean (Min–Max) |
|---:|---|---:|---:|---:|---:|---|
| **2 (retained)** | `[291, 364]` | **0.0743** | **52.34** | 3.389 | 16,198 | `0.752` (`0.677–0.792`) |
| 3 | `[182, 238, 235]` | 0.0738 | 52.04 | 2.785 | 15,150 | **`0.931`** (`0.851–0.977`) |
| 4 | `[140, 193, 166, 156]` | 0.0710 | 48.77 | 2.529 | 14,419 | `0.533` (`0.395–0.692`) |
| 5 | `[157, 139, 132, 122, 105]` | 0.0673 | 43.30 | 2.465 | 13,801 | `0.498` (`0.329–0.782`) |
| 6 | `[107, 94, 114, 104, 99, 137]` | 0.0665 | 41.46 | 2.299 | 13,295 | `0.460` (`0.240–0.560`) |

**Key tradeoff noted:** Under the frozen selection rule (`max silhouette`, then `ARI`, then `-k`), `k=2` wins marginally on silhouette (`0.0743` vs `0.0738`) and Calinski-Harabasz (`52.34` vs `52.04`). However, `k=3` shows substantially higher multi-seed stability (`0.931` vs `0.752`). Stability collapses at `k >= 4`. We retain `k=2` to preserve the verified Phase 3 artifact bundle and keep the two-profile narrative simple for operators.

### Scaling & Algorithm Comparison (Validation)

| Candidate | Std-Space Silhouette | Own-Space Silhouette | Calinski-Harabasz | Davies-Bouldin | Alt-Seed ARI |
|---|---:|---:|---:|---:|---:|
| K-Means Standard `k=2` *(incumbent)* | **0.0743** | 0.0743 | 52.34 | 3.389 | 0.765 |
| K-Means Robust `k=2` | 0.0675 | 0.0950 | 50.56 | 3.455 | 0.899 |
| K-Means `log1p(Solids)` + Standard `k=2` | 0.0730 | 0.0736 | **53.45** | **3.358** | 0.814 |
| K-Means Robust `k=3` | 0.0633 | 0.0868 | 44.13 | 3.152 | **0.949** |
| K-Means `log1p(Solids)` + Standard `k=3` | 0.0563 | 0.0569 | 43.35 | 3.167 | 0.780 |
| GMM Standard `k=2` (BIC `17,100`) | 0.0686 | 0.0686 | 6.49 | 9.700 | — |
| GMM Standard `k=3` (BIC `16,295`) | -0.0299 | -0.0299 | 3.26 | 14.576 | — |

*Silhouettes computed in different scaling geometries are not directly comparable.*

### `Solids` Ablation Check
Dropping `Solids` before fitting `k=2` K-Means changes validation assignments sharply (`ARI = 0.095` vs incumbent `k=2`), while silhouette remains weak (`0.087` in 8D). This confirms the two profiles primarily reflect a continuous gradient anchored by the correlated `Solids–Sulfate–pH` axis rather than discrete natural water types.

### Post-Hoc Incumbent `k=2` Verification (Labels Never Enter Fitting)
- **Split balance:** Cluster 0 (`Higher dissolved solids profile`) = `45.5%` train / `44.4%` val / `45.0%` test; Cluster 1 (`Lower dissolved solids profile`) = `54.6%` / `55.6%` / `55.0%`.
- **Missingness balance (train):** `Sulfate` `21.7%` vs `25.5%`, `ph` `14.9%` vs `14.4%`, `Trihalomethanes` `4.3%` vs `5.7%`.
- **Post-hoc `Potability=0` rate:** Cluster 0 = `62.2%` train / `57.7%` val; Cluster 1 = `60.0%` train / `63.7%` val (overall base rate `61.0%`). Direction flips between train and validation, confirming clusters do **not** proxy or leak the potability label.
- **Top train median shifts (Cluster 0 vs reference median):** `Solids` `26,931` (`+0.52 IQR`), `Sulfate` `314.8` (`-0.34 IQR`), `ph` `6.60` (`-0.22 IQR`). Holdout silhouette: **`0.0747`**.

---

## 5. Verification & Reproduction

```bash
# 1. Generate frozen split and audit (cross-platform CRLF parity)
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 .venv/bin/python -m jalrakshak.member3_data \
  data/water_potability.csv \
  --source https://github.com/jefftrojan/water-quality-analysis/blob/f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv

# 2. Run Member 3 EDA & clustering diagnostics (read-only on frozen artifacts)
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 .venv/bin/python -m jalrakshak.member3_eda

# 3. Run Member 3 verification suite
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 .venv/bin/python -m unittest -v members/member-3-clustering/test_member3.py
```

**Retained artifact checksum:** `artifacts/cluster.joblib` was **not** overwritten, preserving the verified Phase 3 checksum and full integration compatibility with Members 1, 2, and 4.
