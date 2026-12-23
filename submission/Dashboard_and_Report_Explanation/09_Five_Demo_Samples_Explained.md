# 09 — Results & Samples Table and All Five Default Demo Samples Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

---

## 1. Results & Samples Table Columns (`operations-frontend/index.html:1032-1055`)

| Column Header | Meaning | Backend JSON Field |
| --- | --- | --- |
| **Sample** | Sample identifier supplied on submission (or internal DB row ID if blank) | `s.sample_id \|\| s.id` |
| **Outcome** | Final triage status tag (`Review For Followup`, `Verify Measurements`, `No Model Flag`) | `result.summary.priority` |
| **Class-0 score** | Uncalibrated RF probability estimate for dataset label `0` (rounded 3 dp) | `result.classification.score` |
| **Anomaly** | `Flagged` if `-score_samples >= 0.48837`, else `Not flagged` | `result.anomaly.flag` |
| **Profile** | Assigned K-Means water profile label (`k=2`) | `result.cluster.label` |
| **Screened** | UTC/local formatted timestamp when the sample was persisted to SQLite | `s.created` |

---

## 2. Why These Exact Five Reference Samples Were Selected

From `Muse/jalrakshak/public_app.py:55-84` (`load_demo_seed_rows()`):
1. **`WQ-0047` & `WQ-0113`** — loaded from `Muse/evaluation/demo_samples.csv` (full floating-point precision). These are the two canonical **Phase 2 / Phase 3 held-out disagreement examples** verified by `phase3_finalize.py:67-68`.
2. **`WQ-2750`, `WQ-0015`, & `WQ-0315`** — loaded from `Muse/frontend/evaluation_snapshot.json` (`samples` list, stored at 3 dp). Together with the first two, they showcase **every possible triage outcome and disagreement mode** inside the Default Demo Job (`demo-default-water-screening`):
   - **Dual flagged** (`WQ-2750`)
   - **Classifier only** (`WQ-0047`)
   - **Anomaly only** (`WQ-0113`)
   - **Missing supported field** (`WQ-0015` — missing `Sulfate`)
   - **Below both cutoffs** (`WQ-0315`)

*(All five rows originate from the held-out **test** split of `data/cleaned.csv` — verified against `load_partitions()`.)*

---

## 3. Master Comparison Table (All Five Demo Samples)

| Sample ID | Split | True `Potability` | Missing | Obs pH | Est pH | Residual (2 dp) | Class-0 Score | Pred Label | Ano Score | Ano Flag | Cluster Profile | Final Outcome |
| --- | :---: | :---: | :---: | ---: | ---: | ---: | ---: | :---: | ---: | :---: | --- | --- |
| **`WQ-0047`** | `test` | `0` | None | `6.95` | `7.46` | `-0.50` *(exact `-0.502`)* | **`0.709`** | `0` | `0.429` | No | Lower dissolved solids (`1`) | **`review_for_followup`** |
| **`WQ-0113`** | `test` | `0` | None | `7.73` | `6.95` | **`0.77`** *(exact `0.772`)* | **`0.532`** | `1` | **`0.490`** | **Yes** | Lower dissolved solids (`1`) | **`review_for_followup`** |
| **`WQ-2750`** | `test` | `1` | None | `5.91` | `6.97` | `-1.06` | **`0.829`** | `0` | **`0.495`** | **Yes** | Higher dissolved solids (`0`) | **`review_for_followup`** |
| **`WQ-0015`** | `test` | `0` | **`Sulfate`** | `7.50` | `7.00` | `+0.50` | **`0.799`** | `0` | `0.391` | No | Higher dissolved solids (`0`) | **`verify_measurements`** |
| **`WQ-0315`** | `test` | `1` | None | `7.29` | `6.73` | `+0.56` | **`0.229`** | `1` | `0.450` | No | Higher dissolved solids (`0`) | **`no_model_flag`** |

---

## 4. Individual Sample Walkthroughs

### Sample 1: `WQ-0047` — Classifier-Only Disagreement
- **Measurements:** `ph=6.954`, `Hardness=209.638`, `Solids=10575.186`, `Chloramines=4.463`, `Sulfate=315.607`, `Conductivity=391.184`, `Organic_carbon=13.285`, `Trihalomethanes=87.391`, `Turbidity=3.196`
- **Outputs:** Ridge `7.456` (residual `-0.502`); RF `0.7094 >= 0.6553` → label `0`; IF `0.4295 < 0.4884` → not flagged; Cluster `1` (*Lower dissolved solids*).
- **Outcome & exact reason:** `review_for_followup` — complete inputs, classifier crossed its review cutoff while anomaly detector stayed quiet.
- **Follow-up:** Verify inputs and prioritize for confirmatory laboratory testing.
- **Judge pitch:** *"WQ-0047 looks normal individually, so Isolation Forest stays quiet, yet the classifier flags it at 0.709 — and its actual dataset label really is 0."*

