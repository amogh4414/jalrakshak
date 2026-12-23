# Member 2 — Model Results & Evaluation

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

All numbers below are copied verbatim from `Member_2/evaluation/classification.json`, `Member_2/evaluation/anomaly.json`, `Shared_Resources/PHASE3_RESULTS.md`, `evaluation/phase3/validation.json`, and `evaluation/phase3/holdout.json`.

---

## 1. Classification Results — Validation & Holdout

Event class is **`Potability == 0`** (non-potable dataset label, follow-up review priority). Decision rule: flag sample for review when predicted class-0 score `>= threshold`.

### Validation Split (`n = 655`: class `0` = `400`, class `1` = `255`, `REVIEW_BUDGET = 0.40`)

Source: `Member_2/evaluation/classification.json`

| Model | Threshold | Flag Fraction | Class-0 Precision | Class-0 Recall | Class-0 F1 | AP (class 0) | ROC-AUC (class 0) | Balanced Acc | Overall Acc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `prior` (`DummyClassifier`) | `0.6097` | `0.000` | `0.000` | `0.000` | `0.000` | `0.6107` | `0.5000` | `0.5000` | `0.3893` |
| `logistic` (scaled) | `0.6155` | `0.400` | `0.6221` | `0.4075` | `0.4924` | `0.6033` | `0.5041` | `0.5096` | `0.4870` |
| **`random_forest` (selected)** | **`0.6553`** | **`0.400`** | **`0.7405`** | **`0.4850`** | **`0.5861`** | **`0.7411`** | **`0.6672`** | **`0.6092`** | **`0.5817`** |

Exact unrounded validation metrics for `random_forest`:
- Threshold: `0.655286688822873`
- Confusion matrix `[[TP, FN], [FP, TN]]`: `[[194, 206], [68, 187]]`
- Class-0 Precision: `0.7404580152671756`, Recall: `0.485`, F1: `0.5861027190332326`
- Average Precision: `0.7410600120048572`, ROC-AUC: `0.667186274509804`, Balanced Accuracy: `0.6091666666666666`

> **Note on minor 1-row boundary difference in Phase 3 validation table:** In `evaluation/phase3/validation.json` and `PHASE3_RESULTS.md`, the incumbent RF evaluated at its persisted threshold reports `review_fraction = 0.3985` (`261 / 655`), Precision `0.7395` (`0.7394636015325671`), Recall `0.4825`, F1 `0.5840` (`0.583963691376702`), AP `0.7411` (`0.7410600120048572`). That 1-row difference (261 vs 262 flagged) reflects floating-point/boundary behavior right at `0.655286688822873`. Both files match identically on the holdout test set below.

### Holdout Test Split (`n = 656`: class `0` = `400`, class `1` = `256`)

Source: `Member_2/evaluation/classification.json` (verified identically in `evaluation/phase3/holdout.json`)

| Model | Threshold | Flag Fraction | Class-0 Precision | Class-0 Recall | Class-0 F1 | AP (class 0) | ROC-AUC (class 0) | Balanced Acc | Overall Acc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `prior` (`DummyClassifier`) | `0.6097` | `0.000` | `0.000` | `0.000` | `0.000` | `0.6098` | `0.5000` | `0.5000` | `0.3902` |
| `logistic` (scaled) | `0.6155` | `0.422` | `0.6354` | `0.4400` | `0.5199` | `0.6050` | `0.5275` | `0.5227` | `0.5046` |
| **`random_forest` (selected)** | **`0.6553`** | **`0.380`** | **`0.735`** | **`0.458`** | **`0.564`** | **`0.731`** | **`0.666`** | **`0.600`** | **`0.569`** |

Exact holdout metrics for incumbent `random_forest`:
- **Confusion Matrix** (`labels=[0, 1]`): **`[[183, 217], [66, 190]]`**
  - `TP = 183` (actual `0`, flagged `0` — `45.8%` of actual class-0 rows)
  - `FN = 217` (actual `0`, not flagged `1` — `54.2%` of actual class-0 rows)
  - `FP = 66` (actual `1`, flagged `0` — `25.8%` of actual class-1 rows, extra review)
  - `TN = 190` (actual `1`, not flagged `1` — `74.2%` of actual class-1 rows)
- **Total Flagged for Review (`predicted 0`):** `183 + 66 = 249 / 656` (`0.3795731707317073`, i.e., `38.0%`)
- **Class-0 Precision:** `0.7349397590361446` (`0.735`)
- **Class-0 Recall:** `0.4575` (`0.458`)
- **Class-0 F1-Score:** `0.5639445300462249` (`0.564`)
- **Average Precision (class 0):** `0.730676365765556` (`0.731`) — `+0.121` above the class-0 base rate (`0.610`)
- **ROC-AUC (class 0):** `0.666474609375` (`0.666`)
- **Balanced Accuracy:** `0.59984375` (`0.600`)
- **Overall Accuracy:** `0.5685975609756098` (`0.569`)
- **Class-1 (unflagged label) Metrics:** Precision `0.4668304668304668`, Recall `0.7421875`, F1 `0.5731523378582202`

