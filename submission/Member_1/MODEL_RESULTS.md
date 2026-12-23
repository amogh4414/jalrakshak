# Member 1 — Model Results & Honest Evaluation

> **Bottom Line:** Ridge Regression is the best-behaved model tested for pH estimation — beating Random Forest, Gradient Boosting, and Extra Trees on validation while matching or edging out the median baseline — **but predictive signal is extremely weak** (`R² = 0.0066` on holdout). Predicted pH is a weak context check only and **cannot** replace a physical pH meter or laboratory test.

All figures below are verbatim from [`evaluation/regression.json`](../../evaluation/regression.json), `../Shared_Resources/PHASE3_RESULTS.md`, `../evaluation/phase3/validation.json`, and `../evaluation/member3_eda.json`.

---

## 1. Phase 2 Validation & Holdout Results (`evaluation/regression.json`)

Training set with measured `ph`: **`n = 1,678`** (287 missing targets dropped).<br>
Selection rule: **Lowest validation MAE among the two regressors** (`ridge`, `random_forest`).<br>
Selected model: **`ridge`** (`alpha=1.0`, train-only median imputation + `StandardScaler`).

### Validation Split (`n = 559` observed `ph`)

| Model | `n` | MAE (pH) | RMSE (pH) | R² | Beats Median MAE? |
| --- | ---: | ---: | ---: | ---: | :---: |
| Median baseline (`DummyRegressor`) | 559 | 1.2249 *(1.224879)* | 1.5677 *(1.567695)* | -0.00004 *(-3.64e-5)* | — |
| **Ridge (selected)** | **559** | **1.2151** *(1.215060)* | **1.5535** *(1.553478)* | **0.0180** *(0.018020)* | **Yes (-0.0098 pH)** |
| Random Forest (`160` trees, `min_samples_leaf=8`) | 559 | 1.2379 *(1.237856)* | 1.5971 *(1.597148)* | -0.0380 *(-0.037965)* | No (+0.0130 pH) |

### Frozen Holdout Test Split (`n = 548` observed `ph`)

| Model | `n` | MAE (pH) | RMSE (pH) | R² | Beats Median MAE? |
| --- | ---: | ---: | ---: | ---: | :---: |
| Median baseline (`DummyRegressor`) | 548 | 1.2368 *(1.236847)* | 1.6154 *(1.615350)* | -0.0009 *(-0.000883)* | — |
| **Ridge (selected)** | **548** | **1.2360** *(1.235989)* | **1.6093** *(1.609295)* | **0.0066** *(0.006607)* | **Marginally (-0.0009 pH)** |
| Random Forest (`160` trees, `min_samples_leaf=8`) | 548 | 1.2369 *(1.236896)* | 1.6294 *(1.629403)* | -0.0184 *(-0.018373)* | No (+0.00005 pH) |

**Key takeaway:** On the untouched holdout set, Ridge reduces MAE by only **`0.00086` pH units** (0.07%) relative to blindly predicting the training median (`7.03` pH), and explains only **`0.66%` (`R² ≈ 0.007`)** of variance in observed pH. Random Forest actually scores worse than the constant median baseline on both validation (`R² = -0.0380`) and test (`R² = -0.0184`), a classic sign of fitting noise on a weak-signal dataset.

---

## 2. Phase 3 Nonlinear Model Comparison (Validation Only)

In Phase 3, two additional tree ensembles (**Gradient Boosting** and **Extra Trees**) were tested strictly on the frozen validation split (`n = 559`) to check whether nonlinear interactions were missed by Ridge. The Phase 3 promotion rule required **at least 2% lower validation MAE with no higher RMSE** than the incumbent Ridge model.

*(Sources: `../Shared_Resources/PHASE3_RESULTS.md` and `../evaluation/phase3/validation.json`)*

| Regression Model | `n` | Validation MAE (pH) | Validation RMSE (pH) | Validation R² | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| Median baseline | 559 | 1.225 *(1.2249)* | 1.568 *(1.5677)* | -0.00004 | Baseline |
| **Ridge incumbent (retained)** | **559** | **1.215 *(1.2151)*** | **1.553 *(1.5535)*** | **0.0180** | **Retained** |
| Random Forest (Phase 2) | 559 | 1.238 *(1.2379)* | 1.597 *(1.5971)* | -0.0380 | Rejected |
| Gradient Boosting | 559 | 1.231 *(1.2308)* | 1.583 *(1.5830)* | -0.0196 | Rejected |
| Extra Trees | 559 | 1.216 *(1.2155)* | 1.561 *(1.5605)* | 0.0091 | Rejected |

**Why Ridge was retained:** Neither Gradient Boosting (`1.2308` MAE, `1.5830` RMSE) nor Extra Trees (`1.2155` MAE, `1.5605` RMSE) even beat Ridge's raw validation MAE (`1.2151`) or RMSE (`1.5535`), let alone clear the 2% improvement threshold (`≤ 1.1908` MAE). This confirms the weakness is **in the data signal itself**, not a limitation of linear modeling.

---

## 3. Why Is Ridge So Weak? (`R² = 0.0066`, `MAE = 1.2360` vs. Median `1.2368`)

The eight remaining physicochemical measurements carry almost no linear or monotonic relationship with `ph` in the training set (`member3_eda.json`):

