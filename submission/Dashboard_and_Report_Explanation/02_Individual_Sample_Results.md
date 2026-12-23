# 02 — Individual Sample Result Page Explained (`WQ-0113`)

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

This guide walks **step by step** through every single value displayed on the **Individual Sample Result** view (`operations-frontend/index.html:1061-1116`), using the canonical reference sample **`WQ-0113`** from the **Default Demo Job** (`evaluation/demo_samples.csv`).

---

## 1. Reference Sample Inputs (`WQ-0113`, Test Holdout, true dataset `Potability = 0`)

| Parameter | Full-Precision Stored Value | Displayed (4 dp) | Unit (`schema` / UI) |
| --- | ---: | ---: | --- |
| `ph` | `7.7253329080747575` | `7.7253` | pH units |
| `Hardness` | `252.26549119785653` | `252.2655` | mg/L |
| `Solids` | `36477.738112419094` | `36477.7381` | source ppm |
| `Chloramines` | `8.38676100823379` | `8.3868` | source scale |
| `Sulfate` | `426.5435897565111` | `426.5436` | mg/L |
| `Conductivity` | `339.41132665631415` | `339.4113` | µS/cm |
| `Organic_carbon` | `17.485844248946023` | `17.4858` | source scale |
| `Trihalomethanes` | `60.48388466227112` | `60.4839` | source scale |
| `Turbidity` | `3.7248367036446997` | `3.7248` | NTU |

Missing fields: **None** (`data_quality_flags = []`). All 9 inputs are within observed training ranges.

---

## 2. Complete Field-by-Field Breakdown

### 2.1 Regression Estimate — pH: **`6.95`** (Observed: **`7.73`**, Residual: **`0.77`** pH units)
1. **What it means:** The predicted pH computed strictly from the other 8 measurements (excluding `ph`).
2. **How calculated:** Impute (no missing here) → standardize with training mean/std → `Ridge(alpha=1.0)` dot product + intercept `7.094325`. Full precision: **`6.952995527291145`**.
3. **Model:** `Ridge` (`artifacts/regression.joblib`).
4. **Source file & function:** `Muse/jalrakshak/member4_api.py:85-89` → `regress(model, meta, frame, sample)`.
5. **Threshold applied:** **None** (continuous estimate only).
6. **Interpretation:** Estimate is `0.77` pH units below measured pH (`7.73`). That is actually *smaller* than the test MAE (`1.236`), yet still useless for water safety decisions.
7. **Limitations:** Test `R² = 0.007`, validation `R² = 0.018`. Always rely on the measured pH (`7.73`).
8. **Judge explanation:** *"Our Ridge model guesses pH ~6.95 from the other 8 chemistry readings, which is 0.77 below the measured 7.73. It is strictly contextual — measured pH always wins."*

#### Solved Investigation: Why Does `7.73 − 6.95` Display Residual `0.77` Instead of `0.78`?
**Verified root cause: display rounding of full-precision IEEE-754 floats — NOT a math bug.**

From `member4_api.py:88`:
```python
"residual": observed - estimate if observed is not None else None
```
And `operations-frontend/index.html:1084`:
```js
Observed ${num(reg.observed,2)} · residual ${num(reg.residual,2)} pH units.
```

| Quantity | Full-Precision Value (Python) | Rounded to 2 dp (UI) |
| --- | ---: | ---: |
| `observed` (`ph`) | `7.7253329080747575` | **`7.73`** (rounds **up** by `+0.00467`) |
| `estimate` (Ridge) | `6.9529955272911450` | **`6.95`** (rounds **down** by `-0.00300`) |
| `observed - estimate` | **`0.7723373807836129`** | **`0.77`** (rounds **down** by `-0.00234`) |
| Naive `7.73 - 6.95` | `0.78` | App. diff = **`0.01` pH** purely from rounding both inputs first! |

*(The exact same rounding effect appears on `WQ-0047`: `6.953864 - 7.455652 = -0.501788` → displayed as `6.95`, `7.46`, and residual `-0.50`, whereas `6.95 - 7.46 = -0.51`.)*

---