![Random Forest Confusion Matrix — Holdout (n=656, thr=0.655)](evaluation/classification_confusion_matrix.png)

### Holdout Performance by Predictor Availability

From `test_selected_by_predictor_availability` in `Member_2/evaluation/classification.json`:

| Slice | `n` | Class-0 / 1 Support | Flag Fraction | Class-0 Precision | Class-0 Recall | Class-0 F1 | AP (class 0) | ROC-AUC (class 0) | Balanced Acc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`all_observed`** (0 missing) | `399` | `235` / `164` | `0.3584` | `0.7343` | `0.4468` | `0.5556` | `0.7186` | `0.6784` | `0.6076` |
| **`at_least_one_missing`** | `257` | `165` / `92` | `0.4125` | `0.7358` | `0.4727` | `0.5756` | `0.7515` | `0.6470` | `0.5842` |

Both slices maintain nearly identical class-0 precision (`0.734` vs `0.736`), while rows with at least one missing measurement are slightly more likely to be flagged (`41.2%` vs `35.8%`) and show lower ROC-AUC (`0.647` vs `0.678`).

### Random Forest Feature Importances (Gini)

Values shown in `evaluation/classification_feature_importance.png` (Mean Decrease in Gini Impurity across the 240 trees fitted on `train`):

| Rank | Feature | Importance |
|---:|---|---:|
| 1 | `ph` | `0.143` |
| 2 | `Sulfate` | `0.143` |
| 3 | `Chloramines` | `0.122` |
| 4 | `Hardness` | `0.118` |
| 5 | `Solids` | `0.111` |
| 6 | `Conductivity` | `0.096` |
| 7 | `Trihalomethanes` | `0.093` |
| 8 | `Turbidity` | `0.090` |
| 9 | `Organic_carbon` | `0.086` |

Importances are **broadly distributed** (`0.086` to `0.143`), showing that no single physicochemical measurement dominates the dataset label; the classifier relies on multi-feature interactions. *(Values rounded to 3 decimals sum to `1.002`.)*

![Random Forest Feature Importances (Training-Fitted Artifact)](evaluation/classification_feature_importance.png)

---

## 2. Phase 3 Classifier Comparison (Validation Only)

LightGBM, XGBoost, and CatBoost were absent from the project environment (`external_boosting_available = false`). Scikit-learn's `HistGradientBoostingClassifier` served as the dependency-free boosting comparison.

Source: `Shared_Resources/PHASE3_RESULTS.md` (40% validation review cap; exact F1/cutoff from `evaluation/phase3/validation.json`):

| Model | Cutoff (40% cap) | Class-0 Precision | Class-0 Recall | Class-0 F1 | Average Precision |
|---|---:|---:|---:|---:|---:|
| **Random Forest incumbent** | `0.6553` | **`0.7395`** | **`0.4825`** | `0.5840` | **`0.7411`** |
| Logistic Regression | `0.6155` | `0.6221` | `0.4075` | `0.4924` | `0.6033` |
| Balanced Logistic Regression | `0.5060` | `0.6221` | `0.4075` | `0.4924` | `0.6052` |
| Balanced Random Forest | `0.5768` | `0.7519` | `0.4925` | `0.5952` | `0.7392` |
| Class-0-weighted Random Forest | `0.7204` | `0.7405` | `0.4850` | `0.5861` | `0.7475` |
| Histogram Gradient Boosting | `0.7149` | `0.7290` | `0.4775` | `0.5770` | `0.7305` |
| Balanced Histogram Gradient Boosting | `0.6330` | `0.7328` | `0.4800` | `0.5801` | `0.7297` |

**Pre-registered selection rule:** At 40% validation cap, a challenger replaces the incumbent only if it achieves **at least +1 percentage point recall gain**, **at most 2 percentage points precision loss**, and **no average precision decline**.

- **Balanced Random Forest** gained +1.0 pp recall (+4 validation detections) and higher precision (`0.7519`), **but AP dropped slightly** (`0.7392` vs `0.7411`) → did **not** pass.
- **Class-0-weighted Random Forest** raised AP by `+0.0064` (`0.7475`), **but gained only +0.25 pp recall** (+1 validation row) → did **not** pass.
- **Histogram Gradient Boosting** (both unweighted and balanced) trailed the incumbent on precision, recall, and AP.
- **Decision:** Retain the Phase 2 unweighted Random Forest incumbent.

### Review-Budget Threshold Sensitivity (Incumbent RF, Validation)

Source: `Shared_Resources/PHASE3_RESULTS.md` & `evaluation/phase3/validation.json`

| Validation Review Cap | Score Cutoff | Review Fraction | Precision | Recall | F1 |
|---:|---:|---:|---:|---:|---:|
| `30%` | `0.6763` | `0.2992` | `0.755` | `0.370` | `0.4966` |
| **`40%` (current policy)** | **`0.6553`** | **`0.3985`** | **`0.739`** | **`0.483`** | **`0.5840`** |
| `50%` | `0.6296` | `0.4992` | `0.725` | `0.593` | `0.6520` |
| `60%` | `0.6010` | `0.6000` | `0.705` | `0.693` | `0.6986` |

