# 08 — Validation Metrics vs. Held-Out Test Metrics Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

On the **Individual Sample Result** page, `summary.reasons` displays:
- `Validation R²: 0.018`
- `Validation silhouette: 0.074`

On the **Global Model Evaluation** page (`#/evaluation`), the headline tiles display:
- `Held-out R²: 0.007`
- `Held-out silhouette: 0.075`

**Both pairs are genuine, code-verified numbers from two distinct data partitions.**

---

## 1. Exact Three-Way Split Methodology

Source: `Muse/jalrakshak/member3_data.py:29-31` & `evaluation/dataset_audit.json`.

```python
train, rest = train_test_split(clean, test_size=0.4, stratify=clean.Potability, random_state=42)
validation, test = train_test_split(rest, test_size=0.5, stratify=rest.Potability, random_state=42)
```

| Partition | Rows | % of Total | Class `0` | Class `1` | Non-null `ph` | Role in Pipeline |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| **`train`** | **`1,965`** | `59.98%` | `1,198` (`61.0%`) | `767` (`39.0%`) | `1,678` | Fit imputers, scalers, estimators, training ranges, IQR reference, cluster profiles |
| **`validation`** | **`655`** | `19.99%` | `400` (`61.1%`) | `255` (`38.9%`) | `559` | Model selection, `k` selection, `REVIEW_BUDGET` threshold (`0.6553`), `ANOMALY_BUDGET` cutoff (`0.4884`), Phase 3 checks |
| **`test` (holdout)** | **`656`** | `20.02%` | `400` (`61.0%`) | `256` (`39.0%`) | `548` | Final unbiased evaluation only — **never used for fitting or threshold tuning** |
| **Total** | **`3,276`** | `100.00%` | `1,998` (`61.0%`) | `1,278` (`39.0%`) | `2,785` | Frozen `data/cleaned.csv` (`split_id = 44a7bf61...`) |

- **Random seed:** `SEED = 42` (`training.py:19`).
- **Stratification:** Stratified on `Potability` so every split has ~`61%` Class 0 / ~`39%` Class 1.
- **Data leakage prevention:** Every `SimpleImputer`, `StandardScaler`, `Ridge`, `RandomForest`, `IsolationForest`, `KMeans`, `training_ranges`, and `deviation_reference` is fitted **exclusively on `train`**.

---

## 2. Side-by-Side Comparison: Validation vs. Held-Out Test

| Component & Metric | Validation Split (`n = 655` / `559` pH) | Held-Out Test Split (`n = 656` / `548` pH) | Difference (Test − Val) |
| --- | ---: | ---: | ---: |
| **Ridge Regression — MAE (pH)** | `1.2151` | `1.2360` | `+0.0209` |
| **Ridge Regression — RMSE (pH)** | `1.5535` | `1.6093` | `+0.0558` |
| **Ridge Regression — R²** | **`0.0180` (`0.018`)** | **`0.0066` (`0.007`)** | **`-0.0114`** |
| **K-Means (`k=2`) — Silhouette** | **`0.0743` (`0.074`)** | **`0.0747` (`0.075`)** | **`+0.0005`** |
| **RF Classification — Precision (Class 0)** | `0.7405` | `0.7349` | `-0.0055` |
| **RF Classification — Recall (Class 0)** | `0.4850` | `0.4575` | `-0.0275` |
| **RF Classification — F1 (Class 0)** | `0.5861` | `0.5639` | `-0.0222` |
| **RF Classification — Flag Fraction** | `0.3985` *(261/655)* | `0.3796` *(249/656)* | `-0.0189` |
| **RF Classification — AP (Class 0)** | `0.7411` | `0.7307` | `-0.0104` |
| **RF Classification — ROC-AUC** | `0.6672` | `0.6665` | `-0.0007` |
| **Isolation Forest — Flag Fraction** | `0.1008` *(66/655)* | `0.1082` *(71/656)* | `+0.0075` |

---

## 3. Why the Code Shows Validation on Sample Results and Test on Model Evaluation

| Screen | Source JSON Read | Function & Line |
| --- | --- | --- |
| **Individual Sample Result (`summary.reasons`)** | `artifacts/regression.json` → `validation_r2` (`0.01802`)<br>`artifacts/cluster.json` → `validation_silhouette` (`0.07428`) | `member4_api.py:163-168` (`screen()`) |
| **Global Model Evaluation (`#/evaluation`)** | `evaluation/regression.json` → `test.ridge.r2` (`0.00661`)<br>`evaluation/cluster.json` → `test.silhouette` (`0.07474`) | `analyst_api.py:69-92` (`read_evaluation()`) |

This small inconsistency is **explicitly documented** in `DASHBOARD_IMPROVEMENTS.md` — it is *not* an error in either calculation; one reads the artifact manifest's validation metadata and the other reads the final holdout report.

---

## 4. Why These Numbers Differ Naturally
With only ~`550–656` rows per split and very noisy water chemistry signals, random sampling variance causes minor fluctuations:
- Ridge `R²` dropped slightly from `0.018` to `0.007` (both essentially zero — Ridge barely beats the median!).
- RF recall shifted slightly from `0.485` to `0.458` (expected mild optimism on validation where the cutoff was tuned).
- K-Means silhouette moved by only `+0.0005` (`0.0743` → `0.0747`) — consistently weak separation.

---

## 5. Why Global Metrics Never Change When You Screen a New Sample
- Live inference (`POST /api/v1/screen`) runs **read-only predictions** against frozen `.joblib` files; it **never retrains** models or modifies `evaluation/*.json`.
- Global evaluation numbers are loaded **once at backend startup** (`app.state.analyst_metrics = read_evaluation()` in `member4_api.py:239`).
- New samples entered by operators have **no confirmed laboratory ground truth**, so folding them into model accuracy metrics would be scientifically invalid.
