# Project JalRakshak — Research and Competitive Brief

## Concise problem overview

A local administration has complaints about changing water quality across several communities. It has physical/chemical measurements, but records are difficult to interpret quickly and confirmatory laboratory capacity must be prioritised.

The operational problem is therefore not simply “predict potable or not”. It is:

> Which samples should be verified or sent for confirmatory laboratory testing first, and what evidence supports that order?

JalRakshak should be positioned as a screening and lab-triage copilot. It must not certify drinking water.

## Evidence-backed context and social impact

- WHO/UNICEF JMP estimated that 2.1 billion people still lacked safely managed drinking water in 2024; safely managed means on premises, available when needed and free from faecal and priority chemical contamination. Source: https://data.unicef.org/resources/jmp-report-2025/
- In India, Jal Jeevan Mission uses field testing kits for community screening and laboratories for confirmation, reported through WQMIS. A parliamentary answer reported 2,847 water-quality testing laboratories and 82.68 lakh rural drinking-water samples tested in labs during 2024–25. Source: https://sansad.in/getFile/annex/269/AU893_skO6zM.pdf?source=pqars
- The same official workflow states that adverse field-kit results require samples to be sent to the nearest drinking-water laboratory for confirmation using standard methods. Source: https://sansad.in/getFile/annex/270/AU2647_OOpI3I.pdf?source=pqars

### Defensible impact hypothesis

If validated on representative local data, JalRakshak could help officers allocate scarce confirmatory tests to samples with the strongest combined risk, unusualness and measurement-inconsistency signals. It could also reduce false confidence by separating “routine screening”, “verify measurement” and “priority lab confirmation”.

Do not claim lives saved, disease reduced, money saved or faster turnaround until measured prospectively. Future impact metrics: time from sample receipt to lab decision, proportion of confirmed adverse results captured in the top-K queue, queue burden per confirmed adverse result, and performance/missingness by source or community to check inequitable deprioritisation.

## Competitive comparison

| Solution | What it does well | Limitation for this scenario | JalRakshak position |
|---|---|---|---|
| KETOS SHIELD | Automated on-site testing of 30+ parameters, alerts and cloud analytics. https://ketos.co/shield | Hardware/service deployment; not a lightweight layer for existing community records | Software-only triage of existing measurements; complements automated monitoring |
| Hach WIMS / instruments | Central water data, reporting, alerts, SCADA/LIMS/lab integration. https://www.hach.com/digital-solutions/wims | Utility data-management ecosystem; implementation and integration burden | Narrow, explainable queue for a local screening workflow |
| Aquasight | Utility AI for distribution, treatment, assets, anomalies and water-quality prediction. https://www.aquasight.io/solutions | Broad utility platform requiring operational data/integrations | Focused four-model evidence fusion for sample prioritisation |
| Klir | Sampling, permits, limits, compliance reporting and alerts. https://www.klir.com/klir-for-drinking-water | Compliance administration, especially regulated utility workflows | Pre-lab prioritisation and disagreement explanation, not permit management |
| JJM FTK + labs + WQMIS | Official community screening, confirmatory labs and reporting at national scale | Reporting/screening workflow does not itself provide an ML-ranked queue across ambiguous records | Decision-support layer before confirmation; must not replace official workflow |
| Generic Kaggle classifier | Fast potability prediction demo | Safe/unsafe overclaim; no queue, calibration, anomaly/cluster context or data-quality gate | Capacity-aware, auditable screening with limitations |

Competitor claims above are vendor/official descriptions, not independent performance benchmarks.

## Three meaningful USPs achievable in six hours

### 1. Capacity-aware lab queue

The officer enters how many samples can be confirmed today. JalRakshak ranks the batch and marks the top K for immediate follow-up. Evaluate with Precision@K and capture of non-potable samples in the top 10%, 20% and 30% of held-out data.

### 2. Disagreement and data-quality gate

Classifier, anomaly detector, cluster novelty and regression residual are shown separately. Low risk + high anomaly means “verify measurement”; high risk + high anomaly means “priority confirmation”. Missing, impossible or unit-suspicious values are flagged before interpretation.

### 3. Honest evidence fusion

A transparent priority formula, model card, calibration/ranking metrics and reference-range panel are shown separately from ML risk. The system explains uncertainty instead of hiding it behind “safe”.

## Credible datasets: use and limits

| Dataset/source | Best use | Why not primary here |
|---|---|---|
| Kaggle Water Potability, CC0, 3,276 rows. https://www.kaggle.com/datasets/adityakadiwal/water-potability | Primary hackathon dataset; matches regression, classification, anomaly and clustering | Label provenance and representativeness are weak; no microbiology, place or time |
| UCI Water Quality Prediction. https://archive.ics.uci.edu/dataset/733/water+quality+prediction | Future pH forecasting research; daily multi-site Georgia data | Different task/schema; not a potability-label substitute |
| India National Water Data Portal datasets. https://nwdp.nwic.gov.in/dataset/?organization=cwc | Future Indian external validation with agency water-quality records | Harmonising parameters, units, locations and labels exceeds six hours |
| CPCB NWMP data, linked from official answer. https://sansad.in/getFile/lsapps/loksabhaquestions/annex/187/AU1449_UXOWP2.pdf?source=lsapps | Ambient river/lake/groundwater monitoring context | Ambient criteria and parameters differ from drinking-water potability |
| Water Quality Portal via USGS dataRetrieval. https://code.usgs.gov/water/dataRetrieval | Future external validation/API design | Mostly US agency data; domain and label mismatch |

Verify licence, units, target definition and sampling provenance before using any dataset beyond Kaggle.
