# Member 2 — Viva Questions & Answers (28 Q&A)

Concrete, JalRakshak-specific answers grounded verbatim in `Member_2/src/`, `Member_2/evaluation/`, and `Shared_Resources/`. Every technical claim references the exact code, hyperparameter, or verified metric.

---

## A. System Design & Supervised vs. Unsupervised

**Q1. Why does Member 2 deploy two separate models instead of one combined classifier?**
Because the two models answer fundamentally different questions. The `RandomForestClassifier` is **supervised** and estimates similarity to historical rows labeled `Potability == 0` (the non-potable follow-up class). The `IsolationForest` is **unsupervised** and flags geometrically rare combinations of the 9 physicochemical measurements regardless of label. Keeping them strictly separate surfaces **292 disagreement rows** on holdout (`235` classifier-only, `57` anomaly-only), preventing operators from mistaking either single signal for proof of safety or contamination.

**Q2. How do you guarantee strict zero-label isolation in the anomaly detector?**
In `member2_screening.py`, `detector` is fitted via `detector.fit(train[features])`, where `features = list(FEATURES)` contains **only** the 9 measurement columns. It never receives `train.Potability`, never sees classifier probability scores, and never sees the classifier's `0.6553` threshold. Its cutoff (`0.4884`) is calibrated solely from its own validation scores (`ANOMALY_BUDGET = 0.10`).

**Q3. In this project, what does `Potability == 0` mean, and why is it the positive/event class?**
In the Kaggle water-potability dataset, `0` represents the non-potable label and `1` represents the potable label. For a screening tool prioritizing follow-up lab review, missing a potentially non-potable sample is the costly error, so JalRakshak defines **class `0` as the event class** (`event_class = 0`). `class_zero_scores()` explicitly extracts `model.predict_proba(features)[:, list(model.classes_).index(0)]`, and the confusion matrix uses `labels=[0, 1]` so `[[TP, FN], [FP, TN]] = [[183, 217], [66, 190]]`.

**Q4. Can JalRakshak certify that a water sample is safe to drink if both models return `False`?**
No. Every artifact, JSON report, and CLI output carries the mandatory disclaimer: *"Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water."* The 9 physicochemical features exclude microbiological hazards (e.g., *E. coli*), heavy metals, and pesticides, and the classifier itself missed `217 / 400` (`54.2%`) class-0 holdout rows under the 40% review cap.

---

## B. Preprocessing, Split & Data Integrity

**Q5. How was the dataset split, and why did you freeze a `split_id` hash?**
`member3_data.py` runs two stratified `train_test_split` calls with `SEED = 42` to create a **60 / 20 / 20** split of the `3,276` clean rows: `train = 1,965`, `validation = 655`, `test = 656`. Stratification preserves the ~`61%` class-0 / `39%` class-1 ratio in every split. The SHA-256 hash of `cleaned.csv` (`split_id = 44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`) is saved inside every model manifest so all 4 members evaluate on the exact same frozen rows and `phase3_finalize.py` rejects any drift.

**Q6. Which features have missing values, and how did you prevent data leakage during imputation?**
Only 3 of 9 features have nulls in the `3,276`-row dataset: `ph` (`491` missing), `Sulfate` (`781` missing), and `Trihalomethanes` (`162` missing). In `training.py`, `pipeline()` places `SimpleImputer(strategy="median")` as the first step inside each scikit-learn `Pipeline`. Therefore, imputation medians (`ph = 7.032`, `Sulfate = 333.068`, `Trihalomethanes = 66.672`) are computed **exclusively from `train`** (`n = 1,965`), then applied unchanged to validation, holdout, and live API inputs.

**Q7. Why is `StandardScaler` applied only to `LogisticRegression` and not to `RandomForestClassifier` or `IsolationForest`?**
Feature scales span four orders of magnitude (`Turbidity` std `0.79` vs `Solids` std `8,839.81`). `LogisticRegression` relies on L2 regularization and gradient optimization, which are scale-sensitive, so `pipeline(LogisticRegression(max_iter=500), scale=True)` inserts `StandardScaler()`. Both `RandomForestClassifier` and `IsolationForest` are tree-based and make axis-aligned threshold splits that are invariant to monotonic rescaling, so scaling is unnecessary.

**Q8. Why didn't you prune outliers before fitting `IsolationForest`?**
Data-quality sanity checks (negative values, infinities, `ph > 14`) were already enforced in `member3_data.py` with zero violations. Pruning valid statistical extremes (such as `Solids = 61,227.2` or `ph = 0.227`) before training an anomaly detector would remove the very tail behavior it is meant to detect and would prevent fair cross-model comparison across the identical `3,276`-row sample space.

