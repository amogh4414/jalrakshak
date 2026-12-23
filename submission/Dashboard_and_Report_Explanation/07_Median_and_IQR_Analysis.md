# 07 — Measurements Furthest From Training Medians (IQR Analysis) Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

On **anomaly-flagged** samples (`flag == True`), the Screening Workspace shows a horizontal bar chart titled:
> **"Measurements furthest from training medians (IQRs)"**

For example, on **`WQ-0113`**, the top bar shows **`Sulfate +1.76`**.

---

## 1. Core Statistical Definitions
Using **only observed (non-missing) rows in the `train` split (`n = 1,965`)**:
- **Median ($Q2$, 50th percentile):** The middle value separating the lower 50% and upper 50% of training observations. Robust to extreme outliers (unlike the mean).
- **First quartile ($Q1$, 25th percentile):** 25% of training observations fall below $Q1$.
- **Third quartile ($Q3$, 75th percentile):** 75% of training observations fall below $Q3$.
- **Interquartile range ($\text{IQR}$):** The spread of the middle 50% of training data:
  $$\text{IQR} = Q3 - Q1$$

---

## 2. Exact Formula Used by JalRakshak

Source: `Muse/jalrakshak/member4_api.py:101-114` (`detect()`):
```python
deviations = []
if flag:
    for feature, reference in meta.get("deviation_reference", {}).items():
        observed = sample[feature]
        iqr = reference["q3"] - reference["q1"]
        if observed is None or iqr <= 0:
            continue
        offset = (observed - reference["median"]) / iqr
        if math.isfinite(offset):
            deviations.append({"feature": feature, "observed": observed,
                               "training_median": reference["median"], "training_q1": reference["q1"],
                               "training_q3": reference["q3"], "offset_in_iqrs": offset})
    deviations.sort(key=lambda item: abs(item["offset_in_iqrs"]), reverse=True)
return {"score": score, "cutoff": meta["cutoff"], "flag": flag, "deviations": deviations[:3]}
```

$$\text{offset\_in\_iqrs}(f) = \frac{x_{\text{observed}, f} - \text{median}_{\text{train}, f}}{Q3_{\text{train}, f} - Q1_{\text{train}, f}}$$

### Rules & Ranking
- **Only returned when `anomaly.flag == True`:** Unflagged samples return `deviations: []`.
- **Skipped:** Missing values (`observed is None`) and degenerate spreads (`iqr <= 0`).
- **Signed direction:**
  - **Positive (`+`):** Measurement is **above** the training median.
  - **Negative (`-`):** Measurement is **below** the training median.
- **Ranking:** Sorted by **`abs(offset_in_iqrs)` descending**; returns the **top 3** features (`deviations[:3]`).
- **UI bar scaling (`operations-frontend/index.html:1107`):** Width = `Math.min(100, Math.abs(off) * 28)%`. Bars with `|off| >= 1.5` receive the highlight CSS class `.hot`.

---

## 3. Complete Worked Example: `WQ-0113` (`Sulfate +1.76`)

Source reference statistics: `Muse/artifacts/anomaly.json` → `deviation_reference` (computed on `train` only by `phase3_finalize.py:32-38`).

### Step-by-Step Calculation for `Sulfate`
- `n_observed` in `train`: **`1,498`** (of `1,965` training rows; `467` missing excluded).
- `Q1` (25th percentile): **`307.553259`** mg/L
- `Median` (50th percentile): **`333.067652`** mg/L
- `Q3` (75th percentile): **`360.654272`** mg/L
- `IQR = Q3 - Q1`: `360.654272 - 307.553259 =` **`53.101012`** mg/L
- `WQ-0113` observed `Sulfate`: **`426.543590`** mg/L
- Difference from median: `426.543590 - 333.067652 =` **`+93.475938`** mg/L
- **Offset in IQRs:**
  $$\frac{+93.475938}{53.101012} = \mathbf{+1.760342 \approx +1.76\text{ IQRs}}$$

### All 9 Features Ranked for `WQ-0113` (Top 3 Displayed on Dashboard)

| Rank | Feature | Observed | Train $Q1$ | Train Median | Train $Q3$ | Train IQR | `obs − median` | Offset (IQRs) | Shown in UI? |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **1** | **`Sulfate`** | `426.54` | `307.55` | `333.07` | `360.65` | `53.10` | `+93.48` | **`+1.76`** | **Yes (`.hot`)** |
| **2** | **`Hardness`** | `252.27` | `176.90` | `197.46` | `216.76` | `39.87` | `+54.81` | **`+1.37`** | **Yes** |
| **3** | **`Solids`** | `36,477.74` | `15,335.51` | `20,784.57` | `27,071.12` | `11,735.61` | `+15,693.17` | **`+1.34`** | **Yes** |
| 4 | `Organic_carbon` | `17.49` | `12.09` | `14.18` | `16.40` | `4.31` | `+3.31` | `+0.77` | No |
| 5 | `Conductivity` | `339.41` | `366.37` | `424.46` | `484.84` | `118.47` | `-85.05` | `-0.72` | No |
| 6 | `Chloramines` | `8.39` | `6.11` | `7.11` | `8.11` | `1.99` | `+1.28` | `+0.64` | No |
| 7 | `ph` | `7.73` | `6.09` | `7.03` | `8.09` | `2.00` | `+0.69` | `+0.35` | No |
| 8 | `Trihalomethanes` | `60.48` | `55.53` | `66.67` | `77.01` | `21.48` | `-6.19` | `-0.29` | No |
| 9 | `Turbidity` | `3.72` | `3.42` | `3.97` | `4.51` | `1.09` | `-0.24` | `-0.22` | No |

*(For `WQ-2750`, the top 3 displayed are `Organic_carbon +1.80`, `Solids +1.71`, `Conductivity +1.17`.)*

---

## 4. Important Caveats
1. **Why IQR comparisons are useful:** Units vary wildly (`Solids` in tens of thousands vs `Turbidity` around `4`). Dividing by IQR puts every parameter on one **unitless, outlier-robust scale**.
2. **NOT direct Isolation Forest attribution:** Notice the dashboard explicitly warns: *"Descriptive difference, not detector attribution."* Isolation Forest scores **joint multivariate rarity** across 180 random trees — it does not compute feature-by-feature IQR offsets or SHAP values. A sample could be flagged because of an unusual *pair* of ordinary values.
3. **NOT a regulatory violation:** `+1.76 IQRs` compares against this specific CSV's **training median**, **not** WHO, EPA, or BIS IS 10500 drinking-water limits!
4. **Dependency on `phase3_finalize.py`:** `deviation_reference` is attached to `artifacts/anomaly.json` by `phase3_finalize.py:72`. Re-running `member2_screening.py` alone strips it, causing `deviations` to vanish!

---

## 5. Plain-Language Judge Explanation
> *"For flagged anomalies, we express each reading in IQRs away from the training median — the spread of the middle 50% of training samples. For WQ-0113, Sulfate is 426.5 versus median 333.1 with an IQR of 53.1, giving +1.76 IQRs. It's a unitless clue showing which measurements stand out most — not a legal limit violation and not exact tree-level attribution."*
