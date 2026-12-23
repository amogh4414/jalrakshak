# Member 3 — Data Audit & Clustering

**Branch:** `member-3-clustering`  
**Owned scripts:** [`jalrakshak/member3_data.py`](../../jalrakshak/member3_data.py), [`jalrakshak/member3_clustering.py`](../../jalrakshak/member3_clustering.py), [`jalrakshak/member3_eda.py`](../../jalrakshak/member3_eda.py)  
**Diagnostics & tests:** [`REPORT.md`](REPORT.md), [`evaluation/member3_eda.json`](../../evaluation/member3_eda.json), [`test_member3.py`](test_member3.py)  
**Shared dependencies:** [`jalrakshak/schema.py`](../../jalrakshak/schema.py), [`jalrakshak/training.py`](../../jalrakshak/training.py)

## Assigned Task

Own:
1. **Dataset audit & frozen split generation** (`member3_data.py`) — checksum verification, duplicate/conflict checks, missingness reporting, and the single 60/20/20 stratified train/validation/test split shared by all four members.
2. **Unsupervised water-profile clustering** (`member3_clustering.py`) — scaled `KMeans` comparison across `k=2..6`, seed stability analysis, and descriptive original-unit profile summaries.

## Required Inputs and Expected Outputs

- **Raw input:** `data/water_potability.csv` (acquire per [`data/README.md`](../../data/README.md); SHA-256 `904004bde729bfe3d2e195f46343bceead09e32a0eb95bb8184e7e20e029b2bf`).
- **Generated shared split (gitignored):** `data/cleaned.csv` (`3,276` rows; `train`: 1,965, `validation`: 655, `test`: 656; SHA-256 `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`).
- **Clustering feature order (`FEATURES`, 9 columns, excludes `Potability` and `row_id`):**
  `ph`, `Hardness`, `Solids`, `Chloramines`, `Sulfate`, `Conductivity`, `Organic_carbon`, `Trihalomethanes`, `Turbidity`
- **Expected API output block (`cluster`):**
  `status`, `reason`, `artifact_version`, `id` (integer cluster ID), `label` (descriptive profile name), `comparisons` (array of `feature`, `observed`, `median`, `reference_median` for salient features).

## Model Artifact Names

- **Selected pipeline:** `artifacts/cluster.joblib` (~2.3 KB, `KMeans(n_clusters=2)` with train-only median imputation and `StandardScaler`)
- **Manifest:** `artifacts/cluster.json` (`component: "cluster"`, `version: "1"`, `features`, `sklearn_version`, `split_id`, `training_ranges`, `profiles`, `reference_medians`, `selected_k`, `validation_silhouette`, `limitation`)
- **Comparators:** `artifacts/comparators/cluster-3.joblib` through `cluster-6.joblib`
- **Evaluation outputs:** `evaluation/dataset_audit.json`, `evaluation/cluster.json`, `evaluation/cluster_predictions.csv` (contains `row_id, cluster_id` only), `frontend/validation_profiles.png`

## Relevant Evaluation Metrics

Baseline retained in Phase 3 (see [`evaluation/cluster.json`](../../evaluation/cluster.json) and [`PHASE3_RESULTS.md`](../../PHASE3_RESULTS.md)):

| `k` | Validation Silhouette | Val Counts | Alternate-Seed ARI |
|---:|---:|---|---:|
| **2 (selected)** | **0.0743** | `[291, 364]` | `0.765` |
| 3 | 0.0738 | `[182, 238, 235]` | `0.914` |
| 4 | 0.0710 | `[140, 193, 166, 156]` | `0.692` |
| 5 | 0.0673 | `[157, 139, 132, 122, 105]` | `0.329` |
| 6 | 0.0665 | `[107, 94, 114, 104, 99, 137]` | `0.488` |

- **Holdout (`k=2`):** silhouette `0.0747`, counts `[295, 361]`.
- **Training profiles:** Cluster 0 = `"Higher dissolved solids profile"` (`n=893`, median Solids `26,931`); Cluster 1 = `"Lower dissolved solids profile"` (`n=1,072`, median Solids `16,717`).
- **Interpretation:** Weak separation; Phase 3 also tested `RobustScaler` K-Means (higher seed ARI `0.899`, lower standard-space silhouette `0.0675`) and `DBSCAN` (1 assigned cluster + noise at all evaluated radii). Profiles provide descriptive context only.

## Execution Instructions

```powershell
# Acquire data/water_potability.csv first (see data/README.md)
python -m pip install -r requirements.txt
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'

# 1. Audit raw dataset and regenerate frozen split
python -m jalrakshak.member3_data data/water_potability.csv --source https://github.com/jefftrojan/water-quality-analysis/blob/f871f41ee6dabb8b7a1b219842461c8f82bdab28/water_potability.csv

# 2. Fit and evaluate clustering
python -m jalrakshak.member3_clustering

# 3. Verify contract tests
python -m unittest -v test_mvp
```

## Integration Contract

- Do **not** change `split_id` (`44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`) without coordinating with all four members — every artifact manifest verifies `split_id` at API startup.
- Never commit `data/water_potability.csv` or `data/cleaned.csv` until redistribution licensing is verified.
- Keep cluster labels purely descriptive; clusters never trigger safety ratings or follow-up decisions on their own.
- Commit your work on `member-3-clustering` under your own Git identity and open a PR to `main` after tests pass.
- Downstream integration: `jalrakshak/analyst_api.py` summarizes `cluster` profile medians and holdout silhouette from `evaluation/cluster.json`. Keep `frontend/evaluation_snapshot.json` (derived from holdout rows) gitignored alongside `data/*.csv` until dataset redistribution rights are verified.