---

## C. Random Forest Classifier & Hyperparameters

**Q9. What exact hyperparameters are used in the incumbent `RandomForestClassifier`, and why?**
From `member2_screening.py`:
`RandomForestClassifier(n_estimators=240, min_samples_leaf=5, random_state=SEED, n_jobs=2)` (with `SEED = 42`, and scikit-learn defaults `max_features='sqrt'`, `class_weight=None`, `criterion='gini'`).
- **`n_estimators=240`:** Enough trees for stable ensemble probability estimates and smooth ranking scores without unnecessary memory/latency overhead.
- **`min_samples_leaf=5`:** Regularizes every terminal leaf to contain at least 5 training samples, preventing deep memorization of noisy physicochemical labels.
- **`max_features='sqrt'`:** Considers `sqrt(9) = 3` random features at each split, decorrelating trees and improving generalization over greedy single trees.

**Q10. Why did Random Forest beat Logistic Regression so substantially on this dataset?**
On validation, RF achieved `AP = 0.7411` and `ROC-AUC = 0.6672` versus Logistic Regression's `AP = 0.6033` and `ROC-AUC = 0.5041` (virtually random!). Logistic Regression can only learn a single linear hyperplane across the 9 raw measurements, whereas `Potability` in this dataset depends on **nonlinear interactions** (e.g., extreme high/low `ph` or high `Sulfate` in combination with `Chloramines`, `Hardness`, and `Solids`). RF captures those nonlinear multi-feature interactions natively.

**Q11. Why does the incumbent RF show balanced feature importances (`0.086` to `0.143`) rather than one dominant feature?**
Gini importances across the 240 trees are `ph` (`0.143`), `Sulfate` (`0.143`), `Chloramines` (`0.122`), `Hardness` (`0.118`), `Solids` (`0.111`), `Conductivity` (`0.096`), `Trihalomethanes` (`0.093`), `Turbidity` (`0.090`), and `Organic_carbon` (`0.086`). No single parameter linearly determines the label; the model pools weak-to-moderate nonlinear evidence across all 9 physicochemical inputs.

**Q12. Does predictor availability (missing values) affect the Random Forest's holdout performance?**
Yes, modestly. From `test_selected_by_predictor_availability` in `classification.json`, rows with all 9 features observed (`n = 399`) achieved `ROC-AUC = 0.6784`, `AP = 0.7186`, `P = 0.7343`, `R = 0.4468`, and `flag_fraction = 0.3584`. Rows with at least one missing value (`n = 257`) achieved `ROC-AUC = 0.6470`, `AP = 0.7515`, `P = 0.7358`, `R = 0.4727`, and `flag_fraction = 0.4125`. Precision stays stable (~`0.735`), but missingness slightly lowers ranking discrimination (`ROC-AUC`) and shifts flagging rate upward by `5.4 pp`.

---

## D. Thresholding, Review Budget & Class Imbalance

**Q13. Why didn't you just use the default `0.50` probability threshold?**
Because `0.50` ignores **operational lab capacity** and class priors (`61.0%` class 0 in training). At `0.50`, a classifier trained with a `61%` class-0 prior flags far too many samples for limited lab capacity. Instead, Member 2 fixes `REVIEW_BUDGET = 0.40` before touching the holdout set and selects the validation threshold (`0.655286688822873`) that sends at most 40% of validation rows for review.

**Q14. Walk through how `review_cutoff()` handles tied scores and the `DummyClassifier` edge case.**
`review_cutoff()` calls `np.unique(scores, return_counts=True)`, reverses the arrays to accumulate counts from highest score downward, and selects `eligible[-1]` — the **lowest** score where flagging all rows `>= t` (including ties) stays `<= int(len(scores) * REVIEW_BUDGET)` (`262` on `n = 655`). For `DummyClassifier(strategy="prior")`, every sample shares the exact score `0.6097`, so even the single unique threshold flags 100% (`> 40%`) and `eligible` is empty. The fallback `float(np.nextafter(unique[-1], np.inf))` returns one IEEE-754 float step above `0.6097`, legally flagging `0` rows (`flag_fraction = 0.0`).

