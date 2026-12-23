# 01 — Global Model Evaluation Page Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

This guide explains **every metric, label, warning, and missing panel** displayed on JalRakshak's **Global Model Evaluation** page (`operations-frontend/index.html`, route `#/evaluation`), backed by `GET /api/v1/evaluation/metrics` (`jalrakshak/public_app.py:296-304`) and `read_evaluation()` (`jalrakshak/analyst_api.py:69-92`).

Global metrics describe **offline performance on the frozen dataset** (`3,276` rows: Train `1,965`, Validation `655`, Test `656`; `split_id = 44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`). They **never change** when an operator screens a new sample, and they are strictly separated from job-specific counts.

---

## 1. Random Forest Classification

**Displayed values on `#/evaluation` (Test Holdout, `n = 656`):**
- **Precision:** `0.735` (exact: `0.7349397590361446`)
- **Recall:** `0.458` (exact: `0.4575`)
- **F1 score:** `0.564` (exact: `0.5639445300462249`)
- **Event label:** `Class 0`
- **Threshold rule:** `Validation review budget` (`40%`, `REVIEW_BUDGET = 0.40`, cutoff `0.655286688822873`)

### 1.1 What Class 0 and Class 1 Represent
In the source Kaggle/GitHub `water_potability.csv` dataset (`Potability` column):
- **`Class 0` (`1,998 / 3,276 = 61.0%`)** — labelled *non-potable* in the dataset. **JalRakshak defines Class 0 as the positive review event** (`event_class = 0` in `artifacts/classification.json`). A prediction of `0` flags the sample for human follow-up review.
- **`Class 1` (`1,278 / 3,276 = 39.0%`)** — labelled *potable* in the dataset. It is **not** a certification of safe drinking water; the source dataset lacks documented provenance, complete units, and microbiological indicators.

### 1.2 Actual Holdout Confusion Matrix (`n = 656`, threshold = `0.655286688822873`)

Source: `Muse/evaluation/classification.json` → `test.random_forest.confusion_matrix_labels_0_1` (`labels=[0, 1]` in `member2_screening.py:29`).

| Actual Dataset Label | Predicted `0` (Flagged for Review) | Predicted `1` (Not Flagged) | Row Total (Actual) |
| --- | ---: | ---: | ---: |
| **Actual `0` (Event / Review)** | **TP = 183** | **FN = 217** | **400** |
| **Actual `1` (Non-Event)** | **FP = 66** | **TN = 190** | **256** |
| **Column Total (Predicted)** | **249** (`38.0%`) | **407** (`62.0%`) | **656** |

- **TP (`183`):** Actual Class-0 samples correctly flagged for review (`score >= 0.6553`).
- **FP (`66`):** Actual Class-1 samples flagged for review (`score >= 0.6553`, e.g., `WQ-2750` with `score = 0.8289`).
- **FN (`217`):** Actual Class-0 samples missed by the classifier at this budget (`score < 0.6553`, e.g., `WQ-0113` with `score = 0.5324`).
- **TN (`190`):** Actual Class-1 samples not flagged (`score < 0.6553`, e.g., `WQ-0315` with `score = 0.2286`).

### 1.3 Mathematical Formulas & Exact Worked Calculations

#### Precision (Class 0)
$$\text{Precision}_0 = \frac{TP}{TP + FP} = \frac{183}{183 + 66} = \frac{183}{249} = 0.734939759\ldots \approx \mathbf{0.735}\ (73.5\%)$$
*Meaning:* Among samples the classifier flags for review, **73.5%** carry dataset label `0`.

#### Recall / Sensitivity (Class 0)
$$\text{Recall}_0 = \frac{TP}{TP + FN} = \frac{183}{183 + 217} = \frac{183}{400} = \mathbf{0.4575} \approx \mathbf{0.458}\ (45.8\%)$$
*Meaning:* The classifier catches **45.8%** of all actual dataset Class-0 rows under the 40% review cap, leaving **217** (`54.2%`) unflagged by the classifier alone.

