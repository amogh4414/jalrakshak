# JalRakshak — Presentation and Judge Q&A

## 30-second elevator pitch

“Local administrations may receive water-quality records from many communities but cannot send every sample for immediate confirmatory testing. JalRakshak ranks samples for laboratory follow-up using four evidence lenses: potability-risk classification, anomaly detection, water-profile clustering and regression consistency. It explains disagreements, flags questionable measurements and produces a capacity-aware lab queue. It does not certify drinking water; it helps officers decide where confirmatory testing matters first.”

## Seven-slide structure

1. Operational problem: many samples, limited lab capacity.
2. Dataset discovery: missingness, class balance, weak correlations, reference-range mismatch.
3. Workflow: records, quality gate, four models, ranked queue, lab confirmation.
4. Individual ML evidence: regression, classification/anomaly and clustering metrics.
5. Live demo: batch queue, capacity change and disagreement case.
6. Evaluation and limitations: Precision@K/capture, calibration, no microbiology, not certification.
7. Impact and next steps: prospective field validation with accredited lab outcomes and official workflow integration.

## Three-minute demo

- 0:00–0:25 Set decision: officer has 30 samples, lab capacity for 10 today; which 10 go first?
- 0:25–0:55 Upload batch; show validation flags and ranked queue.
- 0:55–1:25 Change lab capacity; P1 queue updates.
- 1:25–2:05 Open disagreement case: low classifier risk but high anomaly; explain verify-measurement action.
- 2:05–2:35 Open P1 case: risk, anomaly, profile, regression residual and reasons.
- 2:35–3:00 Export queue; show metrics/model card and limitation notice.

Select demo cases from held-out rows after training. Do not invent sample values. If location labels are added, mark them as demo metadata not used by models.

## Evaluation story

Generic project: Random Forest form declaring safe/unsafe.

JalRakshak: decision support for scarce lab capacity, with composite triage, disagreement explanation, data-quality gate, calibration/ranking metrics and explicit limitations.

Evidence to show: leakage-free split, MAE/RMSE/R2 with baseline, PR-AUC and confusion matrix, silhouette/stability, Precision@K and non-potable capture in top queue fractions.

## Likely questions

1. Why not classify safe versus unsafe? The label is not regulatory certification; the operational need is prioritisation.
2. Why is accuracy not above 90%? Weak feature-label relationships and published results around high-60s/low-70s; we prioritised leakage-free ranking, recall and calibration.
3. What does anomaly mean? Unusual multivariate profile; possible novelty or measurement error, not proof of contamination.
4. Why can classifier and anomaly disagree? Classification learns label patterns; anomaly learns typicality.
5. Why regression if R2 is low? It checks internal measurement consistency; large residuals trigger verification. We disclose baseline performance.
6. How was regression target chosen? Predeclared tournament using validation MAE improvement, missingness and interpretability.
7. How was cluster count chosen? Silhouette, inertia, sizes, seed stability and profile interpretability.
8. Can a cluster be safe? No; clusters describe profiles. Safety needs standards and confirmatory testing including microbiology.
9. How was leakage prevented? Split first; preprocessing/resampling inside training pipelines; validation for choices; test reserved for final reporting.
10. Why triage weights? Transparent operational assumptions, ablated against classifier-only ranking and recalibrated with field outcomes.
11. What if units are wrong? Quality gate flags implausible values; reference scoring requires confirmed units/source.
12. Real deployment? Decision-support over existing records, prospective validation against accredited labs, then official workflow integration. It does not replace field kits, labs or standards.

## Sources and future data

- Kaggle Water Potability, CC0: https://www.kaggle.com/datasets/adityakadiwal/water-potability
- IS 10500 summary: https://www.pib.gov.in/PressReleasePage.aspx?PRID=1807834&lang=2&reg=48
- WHO drinking-water quality acceptability chapter: https://www.who.int/docs/default-source/wash-documents/water-safety-and-quality/dwq-guidelines-4/gdwq4-with-add1-chap10.pdf
- India NWMP data on data.gov.in for future external validation; parameters/years/labels differ, so do not merge casually: https://www.data.gov.in/keywords/Conductivity
- UCI: no directly matching nine-feature potability dataset was verified in this research pass. Verify target, licence and schema before using any UCI substitute.
- Future integration: WQMIS-style official workflow would require institutional access and approval; do not promise live government integration.

## Closing line

“JalRakshak tells the officer which samples deserve scarce laboratory confirmation first — and shows its evidence.”