### 2.2 Classification — Class-0 Review Score: **`0.532`** (Threshold: **`0.655`**, Predicted Dataset Label: **`1`**)
1. **What it means:** Uncalibrated Random Forest fraction of trees/weighted leaves voting for dataset label `0` (non-potable follow-up class).
2. **How calculated:** `model.predict_proba(frame)[0, 0]` (`list(classes_).index(0) == 0`). Full precision: **`0.5324069955779513`**.
3. **Model:** `RandomForestClassifier(n_estimators=240, min_samples_leaf=5, random_state=42)` (`artifacts/classification.joblib`, `n_jobs=1` enforced at load time for single/CSV parity).
4. **Source file & function:** `Muse/jalrakshak/member4_api.py:92-95` → `classify()`.
5. **Threshold applied:** `score >= 0.655286688822873`. Here `0.5324 < 0.6553`, so **`dataset_label = 1`** (classifier does **not** flag).
6. **Interpretation:** Sample does not look strongly like the top-40% Class-0 review profile in the training set.
7. **Limitations:** *Not* a probability of safety (`WQ-0113`'s actual dataset label **is `0`**, so this is a **false negative** for the classifier!).
8. **Judge explanation:** *"The classifier gave WQ-0113 a 0.532 review score, below our 0.655 cutoff, so it alone would have missed this row — demonstrating why we also run an independent anomaly detector."*

---

### 2.3 Anomaly Detection — Isolation Forest: **`Flagged unusual`** (Score: **`0.490`**, Cutoff: **`0.488`**)
1. **What it means:** `WQ-0113`'s multivariate chemistry combination is rarer than ~90% of validation rows.
2. **How calculated:** `-model.score_samples(frame)[0]`. Raw sklearn `score_samples` = **`-0.4898389106772806`** → negated = **`0.4898389106772806`** (rounds to `0.490`).
3. **Model:** `IsolationForest(n_estimators=180, random_state=42)` (`artifacts/anomaly.joblib`).
4. **Source file & function:** `Muse/jalrakshak/member4_api.py:98-115` → `detect()`.
5. **Threshold applied:** `score >= 0.488370142331003` (validation 90th percentile). `0.489839 >= 0.488370` (margin: **`+0.00147`**) → **`flag = True`**.
6. **Interpretation:** Marginally above the rarity cutoff. The top-3 IQR deviations (`Sulfate +1.76`, `Hardness +1.37`, `Solids +1.34`) give operators descriptive context on which readings stand furthest from training medians.
7. **Limitations:** *Not* a contamination probability; has no ground truth.
8. **Judge explanation:** *"Isolation Forest flagged WQ-0113 at 0.490 vs cutoff 0.488 because its chemistry sits in a sparse region — notably Sulfate at +1.76 IQRs above the median. That caught a sample the classifier alone missed."*

---

### 2.4 Water Profile — Clustering: **`Lower dissolved solids profile`** (`Cluster 1`)
1. **What it means:** Closest standardized centroid among `k = 2` K-Means clusters learned from `train`.
2. **How calculated:** `SimpleImputer(median)` → `StandardScaler()` → nearest Euclidean centroid in `KMeans(n_clusters=2)`.
3. **Model:** `artifacts/cluster.joblib`.
4. **Source file & function:** `Muse/jalrakshak/member4_api.py:118-123` → `profile()`.
5. **Threshold applied:** Nearest centroid (no probability threshold).
6. **Interpretation:** Descriptive label only! **Paradox worth noting to judges:** `WQ-0113` actually has *high* `Solids = 36,478` (Cluster 0 median is `26,931`), **yet** it landed in Cluster `1` (`Lower dissolved solids profile`) because K-Means uses **all 9 standardized features**, and its high `ph (7.73)`, `Hardness (252.3)`, `Chloramines (8.39)`, `Sulfate (426.5)`, and low `Conductivity (339.4)` pulled it closer to Cluster 1's centroid!
7. **Limitations:** Weak silhouette (`0.074` val / `0.075` test). Never indicates safe/unsafe water.
8. **Judge explanation:** *"Clusters are descriptive profiles over all 9 scaled variables, named after the single biggest median difference (`Solids`). Even high-Solids rows like WQ-0113 can join Cluster 1 when their other 8 readings align more closely with it."*

---

### 2.5 Final Screening Outcome: **`Review for laboratory follow-up`** (`priority = "review_for_followup"`)
1. **What it means:** At least one model flagged this complete, in-range sample.
2. **Source file & function:** `Muse/jalrakshak/member4_api.py:173-184` → `screen()`.
3. **Rule triggered:** `data_quality_flags == []` (no missing/out-of-range fields), AND `anomaly_flag == True` → `priority = "review_for_followup"`, `action = "Review flagged signals for possible laboratory follow-up."`.
4. **Reasons emitted by backend:**
   - `"Detector flagged a measurement pattern unusual for the training data."`
   - `"The models assess different signals: dataset-label association and statistical rarity."`
   - `"pH estimate evidence: validation R² 0.018. Use a measurement for decisions."`
   - `"Water profile evidence: validation silhouette 0.074. Profile membership is descriptive."`

> **Notice the `validation R² 0.018` / `validation silhouette 0.074` inside `reasons`:** Those come from the artifact manifests (`artifacts/regression.json`, `artifacts/cluster.json`), whereas `#/evaluation` shows the **held-out test** metrics (`0.007` and `0.075`). See Chapter `08_Validation_vs_Test_Metrics.md` for full details.
