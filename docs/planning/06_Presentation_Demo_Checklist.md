# JalRakshak — Presentation, Two-Minute Demo and Checklist

## Short presentation structure

1. **Decision problem:** many community samples, limited confirmatory lab capacity.
2. **Dataset discovery:** class balance, missingness, weak signal and reference-range mismatch; therefore screening, not certification.
3. **Solution:** quality gate plus regression, classification, anomaly and clustering evidence fused into a capacity-aware queue.
4. **Technical evidence:** individual metrics, calibration, cluster quality and Precision@K ablation.
5. **Live demo:** batch queue, capacity change, disagreement case and export.
6. **Limitations and next validation:** no microbiology, domain shift, prospective testing against accredited lab outcomes.

## Two-minute live demonstration script

**0:00–0:20 — Frame the decision**

“An officer has a batch of community water samples but limited confirmatory lab capacity today. JalRakshak does not declare water safe. It ranks which samples should be verified or lab-tested first and shows why.”

**0:20–0:45 — Upload and validate**

Upload the held-out demo CSV. Point out schema checks, missing/impossible values and the separate verify-measurement queue.

**0:45–1:10 — Capacity-aware queue**

Set lab capacity to the demo value. Show P1 samples updating and explain the transparent priority components. Mention Precision@K/capture from held-out evaluation, using only the team’s measured result.

**1:10–1:35 — Disagreement case**

Open a low-classifier-risk but high-anomaly sample: “The label model is not alarmed, but the profile is unusual. JalRakshak recommends verifying the measurement rather than ignoring it or calling it contaminated.”

**1:35–1:50 — P1 evidence**

Open a P1 sample and show risk, anomaly, profile, regression residual and reasons in one summary.

**1:50–2:00 — Close responsibly**

Export the queue. Show the limitation notice: “Screening indicator only; microbial safety is not assessed and official confirmation is required.”

Demo data must come from held-out rows. Do not invent values or metrics. Location labels, if used, are demo metadata and not model inputs.

## Likely judges’ questions and defensible answers

1. **Why not safe/unsafe?** The label is not certification and the operational need is prioritisation under limited lab capacity.
2. **Why is accuracy modest?** Weak feature-label signal; published conventional results are around the high-60s/low-70s. We report ranking, recall, PR-AUC and calibration rather than inflating accuracy.
3. **Why these triage weights?** Transparent starting assumptions, tested by classifier-only versus composite Precision@K/capture and adjustable after field validation.
4. **What is an anomaly?** An unusual multivariate profile; possible novelty or measurement error, not proof of contamination.
5. **Why can models disagree?** Classification learns label patterns; anomaly learns typicality; clustering describes profiles; regression checks internal consistency.
6. **Why regression if R2 is low?** It is a consistency signal compared with a mean baseline, not a replacement measurement.
7. **How was cluster count chosen?** Silhouette, inertia, sizes, seed stability and interpretable centroid profiles.
8. **Can a cluster be safe?** No. Clusters are descriptive; safety needs standards and confirmatory testing including microbiology.
9. **How was leakage prevented?** Split first; imputation/scaling/resampling inside training pipelines; validation for choices; test reserved for final reporting.
10. **What if units are wrong?** Quality gate flags implausible values; reference checks require confirmed units/source.
11. **How is this different from KETOS/Klir/Aquasight?** Those focus on instruments, compliance or utility operations. JalRakshak is a lightweight triage layer for existing records.
12. **What is the social impact?** A hypothesis: better allocation of confirmatory testing and fewer false assurances. It requires prospective validation; we do not claim health or cost outcomes yet.

## Mandatory deliverables checklist

### Team

- [ ] Cleaned data
- [ ] Individual notebooks/scripts for all four members
- [ ] Saved models/artifacts
- [ ] Evaluation outputs
- [ ] Integrated dashboard/application
- [ ] Short explanation of screening limitations

### Member 1 — Regression

- [ ] At least two regressors compared
- [ ] MAE, RMSE and R2 reported
- [ ] Baseline and target-selection rationale included

### Member 2 — Classification and anomaly

- [ ] Classification metrics and confusion matrix
- [ ] Separate anomaly-detection method/results
- [ ] Explanation of classification/anomaly disagreement

### Member 3 — Clustering

- [ ] K-Means or DBSCAN on scaled attributes
- [ ] Appropriate cluster evaluation metric
- [ ] Parameter-pattern description for each group
- [ ] No cluster labelled unsafe without defensible standard

### Member 4 — Integrated application

- [ ] Loads all three analytical components
- [ ] Accepts a water sample
- [ ] Displays regression estimate, classification output and anomaly flag
- [ ] Concise screening summary
- [ ] Input validation and graceful errors
- [ ] Clear limitation/non-certification notice

### Common technical evidence

- [ ] EDA with meaningful observations
- [ ] Missing values, outliers and scaling handled/documented
- [ ] Suitable train/validation/test strategy
- [ ] Algorithms compared, not selected by accuracy alone
- [ ] Task-appropriate metrics
- [ ] Unseen-data evaluation, leakage risks, assumptions and limitations
- [ ] Joblib/Pickle persistence where appropriate
- [ ] Input schema, output format, saved artifact and usage note from each model owner
