# Member 3 — Model Results, Diagnostics & Disagreement Analysis

> **Evidence boundary:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

All values below come verbatim from `evaluation/cluster.json`, `evaluation/member3_eda.json`, `evaluation/phase3/validation.json`, and `evaluation/phase3/holdout.json`.

---

## 1. K-Means Model Selection Sweep (`k = 2..6`, Validation `n = 655`)

Fitted strictly on training data (`n = 1,965`) with train-fitted median imputation + `StandardScaler`, `init="k-means++"`, `n_init=15`, `random_state=42`. All internal metrics below are computed on validation rows projected into the **same train-standardized 9D space**.

### Core Selection Metrics (`cluster.json`) & Extended Diagnostics (`member3_eda.json`)

| `k` | Val Counts | Min Size | Silhouette | Alt-Seed ARI (`42` vs `43`) | 10-Seed ARI Mean (Min–Max, Std)† | Calinski-Harabasz | Davies-Bouldin | Train Inertia |
|---:|---|---:|---:|---:|---|---:|---:|---:|
| **`2` (retained)** | `[291, 364]` | `44.4%` | **`0.07428`** | `0.76488` | `0.75220` (`0.67657–0.79189`, `0.03221`) | **`52.335`** | `3.38886` | `16,198.35` |
| `3` | `[182, 238, 235]` | `27.8%` | `0.07378` | **`0.91404`** | **`0.93079`** (`0.85051–0.97659`, `0.04026`) | `52.042` | `2.78542` | `15,150.13` |
| `4` | `[140, 193, 166, 156]` | `21.4%` | `0.07097` | `0.69245` | `0.53266` (`0.39536–0.69245`, `0.09524`) | `48.774` | `2.52917` | `14,418.63` |
| `5` | `[157, 139, 132, 122, 105]` | `16.0%` | `0.06729` | `0.32876` | `0.49753` (`0.32876–0.78151`, `0.15242`) | `43.295` | `2.46486` | `13,800.86` |
| `6` | `[107, 94, 114, 104, 99, 137]` | `14.4%` | `0.06655` | `0.48839` | `0.45967` (`0.23997–0.55951`, `0.09268`) | `41.458` | `2.29877` | `13,294.79` |

*†10 seeds tested (`42..51`), yielding `9` pairwise ARI comparisons against base seed `42`.*

- **Minimum 5% size constraint:** Every `k ∈ {2, 3, 4, 5, 6}` passed (`≥ 33` validation samples per cluster).
- **Retained model:** `k = 2` wins the frozen rule (`max silhouette`, tie-break `alternate_seed_ari`, then `-k`) and also leads Calinski-Harabasz (`52.335` vs `52.042`).
- **`k = 2` vs `k = 3` stability tradeoff:** `k = 3` achieves noticeably higher multi-seed stability (`ARI mean 0.93079` vs `0.75220`, `min 0.85051` vs `0.67657`), whereas stability collapses for `k ≥ 4` (`0.46–0.53`). `k = 2` is retained to honor the frozen Phase 3 artifact (`de616eef...`) and keep operator interpretation simple.
- **Holdout (`test`, `n = 656`):** Silhouette = **`0.07474`** (`0.07474472482961267`), counts = `[295, 361]` (`45.0%` / `55.0%`), coverage = `100%`.

![Validation silhouette and stability sweep across k=2..6](evaluation/silhouette_evaluation.png)

---

## 2. Phase 3 Comparisons: `RobustScaler`, `log1p(Solids)`, `GMM` & `DBSCAN`

All alternatives were fit strictly on training data and evaluated on validation (`n = 655`). *Silhouettes measured in different scaling geometries (`own_space`) are **not** directly comparable; use `Std-Space Silhouette` for apples-to-apples comparisons.*

### Scaling & Soft-Clustering Alternatives (`member3_eda.json` & `phase3/validation.json`)

| Candidate | Val Counts | Std-Space Sil | Own-Space Sil | CH | DB | Alt-Seed ARI | Val BIC |
|---|---|---:|---:|---:|---:|---:|---:|
| **K-Means Standard `k=2` *(incumbent)*** | `[291, 364]` | **`0.07428`** | `0.07428` | `52.335` | `3.38886` | `0.76488` | — |
| K-Means Standard `k=3` | `[182, 238, 235]` | `0.07378` | `0.07378` | `52.042` | `2.78542` | `0.91404` | — |
| K-Means `RobustScaler` `k=2` | `[355, 300]` | `0.06751` | `0.09502` | `50.563` | `3.45481` | `0.89871` | — |
| K-Means `RobustScaler` `k=3` | `[129, 260, 266]` | `0.06327` | `0.08682` | `44.133` | `3.15203` | **`0.94896`** | — |
| K-Means `RobustScaler` `k=4` *(Phase 3)* | `[104, 222, 87, 242]` | `0.05895` | `0.08570` | — | — | `0.91729` | — |
| K-Means `log1p(Solids)` + Standard `k=2` | `[346, 309]` | `0.07295` | `0.07356` | **`53.452`** | **`3.35837`** | `0.81384` | — |
| K-Means `log1p(Solids)` + Standard `k=3` | `[220, 177, 258]` | `0.05629` | `0.05685` | `43.349` | `3.16697` | `0.77984` | — |
| GMM Standard `k=2` | `[237, 418]` | `0.06860` | `0.06860` | `6.488` | `9.69986` | — | `17,099.57` |
| GMM Standard `k=3` | `[263, 218, 174]` | `-0.02990` | `-0.02990` | `3.258` | `14.57627` | — | `16,295.12` |