#### F1 Score (Class 0)
$$F1_0 = \frac{2 \cdot \text{Precision}_0 \cdot \text{Recall}_0}{\text{Precision}_0 + \text{Recall}_0} = \frac{2 \cdot TP}{2 \cdot TP + FP + FN} = \frac{366}{366 + 66 + 217} = \frac{366}{649} = 0.56394453\ldots \approx \mathbf{0.564}$$

#### Accuracy vs. Precision
$$\text{Accuracy} = \frac{TP + TN}{TP + FP + FN + TN} = \frac{183 + 190}{656} = \frac{373}{656} = 0.56859756\ldots \approx \mathbf{0.569}\ (56.9\%)$$
*Key difference:* **Precision** asks *"When I raise an alarm, how often is the dataset label really 0?"* **Accuracy** measures overall correctness across both classes — which is misleading when `61%` of rows are Class 0 and a review team only inspects flagged rows.

### 1.4 Additional Held-Out Metrics (in `classification.json`, not all displayed on UI)

| Model (Test `n = 656`) | Threshold | Flag Fraction | Class-0 Precision | Class-0 Recall | Class-0 F1 | AP (Class 0) | ROC-AUC | Balanced Accuracy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `prior` (Dummy baseline) | `0.6097` | `0.000` | `0.000` | `0.000` | `0.000` | `0.610` | `0.500` | `0.500` |
| `logistic` (scaled) | `0.6155` | `0.422` | `0.635` | `0.440` | `0.520` | `0.605` | `0.527` | `0.523` |
| **`random_forest` (selected)** | **`0.6553`** | **`0.380`** | **`0.735`** | **`0.458`** | **`0.564`** | **`0.731`** | **`0.666`** | **`0.600`** |

### 1.5 Why Precision Is Much Higher Than Recall
Two concrete mechanisms drive this gap:
1. **High base rate of Class 0 (`61.0%`):** In the held-out test set, `400 / 656 = 60.98%` of samples are already Class 0. Raising the review bar above `0.50` to **`0.6553`** keeps only the highest-scoring `38.0%` (`249` samples), concentrating precision to `73.5%` (up `+12.5` percentage points over base rate).
2. **40% Validation Review Budget (`REVIEW_BUDGET = 0.40`):** You literally *cannot* catch more than ~`262` validation rows out of `400` actual Class-0 rows (`max possible recall = 262 / 400 = 65.5%` even for an oracle!). On validation, RF reaches `194 / 400 = 48.5%` recall; on test, `183 / 400 = 45.75%`.

### 1.6 Validation Review Budget & Threshold Trade-off
From `Muse/jalrakshak/member2_screening.py:14, 34-41`:
```python
REVIEW_BUDGET = 0.40

def review_cutoff(scores):
    """Use the most permissive threshold that stays within the validation cap, including ties."""
    unique, counts = np.unique(scores, return_counts=True)
    flagged = counts[::-1].cumsum()
    eligible = unique[::-1][flagged <= int(len(scores) * REVIEW_BUDGET)]
    if eligible.size:
        return float(eligible[-1])
    return float(np.nextafter(unique[-1], np.inf))
```
Because `len(validation) = 655`, `int(655 * 0.40) = 262`. The most permissive score keeping cumulative flagged count `<= 262` (handling score ties) is **`0.655286688822873`**, which flags `261 / 655 = 39.85%` (note `classification.json` records `flag_fraction = 0.4` from an earlier tie-boundary rounding — see `DASHBOARD_IMPROVEMENTS.md`).

Validation trade-off from `Muse/evaluation/phase3/validation.json`:

| Review Budget | Cutoff | Review Fraction | Precision (Class 0) | Recall (Class 0) | F1 (Class 0) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| `30%` | `0.6763` | `0.299` | `0.755` | `0.370` | `0.497` |
| **`40%` (deployed)** | **`0.6553`** | **`0.398`** | **`0.739`** | **`0.483`** | **`0.584`** |
| `50%` | `0.6296` | `0.499` | `0.725` | `0.593` | `0.652` |
| `60%` | `0.6010` | `0.600` | `0.705` | `0.693` | `0.699` |