**Q15. Is there class imbalance here, and why did you keep `class_weight=None` in the incumbent RF?**
Yes, but mildly **in favor of** the event class: class `0` is `61.0%` (`1,198 / 1,965`) of training and class `1` is `39.0%` (`767 / 1,965`). Phase 3 explicitly tested `forest_balanced` and `forest_class0_weighted`. At the 40% validation review cap, `forest_balanced` dropped AP slightly (`0.7392` vs `0.7411`), and `forest_class0_weighted` improved AP by `+0.0064` (`0.7475`) but only caught `+1` extra validation row (`0.4850` vs `0.4825`). Because neither cleared the pre-registered replacement bar, the unweighted incumbent was retained.

**Q16. What happens if an agency increases its lab review budget from 40% to 50%?**
From the Phase 3 sensitivity table (`validation.json`), lowering the cutoff from `0.6553` (`40%` cap) to `0.6296` (`50%` cap) increases class-0 **recall** from `0.483` to `0.593` (`+44` more class-0 validation rows caught) and **F1** from `0.5840` to `0.6520`, while **precision** dips modestly from `0.739` to `0.725` — at the cost of reviewing `66` extra total samples.

---

## E. Evaluation Metrics & Phase 3 Comparisons

**Q17. Read the holdout confusion matrix `[[183, 217], [66, 190]]` and compute Precision, Recall, and F1 by hand.**
With `labels=[0, 1]` (row = actual, col = predicted, `0` = positive event):
- `TP = 183`, `FN = 217` (actual `0` total = `400`)
- `FP = 66`, `TN = 190` (actual `1` total = `256`)
- **Precision** = `183 / (183 + 66) = 183 / 249 = 0.7349` (`0.735`)
- **Recall** = `183 / (183 + 217) = 183 / 400 = 0.4575` (`0.458`)
- **F1** = `2 * 0.7349 * 0.4575 / (0.7349 + 0.4575) = 0.5639` (`0.564`)
- **Flag fraction** = `249 / 656 = 0.3796` (`38.0%`).

**Q18. Why do you report Average Precision (`0.731`) alongside Accuracy (`0.569`) and ROC-AUC (`0.666`)?**
Under a fixed `40%` review budget, raw overall accuracy is constrained and misleadingly low (`56.9%` because intentionally capping flags at ~38% forces `FN = 217`). **Average Precision (AP)** summarizes the entire Precision-Recall ranking curve relative to the class-0 base rate (`0.610`). RF's `AP = 0.731` is `+0.121` above random guessing (`0.610`) and `+0.126` above Logistic Regression (`0.605`), demonstrating meaningful prioritization value when labs can only test the top slice of submissions.

**Q19. Why were LightGBM, XGBoost, and CatBoost not used in Phase 3?**
They were not installed in the project environment (`external_boosting_available: {lightgbm: false, xgboost: false, catboost: false}`). To keep the submission dependency-free inside the existing `scikit-learn==1.9.1` stack, Phase 3 benchmarked `HistGradientBoostingClassifier` (both unweighted and balanced). It achieved `AP = 0.7305` (unweighted) and `0.7297` (balanced) — both below the incumbent RF's `0.7411`.

**Q20. Explain why `validation.json` (Phase 3) shows RF `R=0.4825, P=0.7395` while `classification.json` (Phase 2) shows `R=0.4850, P=0.7405`.**
It is a **1-row boundary artifact** at the persisted cutoff `0.655286688822873` on validation (`n = 655`): `classification.json` reports `262 / 655` (`0.4000`) flagged (`194` TPs), whereas `validation.json` reports `261 / 655` (`0.3985`) flagged (`193` TPs). Holdout evaluation (`n = 656`) is 100% identical across both `classification.json` and `holdout.json` (`249` flagged, `[[183, 217], [66, 190]]`).

---

## F. Isolation Forest, Anomalies & IQR Deviations vs. SHAP

**Q21. How does Isolation Forest detect anomalies using isolation paths?**
Isolation Forest builds `180` random binary trees (`n_estimators=180`). At each node, it picks a random feature and a random split value between that feature's min and max in the subsample. **Anomalies lie in sparse regions far from dense clusters**, so they are isolated in **shorter average path lengths** (fewer splits) from root to leaf. Normal points sit in crowded regions and require more splits to isolate.

**Q22. Why do you negate `detector.score_samples(...)`, and what does `contamination='auto'` do here?**
In scikit-learn, `IsolationForest.score_samples(X)` returns negative anomaly scores where **more negative = more anomalous**. Negating (`-detector.score_samples(X)`) flips the direction so **higher = more unusual** (`score_direction = "higher_is_more_unusual"`), which is much more intuitive for operators and UI gauges. `contamination='auto'` keeps scikit-learn's internal default offset unchanged because JalRakshak ignores `.predict()`'s `-1/1` label and explicitly calibrates its own validation 90th-percentile cutoff (`0.488370`, `ANOMALY_BUDGET = 0.10`, `method="higher"`).

