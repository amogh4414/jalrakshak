# 14 — 55 Dashboard & Technical Viva Questions and Answers

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

All answers are verified strictly against JalRakshak's actual code, frozen artifacts, and evaluation JSONs.

---

## Section A — Global Model Evaluation & Classification (Q1–Q14)

**Q1. On the Model Evaluation page, what do Class 0 and Class 1 represent?**
`Class 0` (`1,998` rows, `61.0%`) is the dataset's *non-potable* label — defined as our **positive review event** (`event_class = 0`). `Class 1` (`1,278` rows, `39.0%`) is the dataset's *potable* label, which is NOT drinking-water certification.

**Q2. Show the actual held-out confusion matrix for Random Forest.**
At threshold `0.655287` (`n = 656`, `labels=[0, 1]`): `[[183, 217], [66, 190]]`. That is `TP = 183`, `FN = 217` (actual `0`: `400`), `FP = 66`, `TN = 190` (actual `1`: `256`).

**Q3. How is Precision `0.735` calculated?**
`TP / (TP + FP) = 183 / (183 + 66) = 183 / 249 = 0.73494 ≈ 0.735` (`73.5%`).

**Q4. How is Recall `0.458` calculated?**
`TP / (TP + FN) = 183 / (183 + 217) = 183 / 400 = 0.4575 ≈ 0.458` (`45.8%`).

**Q5. How is F1 `0.564` calculated?**
`2 * TP / (2 * TP + FP + FN) = 366 / 649 = 0.56394 ≈ 0.564`.

**Q6. Why is Precision (`0.735`) much higher than Recall (`0.458`)?**
Two reasons: (1) Class 0 already makes up `61%` of the test set, so flagging only the top `38%` highest-scoring rows concentrates precision to `73.5%`; (2) the `40%` validation review budget caps flagged validation rows at `262`, mathematically capping maximum possible recall even for a perfect ranker.

**Q7. Why isn't Accuracy (`0.569`) the headline metric?**
Because Accuracy mixes both classes and hides how well flagged alarms perform when lab capacity is constrained (`61%` base rate). Precision/Recall at a review budget match how triage actually operates.

**Q8. Why is the classification threshold `0.655` instead of `0.50`?**
`review_cutoff()` (`member2_screening.py:34-41`) picks the most permissive unique validation score keeping cumulative flagged count `<= int(655 * 0.40) = 262`, yielding `0.655286688822873`.

**Q9. What happens if you lower the review budget from 40% to 30%, or raise it to 60%?**
On validation (`phase3/validation.json`): at `30%` (`0.676`), Precision rises to `0.755` but Recall falls to `0.370`. At `60%` (`0.601`), Precision drops to `0.705` while Recall climbs to `0.693`.

**Q10. Is the class-0 score (`0.532`, `0.709`, etc.) a calibrated probability of unsafe water?**
No. It is the uncalibrated `RandomForestClassifier.predict_proba()` fraction across 240 trees for dataset label `0`. It is neither calibrated nor a health-risk probability.

**Q11. Why did Random Forest beat Logistic Regression and the Prior baseline?**
Test AP (Class 0): RF `0.731` vs Logistic `0.605` vs Prior `0.610`. ROC-AUC: RF `0.666` vs Logistic `0.527` vs Prior `0.500`. Water chemistry interactions are nonlinear.

**Q12. Why were Phase 3 candidates (HistGB, balanced RF, weighted RF) NOT deployed?**
None met the pre-committed Phase 3 validation rule (`+1.0` pp recall, `<= 2.0` pp precision loss, no lower AP at 40% budget) — see `evaluation/phase3/validation.json`.

**Q13. Is Class-0 performance affected when predictors are missing?**
From `classification.json`: on `all_observed` (`n=399`), precision `0.734`, recall `0.447`, ROC-AUC `0.678`; on `at_least_one_missing` (`n=257`), precision `0.736`, recall `0.473`, ROC-AUC `0.647`.

