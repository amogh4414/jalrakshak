# JalRakshak — Technical and Execution Plan

## Member 1: Regression as consistency check

Do not preselect pH blindly. Run a target tournament across pH, Hardness, Solids, Chloramines, Sulfate, Conductivity, Organic_carbon, Trihalomethanes and Turbidity.

- Predict each target from the other eight measurements; exclude Potability to avoid leakage.
- Compare mean/median baseline, Ridge, Random Forest and Extra Trees or HistGradientBoosting.
- Use identical splits and preprocessing inside pipelines.
- Report MAE, RMSE, R2 and MAE improvement over baseline.
- Predeclare selection rule: best validation MAE improvement, acceptable missingness and interpretability.
- Weak correlations may produce R2 near zero or negative. Report honestly. In the app, a large standardised residual means the measurement pattern is internally inconsistent and should be verified; it does not prove unsafe water.
- Save pipeline, feature order, units, training range, metrics and residual reference distribution.

## Member 2: Classification and anomaly detection

- Define risk = 1 - P(Potability = 1).
- Compare Logistic Regression, Random Forest, Extra Trees, HistGradientBoosting/XGBoost if available, and RBF SVM if time permits.
- Stratified split; imputation/scaling inside pipelines; no SMOTE before splitting. Prefer class weights first.
- Report PR-AUC, ROC-AUC, balanced accuracy, precision, recall, F1, confusion matrix and Brier score/calibration.
- Tune threshold for screening: missing a non-potable sample costs more than an extra confirmatory test, subject to lab capacity.
- Explain with permutation importance; add SHAP only if stable by Hour 4.
- Isolation Forest for anomaly percentile. Contamination is an operational review rate, not true contamination prevalence.
- Anomaly is not unsafe: it may indicate novelty, a contamination pattern or measurement error.

## Member 3: Water-profile clustering

- Scale features and use the shared missing-value contract.
- K-Means k=2..6; compare silhouette, inertia/elbow, cluster sizes and seed stability.
- PCA only for visualisation; report explained variance.
- Profile clusters by medians in original units. Name them descriptively after inspecting centroids, never “safe” or “unsafe”.
- DBSCAN only as a noise sensitivity check if time permits.
- Save preprocessing, centroids, profile table and distance reference distribution for novelty percentile.

## Member 4: Integrated application

Priority: batch queue, single-sample form, evidence/model-card page.

- Load saved artifacts; do not retrain in the app.
- Schema validation, graceful errors, demo cases, CSV export and limitation notice.
- Show reasons, not just scores.
- Offline fallback: preloaded demo CSV, screenshots and recorded demo.
- Test valid, missing, impossible, extreme and batch inputs.

## Agent allocation

- Codex: architecture, model interfaces, backend/integration, debugging.
- Antigravity: frontend, UI/UX, visual design, browser testing.
- Muse: strategy, research, evaluation integrity, project management, presentation, judge preparation.
- Amogh: triage-score logic, evaluation/ablation and final technical narrative.

## Integration contract — freeze by minute 45

Shared input order: ph, Hardness, Solids, Chloramines, Sulfate, Conductivity, Organic_carbon, Trihalomethanes, Turbidity.

Each owner supplies artifact, feature order/units, preprocessing, output schema, metrics, valid example with expected output, limitations and failure behaviour.

Output fields: sample_id, risk_probability, anomaly_score, anomaly_percentile, cluster_id, cluster_profile, profile_novelty_percentile, regression_target, regression_estimate, regression_residual_percentile, priority_score, priority_tier, reasons, data_quality_flags.

Member 4 integrates dummy artifacts by minute 90.

## Six-hour plan

- 0:00–0:30 Dataset audit, definitions, split strategy. Exit: shared data contract, no leakage.
- 0:30–0:45 Freeze integration contract and demo story.
- 0:45–1:30 EDA, baselines, dummy artifacts, UI skeleton. Exit: app runs end-to-end.
- 1:30–2:30 Model v1 for all components. Exit: metrics and artifacts exist.
- 2:30–3:15 Compare models; select target, threshold and clusters on validation only.
- 3:15–4:15 Real integration, batch queue and explanations.
- 4:15–4:45 Triage ablation, quality gates and edge-case tests.
- 4:45 Feature freeze; only bug fixes, copy and demo polish.
- 4:45–5:20 Presentation, demo cases, screenshots, backup recording.
- 5:20–5:45 Judge Q&A and individual contribution rehearsal.
- 5:45–6:00 Final packaging.

## Cut order if time slips

Protect: correct methodology, individual evidence, batch queue, classifier + anomaly, cluster profile, regression residual, integration tests.

Cut first: SHAP, DBSCAN, what-if sliders and visual extras.

## Risks

- Label is not regulatory potability: use screening-risk language and lab confirmation.
- No microbiology: chemical screening cannot establish microbial safety.
- Unrealistic TDS/units: data-quality warning; keep reference check separate.
- Weak regression: baseline comparison and honest R2.
- Accuracy around 0.65–0.72: optimise ranking, recall, calibration and Precision@K.
- Leakage: split first; preprocessing/resampling only in training pipelines.
- Cluster/anomaly overinterpretation: descriptive language and alternative explanations.
- Integration/demo failure: dummy artifacts, feature freeze, screenshots and backup recording.
- Artifact version mismatch: record library versions and test in presentation environment.

## Submission checklist

Cleaned data/data dictionary; Member 1–3 notebooks/scripts, artifacts and metrics; integrated dashboard; schemas/versions; triage formula and ablation; model card/limitations; held-out demo CSV; screenshots/backup; presentation; README with run instructions and versions.
