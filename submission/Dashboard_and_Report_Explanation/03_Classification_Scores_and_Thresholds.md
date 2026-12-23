# 03 — Classification Scores and Thresholds Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

---

## 1. What Is the "Class-0 Review Score"?

From `Muse/jalrakshak/member2_screening.py:18-19` and `member4_api.py:92-95`:
```python
def class_zero_scores(model, features):
    return model.predict_proba(features)[:, list(model.classes_).index(0)]

def classify(model, meta, frame, sample):
    score = float(model.predict_proba(frame)[0, list(model.classes_).index(0)])
    return {"dataset_label": 0 if score >= meta["threshold"] else 1,
            "score": score, "threshold": meta["threshold"]}
```
- **Model:** `RandomForestClassifier(n_estimators=240, min_samples_leaf=5, random_state=42)` (no class weighting, unscaled inputs after median imputation).
- **Exact nature of the score:** **Uncalibrated Random Forest class-0 probability estimate** — the mean across `240` decision trees of the fraction of training samples in each reached leaf that had `Potability == 0`.
  - It is **NOT** isotonic/Platt calibrated (`CalibratedClassifierCV` is not applied).
  - It is **NOT** a probability that water is unsafe to drink, nor is `1 - score` a probability of safety.
- **Why `"not a probability of safety"`:** The source dataset label `Potability` lacks documented regulatory criteria, microbiological testing, heavy-metal panels, and verified sampling units. A score of `0.83` means *"this measurement row looks similar to training rows labelled 0"*, not *"83% chance of illness"*.

---

## 2. Why Is the Threshold `0.655` (`0.655286688822873`) Instead of `0.50`?

Because **`0.50` ignores operational capacity and class imbalance!**

1. **Class imbalance:** `61.0%` of training rows (`1,198 / 1,965`) are already `Class 0`. With a naive `0.50` cutoff, a classifier flags far more than half the incoming samples, overwhelming a laboratory team.
2. **Validation review budget (`REVIEW_BUDGET = 0.40`):** JalRakshak chooses the threshold on the **655-row validation split** so that **at most 40%** (`int(655 * 0.40) = 262` rows) are flagged for review:
   ```python
   unique, counts = np.unique(scores, return_counts=True)
   flagged = counts[::-1].cumsum()
   eligible = unique[::-1][flagged <= int(len(scores) * REVIEW_BUDGET)]
   ```
   That yields **`threshold = 0.655286688822873`**, flagging `261 / 655 = 39.85%` of validation rows (and `249 / 656 = 37.96%` of held-out test rows).
3. **Rule for predicted label:**
   - If `score >= 0.655286688822873` → **`dataset_label = 0`** (classifier flags for review).
   - If `score < 0.655286688822873` → **`dataset_label = 1`** (classifier does not flag).

---

## 3. Worked Comparison Using the Five Actual Demo Samples

| Sample ID | Class-0 Score (Full) | Displayed (3 dp) | vs. Threshold `0.6553` | Margin (`score - thr`) | Predicted Label | Classifier Flag? | True Dataset `Potability` | Final Screening Outcome |
| --- | ---: | ---: | :---: | ---: | ---: | :---: | ---: | --- |
| **`WQ-0113`** | `0.532407` | **`0.532`** | `< 0.6553` | `-0.1229` | **`1`** | No | `0` *(FN)* | **`review_for_followup`** *(anomaly flagged)* |
| **`WQ-0047`** | `0.709366` | **`0.709`** | `>= 0.6553` | `+0.0541` | **`0`** | **Yes** | `0` *(TP)* | **`review_for_followup`** *(classifier flagged)* |
| **`WQ-2750`** | `0.828887` | **`0.829`** | `>= 0.6553` | `+0.1736` | **`0`** | **Yes** | `1` *(FP)* | **`review_for_followup`** *(both flagged)* |
| **`WQ-0015`** | `0.798752` | **`0.799`** | `>= 0.6553` | `+0.1435` | **`0`** | **Yes** | `0` *(TP)* | **`verify_measurements`** *(missing `Sulfate`!)* |
| **`WQ-0315`** | `0.228635` | **`0.229`** | `< 0.6553` | `-0.4267` | **`1`** | No | `1` *(TN)* | **`no_model_flag`** *(neither flagged)* |

### Key Takeaways From These Five Examples
- **`0.532` (`WQ-0113`)** is *below* `0.655`, yet still gets `review_for_followup` because **Isolation Forest independently flagged it** (`0.490 >= 0.488`).
- **`0.799` (`WQ-0015`)** is strongly *above* `0.655`, yet gets `verify_measurements` (not `review_for_followup`) because **`Sulfate` is missing**, forcing data-quality verification first (`member4_api.py:173-175`).
- **`0.829` (`WQ-2750`)** is the *highest* score among the five samples, yet its original dataset label was `1` (*potable*) — concrete proof that **a high score is not guaranteed non-potability**.
- **`0.229` (`WQ-0315`)** is far below `0.655` and not anomalous — yet JalRakshak still displays `"No model flag — not certified safe"`.

---

## 4. Why Classification Alone Does Not Determine the Final Outcome
In `Muse/jalrakshak/member4_api.py`, the final outcome (`summary.priority`) depends on **three independent checks in strict order**:
1. Data quality flags (missing supported field, value outside training range, or unavailable model component).
2. Either supervised classification (`score >= 0.6553`) **OR** unsupervised anomaly detection (`score >= 0.4884`).
3. If neither triggers and no data-quality flags exist → `no_model_flag`.

A high classification score never overrides a missing measurement, and a low classification score never suppresses an anomaly flag!

---

## 5. Plain-Language Judge Explanation
> *"Instead of using a blind 0.50 cutoff, we calibrate our Random Forest threshold on the validation set to match a 40% laboratory review budget (`0.655`). The score measures similarity to historical Class-0 rows — not a probability of contamination or safety. If a sample scores 0.532, the classifier does not flag it, but our independent anomaly detector or missing-data checks can still route it for review."*