Moving from `40%` to `50%` recovers `44` more class-0 validation rows while sending `66` more total samples for lab review. The deployment retains `40%` to match the agreed screening workload.

---

## 3. Isolation Forest Anomaly Detection Results

Source: `Member_2/evaluation/anomaly.json`

| Parameter / Metric | Value |
|---|---|
| Algorithm | `IsolationForest(n_estimators=180, random_state=42, n_jobs=2)` |
| `contamination` parameter | `'auto'` (scikit-learn default; cutoff calibrated on validation) |
| Score direction | `-score_samples(X)` (**higher = more unusual**) |
| Validation nominal flag budget | `0.1` (`10%`) |
| **Calibrated cutoff (validation 90th pct, `method="higher"`)** | **`0.488370142331003` (`0.4884`)** |
| Validation flag fraction | `0.10076335877862595` (`10.1%`, `66 / 655`) |
| **Holdout flagged** | **`71 / 656` (`10.82%`, `0.10823170731707317`)** |
| Holdout unflagged | `585 / 656` (`89.18%`) |
| `classification_without_anomaly` (classifier-only) | **`235`** |
| `anomaly_without_classification` (anomaly-only) | **`57`** |
| Total disagreements (`predicted_zero != anomaly_flag`) | **`292`** (`44.5%` of holdout) |
| Agreement: both flagged | `14` (`249 - 235 = 14` = `71 - 57`) |
| Agreement: neither flagged | `350` (`656 - 249 - 57 = 350`) |
| Evaluation limit | *"No anomaly ground truth. Flag rates describe detector behavior."* |

![Anomaly Score Distribution — Holdout Set (n=656, 71 Flagged / 10.8%)](evaluation/anomaly_score_distribution.png)

![Isolation Forest Anomalies in Train-Fitted PCA Projection (Holdout, n=656)](evaluation/anomaly_pca_visualization.png)

---

## 4. Disagreement Demo Cases (`WQ-0047` & `WQ-0113`)

Verified in `evaluation/phase3/holdout.json`:

| Sample ID | Dataset Label (`Potability`) | Classifier Score (thr `0.6553`) | Classifier Flag | Anomaly Score (cut `0.4884`) | Anomaly Flag | Pattern |
|---|---:|---:|:---:|---:|:---:|---|
| **`WQ-0047`** | `0` | `0.7094` (`0.7093660829230681`) | **`True`** | `0.4295` (`0.4294858133982843`) | `False` | **Classifier-only** |
| **`WQ-0113`** | `0` | `0.5324` (`0.5324069955779513`) | `False` | `0.4898` (`0.4898389106772806`) | **`True`** | **Anomaly-only** |

What these two rows teach:
- **`WQ-0047`:** Looks chemically typical to Isolation Forest (`0.4295 < 0.4884`), yet its feature combination closely resembles historical `Potability == 0` rows (`0.7094 >= 0.6553`).
- **`WQ-0113`:** Looks benign to the Random Forest (`0.5324 < 0.6553`), yet it is isolated faster than 90% of validation rows (`0.4898 >= 0.4884`). Notice in `anomaly_pca_visualization.png` that `WQ-0113` sits near the center of the 2D PCA plot (`PC1 ≈ -0.9, PC2 ≈ 0.5`): because PC1+PC2 capture only `26.5%` of training variance (`13.93% + 12.52%`), a rare **9-dimensional** combination can look completely ordinary in 2D projection!
- Notably, **both** demo cases carry dataset label `Potability == 0` — demonstrating why neither single signal catches every review-worthy sample.

---

## 5. Unusual Chemistry vs. Contamination

It is critical **never** to equate an Isolation Forest flag with "confirmed contamination":

| Concept | What It Actually Means | Can JalRakshak Measure It? |
|---|---|---|
| **Unusual chemistry (statistical anomaly)** | A sample whose 9-feature combination lies in a sparse region of the training distribution, requiring fewer random tree splits to isolate | **Yes** — via `IsolationForest` (`-score_samples >= 0.4884`) |
| **Contamination (health/safety hazard)** | Presence of pathogens, heavy metals, toxic organics, or regulatory limit exceedances that make water unsafe to drink | **No** — requires certified laboratory testing (no contamination or anomaly ground truth exists in this Kaggle dataset) |

A sample can be **unusual yet safe** (e.g., high natural mineral hardness from a limestone aquifer) or **statistically typical yet contaminated** (e.g., bacterial contamination like *E. coli*, which is completely invisible to these 9 physicochemical sensors).

---

## 6. Frozen Artifact Verification (Phase 3 Audit)

From `evaluation/phase3/holdout.json`:
- `split_id`: `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`
- `classification.joblib` SHA-256: `9564ec51a4b6872b09c93a0a441577587ab084555621e066882f2b8abf7a26aa`
- `anomaly.joblib` SHA-256: `7c13d66301fd907afdfa9114bbfab3c64e20d7cd71e9b494b32480b5ce65a50f`
- `unchanged_disagreement_ids`: `292` (exact set parity confirmed)