*Plain-language judge takeaway:* Raising the threshold lowers flags and raises precision (fewer false alarms) but misses more Class-0 samples (lower recall). Lowering the threshold catches more Class-0 samples (higher recall) but floods lab capacity with more false alarms.

### 1.7 Honest Assessment & Why It Cannot Certify Drinking Water
- **Strength:** Clearly beats random guessing (`ROC-AUC 0.666 vs 0.500`, `AP 0.731 vs 0.610`) and linear logistic regression (`AP 0.605`), making it **useful for ranking/triage** inside a fixed lab budget.
- **Weakness:** `54.2%` of actual Class-0 rows are missed at the `40%` review cap (`FN = 217`), overall accuracy is `56.9%`, and `Potability` in the CSV has **no microbiological measurements** (no *E. coli*, coliforms, heavy metals like lead/arsenic, or pesticides), **no sampling protocol**, and **partially undocumented units**. Therefore it **cannot certify drinking water**.

---

## 2. Isolation Forest & Signal Agreement

**Displayed values on `#/evaluation`:**
- **Anomaly-flagged test samples:** `71` (out of `656` = **`10.82%`**)
- **Panel status:** `"Agreement counts not exposed"`
- **Limitation shown:** `"No anomaly ground truth"`

### 2.1 How Isolation Forest Works
Implemented in `Muse/jalrakshak/member2_screening.py:66-70`:
```python
detector = pipeline(IsolationForest(n_estimators=180, random_state=SEED, n_jobs=2))
detector.fit(train[features])
validation_anomaly = -detector.score_samples(validation[features])
cutoff = float(np.quantile(validation_anomaly, 1 - ANOMALY_BUDGET, method="higher"))
```
- **Zero-label isolation:** Trained **strictly** on the 9 physicochemical inputs (`SimpleImputer(strategy="median")` only — **no scaling**, **no `Potability` labels**, **no classifier scores**).
- **Random partitioning:** Builds `180` isolation trees (`max_samples="auto"` → 256 rows per tree). Geometrically rare/extreme combinations sit in sparser regions and require **fewer random splits** (shorter path length) to isolate.
- **Score transformation:** `scikit-learn`'s `score_samples(X)` returns **negative** values where *more negative = more unusual*. JalRakshak negates it (`-detector.score_samples(X)`), so **higher = more unusual** (test range: `0.3686` to `0.5719`, median `0.4314`).
- **Cutoff selection:** `ANOMALY_BUDGET = 0.10` → 90th percentile on validation using `method="higher"` = **`0.488370142331003`**, flagging `66 / 655 = 10.08%` of validation rows and **`71 / 656 = 10.82%`** of held-out test rows.
- **No ground truth:** The dataset contains no verified "anomaly" labels. Flag rates describe *detector behavior*, not confirmed contamination. Unusual chemistry can be natural (e.g., hard mineral groundwater) or a transcription error, and contaminated water (e.g., microbial pollution) can look completely ordinary on these 9 parameters.

### 2.2 Investigation: Why Signal-Agreement Counts Are Missing from the Dashboard

**Verified against actual artifacts** (`Muse/evaluation/anomaly.json` and `Muse/evaluation/phase3/holdout.json`):

| Signal Agreement Category (Test Holdout, `n = 656`) | Verified Count | Share of Test Set | Verification |
| --- | ---: | ---: | --- |
| **Classifier only** (`cls >= 0.6553`, `ano < 0.4884`) | **`235`** | `35.8%` | `anomaly.json: "classification_without_anomaly": 235` |
| **Anomaly only** (`cls < 0.6553`, `ano >= 0.4884`) | **`57`** | `8.7%` | `anomaly.json: "anomaly_without_classification": 57` |
| **Both flagged** (`cls >= 0.6553`, `ano >= 0.4884`) | **`14`** | `2.1%` | `test_flagged (71) - anomaly_only (57) = 14`; confirmed by script |
| **Neither flagged** (`cls < 0.6553`, `ano < 0.4884`) | **`350`** | `53.4%` | `656 - (235 + 57 + 14) = 350`; confirmed by script |
| **Total** | **`656`** | **`100.0%`** | `235 + 14 = 249` matches confusion matrix `TP (183) + FP (66)` |

