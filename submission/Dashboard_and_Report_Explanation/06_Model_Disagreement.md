# 06 — Classifier and Anomaly Detector Disagreement Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

---

## 1. What the Warning Means
On the Screening Workspace result panel, JalRakshak displays:
> **"Classifier and anomaly detector disagree."**
> *"Classification estimates dataset-label patterns; anomaly detection measures statistical rarity. Disagreement is information — verify the measurements and consider laboratory follow-up."*

### Important Frontend Bug Discovered During Code Audit!
Inspecting `Muse/operations-frontend/index.html:1068-1069`:
```js
const disagreement = cls.flag!==undefined&&an.flag!==undefined ? (cls.flag!==an.flag)
  : (cls.dataset_label!==undefined&&an.flag!==undefined);
```
- The backend (`member4_api.py:94`) returns `classification.dataset_label` (`0` or `1`) — **NOT** `classification.flag`!
- Therefore `cls.flag` is always `undefined`, so the fallback `(cls.dataset_label!==undefined && an.flag!==undefined)` evaluates to **`true` on EVERY complete sample** — even when **both models agree** (`WQ-2750` dual-flagged and `WQ-0315` neither-flagged!).
- **By contrast, the backend is 100% correct** (`member4_api.py:159-160`):
  ```python
  if results["classification"]["status"] == results["anomaly"]["status"] == "ok" and classification_flag != anomaly_flag:
      reasons.append("The models assess different signals: dataset-label association and statistical rarity.")
  ```
  (Logged in `DASHBOARD_IMPROVEMENTS.md` with the exact 1-line fix: `const clsFlag = cls.flag !== undefined ? cls.flag : cls.dataset_label === 0; const disagreement = clsFlag !== an.flag;`.)

---

## 2. Why Disagreement Occurs (Two Fundamentally Different Questions)

| Property | Random Forest Classifier | Isolation Forest Anomaly Detector |
| --- | --- | --- |
| **Question answered** | *"Does this sample resemble historical rows labelled `Potability = 0`?"* | *"Is this 9-feature chemistry combination statistically rare in `train`?"* |
| **Learning type** | **Supervised** (uses `Potability` labels) | **Unsupervised** (zero labels, zero classifier input) |
| **Scaling** | Median-imputed, unscaled | Median-imputed, unscaled |
| **Cutoff source** | Validation `40%` review budget (`0.6553`) | Validation `10%` rarity budget (`0.4884`) |
| **Held-out flag count** | `249 / 656` (`38.0%`) | `71 / 656` (`10.8%`) |

Because the two models answer **different questions** and have **different budgets (`40%` vs `10%`)**, disagreement is expected — **292 of 656 held-out rows (`44.5%`) disagree!**

---

## 3. Held-Out Disagreement Matrix (`n = 656`, Verified From Artifacts)

| Category | Count | Share | Classifier (`>=0.6553`) | Anomaly (`>=0.4884`) | Default Demo Reference Sample |
| --- | ---: | ---: | :---: | :---: | --- |
| **Both flagged (Agreement)** | **`14`** | `2.1%` | **Yes** | **Yes** | **`WQ-2750`** (`cls=0.829`, `ano=0.495`) |
| **Classifier only (Disagreement)** | **`235`** | `35.8%` | **Yes** | No | **`WQ-0047`** (`cls=0.709`, `ano=0.429`) & **`WQ-0015`** (`cls=0.799`, `ano=0.391`, missing `Sulfate`) |
| **Anomaly only (Disagreement)** | **`57`** | `8.7%` | No | **Yes** | **`WQ-0113`** (`cls=0.532`, `ano=0.490`) |
| **Neither flagged (Agreement)** | **`350`** | `53.4%` | No | No | **`WQ-0315`** (`cls=0.229`, `ano=0.450`) |
| **Total** | **`656`** | **`100.0%`** | `249` | `71` | `5` reference samples |

*(Check: `235 + 14 = 249` = RF `TP 183 + FP 66`; `57 + 14 = 71` = `anomaly.json: test_flagged`; `235 + 57 = 292` = `holdout.json: unchanged_disagreement_ids`.)*

---

## 4. Why Disagreement Is Useful & Why Neither Model Is Necessarily Wrong
- **Classifier-only (`WQ-0047`, true label `0`):** Typical chemistry values (not extreme), yet subtle multi-feature interactions resemble historical Class-0 rows. Isolation Forest wasn't "wrong" — `WQ-0047` really *isn't* statistically rare (`0.429`).
- **Anomaly-only (`WQ-0113`, true label `0`):** Unusual combination (`Sulfate 426.5`, `Hardness 252.3`, `Solids 36,478`) caught by Isolation Forest (`0.490`), even though the classifier scored it `0.532` (missed Class 0!). **Here the anomaly detector caught a real Class-0 row the classifier missed.**
- **Dual-flagged (`WQ-2750`, true label `1`):** Looks unusual *and* strongly Class-0 — yet its original dataset label was `1`. Shows why even dual agreement still requires **human laboratory verification**.

---

## 5. Why JalRakshak Does NOT Use a Majority Vote (AND Rule)
- An **AND rule** ("flag only if both agree") would throw away `235 + 57 = 292` warnings and only flag **`14 / 656` (`2.1%`)** of the test set — crippling recall!
- Instead, JalRakshak uses an **OR rule with preserved explanation** (`elif classification_flag or anomaly_flag:`) so operators see *which* signal fired and *why* the two models differ.

---

## 6. What the Operator Should Do Next
1. Check measurement units and sample ID / transcription (rule out entry error).
2. Inspect the top-3 IQR deviations (when anomaly is flagged).
3. Request **confirmatory laboratory testing** covering relevant physical, chemical, and microbiological panels.
4. Use **AI Analyst → `Explain disagreement`** (`mode: "disagreement"`) to attach a grounded briefing comparing both scores against their cutoffs before submitting the report for administrative review.

---

## 7. How the AI Analyst Explains Disagreement
From `Muse/jalrakshak/analyst_api.py:165-171`, the backend computes the exact `relation` deterministically:
- Both flagged → `"Both components flagged this sample."`
- Neither flagged → `"Neither component flagged this sample."`
- Classifier only → `"Only the classifier flagged this sample."`
- Anomaly only → `"Only the anomaly detector flagged this sample."`
Always followed by: *"The classifier compares the sample with dataset labels. Isolation Forest assesses statistical rarity."* Gemini (when configured) can only **select** this pre-verified section ID — it can never invent scores or rewrite the logic.