### DBSCAN Density-Based Check (`evaluation/phase3/validation.json`)

Assigned by nearest training core point within `eps`, otherwise noise (`-1`).

| Quantile | `eps` | Noise (`-1`) | Cluster `0` | Coverage | Std-Space Sil |
|---:|---:|---:|---:|---:|---:|
| `0.25` | `1.62567` | `306` | `349` | `53.28%` | `null` (single cluster) |
| `0.50` | `1.88111` | `142` | `513` | `78.32%` | `null` (single cluster) |
| `0.75` | `2.24574` | `40` | `615` | `93.89%` | `null` (single cluster) |
| `0.90` | `2.59569` | `11` | `644` | `98.32%` | `null` (single cluster) |

**Takeaway:** At every tested `eps`, DBSCAN collapses the entire dataset into **one dense cloud (`Cluster 0`) plus fringe noise (`-1`)** — direct evidence that there are no separated density-based natural water types.

### `Solids` Ablation Check (`member3_eda.json`)
Dropping `Solids` and refitting `k=2` K-Means in the remaining 8 standardized dimensions yields `ARI = 0.09468` vs the incumbent `k=2` assignments (`own-space silhouette = 0.08702`, `std-space silhouette = 0.07865`). This confirms the two profiles mainly partition a continuous gradient anchored by the correlated `Solids–Sulfate–ph` axis.

---

## 3. Cluster 0 vs Cluster 1 — Original-Unit Training Profiles

Computed on training rows only (`Cluster 0: n = 893` / `45.45%`; `Cluster 1: n = 1,072` / `54.55%`), using **original observed (unimputed) medians** and IQR-scaled shifts relative to the global training median.

| Feature | Ref Median (`n=1,965`) | Cluster 0 Median (`Higher dissolved solids`) | C0 Shift (IQR / z) | Cluster 1 Median (`Lower dissolved solids`) | C1 Shift (IQR / z) |
|---|---:|---:|---:|---:|---:|
| **`Solids`** | `20,784.57` | **`26,931.24`** | `+0.5238` / `+0.6714` | **`16,717.35`** | `-0.3466` / `-0.5593` |
| **`Sulfate`** | `333.07` | **`314.80`** | `-0.3440` / `-0.4939` | **`349.92`** | `+0.3174` / `+0.4321` |
| **`ph`** | `7.03` | **`6.60`** | `-0.2180` / `-0.3388` | **`7.46`** | `+0.2154` / `+0.2805` |
| `Chloramines` | `7.11` | `6.74` | `-0.1868` / `-0.2153` | `7.36` | `+0.1286` / `+0.1793` |
| `Turbidity` | `3.97` | `4.15` | `+0.1733` / `+0.1754` | `3.84` | `-0.1123` / `-0.1461` |
| `Conductivity` | `424.46` | `444.68` | `+0.1707` / `+0.2146` | `406.71` | `-0.1498` / `-0.1788` |
| `Hardness` | `197.46` | `191.14` | `-0.1587` / `-0.1844` | `201.63` | `+0.1046` / `+0.1536` |
| `Trihalomethanes` | `66.67` | `65.30` | `-0.0636` / `-0.0736` | `67.50` | `+0.0387` / `+0.0622` |
| `Organic_carbon` | `14.18` | `14.08` | `-0.0213` / `-0.0368` | `14.22` | `+0.0102` / `+0.0307` |

- **Split balance (`C0 / C1`):** Train `45.45% / 54.55%` (`893 / 1,072`), Validation `44.43% / 55.57%` (`291 / 364`), Test `44.97% / 55.03%` (`295 / 361`).
- **Missingness balance (train, `C0` vs `C1`):** `Sulfate` `21.72%` vs `25.47%`; `ph` `14.89%` vs `14.37%`; `Trihalomethanes` `4.26%` vs `5.69%`.
- **Observed counts (`C0 / C1`):** `ph` `760 / 918`, `Sulfate` `699 / 799`, `Trihalomethanes` `855 / 1,011`; all other features `893 / 1,072`.

![Validation cluster profiles across the 9 features](evaluation/validation_profiles.png)

---

## 4. Why Clusters Overlap & Why Cluster Membership ≠ Water Safety