**Q14. Why can't this classifier certify safe drinking water?**
It misses `217 / 400` (`54.2%`) of dataset Class-0 rows at the 40% budget, overall accuracy is `56.9%`, and the dataset lacks microbiological (*E. coli*), heavy-metal, and verified unit metadata.

---

## Section B — Isolation Forest & Signal Agreement (Q15–Q23)

**Q15. How does Isolation Forest score a water sample?**
180 random trees (`max_samples=256`, `random_state=42`) isolate samples in fewer splits when their 9D chemistry lies in sparse/extreme regions. JalRakshak negates sklearn's `score_samples` so **higher = more unusual**.

**Q16. How was the anomaly cutoff `0.488` chosen?**
`ANOMALY_BUDGET = 0.10`: `np.quantile(validation_anomaly, 0.90, method="higher") = 0.488370142331003`, flagging `66 / 655` (`10.08%`) on validation and `71 / 656` (`10.82%`) on test.

**Q17. What are the true held-out signal agreement counts?**
From `evaluation/anomaly.json` & `phase3/holdout.json` (`n = 656`): **Classifier only = `235`**, **Anomaly only = `57`**, **Both = `14`**, **Neither = `350`**. Total disagreements = `292` (`44.5%`).

**Q18. Why does the Model Evaluation page say `"Agreement counts not exposed"`?**
`analyst_api.py:86-90` (`read_evaluation()`) only passes `("test_n", "test_flagged", "evaluation_limit")` from `anomaly.json` and drops `classification_without_anomaly` (`235`) and `anomaly_without_classification` (`57`). The UI expects keys not returned by the API and honestly renders an empty state instead of hardcoding numbers.

**Q19. Why is there no precision, recall, or F1 for Isolation Forest?**
Because the dataset has **no anomaly ground-truth labels** — only `Potability`. Flag rates (`10.8%`) describe detector rarity behavior, not confirmed contamination.

**Q20. Does `WQ-0113` at `0.490` vs cutoff `0.488` prove severe contamination?**
No. It is only `+0.00147` above the rarity threshold. Distance from the cutoff has no validated severity mapping — it flags unusual chemistry for human verification.

**Q21. Does Isolation Forest use `StandardScaler`?**
No — only `SimpleImputer(strategy="median")`. Axis-aligned tree splits are invariant to monotonic feature scaling.

**Q22. How is strict independence guaranteed between Classifier and Anomaly Detector?**
`detector.fit(train[features])` receives only the 9 raw measurement columns — never `Potability`, never RF probabilities, never RF thresholds (`member2_screening.py:66-67`).

**Q23. Why not combine them with an AND (majority vote) rule?**
An AND rule would flag only `14 / 656` (`2.1%`) of holdout rows, dropping `235` classifier-only and `57` anomaly-only warnings — including real Class-0 cases like `WQ-0047` and `WQ-0113`.

---

## Section C — Regression & Clustering (Q24–Q33)

**Q24. Which features predict pH in Ridge Regression, and why is `ph` excluded?**
`PH_FEATURES = FEATURES[1:]` (8 features). Including `ph` would be trivial target leakage (`R² = 1.0`).

**Q25. Explain Ridge MAE `1.236` and R² `0.007` in plain language.**
Average absolute error is `1.236` pH units (over 17× error in hydrogen-ion activity on a logarithmic scale!), and Ridge explains only `0.66%` of variance beyond guessing the mean.

**Q26. How does Ridge compare to the median baseline?**
Test MAE: Ridge **`1.2360`** vs Median baseline (`7.0318`) **`1.2368`** — an improvement of only **`0.00086` pH units** (`0.07%`). Virtually tied!

**Q27. Why keep Ridge Regression if it barely beats the median baseline?**
To satisfy the regression component transparently, prove baseline discipline, provide optional context when comparing against measured pH, and never hide weak results.

**Q28. Why does `WQ-0113` show observed `7.73`, estimate `6.95`, and residual `0.77` instead of `0.78`?**
Display rounding! Exact values are `7.725333 - 6.952996 = 0.772337`. Rounded independently to 2 decimals: `7.73`, `6.95`, and **`0.77`**.

