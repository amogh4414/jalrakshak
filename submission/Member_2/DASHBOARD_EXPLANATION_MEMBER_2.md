# Member 2 — Dashboard Guide: Classification & Isolation Forest Anomaly Detection

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

**Your viva responsibility:** Random Forest classification, Class 0/1 meaning, confusion matrix, precision/recall/F1, validation review budget (`0.655`), Isolation Forest anomaly score direction, and validation anomaly cutoff (`0.488`).

---

## Key Numbers to Know Cold (Verified From Backend & Artifacts)

### 1. Random Forest Classification (`n_estimators=240`, `min_samples_leaf=5`, unscaled)
- **Event class:** `Class 0` (dataset non-potable label, `61.0%` base rate).
- **Threshold (`REVIEW_BUDGET = 0.40`):** **`0.655287`** (`261/655 = 39.8%` val flagged; `249/656 = 38.0%` test flagged).
- **Holdout Confusion Matrix (`n=656`, `labels=[0,1]`):** `[[183, 217], [66, 190]]` → `TP=183, FN=217, FP=66, TN=190`.
- **Precision₀:** `183 / 249 = 0.735` (`73.5%`)
- **Recall₀:** `183 / 400 = 0.458` (`45.8%`)
- **F1₀:** `366 / 649 = 0.564`
- **Accuracy:** `373 / 656 = 0.569` | **AP:** `0.731` | **ROC-AUC:** `0.666`.
- **Demo scores vs `0.6553`:** `WQ-0047 (0.709, lbl 0)`, `WQ-0113 (0.532, lbl 1)`, `WQ-2750 (0.829, lbl 0)`, `WQ-0015 (0.799, lbl 0, missing Sulfate!)`, `WQ-0315 (0.229, lbl 1)`.

### 2. Isolation Forest (`n_estimators=180`, zero labels, no scaling)
- **Score transform:** `-model.score_samples(frame)[0]` → **higher = more unusual**.
- **Cutoff (`ANOMALY_BUDGET = 0.10`):** Validation 90th percentile (`method="higher"`) = **`0.488370`**.
- **Holdout flagged:** **`71 / 656` (`10.82%`)** — **no anomaly ground truth**.
- **Verified holdout agreement counts (`anomaly.json` / `phase3/holdout.json`):**
  - Classifier only: **`235`** | Anomaly only: **`57`** | Both: **`14`** | Neither: **`350`** | Total: **`656`**.
- **Why missing on `#/evaluation`:** `analyst_api.py:86-90` drops `classification_without_anomaly` & `anomaly_without_classification`.

## Complete Reference Chapters
- [01 — Global Model Evaluation](../Dashboard_and_Report_Explanation/01_Global_Model_Evaluation.md)
- [03 — Classification Scores & Thresholds](../Dashboard_and_Report_Explanation/03_Classification_Scores_and_Thresholds.md)
- [04 — Anomaly Scores & Thresholds](../Dashboard_and_Report_Explanation/04_Anomaly_Scores_and_Thresholds.md)
- [06 — Model Disagreement](../Dashboard_and_Report_Explanation/06_Model_Disagreement.md)
- [14 — 55 Dashboard Viva Q&As (Q1–Q23)](../Dashboard_and_Report_Explanation/14_Dashboard_Viva_Questions.md)
- [16 — Complete Dashboard Handbook (PDF)](../Dashboard_and_Report_Explanation/16_Complete_Dashboard_Handbook.pdf)