### Sample 2: `WQ-0113` — Anomaly-Only Disagreement (Primary Example)
- **Measurements:** `ph=7.725`, `Hardness=252.265`, `Solids=36477.738`, `Chloramines=8.387`, `Sulfate=426.544`, `Conductivity=339.411`, `Organic_carbon=17.486`, `Trihalomethanes=60.484`, `Turbidity=3.725`
- **Outputs:** Ridge `6.953` (residual `+0.772` → displays `0.77`); RF `0.5324 < 0.6553` → label `1`; IF **`0.4898 >= 0.4884` → flagged** (top IQRs: `Sulfate +1.76`, `Hardness +1.37`, `Solids +1.34`); Cluster `1` (*Lower dissolved solids*).
- **Outcome & exact reason:** `review_for_followup` — complete inputs, anomaly detector flagged rare multivariate chemistry despite classifier missing it.
- **Follow-up:** Check Sulfate/Hardness/Solids units and send for confirmatory laboratory testing.
- **Judge pitch:** *"Our hero disagreement case: the classifier missed WQ-0113 at 0.532, yet our independent anomaly detector caught it at 0.490 — proving two independent signals beat one."*

### Sample 3: `WQ-2750` — Dual-Flagged Agreement (False Positive Warning!)
- **Measurements:** `ph=5.913`, `Hardness=184.393`, `Solids=40847.76`, `Chloramines=7.042`, `Sulfate=331.96`, `Conductivity=563.41`, `Organic_carbon=21.917`, `Trihalomethanes=58.839`, `Turbidity=3.9`
- **Outputs:** Ridge `6.975` (residual `-1.062`); RF **`0.8289 >= 0.6553` → label `0`**; IF **`0.4950 >= 0.4884` → flagged** (top IQRs: `Organic_carbon +1.80`, `Solids +1.71`, `Conductivity +1.17`); Cluster `0` (*Higher dissolved solids*).
- **Outcome & exact reason:** `review_for_followup` — both models independently flagged this sample.
- **Important nuance:** Original dataset `Potability` is **`1`**! High agreement still does not guarantee non-potability — lab testing decides.
- **Judge pitch:** *"Both models agree on WQ-2750 — acidic pH 5.91, very high solids and organic carbon — yet its CSV label was 1. That's why we never automate condemnation without lab tests."*

### Sample 4: `WQ-0015` — Missing Measurement (`verify_measurements`)
- **Measurements:** `ph=7.496`, `Hardness=205.345`, `Solids=28388.005`, `Chloramines=5.073`, **`Sulfate=null`**, `Conductivity=444.645`, `Organic_carbon=13.228`, `Trihalomethanes=70.3`, `Turbidity=4.777`
- **Outputs:** Ridge `6.998` (residual `+0.498`); RF **`0.7988 >= 0.6553` → label `0`**; IF `0.3912 < 0.4884` → not flagged; Cluster `0` (*Higher dissolved solids*).
- **Outcome & exact reason:** **`verify_measurements`** — missing `Sulfate` adds a `data_quality_flag` (`training median 333.07 mg/L` applied), which **short-circuits ahead of** `review_for_followup`.
- **Follow-up:** Obtain or enter the actual Sulfate measurement and re-screen; also note the high `0.799` classifier score.
- **Judge pitch:** *"WQ-0015 tests graceful missing-value handling: models impute Sulfate's median so we still get outputs, but data quality always wins and prompts the operator to verify first."*

### Sample 5: `WQ-0315` — Neither Model Flagged (`no_model_flag`)
- **Measurements:** `ph=7.292`, `Hardness=174.48`, `Solids=33991.652`, `Chloramines=9.512`, `Sulfate=259.165`, `Conductivity=435.108`, `Organic_carbon=16.294`, `Trihalomethanes=81.69`, `Turbidity=4.467`
- **Outputs:** Ridge `6.732` (residual `+0.560`); RF `0.2286 < 0.6553` → label `1`; IF `0.4500 < 0.4884` → not flagged; Cluster `0` (*Higher dissolved solids*).
- **Outcome & exact reason:** **`no_model_flag`** — complete, in-range, neither threshold crossed.
- **Follow-up:** Routine monitoring; still **not certified safe** (no microbial or heavy-metal testing).
- **Judge pitch:** *"WQ-0315 is our calm baseline with no flags — yet our UI still explicitly prints 'not certified safe' because nine basic chemistry readings can never replace microbiological lab testing."*