**Q23. What is the difference between "unusual chemistry" and "contamination", and why does `anomaly.json` state there is no ground truth?**
"Unusual chemistry" means a sample's 9-feature combination is statistically rare relative to the training distribution (e.g., `71 / 656 = 10.8%` on holdout). "Contamination" means actual unsafe water (pathogens, toxic metals, exceeded regulatory standards). Because the Kaggle dataset contains **no anomaly or contamination ground-truth labels**, Isolation Forest flag rates describe **statistical detector behavior**, not true contamination precision or recall.

**Q24. Are the `deviation_reference` feature offsets shown on flagged samples SHAP values?**
**No.** `phase3_finalize.py` computes training-only univariate quartiles (`q1`, `median`, `q3`, `n_observed`) for each of the 9 features and stores them under `deviation_reference` in `artifacts/anomaly.json`. When a sample is flagged, `member4_api.py` displays the top 3 observed features with the largest `|(observed - median) / IQR|`. These are **descriptive univariate context checks** — they do **not** compute SHAP/Shapley values and do **not** explain which exact feature-interaction splits drove Isolation Forest's isolation path length.

---

## G. Code Walkthrough, Integrity & Future Improvements

**Q25. Explain the disagreement cases `WQ-0047` and `WQ-0113` — especially why `WQ-0113` looks central in the PCA plot.**
From `holdout.json`:
- **`WQ-0047`** (`Potability = 0`): classifier score **`0.7094`** (`>= 0.6553`, **FLAG**), anomaly score **`0.4295`** (`< 0.4884`, unflagged) → **classifier-only**.
- **`WQ-0113`** (`Potability = 0`): classifier score **`0.5324`** (`< 0.6553`, unflagged), anomaly score **`0.4898`** (`>= 0.4884`, **FLAG**) → **anomaly-only**.
In `anomaly_pca_visualization.png`, `WQ-0113` sits near the center because PC1 (`13.93%`) + PC2 (`12.52%`) capture only **`26.5%`** of training variance. A sample can sit inside the middle of a 2D projection while still occupying a sparse corner of the full **9-dimensional** space.

**Q26. What breaks if you re-run `member2_screening.py` without running `phase3_finalize.py` afterward?**
`member2_screening.py` calls `save_component("anomaly", ...)`, which overwrites `artifacts/anomaly.json` with a fresh manifest that **lacks `deviation_reference`**. As a result, `member4_api.py`'s `meta.get("deviation_reference", {})` returns empty, and anomaly-flagged samples lose their descriptive top-3 IQR deviation context until `phase3_finalize.py` is re-run.

**Q27. What does `phase3_finalize.py` verify before publishing `holdout.json`?**
Without retraining anything, it: (1) checks that `validation.json` selected `"incumbent"` and matches `digest(DATA / "cleaned.csv")`; (2) verifies the SHA-256 checksums and `split_id` of all 4 frozen `.joblib` models (`classification`, `regression`, `cluster`, `anomaly`); (3) verifies the production classifier threshold equals `0.655286688822873`; (4) re-scores holdout and asserts exact set equality with all **292** row IDs in `heldout_disagreements.csv` (including `WQ-0047` and `WQ-0113`); and (5) writes `holdout.json` plus restores `deviation_reference` in `artifacts/anomaly.json`.

**Q28. What concrete improvements would you prioritize for a production version of Member 2?**
1. **External, lab-validated dataset with true provenance & units** (including microbiological/heavy-metal parameters and regional metadata) so models can be evaluated on real temporal/geographic holdouts rather than a single Kaggle CSV.
2. **Probability calibration** (e.g., isotonic/Platt scaling on validation) so RF scores correspond more closely to empirical risk estimates.
3. **Model-faithful local explanations** (e.g., `TreeSHAP` for the Random Forest and depth-based feature contribution methods like DIFFI for Isolation Forest) to complement the descriptive IQR offsets.
4. **Missingness indicator features** (`MissingIndicator`) inside the pipeline to capture whether absence of `ph`, `Sulfate`, or `Trihalomethanes` itself carries screening signal.
5. **Anomaly ground truth & drift monitoring** — track real lab confirmation outcomes on flagged samples (especially the `292` disagreements) to measure true positive yield and detect sensor/seasonal distribution drift.
6. **External boosting benchmarks** — evaluate `LightGBM`, `XGBoost`, and `CatBoost` alongside hyperparameter tuning inside nested CV once added to the environment.