*Total disagreements:* `235 + 57 = 292 / 656 = 44.5%` (matches `holdout.json: "unchanged_disagreement_ids": 292`).

**Exact root cause why the dashboard shows `"Agreement counts not exposed"`:**
1. **Backend filtering (`Muse/jalrakshak/analyst_api.py:86-90`):**
   ```python
   try:
       model = report("anomaly")
       result["anomaly"] = {key: model[key] for key in ("test_n", "test_flagged", "evaluation_limit")}
   except (OSError, ValueError, KeyError, TypeError):
       pass
   ```
   Even though `evaluation/anomaly.json` **already stores** `classification_without_anomaly` (`235`) and `anomaly_without_classification` (`57`), `read_evaluation()` drops both keys and never computes `both` (`14`) or `neither` (`350`).
2. **Frontend expectation (`Muse/operations-frontend/index.html:1259-1265`):** The UI looks for `m.signal_agreement` / `m.disagreement` / `an.agreement` with keys `dual_flagged`, `classifier_only`, `anomaly_only`, `below_both` — none of which `read_evaluation()` exposes. Because `agreeRows.length === 0`, the empty-state message renders honestly without inventing values.

> **Production code note:** Per documentation-only safety rules, no production code was modified to hardcode these numbers. See `DASHBOARD_IMPROVEMENTS.md` for the exact 5-line API fix.

---

## 3. Regression — pH Estimate (Ridge Regression)

**Displayed values on `#/evaluation` (Test Holdout, `n = 548` rows with observed `ph`):**
- **MAE:** `1.236` pH units (exact: `1.2359885179713754`)
- **R²:** `0.007` (exact: `0.0066068729718185`)
- **Displayed notes:** `Median baseline comparison`, `Weak signal`

### 3.1 Features & Leakage Prevention
- **Target:** `ph` (continuous, valid range `0–14`).
- **Predictors (`PH_FEATURES = FEATURES[1:]`, `schema.py:5`):** `Hardness`, `Solids`, `Chloramines`, `Sulfate`, `Conductivity`, `Organic_carbon`, `Trihalomethanes`, `Turbidity` (**8 features — `ph` is strictly excluded from its own inputs**).
- **Missing targets dropped:** `train = 1,678`, `validation = 559`, `test = 548` (rows with `ph = NaN` are dropped before fitting/scoring).

### 3.2 How Ridge Regularization Works
Pipeline (`member1_regression.py:24`): `SimpleImputer(median)` → `StandardScaler()` → `Ridge(alpha=1.0)` (sklearn default).

Ridge minimizes squared error plus an L2 penalty on the standardized coefficients $w$:
$$\min_{w,\, b}\ \sum_{i=1}^{n} \left(y_i - (b + w^\top z_i)\right)^2 + \alpha \sum_{j=1}^{8} w_j^2, \qquad \alpha = 1.0$$

Exact fitted parameters (from `artifacts/regression.joblib`, verified via Python):
- **Intercept $b$:** `7.094325` (training mean pH)
- **Standardized coefficients $w_j$:** `Solids: -0.1684`, `Organic_carbon: +0.0921`, `Chloramines: -0.0702`, `Hardness: +0.0671`, `Turbidity: -0.0487`, `Conductivity: +0.0301`, `Sulfate: +0.0048`, `Trihalomethanes: +0.0023`.

Notice how tiny every coefficient is relative to the pH standard deviation (`1.596`) — the other 8 measurements carry almost no linear signal for pH!