| Predictor | Pearson `r` with `ph` | Spearman `ρ` with `ph` |
| --- | ---: | ---: |
| `Solids` | -0.1051 | -0.1064 |
| `Hardness` | 0.0499 | 0.0984 |
| `Organic_carbon` | 0.0596 | 0.0568 |
| `Turbidity` | -0.0343 | -0.0473 |
| `Chloramines` | -0.0373 | -0.0445 |
| `Sulfate` | 0.0215 | 0.0167 |
| `Conductivity` | 0.0205 | 0.0102 |
| `Trihalomethanes` | 0.0044 | 0.0008 |

- The strongest linear correlation anywhere in the table is **`Solids` at `r = -0.1051`**, which alone corresponds to $r^2 \approx 0.011$ (about 1.1% of variance).
- Even combined with all 7 other predictors (each $|r| \le 0.06$), a regularized model wisely **shrinks predictions close to the training mean/median** (`7.03` pH) to avoid making large wrong guesses.
- Meanwhile, observed training `ph` spans `0.2275` to `13.5412` with **`std = 1.5962`** and **`IQR = 1.9971`**. When the signal-to-noise ratio is this low, minimizing squared/absolute error naturally yields a narrow band of predictions around `~6.4–7.8` pH and an average error of `~1.24` pH.
- **Chemistry context:** True water pH depends directly on **hydrogen ion activity**, dissolved **$\text{CO}_2$ / bicarbonate / carbonate alkalinity**, and acid–base equilibria — none of which are recorded in `water_potability.csv`.

---

## 4. Predictor-Availability Breakdown (Holdout)

From `test_selected_by_predictor_availability` in [`evaluation/regression.json`](../../evaluation/regression.json):

| Holdout Subset | `n` | % of Holdout | Ridge MAE (pH) | Ridge RMSE (pH) | Ridge R² |
| --- | ---: | ---: | ---: | ---: | ---: |
| `all_observed` (all 8 predictors present) | 399 | 72.8% | **1.2012** *(1.201182)* | **1.5695** *(1.569495)* | **0.0110** *(0.011024)* |
| `at_least_one_missing` (imputation triggered) | 149 | 27.2% | 1.3292 *(1.329195)* | 1.7113 *(1.711323)* | -0.0089 *(-0.008911)* |
| Combined holdout | 548 | 100.0% | 1.2360 *(1.235989)* | 1.6093 *(1.609295)* | 0.0066 *(0.006607)* |

**How to interpret this honestly:**
- When all 8 measurements are present (`n=399`), error is lower (`MAE = 1.2012`, `R² = 0.0110`) than when `Sulfate` or `Trihalomethanes` had to be median-imputed (`n=149`, `MAE = 1.3292`, `R² = -0.0089`).
- **Avoid over-claiming causation:** The `at_least_one_missing` slice is much smaller (`149` rows), so sampling variance (a few extreme pH rows) can easily swing MAE by `~0.13` pH and push `R²` slightly below zero. The difference is reported as a diagnostic observation, not proof that missingness alone causes higher error.

---

## 5. Evaluation Charts

### Observed vs. Predicted pH (Holdout, `n = 548`)

![pH Regression: Observed vs Predicted (Narrow Prediction Range)](evaluation/regression_actual_vs_predicted.png)

- Observed pH ranges across almost the full `0–14` scale (including extreme values near `1` and `14`), while Ridge predictions stay tightly compressed between roughly **`6.4` and `7.8` pH**, hovering around the training median (`7.03` pH, dotted brown line).
- A strong regressor would align tightly along the dashed black diagonal (`predicted = observed`). Here the cloud is nearly horizontal — a textbook visual signature of near-zero explanatory power (`R² = 0.007`).

### Baseline Comparison — MAE & RMSE (Validation & Holdout)

![pH Regression Baseline Comparison (All Models Near Median Baseline)](evaluation/regression_baseline_comparison.png)

- On **both** MAE (left) and RMSE (right), the three models sit within a razor-thin band (`~1.215–1.238` MAE and `~1.553–1.629` RMSE).
- Notice how every model gets slightly worse on holdout (`n=548`) than validation (`n=559`), and how **Ridge is consistently the lowest bar in all four comparisons** (validation MAE, holdout MAE, validation RMSE, holdout RMSE), while Random Forest shows higher RMSE (worse large-error behavior) on both splits.

---

## 6. Why Predicted pH Cannot Replace Lab Measurement

1. **Error magnitude spans the safe range:** An average error of **`±1.24` pH units** (RMSE **`1.61` pH**) is almost as wide as a typical drinking-water guideline window (e.g., 6.5–8.5 pH is only `2.0` units wide). A sample whose true pH is dangerously acidic (`5.5`) or alkaline (`9.5`) will typically still be predicted near **`~7.0–7.2` pH**.
2. **Compressed prediction range misses extremes:** Because Ridge shrinks toward the training median, it **systematically under-reacts** to extreme acidic/alkaline samples — the exact samples most urgent to catch!
3. **Missing governing chemistry:** Without alkalinity, dissolved $\text{CO}_2$, carbonate/bicarbonate ions, or temperature, the model does not observe the physical quantities that determine pH.
4. **No external validation or lab provenance:** Source units for several columns (`Solids`, `Chloramines`, `Organic_carbon`, `Trihalomethanes`) are ambiguous, and there is no external geographic/temporal holdout.
5. **Correct intended use:** Treat JalRakshak's pH output strictly as a **low-confidence context estimate** in a screening prototype — always confirm water quality with a calibrated pH meter or accredited laboratory test.