**Q29. How was `k = 2` selected for K-Means clustering?**
Tested `k = 2..6` with `n_init = 15`, requiring `>= 5%` of validation rows per cluster. Ranked by `(silhouette, alternate_seed_ari, -k)`. `k = 2` won with validation silhouette **`0.0743`** (`[291, 364]`, `ARI = 0.765`).

**Q30. What does silhouette `0.075` mean?**
Very weak separation — points lie in one continuous cloud with heavy overlap, not distinct clusters.

**Q31. How were `"Higher/Lower dissolved solids profile"` named?**
By computing `(cluster_median - global_median) / IQR` on `train`. `Solids` had the largest magnitude in both clusters (`+0.524` in Cluster `0`, `-0.347` in Cluster `1`).

**Q32. Why did `WQ-0113` (high `Solids = 36,478`) get assigned to `"Lower dissolved solids profile"`?**
Because K-Means assigns by Euclidean distance across **all 9 standardized features** — its high `ph (7.73)`, `Hardness (252.3)`, `Sulfate (426.5)`, `Chloramines (8.39)`, and low `Conductivity (339.4)` pulled it closer to Cluster `1`'s centroid.

**Q33. Does `"Higher dissolved solids profile"` mean unsafe water?**
No. Natural mineral water has high dissolved solids without hazard; profiles are purely descriptive.

---

## Section D — Decision Logic, IQR, Splits & Demo Samples (Q34–Q44)

**Q34. What are the 3 final screening priorities and their exact precedence?**
1. `verify_measurements` (if ANY `data_quality_flags`: missing field, out-of-range value, or unavailable component).
2. `review_for_followup` (if no flags AND `classifier_flag OR anomaly_flag`).
3. `no_model_flag` (otherwise — still displays `"not certified safe"`).

**Q35. Why does `WQ-0015` (score `0.799`) show `Verify measurements` while `WQ-0113` (score `0.532`) shows `Review for laboratory follow-up`?**
`WQ-0015` is missing `Sulfate`, triggering a `data_quality_flag` that short-circuits *before* checking model flags. `WQ-0113` has all 9 readings complete and in range, so Isolation Forest's flag (`0.490`) routes it to `review_for_followup`.

**Q36. Explain `Sulfate +1.76` on `WQ-0113` mathematically.**
Training `Sulfate`: `Q1 = 307.55`, `Median = 333.07`, `Q3 = 360.65`, `IQR = 53.10`. Observed = `426.54`. Offset = `(426.54 - 333.07) / 53.10 = 93.48 / 53.10 = +1.76 IQRs`.

**Q37. Is `+1.76 IQRs` a legal violation or SHAP feature attribution?**
Neither. It compares against this dataset's training median (not WHO/BIS limits), and it is purely descriptive — not exact Isolation Forest tree attribution.

**Q38. Why are IQR bars hidden on unflagged samples like `WQ-0047`?**
In `member4_api.py:102`, `deviations` are computed strictly inside `if flag:`; unflagged samples return `deviations: []`.

**Q39. Why do Sample Results show `R² 0.018` / `silhouette 0.074` while Model Evaluation shows `0.007` / `0.075`?**
`member4_api.py:163-168` reads **validation** metrics from `artifacts/*.json`, whereas `analyst_api.py:69-92` reads **held-out test** metrics from `evaluation/*.json`.

**Q40. Do global metrics change when I screen a new sample?**
No. Models are frozen and live samples lack laboratory ground truth; `analyst_metrics` is read once at server startup.

**Q41. Why did `WQ-2750` have true label `1` despite BOTH models flagging it?**
Because ML models on 9 noisy parameters make false positives! That proves why dual agreement still triggers *human lab follow-up*, never automatic water shutoff.

**Q42. Why are there 5 samples in the Default Demo Job (`3` follow-up, `1` verify, `1` no flag)?**
`load_demo_seed_rows()` loads `WQ-0047` & `WQ-0113` from `demo_samples.csv` plus `WQ-2750`, `WQ-0015`, & `WQ-0315` from `evaluation_snapshot.json` to demonstrate every outcome and disagreement case.

