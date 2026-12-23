# Member 3 — Dashboard Guide: Clustering, IQR Analysis, Disagreement & Shared Preprocessing

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

**Your viva responsibility:** K-Means `k=2`, silhouette scores (`0.074` val / `0.075` test), cluster profile naming, IQR deviations (`Sulfate +1.76`), classification-anomaly disagreement analysis, and the shared frozen preprocessing/split pipeline.

---

## Key Numbers to Know Cold (Verified From Backend & Artifacts)

### 1. Shared Preprocessing & Frozen Split (`member3_data.py`)
- Raw CSV: `3,276` rows × `10` columns (`0` duplicates, `0` conflicts, `0` negatives, `0` `ph > 14`).
- Missing values: `Sulfate` `781` (`23.8%`), `ph` `491` (`15.0%`), `Trihalomethanes` `162` (`5.0%`).
- Stratified 60/20/20 split (`seed=42`): Train `1,965` / Val `655` / Test `656`.
- `split_id`: `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`.

### 2. Water-Profile Clustering (`member3_clustering.py`)
- `SimpleImputer("median")` → `StandardScaler()` → `KMeans(k=2, n_init=15, random_state=42)`.
- **Validation silhouette:** **`0.0743`** (`[291, 364]`, `ARI = 0.7649`); **Test silhouette:** **`0.0747`** (`[295, 361]`) → **weak separation**.
- **Label derivation (`(cluster_median - global_median) / IQR`):** `Solids` had the largest `|effect|` in both clusters (`+0.524` → *Higher dissolved solids profile*, `-0.347` → *Lower dissolved solids profile*).
- **Key judge insight:** `WQ-0113` has high `Solids (36,478)` yet joins *Lower dissolved solids profile* because K-Means measures Euclidean distance across **all 9 standardized features**.

### 3. IQR Deviation Worked Example (`WQ-0113`: `Sulfate +1.76`)
- `Q1 = 307.55`, `Median = 333.07`, `Q3 = 360.65`, `IQR = 53.10`, `Observed = 426.54`.
- `(426.54 - 333.07) / 53.10 = +1.76 IQRs` (top 3 shown only when `anomaly.flag == True`).
- Descriptive clue only — NOT a legal limit violation and NOT exact tree attribution.

### 4. Held-Out Disagreement Breakdown (`n = 656`)
- Classifier only: **`235`** | Anomaly only: **`57`** | Both: **`14`** | Neither: **`350`** (`292` disagreements = `44.5%`).
- Remember frontend note (`operations-frontend/index.html:1068`): UI checks `cls.flag` (absent), causing disagreement banner to show on all samples — backend `summary.reasons` is accurate!

## Complete Reference Chapters
- [06 — Model Disagreement](../Dashboard_and_Report_Explanation/06_Model_Disagreement.md)
- [07 — Median & IQR Analysis](../Dashboard_and_Report_Explanation/07_Median_and_IQR_Analysis.md)
- [08 — Validation vs. Test Metrics](../Dashboard_and_Report_Explanation/08_Validation_vs_Test_Metrics.md)
- [09 — Five Demo Samples Explained](../Dashboard_and_Report_Explanation/09_Five_Demo_Samples_Explained.md)
- [13 — Data Preprocessing Explained](../Dashboard_and_Report_Explanation/13_Data_Preprocessing_Explained.md)
- [14 — 55 Dashboard Viva Q&As (Q29–Q44)](../Dashboard_and_Report_Explanation/14_Dashboard_Viva_Questions.md)
- [16 — Complete Dashboard Handbook (PDF)](../Dashboard_and_Report_Explanation/16_Complete_Dashboard_Handbook.pdf)