### 3.3 Formulas: MAE, RMSE, and R²
$$\text{MAE} = \frac{1}{n}\sum_{i=1}^{n}|y_i - \hat{y}_i| = \mathbf{1.236\text{ pH units}}$$
$$\text{RMSE} = \sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i - \hat{y}_i)^2} = \mathbf{1.609\text{ pH units}}$$
$$R^2 = 1 - \frac{\sum_{i=1}^{n}(y_i - \hat{y}_i)^2}{\sum_{i=1}^{n}(y_i - \bar{y}_{\text{test}})^2} = \mathbf{0.0066 \approx 0.007}$$

- **What `MAE = 1.236 pH` means:** Because pH is logarithmic, **1.24 pH units is more than a 17× difference in hydrogen-ion activity ($10^{1.24} \approx 17.4$)!** An error of ±1.24 pH cannot verify drinking-water acidity.
- **What `R² = 0.007` means:** Ridge explains only **0.66%** of the variance in held-out pH beyond simply guessing the average pH.

### 3.4 Median Baseline Comparison

| Model (Test `n = 548`) | MAE (pH) | RMSE (pH) | R² |
| --- | ---: | ---: | ---: |
| **Median baseline** (always predicts train median `7.0318`) | **`1.2368`** | `1.6154` | `-0.0009` |
| **Ridge Regression (selected)** | **`1.2360`** | **`1.6093`** | **`0.0066`** |
| Random Forest Regressor (Phase 2) | `1.2369` | `1.6294` | `-0.0184` |

Ridge beats the median baseline by only **`0.00086` pH units** (`0.07%` relative improvement) — practically tied with predicting a constant `7.03`! (Validation winner: Ridge `1.2151` vs Median `1.2249` vs RF `1.2379`; Phase 3 Extra Trees `1.2155` and Gradient Boosting `1.2308` also failed the 2% improvement bar.)

### 3.5 Why Regression Is Retained Despite Weak Performance
1. **Scientific honesty & requirement coverage:** The hackathon task requires a regression component alongside classification, anomaly detection, and clustering. Retaining and transparently labeling Ridge `"weak signal"` demonstrates mature ML discipline instead of fabricating performance.
2. **Optional cross-check context:** On `all_observed` rows (`n = 399`), MAE is `1.201` (`R² = 0.011`) vs `1.329` (`R² = -0.009`) when `>= 1` predictor is missing.
3. **Rule of thumb:** Always trust **measured pH** (e.g., calibrated probe/lab meter) over the Ridge estimate.

---

## 4. Water-Profile Clustering (K-Means)

**Displayed values on `#/evaluation`:**
- **Silhouette score:** `0.075` (exact test: `0.07474472482961267`)
- **Label:** `Weak separation`
- **Profiles:** `Higher dissolved solids profile` (Cluster `0`), `Lower dissolved solids profile` (Cluster `1`)

### 4.1 How K-Means Works & How `k = 2` Was Selected
Implemented in `Muse/jalrakshak/member3_clustering.py:24-36`:
```python
for k in range(2, 7):
    model = pipeline(KMeans(n_clusters=k, random_state=SEED, n_init=15), scale=True).fit(train_x)
    alternate = pipeline(KMeans(n_clusters=k, random_state=SEED + 1, n_init=15), scale=True).fit(train_x)
```
- **Preprocessing:** `SimpleImputer(strategy="median")` → `StandardScaler()` (zero mean, unit variance on `train` so `Solids` in thousands does not drown out `Turbidity` around `4`).
- **Distance & Centroids:** Euclidean distance in 9D standardized space; each centroid is the arithmetic mean of assigned standardized points (`n_init=15` random `k-means++` restarts).
- **Eligibility & Selection:** Minimum `5%` of validation rows per cluster (`>= 33` rows), ranked by `(silhouette, alternate_seed_ari, -k)`.