**Q43. Is the disagreement warning banner on the Operations UI always accurate?**
No — good catch! In `operations-frontend/index.html:1068`, the UI checks `cls.flag` (which the backend doesn't return), falling back to `cls.dataset_label !== undefined && an.flag !== undefined` (always `true`!). The **backend** `summary.reasons` check (`member4_api.py:159`) is accurate.

**Q44. Why is `n_jobs=1` forced at API load time?**
To guarantee exact floating-point parity between single-sample requests (`/api/v1/screen`) and batch CSV requests (`/api/v1/screen-csv`), avoiding nondeterministic thread reduction order.

---

## Section E — AI Analyst, Reports, Security & Operations (Q45–Q55)

**Q45. Can Gemini hallucinate a fake water-quality score or safety claim?**
No. Gemini **never writes prose sent to clients**. It receives approved deterministic text sections and returns **only a JSON enum list of section IDs** (`gemini_analyst.py:55-76`).

**Q46. What Gemini model is configured by default, and what happens without an API key?**
Default is `gemini-3.5-flash` (env `GEMINI_ANALYST_MODEL`). Without `GEMINI_API_KEY`/`GOOGLE_API_KEY`, it returns HTTP `200` with `source: "deterministic"` and `fallback_reason: "gemini_not_configured"`.

**Q47. Does a Gemini outage return HTTP `503`?**
No! Gemini failures (timeout, 429, 401, SDK missing) fall back gracefully to HTTP `200 deterministic`. HTTP `503` only occurs when **zero ML screening models** are available.

**Q48. Is the Gemini API key ever exposed to the browser?**
Never — it lives strictly in backend environment variables and is even scrubbed (`"[redacted]"`) if pasted into a question.

**Q49. How does JalRakshak guarantee new operational jobs contain zero demo data?**
`create_job()` and `create_job_from_complaint()` insert `is_demo=0` with zero seeded rows. Only `demo-default-water-screening` (`is_demo=1`) receives the 5 reference samples via `ensure_demo_samples()`, and SQL queries filter strictly by `WHERE job=?`.

**Q50. How do `CMP` and `WRK` tracking numbers connect?**
Each approved complaint (`CMP-XXXXXXXX`) spawns one blank job → one versioned report (`investigation_reports`) → at most one corrective work order (`WRK-000001`), linked via `UNIQUE` foreign keys to `complaint_id` and `report_id`.

**Q51. Can a village resident see internal ML scores or operator details?**
No. `_complaint_dict(..., for_village=True)` (`workspace.py:678-731`) strips `job_id`, `reviewed_by`, raw samples, ML outputs, and internal events. Residents see only `published_summary.text` after admin approval.

**Q52. Are Government Referral reports automatically transmitted to authorities?**
No. `government_referrals` are **internal records only**; no verified external government transmission channel is implemented, and the UI states this explicitly.

**Q53. What formats can reports be exported in?**
Approved investigation reports export as JSON (`GET /api/v1/admin/reports/{id}/export`). Job data exports as JSON (`/api/v1/jobs/export`) and client-side CSV. Lab briefings/reports export as Markdown (`.md`) and browser Print/Save-as-PDF (`window.print()`).

**Q54. How are concurrent edits prevented on investigation reports?**
Optimistic locking via integer `version` (`_require_version()` returns HTTP `409 Conflict` if stale) plus SQLite `BEGIN IMMEDIATE` transactions and `UNIQUE` audit event constraints.

**Q55. Summarize the single biggest scientific limitation of JalRakshak in one sentence.**
JalRakshak screens nine physicochemical parameters from a single public dataset with weak pH regression (`R² 0.007`), weak clustering (`sil 0.075`), no anomaly ground truth, and zero microbiological or heavy-metal testing — so it prioritizes laboratory follow-up and can **never** certify safe drinking water.
