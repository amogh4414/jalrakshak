# Project JalRakshak — Strategy

## Executive decision

Do not build another “safe / unsafe” water predictor. Build **JalRakshak as a lab-triage copilot**: it helps a local administration decide which water samples should receive confirmatory laboratory testing first.

For one sample or a batch CSV, it produces:

1. A capacity-aware P1/P2/P3 lab queue.
2. Four evidence lenses: regression consistency, potability-risk classification, anomaly detection and water-profile clustering.
3. A disagreement explanation instead of one hidden label.
4. Data-quality and reference-range gates for missing, impossible, out-of-range or unit-suspicious values.
5. An auditable screening summary stating that output is not official drinking-water certification.

This matches the scenario: complaints across communities, difficult-to-interpret records and limited laboratory capacity.

## Critical dataset finding

The Kaggle dataset contains 3,276 samples, nine physicochemical inputs and a binary Potability label; Kaggle lists it as CC0 Public Domain: https://www.kaggle.com/datasets/adityakadiwal/water-potability

Published summaries report 1,278 potable (39.01%) and 1,998 non-potable (60.99%) samples; missing pH 491, sulfate 781 and trihalomethanes 162; mean Solids/TDS about 22,014 ppm; and absolute feature-label Pearson correlations below 0.10.

India’s IS 10500:2012 acceptable/permissible limits include pH 6.5–8.5 with no relaxation, turbidity 1/5 NTU and TDS 500/2,000 mg/L: https://www.pib.gov.in/PressReleasePage.aspx?PRID=1807834&lang=2&reg=48

Interpretation: treat Kaggle as an educational screening dataset, not representative proof that water is drinkable. It has no microbiological result such as E. coli, and its TDS distribution is incompatible with ordinary drinking-water interpretation if ppm is taken literally.

Judge-winning sentence: “We found that the label and several distributions do not align cleanly with drinking-water reference ranges, so we designed JalRakshak for prioritisation and data-quality screening, not potability certification.”

Published conventional-model results on this dataset are commonly in the high-60% to low-70% accuracy range. A stacked-model study reported 70.63% for Extra Trees and 69.53% accuracy / 77.62% AUC for its stack: https://pubmed.ncbi.nlm.nih.gov/40048059/

Investigate any internal result above roughly 85% for leakage, duplicates, preprocessing before splitting, SMOTE before splitting or test-set tuning.

## User and gap

Primary user: a local administration or water-quality officer reviewing samples from multiple communities with limited confirmatory lab capacity.

Under Jal Jeevan Mission, monitoring uses laboratories and community field testing kits, reported through WQMIS. A Government of India release reported 2,118 testing laboratories and, up to 30 January 2024, more than 60.93 lakh lab-tested and 99.99 lakh field-kit-tested samples during 2023–24: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2002710&reg=48&lang=2

Existing categories:

- KETOS/Hach: automated monitoring and instruments; hardware/deployment focused.
- Aquasight/Pani: utility and treatment-plant operations; SCADA/process focused.
- Klir/120Water: compliance sampling and reporting.
- JJM WQMIS: official reporting and confirmatory workflow.
- Generic Kaggle demos: classifier plus safe/unsafe overclaim.

Landscape orientation: https://aecaiindex.com/guides/ai-for-water-treatment-plants/

Defensible niche: a low-cost, explainable software layer between existing records/field screening and confirmatory laboratories. It complements hardware and official systems; it does not replace them.

## Product specification

### Batch Lab Queue — hero screen

- Upload CSV with nine measurements; optional sample_id, location and collection_date metadata.
- Validate schema, declared units, missingness and impossible values.
- Rank by Triage Priority Score.
- Officer sets lab capacity; the top K samples become the immediate queue.
- Show tier, reasons, anomaly, profile and data-quality flags.
- Export ranked queue CSV.

### Single-Sample Screening

Show risk probability, anomaly percentile, nearest profile/novelty, regression estimate versus measured value, reference-range check, plain-language reasons and next action.

### Evidence and Model Card

Show dataset/licence, split, metrics, confusion matrix, calibration, cluster quality, limitations and the non-certification notice.

## Triage Priority Score

Initial transparent formula, with components scaled 0–1:

Priority = 0.45 classifier risk + 0.25 anomaly percentile + 0.15 profile-novelty percentile + 0.15 regression-inconsistency percentile

Weights are operational assumptions, not scientific constants. Compare classifier-only versus composite ranking on held-out data using Precision@K and capture of non-potable samples in the top 10%, 20% and 30%. Adjust only on validation data.

Data-quality failures are gates: impossible pH or missing critical fields means “Verify measurement before ranking.” Reference-range exceedances stay separate in the demo; include them in scoring only in a future field mode after units, source and standard are confirmed.

## Disagreement engine

- High risk + high anomaly: risky and unusual; P1 confirmatory test.
- High risk + low anomaly: common risky profile; prioritise by queue rank.
- Low risk + high anomaly: label-like but unusual; verify measurement, then lab-test if confirmed.
- Low risk + low anomaly: routine monitoring; never call it certified safe.