| `k` | Validation Silhouette | Validation Cluster Counts | Alternate-Seed ARI (`seed 42 vs 43`) | Eligible? |
| ---: | ---: | --- | ---: | :---: |
| **`2` (selected)** | **`0.0743`** | `[291, 364]` | `0.7649` | **Yes** |
| `3` | `0.0738` | `[182, 238, 235]` | `0.9140` | Yes |
| `4` | `0.0710` | `[140, 193, 166, 156]` | `0.6924` | Yes |
| `5` | `0.0673` | `[157, 139, 132, 122, 105]` | `0.3288` | Yes |
| `6` | `0.0665` | `[107, 94, 114, 104, 99, 137]` | `0.4884` | Yes |

### 4.2 Silhouette Score Formula & Meaning
For each sample $i$ in standardized space:
$$s(i) = \frac{b(i) - a(i)}{\max(a(i), b(i))}$$
where $a(i)$ is mean intra-cluster distance and $b(i)$ is mean distance to the nearest other cluster. Range is $[-1, +1]$:
- `> 0.50`: reasonably distinct clusters;
- `0.25–0.50`: weak-to-moderate structure;
- **`0.075` (JalRakshak test):** **Very weak separation** — the two profiles form a continuous cloud with heavily overlapping borders, not sharp natural groups.

### 4.3 How Cluster Profile Names Were Derived (Actual Effect Sizes)
From `Muse/jalrakshak/member3_clustering.py:42-52`, each cluster is named using the **largest IQR-normalized median shift** from the global training median:
$$\text{effect}(f, c) = \frac{\text{median}_{c}(f) - \text{median}_{\text{train}}(f)}{Q3_{\text{train}}(f) - Q1_{\text{train}}(f)}$$

| Feature | Global Train Median | Cluster `0` Median (`n=893`) | Cluster `0` Effect (IQRs) | Cluster `1` Median (`n=1,072`) | Cluster `1` Effect (IQRs) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **`Solids` (#1 salient)** | `20,784.6` | **`26,931.2`** | **`+0.524`** | **`16,717.3`** | **`-0.347`** |
| **`Sulfate` (#2 salient)** | `333.07` | `314.80` | `-0.344` | `349.92` | `+0.317` |
| **`ph` (#3 salient)** | `7.03` | `6.60` | `-0.218` | `7.46` | `+0.215` |
| `Chloramines` | `7.11` | `6.74` | `-0.187` | `7.36` | `+0.129` |
| `Turbidity` | `3.97` | `4.15` | `+0.173` | `3.84` | `-0.112` |
| `Conductivity` | `424.46` | `444.68` | `+0.171` | `406.71` | `-0.150` |
| `Hardness` | `197.46` | `191.14` | `-0.159` | `201.63` | `+0.105` |
| `Trihalomethanes` | `66.67` | `65.30` | `-0.064` | `67.50` | `+0.039` |
| `Organic_carbon` | `14.18` | `14.08` | `-0.021` | `14.22` | `+0.010` |

Because `Solids` has the largest `|effect|` in both clusters (`+0.524` and `-0.347`), the code names:
- Cluster `0` → **`"Higher dissolved solids profile"`**
- Cluster `1` → **`"Lower dissolved solids profile"`**

**Why higher dissolved solids does not mean unsafe water:** Mineral-rich spring water or municipal supplies with natural hardness/salts have higher TDS without chemical or microbial hazard. The label describes *measurement profile relative to this dataset*, never drinking-water safety.

---

## Plain-Language 20-Second Judge Summary
> *"On 656 held-out samples, our Random Forest catches 45.8% of Class-0 review events with 73.5% precision under a 40% lab review cap. Isolation Forest independently flags 10.8% statistically unusual samples (71 rows) with no ground-truth labels. Our Ridge pH model is intentionally labelled weak (R² = 0.007, MAE = 1.236 vs baseline 1.237), and K-Means clustering shows weak separation (silhouette = 0.075). We report all weaknesses transparently because JalRakshak is a triage tool, never a drinking-water certifier."*
