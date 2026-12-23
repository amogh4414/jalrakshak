# 04 — Anomaly Scores and Thresholds Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

---

## 1. How the Isolation Forest Score Is Calculated (and Transformed)

Source: `Muse/jalrakshak/member2_screening.py:66-70` and `Muse/jalrakshak/member4_api.py:98-100`.

```python
# Training (member2_screening.py)
detector = pipeline(IsolationForest(n_estimators=180, random_state=SEED, n_jobs=2))
detector.fit(train[features])
validation_anomaly = -detector.score_samples(validation[features])
cutoff = float(np.quantile(validation_anomaly, 1 - ANOMALY_BUDGET, method="higher"))

# Live inference (member4_api.py)
def detect(model, meta, frame, sample):
    score = float(-model.score_samples(frame)[0])
    flag = score >= meta["cutoff"]
```

### Exact Transformation
1. `scikit-learn`'s `IsolationForest.score_samples(X)` implements the negative anomaly score:
   $$s_{\text{sklearn}}(x) = -2^{-\frac{\mathbb{E}[h(x)]}{c(n)}} \in [-1, 0]$$
   where $\mathbb{E}[h(x)]$ is the average path length to isolate $x$ across `180` trees, and $c(n)$ is the average path length of an unsuccessful search in a binary search tree of subsample size $n = 256$.
2. **JalRakshak negates it:**
   $$\text{score}_{\text{JalRakshak}}(x) = -s_{\text{sklearn}}(x) = +2^{-\frac{\mathbb{E}[h(x)]}{c(n)}} \in [0, 1]$$
   - **Higher score = shorter isolation path = more statistically unusual.**
   - **Lower score = longer isolation path = more typical (dense region of training data).**
   - Stored in `artifacts/anomaly.json`: `"score_direction": "higher_is_more_unusual"`.

### Verification on `WQ-0113`
- Raw `model.score_samples(frame)[0]` = **`-0.4898389106772806`**
- Displayed JalRakshak score = `-(-0.4898389106772806)` = **`+0.4898389106772806` → `0.490`**

### Key Hyperparameters
- `n_estimators = 180`
- `max_samples = "auto"` (`min(256, 1965) = 256` rows per tree)
- `contamination = "auto"` (ignored because JalRakshak replaces sklearn's default cutoff with its own validation quantile!)
- `random_state = 42`
- Preprocessing: **`SimpleImputer(strategy="median")` only** — no scaling (tree splits are invariant to monotonic feature scaling), no labels, no classifier scores.

---

## 2. How the Cutoff `0.488` (`0.488370142331003`) Was Obtained

From `member2_screening.py:15, 69`:
- `ANOMALY_BUDGET = 0.10` (target ~10% unusual-pattern flag rate on validation).
- `np.quantile(validation_anomaly, 1 - 0.10, method="higher")` picks the smallest validation score **at or above the 90th percentile** (`655` validation rows → `index ceil` of `0.90 × 654`), giving **`0.488370142331003`**.

| Split | Row Count | Min Score | Median Score | Max Score | Flagged (`>= 0.488370`) | Flag Fraction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Validation** | `655` | `0.3664` | `0.4336` | `0.5602` | `66` | **`10.08%`** |
| **Held-Out Test** | `656` | `0.3686` | `0.4314` | `0.5719` | **`71`** | **`10.82%`** |

### Why `0.490` (`WQ-0113`) Is Flagged
`0.489839 >= 0.488370` (`+0.001469` above the cutoff). Even a tiny margin above the cutoff triggers `flag = True` because the decision rule is a strict binary threshold (`score >= meta["cutoff"]`).

---

## 3. Does Distance From the Cutoff Have Validated Interpretation?
**No — be honest with judges.**
- There is **no ground-truth contamination severity** to calibrate score margins against.
- A score of `0.52` is strictly *more unusual in Isolation Forest tree geometry* than `0.49`, **not** proven to be "more toxic" or "higher risk".
- Because `WQ-0113` sits only `+0.00147` above `0.48837`, it is a **borderline rarity flag** — useful as a reason to check measurements and consider lab testing, not proof of severe contamination.

---

## 4. Anomaly Scores Across All Five Demo Samples

| Sample ID | Raw sklearn `score_samples` | JalRakshak Score (4 dp) | Displayed (3 dp) | Margin vs `0.4884` | Flagged? |
| --- | ---: | ---: | ---: | ---: | :---: |
| **`WQ-2750`** | `-0.4950` | `0.4950` | **`0.495`** | `+0.0067` | **Yes** |
| **`WQ-0113`** | `-0.4898` | `0.4898` | **`0.490`** | `+0.0015` | **Yes** |
| **`WQ-0315`** | `-0.4500` | `0.4500` | **`0.450`** | `-0.0384` | No |
| **`WQ-0047`** | `-0.4295` | `0.4295` | **`0.429`** | `-0.0589` | No |
| **`WQ-0015`** | `-0.3912` | `0.3912` | **`0.391`** | `-0.0971` | No |

Notice **`WQ-0015`** has the *lowest* anomaly score (`0.391`, very typical!) yet has a high classifier score (`0.799`) — and **`WQ-0113`** sits above cutoff (`0.490`) despite a *low* classifier score (`0.532`). That proves the two models respond to genuinely different signals.

---

## 5. Why an Anomaly Score Is Not a Contamination Probability
1. **Unsupervised geometry only:** Measures isolation depth relative to `train` — ignores health standards and labels completely.
2. **Benign anomalies exist:** Unusually mineral-rich groundwater or a newly tapped deep borewell looks rare without being unsafe.
3. **Unflagged hazards exist:** Bacterial contamination (*E. coli*), arsenic, fluoride, or lead are **not in the 9 inputs**, so contaminated water can receive a perfectly "normal" score like `0.391`.
4. **No validation ground truth:** Without labelled real-world anomalies, `0.490` cannot be converted into a probability or risk tier.

---

## 6. Plain-Language Judge Explanation
> *"Isolation Forest looks only at the 9 chemistry numbers — zero labels. We negate scikit-learn's score so higher means more unusual, and set the cutoff at the validation 90th percentile (`0.488`). At `0.490`, WQ-0113 sits just above the rarity line, flagging unusual chemistry — not proven contamination."*