1. **Spherical, isotropic feature cloud (PCA):** Train PCA explained variance ratios across all 9 components are nearly flat — **`13.93%`, `12.52%`, `11.77%`, `11.32%`, `11.08%`, `10.75%`, `10.40%`, `10.02%`, `8.21%`**. The first two PCs capture only **`26.45%`** (`PC1 + PC2`) and the first five capture **`60.62%`**. Even the strongest pairwise feature correlation is weak (`Solids ↔ Sulfate`: Pearson `-0.2137`, Spearman `-0.1819`).
2. **Continuous overlap, not discrete islands:** Weak silhouette (`~0.075`), GMM deterioration at `k=3` (`sil = -0.0299`), and DBSCAN collapsing into 1 cloud + noise all agree: water samples form a smooth diffuse continuum.
3. **Zero linear signal with `Potability`:** Every feature has `|r| ≤ 0.0309` and `|Cohen's d| ≤ 0.0634` against `Potability` (explaining why Logistic Regression sits near chance, `AP = 0.605`, while Random Forest extracts nonlinear interaction signal, `AP = 0.731`).
4. **Post-hoc label check proves cluster ≠ safety:** Even though labels **never** entered clustering, checking `Potability == 0` rates post-hoc shows the direction **flips** between train and validation around the `~61.0%` base rate:
   - Cluster `0`: `62.15%` train → `57.73%` validation
   - Cluster `1`: `59.98%` train → `63.74%` validation
   Therefore, neither cluster can be interpreted as "safe" or "unsafe" water — cluster IDs provide **physicochemical context only**.

![2D PCA visualization of K-Means k=2 clusters](evaluation/clustering_pca_visualization.png)

---

## 5. Held-Out Classification vs Anomaly Disagreement (`n = 656`)

Compares Member 1's supervised classifier (`RandomForestClassifier`, class-0 review threshold `0.65529`, total flags = **`249`**) against Member 2's unsupervised anomaly detector (`IsolationForest`, cutoff `0.48837`, total flags = **`71`**) on the held-out test set (`400` class `0`, `256` class `1`).

| Bucket | Total (`n`) | `% of Test` | True `y = 0` (Non-Potable) | True `y = 1` (Potable) | Interpretation |
|---|---:|---:|---:|---:|---|
| **Classifier only** | **`235`** | `35.82%` | `172` | `63` | High-risk nonlinear combination inside normal feature density |
| **Anomaly only** | **`57`** | `8.69%` | `28` | `29` | Statistically unusual reading; classifier score below cutoff |
| **Both flagged** | **`14`** | `2.13%` | `11` | `3` | Both unusual AND classifier-flagged (`11/14 = 78.6%` are `y=0`) |
| **Neither flagged** | **`350`** | `53.35%` | `189` | `161` | Routine in-distribution sample below classifier threshold |
| **Total** | **`656`** | **`100.00%`** | **`400`** | **`256`** | **`292` total disagreement IDs (`44.51%`)** |

**Cross-check against `holdout.json` confusion matrix `[[183, 217], [66, 190]]`:**
- Classifier flagged `y=0`: `172 + 11 = 183` ✓ | Classifier flagged `y=1`: `63 + 3 = 66` ✓ | Total: `249` ✓
- Classifier not flagged `y=0`: `28 + 189 = 217` ✓ | Classifier not flagged `y=1`: `29 + 161 = 190` ✓
- Anomaly flagged: `57 + 14 = 71` (`39` `y=0`, `32` `y=1`) ✓
- Total disagreement IDs: `235 + 57 = 292` (matches `holdout.json["unchanged_disagreement_ids"] = 292`) ✓

**Illustrative demo cases from `holdout.json`:**
- `WQ-0047` (`y=0`): `classification_score = 0.7094` (flagged `true`), `anomaly_score = 0.4295` (flagged `false`) → **Classifier only**.
- `WQ-0113` (`y=0`): `classification_score = 0.5324` (flagged `false`), `anomaly_score = 0.4898` (flagged `true`) → **Anomaly only**.

**Why disagreement is informative, not a bug:** Supervised classification and unsupervised anomaly detection answer *different questions*. Random Forest flags regions where labeled class-0 rates are enriched (`235` rows, `73.2%` actually `y=0`); Isolation Forest flags low-density extremes regardless of label (`57` rows, `49.1%` `y=0` — close to random with respect to `Potability`). The small `Both` overlap (`14` rows, `78.6%` `y=0`) represents the highest-priority screening queue.

![Held-out classification vs anomaly disagreement breakdown](evaluation/classification_anomaly_disagreement.png)

---

## 6. Supporting EDA Visualizations

![Missing value counts by feature](evaluation/missing_values_bar.png)

![Binary Potability class distribution](evaluation/potability_class_distribution.png)

![Physicochemical feature distributions](evaluation/feature_distributions.png)

![Feature correlation heatmap](evaluation/correlation_heatmap.png)
