# Member 1 — Dashboard Guide: Regression, pH Estimation & Residual Analysis

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

**Your viva responsibility:** Ridge Regression pH estimate, residual calculation (including rounding), MAE, RMSE, R², median baseline comparison, and regression-specific preprocessing.

---

## Key Numbers to Know Cold (Verified From Backend & Artifacts)

| Metric / Field | Validation (`n=559`) | Held-Out Test (`n=548`) | Where Displayed |
| --- | ---: | ---: | --- |
| **Ridge MAE (selected, `alpha=1.0`)** | `1.215` pH | **`1.236` pH** | Model Evaluation (`#/evaluation`) |
| **Median Baseline MAE (`7.0318`)** | `1.225` pH | **`1.237` pH** | Model Evaluation comparison |
| **Ridge RMSE** | `1.553` pH | **`1.609` pH** | `evaluation/regression.json` |
| **Ridge R²** | **`0.018`** *(sample reasons)* | **`0.007`** *(`#/evaluation`)* | Sample Result vs Model Evaluation |
| **RF Regressor MAE (rejected)** | `1.238` pH | `1.237` pH | `evaluation/regression.json` |

## Why `WQ-0113` Displays `Observed 7.73 · Estimate 6.95 · Residual 0.77` (Not `0.78`)
- Full-precision Python subtraction (`member4_api.py:88`):
  `7.7253329080747575 - 6.952995527291145 = 0.7723373807836129`.
- Rounded independently to 2 dp in `operations-frontend/index.html:1084`: `7.73`, `6.95`, and **`0.77`**.

## Regression Preprocessing Checklist
1. **`ph` excluded from predictors:** `PH_FEATURES = FEATURES[1:]` (8 predictors only — zero target leakage).
2. **Missing `ph` targets dropped:** `train = 1,678`, `val = 559`, `test = 548`.
3. **Train-only pipeline:** `SimpleImputer(strategy="median")` → `StandardScaler()` → `Ridge(alpha=1.0)`.
4. **Why kept despite weak signal (`+0.00086` pH over baseline):** Honest scientific benchmarking and optional cross-check context — measured pH **always** takes priority.

## Complete Reference Chapters
- [01 — Global Model Evaluation](../Dashboard_and_Report_Explanation/01_Global_Model_Evaluation.md)
- [02 — Individual Sample Results (`WQ-0113`)](../Dashboard_and_Report_Explanation/02_Individual_Sample_Results.md)
- [08 — Validation vs. Test Metrics](../Dashboard_and_Report_Explanation/08_Validation_vs_Test_Metrics.md)
- [13 — Data Preprocessing Explained](../Dashboard_and_Report_Explanation/13_Data_Preprocessing_Explained.md)
- [14 — 55 Dashboard Viva Q&As (Q24–Q28)](../Dashboard_and_Report_Explanation/14_Dashboard_Viva_Questions.md)
- [16 — Complete Dashboard Handbook (PDF)](../Dashboard_and_Report_Explanation/16_Complete_Dashboard_Handbook.pdf)
