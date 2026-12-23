# 05 — Final Screening Decision Logic Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

This guide documents the **exact server-side decision rules** in `Muse/jalrakshak/member4_api.py:57-83, 127-184` (`validate()` and `screen()`), with zero guesswork.

---

## 1. Input Validation Gate (`validate()`, `member4_api.py:57-83`)
Before any model runs, malformed requests are rejected with **HTTP `422`**:
- Must be a JSON object containing only the 9 canonical `FEATURES` + optional string `sample_id`.
- Every provided measurement must be a finite numeric `int` or `float`, **`>= 0`**, and **`ph <= 14`**.
- **Missing-value rule:** Only `NULLABLE = {"ph", "Sulfate", "Trihalomethanes"}` (`schema.py:6`) may be `null`, and **at most one** of those three may be blank per sample. Two or more blanks (or any blank in the other 6 required parameters) → **HTTP `422`**.
- Booleans (`true`/`false`), strings, `NaN`, `Infinity`, negative values, or `ph > 14` → **HTTP `422`**.

---

## 2. Three Final Outcome Categories (`summary.priority`)

Exact source code (`Muse/jalrakshak/member4_api.py:173-181`):
```python
ready = sum(result["status"] == "ok" for result in results.values())
if not ready:
    raise HTTPException(503, "No screening component could return a result.")
if ready < len(results):
    flags.append("Some analytical components are unavailable.")
if flags:
    priority = "verify_measurements"
    action = "Verify measurements and review available signals."
elif classification_flag or anomaly_flag:
    priority = "review_for_followup"
    action = "Review flagged signals for possible laboratory follow-up."
else:
    priority = "no_model_flag"
    action = "No model flag in this screen."
```

| Backend `summary.priority` | UI Heading (`operations-frontend/index.html:1065-1067`) | Trigger Condition (Strict Order) |
| --- | --- | --- |
| **`verify_measurements`** | `"Verify measurements first"` | **Priority 1:** `len(data_quality_flags) > 0` |
| **`review_for_followup`** | `"Review for laboratory follow-up"` | **Priority 2:** `data_quality_flags == []` AND (`classification_flag` OR `anomaly_flag`) |
| **`no_model_flag`** | `"No model flag — not certified safe"` | **Priority 3:** `data_quality_flags == []` AND neither model flagged |
| *(HTTP `503`)* | Error banner | All 4 model components unavailable (`ready == 0`) |

### What Populates `data_quality_flags`? (`member4_api.py:149-152, 171-172`)
1. **Missing supported field (`ph`, `Sulfate`, or `Trihalomethanes` is `null`):**
   `"{key} is missing; models that use it apply their training median."`
2. **Value outside `meta["training_ranges"]` (`[min, max]` observed on `train`):**
   `"{key} is outside the observed training range. Verify its value and units."`
3. **Partial model failure (`ready < 4`):**
   `"Some analytical components are unavailable."`

---

## 3. Decision Tree (Exact Code Precedence)

```mermaid
flowchart TD
    A["Incoming sample JSON"] --> B{"Valid schema, >=0, ph<=14,\n<=1 blank in {ph,Sulfate,THM}?"}
    B -- No --> E422["HTTP 422 Validation Error\n(rejected before inference)"]
    B -- Yes --> C["Run 4 independent models\n(regression, classification, anomaly, cluster)"]
    C --> D{"ready == 0?"}
    D -- Yes --> E503["HTTP 503 Unavailable"]
    D -- No --> F{"Any data_quality_flags?\n(1) missing field\n(2) outside train min/max\n(3) ready < 4"}
    F -- Yes --> P1["verify_measurements\n'Verify measurements first'"]
    F -- No --> G{"classification.dataset_label == 0\nOR anomaly.flag == True?"}
    G -- Yes --> P2["review_for_followup\n'Review for laboratory follow-up'"]
    G -- No --> P3["no_model_flag\n'No model flag — not certified safe'"]
```

---

## 4. Complete Truth Table

| Invalid / >1 Blank? | Any `data_quality_flags`? | Classifier Flag (`cls >= 0.6553`) | Anomaly Flag (`ano >= 0.4884`) | Outcome / HTTP Status | Disagreement? | Demo Example |
| :---: | :---: | :---: | :---: | --- | :---: | --- |
| **Yes** | — | — | — | **HTTP `422`** | — | — |
| No | **Yes** | Any | Any | **`verify_measurements`** | Possible (still noted in `reasons`) | **`WQ-0015`** (`Sulfate` missing, `cls=0.799`) |
| No | No | **Yes** | **Yes** | **`review_for_followup`** | No (dual agreement) | **`WQ-2750`** (`cls=0.829`, `ano=0.495`) |
| No | No | **Yes** | No | **`review_for_followup`** | **Yes** (classifier only) | **`WQ-0047`** (`cls=0.709`, `ano=0.429`) |
| No | No | No | **Yes** | **`review_for_followup`** | **Yes** (anomaly only) | **`WQ-0113`** (`cls=0.532`, `ano=0.490`) |
| No | No | No | No | **`no_model_flag`** | No (neither flagged) | **`WQ-0315`** (`cls=0.229`, `ano=0.450`) |

---

## 5. Exact Answer: Why Does `WQ-0015` (`0.799`) Get `Verify measurements` While `WQ-0113` (`0.532`) Gets `Review for laboratory follow-up`?

Compare both samples side-by-side against `member4_api.py:173-179`:

| Check | `WQ-0015` (Score `0.799`) | `WQ-0113` (Score `0.532`) |
| --- | --- | --- |
| Missing supported field? | **YES — `Sulfate` is `null`!** | No (all 9 observed) |
| Outside training range? | No | No |
| Components ready? | `4 / 4` | `4 / 4` |
| `data_quality_flags` non-empty? | **TRUE** → **short-circuits at `if flags:`** | **FALSE** → proceeds to `elif` |
| Classifier flag (`>= 0.6553`) | True (`0.7988`) | False (`0.5324`) |
| Anomaly flag (`>= 0.4884`) | False (`0.3912`) | True (`0.4898`) |
| **Resulting `priority`** | **`verify_measurements`** | **`review_for_followup`** |

*Note:* `WQ-0015`'s high classifier score is **not discarded** — `summary.reasons` still states `"Classifier reached its review threshold for dataset label 0."` The system simply tells the operator to **verify/obtain the missing `Sulfate` measurement first** because models imputed its training median (`333.07 mg/L`).

---

## 6. Plain-Language Judge Explanation
> *"Data quality always comes first. If a measurement is missing, out of range, or a model is offline, we return `Verify measurements first` even when a score is high — like WQ-0015 at 0.799 with missing Sulfate. When all 9 readings are valid and complete, either the classifier or the anomaly detector can trigger `Review for laboratory follow-up` — like WQ-0113 at 0.532 because Isolation Forest flagged rarity at 0.490. And even when neither flags, we explicitly label it `not certified safe`."*
