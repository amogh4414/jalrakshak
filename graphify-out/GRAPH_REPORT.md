# Graph Report - .  (2026-12-23)

## Corpus Check
- Corpus is ~20,822 words - fits in a single context window. You may not need a graph.

## Summary
- 863 nodes · 1333 edges · 60 communities (59 shown, 1 thin omitted)
- Extraction: 99% EXTRACTED · 1% INFERRED · 0% AMBIGUOUS · INFERRED: 19 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Core ML Pipelines & Artifacts|Core ML Pipelines & Artifacts]]
- [[_COMMUNITY_Anomaly Deviation Reference Quantiles|Anomaly Deviation Reference Quantiles]]
- [[_COMMUNITY_Phase 3 Validation Comparison Schema|Phase 3 Validation Comparison Schema]]
- [[_COMMUNITY_Anomaly Evaluation & Demo Cases|Anomaly Evaluation & Demo Cases]]
- [[_COMMUNITY_Cluster Selection & Metrics Schema|Cluster Selection & Metrics Schema]]
- [[_COMMUNITY_Regression Metrics & Evaluation|Regression Metrics & Evaluation]]
- [[_COMMUNITY_Classification Budget Threshold Metrics|Classification Budget Threshold Metrics]]
- [[_COMMUNITY_Cluster 0 Profile Metadata|Cluster 0 Profile Metadata]]
- [[_COMMUNITY_Cluster 1 Profile Metadata|Cluster 1 Profile Metadata]]
- [[_COMMUNITY_Cluster Artifact Manifest Fields|Cluster Artifact Manifest Fields]]
- [[_COMMUNITY_Dataset Audit Summary Metadata|Dataset Audit Summary Metadata]]
- [[_COMMUNITY_Regression Artifact Manifest Fields|Regression Artifact Manifest Fields]]
- [[_COMMUNITY_API Contract & Endpoints|API Contract & Endpoints]]
- [[_COMMUNITY_Classification Artifact Manifest Fields|Classification Artifact Manifest Fields]]
- [[_COMMUNITY_Anomaly Artifact Manifest Fields|Anomaly Artifact Manifest Fields]]
- [[_COMMUNITY_MVP Test Suite & App Factory|MVP Test Suite & App Factory]]
- [[_COMMUNITY_Balanced Logistic Regression Budget|Balanced Logistic Regression Budget]]
- [[_COMMUNITY_Balanced Random Forest Budget|Balanced Random Forest Budget]]
- [[_COMMUNITY_Classification Per-Class Summary Metrics|Classification Per-Class Summary Metrics]]
- [[_COMMUNITY_Runtime Dependencies & LAN Access|Runtime Dependencies & LAN Access]]
- [[_COMMUNITY_Dataset Provenance & Evidence Boundary|Dataset Provenance & Evidence Boundary]]
- [[_COMMUNITY_Classification Evaluation Summary|Classification Evaluation Summary]]
- [[_COMMUNITY_Phase 3 Explainability & PCA View|Phase 3 Explainability & PCA View]]
- [[_COMMUNITY_Training Stats pH Summary|Training Stats: pH Summary]]
- [[_COMMUNITY_Logistic Classifier Metrics|Logistic Classifier Metrics]]
- [[_COMMUNITY_Prior Baseline Classifier Metrics|Prior Baseline Classifier Metrics]]
- [[_COMMUNITY_Random Forest Classifier Metrics|Random Forest Classifier Metrics]]
- [[_COMMUNITY_Training Stats Hardness Summary|Training Stats: Hardness Summary]]
- [[_COMMUNITY_Training Stats Solids Summary|Training Stats: Solids Summary]]
- [[_COMMUNITY_Training Stats Chloramines Summary|Training Stats: Chloramines Summary]]
- [[_COMMUNITY_Training Stats Sulfate Summary|Training Stats: Sulfate Summary]]
- [[_COMMUNITY_Training Stats Conductivity Summary|Training Stats: Conductivity Summary]]
- [[_COMMUNITY_Training Stats Organic Carbon Summary|Training Stats: Organic Carbon Summary]]
- [[_COMMUNITY_Training Stats Trihalomethanes Summary|Training Stats: Trihalomethanes Summary]]
- [[_COMMUNITY_Training Stats Turbidity Summary|Training Stats: Turbidity Summary]]
- [[_COMMUNITY_Phase 3 Clustering Comparison Schema|Phase 3 Clustering Comparison Schema]]
- [[_COMMUNITY_Test Metrics All Observed Features|Test Metrics: All Observed Features]]
- [[_COMMUNITY_Cluster Validation Assignment Counts|Cluster Validation Assignment Counts]]
- [[_COMMUNITY_Test Metrics Missing Features|Test Metrics: Missing Features]]
- [[_COMMUNITY_Classification Class-0 Evaluation|Classification Class-0 Evaluation]]
- [[_COMMUNITY_Holdout Classification Summary|Holdout Classification Summary]]
- [[_COMMUNITY_System Architecture & Split Policy|System Architecture & Split Policy]]
- [[_COMMUNITY_Holdout Verification Metadata|Holdout Verification Metadata]]
- [[_COMMUNITY_Holdout Cluster Assignment Metrics|Holdout Cluster Assignment Metrics]]
- [[_COMMUNITY_Robust K-Means k=2 Metrics|Robust K-Means k=2 Metrics]]
- [[_COMMUNITY_Class-0 Precision & Recall|Class-0 Precision & Recall]]
- [[_COMMUNITY_Macro Average Classification Metrics|Macro Average Classification Metrics]]
- [[_COMMUNITY_Class-1 Precision & Recall|Class-1 Precision & Recall]]
- [[_COMMUNITY_Holdout Anomaly Disagreement Counts|Holdout Anomaly Disagreement Counts]]
- [[_COMMUNITY_Holdout Macro Average Metrics|Holdout Macro Average Metrics]]
- [[_COMMUNITY_Verified Incumbent Model Checksums|Verified Incumbent Model Checksums]]
- [[_COMMUNITY_Weighted Average Classification Metrics|Weighted Average Classification Metrics]]
- [[_COMMUNITY_Holdout Regression Summary|Holdout Regression Summary]]
- [[_COMMUNITY_DBSCAN Evaluation (eps=0.25)|DBSCAN Evaluation (eps=0.25)]]
- [[_COMMUNITY_DBSCAN Evaluation (eps=0.50)|DBSCAN Evaluation (eps=0.50)]]
- [[_COMMUNITY_DBSCAN Evaluation (eps=0.75)|DBSCAN Evaluation (eps=0.75)]]
- [[_COMMUNITY_DBSCAN Evaluation (eps=0.90)|DBSCAN Evaluation (eps=0.90)]]
- [[_COMMUNITY_Robust K-Means k=3 Metrics|Robust K-Means k=3 Metrics]]
- [[_COMMUNITY_Robust K-Means k=4 Metrics|Robust K-Means k=4 Metrics]]
- [[_COMMUNITY_Package Initialization|Package Initialization]]

## God Nodes (most connected - your core abstractions)
1. `load_partitions()` - 14 edges
2. `missing` - 11 edges
3. `load_models()` - 11 edges
4. `digest()` - 11 edges
5. `pipeline()` - 11 edges
6. `save_component()` - 11 edges
7. `MVPTests` - 11 edges
8. `training_ranges` - 10 edges
9. `deviation_reference` - 10 edges
10. `training_ranges` - 10 edges

## Surprising Connections (you probably didn't know these)
- `Rationale: Retain Standard-Scaled K-Means (k=2) over RobustScaler K-Means & DBSCAN` --references--> `frontend/validation_profiles.png (Train-Fitted PCA Profile Comparison)`  [INFERRED]
  evaluation/phase3/validation.json → frontend/validation_profiles.png
- `plot_profiles()` --implements--> `frontend/validation_profiles.png (Train-Fitted PCA Profile Comparison)`  [EXTRACTED]
  jalrakshak/phase3_validate.py → frontend/validation_profiles.png
- `Screening Prototype Limitation Disclaimer` --rationale_for--> `frontend/validation_profiles.png (Train-Fitted PCA Profile Comparison)`  [EXTRACTED]
  jalrakshak/schema.py → frontend/validation_profiles.png
- `frontend/index.html (Minimal Verification Shell)` --references--> `Instrument v2 Dashboard and Optional Gemini AI Analyst`  [EXTRACTED]
  frontend/index.html → README.md
- `frontend/validation_profiles.png (Validation PCA Profile View)` --references--> `Profile Clustering Component (K-Means k=2)`  [EXTRACTED]
  frontend/validation_profiles.png → members/member-3-clustering/README.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Four-Member Collaboration and Shared Contract** — member_1_branch, member_2_branch, member_3_branch, member_4_branch, frozen_split_policy, api_contract_v1 [EXTRACTED 1.00]
- **JalRakshak v1 HTTP Screening Surface** — endpoint_get_health, endpoint_post_screen, endpoint_post_screen_csv, endpoint_get_docs, api_error_contract, jalrakshak_member4_api [EXTRACTED 1.00]
- **Four-Component Inference Pipeline Bundle** — ph_regression_component, classification_component, anomaly_detection_component, clustering_component, artifact_bundle_contract, followup_workflow_policy [EXTRACTED 1.00]
- **Frozen split_id Artifact Verification Group (44a7bf61...)** — data_cleaned_csv, concept_frozen_split_id, artifact_regression_joblib, artifact_classification_joblib, artifact_anomaly_joblib, artifact_cluster_joblib, artifact_regression_json, artifact_classification_json, artifact_anomaly_json, artifact_cluster_json, evaluation_phase3_validation, evaluation_phase3_holdout, jalrakshak_member4_api_load_models, jalrakshak_phase3_finalize [EXTRACTED 1.00]
- **Core 4-Model Screening Inference Pipeline** — jalrakshak_member4_api_load_models, jalrakshak_member4_api_validate, jalrakshak_member4_api_regress, jalrakshak_member4_api_classify, jalrakshak_member4_api_detect, jalrakshak_member4_api_profile, jalrakshak_member4_api_screen, artifact_regression_joblib, artifact_classification_joblib, artifact_anomaly_joblib, artifact_cluster_joblib [EXTRACTED 1.00]
- **Anomaly deviation_reference Train-to-Inference Contract** — jalrakshak_phase3_finalize, artifact_anomaly_json, concept_deviation_reference, jalrakshak_member4_api_detect [EXTRACTED 1.00]

## Communities (60 total, 1 thin omitted)

### Community 0 - "Core ML Pipelines & Artifacts"
Cohesion: 0.08
Nodes (66): artifacts/anomaly.joblib (Isolation Forest Detector), artifacts/anomaly.json (Anomaly Manifest + deviation_reference), artifacts/classification.joblib (Random Forest Classifier), artifacts/classification.json (Classification Manifest), artifacts/cluster.joblib (K-Means k=2 Profiler), artifacts/cluster.json (Cluster Manifest), artifacts/comparators/classification-logistic.joblib, artifacts/comparators/classification-prior.joblib (+58 more)

### Community 1 - "Anomaly Deviation Reference Quantiles"
Cohesion: 0.04
Nodes (46): median, n_observed, q1, q3, median, n_observed, q1, q3 (+38 more)

### Community 2 - "Phase 3 Validation Comparison Schema"
Cohesion: 0.05
Nodes (42): classification, external_boosting_available, selected, selected_threshold, selection_rule, train_label_counts, extra_trees, forest_phase2 (+34 more)

### Community 3 - "Anomaly Evaluation & Demo Cases"
Cohesion: 0.05
Nodes (37): Heldout Signal Disagreement Demo Cases (WQ-0047, WQ-0113), anomaly_without_classification, classification_without_anomaly, cutoff, evaluation_limit, limitation, test_flag_fraction, test_flagged (+29 more)

### Community 4 - "Cluster Selection & Metrics Schema"
Cohesion: 0.05
Nodes (37): alternate_seed_ari, counts, silhouette, alternate_seed_ari, counts, silhouette, alternate_seed_ari, counts (+29 more)

### Community 5 - "Regression Metrics & Evaluation"
Cohesion: 0.07
Nodes (35): mae, n, r2, rmse, mae, n, r2, rmse (+27 more)

### Community 6 - "Classification Budget Threshold Metrics"
Cohesion: 0.16
Nodes (36): average_precision, cutoff, f1-score, precision, recall, review_fraction, average_precision, cutoff (+28 more)

### Community 7 - "Cluster 0 Profile Metadata"
Cohesion: 0.10
Nodes (31): label, medians, observed_counts, salient_features, training_count, label, medians, observed_counts (+23 more)

### Community 8 - "Cluster 1 Profile Metadata"
Cohesion: 0.10
Nodes (31): label, medians, observed_counts, salient_features, training_count, label, medians, observed_counts (+23 more)

### Community 9 - "Cluster Artifact Manifest Fields"
Cohesion: 0.07
Nodes (28): component, features, limitation, reference_medians, Chloramines, Conductivity, Hardness, Organic_carbon (+20 more)

### Community 10 - "Dataset Audit Summary Metadata"
Cohesion: 0.07
Nodes (28): clean_rows, columns, conflicting_rows_removed, download_source, duplicates_removed, label_counts, 0, 1 (+20 more)

### Community 11 - "Regression Artifact Manifest Fields"
Cohesion: 0.10
Nodes (20): component, features, limitation, selected, sklearn_version, split_id, target, training_ranges (+12 more)

### Community 12 - "API Contract & Endpoints"
Cohesion: 0.17
Nodes (18): API Contract v1 (schema_version: '1'), API Error Contract (413, 415, 422, 503), GET /docs (OpenAPI Explorer), GET /health, POST /api/v1/screen, POST /api/v1/screen-csv, frontend/index.html, frontend/index.html (Minimal Verification Shell) (+10 more)

### Community 13 - "Classification Artifact Manifest Fields"
Cohesion: 0.10
Nodes (19): component, event_class, features, limitation, selected, sklearn_version, split_id, threshold (+11 more)

### Community 14 - "Anomaly Artifact Manifest Fields"
Cohesion: 0.11
Nodes (18): component, cutoff, features, limitation, score_direction, sklearn_version, split_id, training_ranges (+10 more)

### Community 15 - "MVP Test Suite & App Factory"
Cohesion: 0.18
Nodes (4): create_app(), MVPTests, Verify the frozen split, train-only preprocessing and saved API output parity., request_for()

### Community 16 - "Balanced Logistic Regression Budget"
Cohesion: 0.47
Nodes (14): average_precision, cutoff, f1-score, precision, recall, review_fraction, logistic_balanced, 0.5 (+6 more)

### Community 17 - "Balanced Random Forest Budget"
Cohesion: 0.47
Nodes (14): average_precision, cutoff, f1-score, precision, recall, review_fraction, forest_balanced, 0.6 (+6 more)

### Community 18 - "Classification Per-Class Summary Metrics"
Cohesion: 0.18
Nodes (13): f1-score, precision, recall, support, per_class, per_class, 1, accuracy (+5 more)

### Community 19 - "Runtime Dependencies & LAN Access"
Cohesion: 0.17
Nodes (11): fastapi==0.136.3, httpx==0.28.1, joblib==1.6.0, numpy==2.4.6, pandas==3.0.3, scikit-learn==1.9.1, uvicorn==0.48.0, handoff/LAN_ACCESS.md (+3 more)

### Community 20 - "Dataset Provenance & Evidence Boundary"
Cohesion: 0.29
Nodes (9): data/README.md, Known Dataset Missingness and Source-Unit Ambiguity, Unverified Redistribution Rights (Git-Excluded Raw CSV), Evidence Boundary (Cannot Certify Drinking Water), Instrument v2 Dashboard and Optional Gemini AI Analyst, Kaggle Water Quality / Water Potability Dataset (Aditya Kadiwal), Pinned Dataset Audit Mirror (jefftrojan/water-quality-analysis), UCI Water Treatment Plant Dataset (Excluded) (+1 more)

### Community 21 - "Classification Evaluation Summary"
Cohesion: 0.18
Nodes (10): limitation, selected, selection, test, thresholds, logistic, prior, random_forest (+2 more)

### Community 22 - "Phase 3 Explainability & PCA View"
Cohesion: 0.29
Nodes (9): Independent Anomaly Detector (Isolation Forest), Phase 3 anomaly.deviations (Training-IQR Offsets), Dataset-Label Classifier (Random Forest, Class-0 Event), Profile Clustering Component (K-Means k=2), matplotlib==3.11.0 (Exploratory PCA Plot Only), Held-Out Disagreement Demo Cases (WQ-0047 and WQ-0113), frontend/validation_profiles.png (Validation PCA Profile View), Phase 3 Model Comparison and Selection Criteria (+1 more)

### Community 23 - "Training Stats: pH Summary"
Cohesion: 0.20
Nodes (10): 25%, 50%, 75%, count, max, mean, min, std (+2 more)

### Community 24 - "Logistic Classifier Metrics"
Cohesion: 0.39
Nodes (9): average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, per_class, roc_auc_class_0, logistic (+1 more)

### Community 25 - "Prior Baseline Classifier Metrics"
Cohesion: 0.39
Nodes (9): average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, per_class, roc_auc_class_0, prior (+1 more)

### Community 26 - "Random Forest Classifier Metrics"
Cohesion: 0.39
Nodes (9): average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, per_class, roc_auc_class_0, random_forest (+1 more)

### Community 27 - "Training Stats: Hardness Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 28 - "Training Stats: Solids Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 29 - "Training Stats: Chloramines Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 30 - "Training Stats: Sulfate Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 31 - "Training Stats: Conductivity Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 32 - "Training Stats: Organic Carbon Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 33 - "Training Stats: Trihalomethanes Summary"
Cohesion: 0.22
Nodes (9): Trihalomethanes, 25%, 50%, 75%, count, max, mean, min (+1 more)

### Community 34 - "Training Stats: Turbidity Summary"
Cohesion: 0.22
Nodes (9): Turbidity, 25%, 50%, 75%, count, max, mean, min (+1 more)

### Community 35 - "Phase 3 Clustering Comparison Schema"
Cohesion: 0.22
Nodes (9): cluster, comparison_space, dbscan_assignment, incumbent, pca_explained_variance_ratio, visualized_robust_k, counts, coverage (+1 more)

### Community 36 - "Test Metrics: All Observed Features"
Cohesion: 0.25
Nodes (8): average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, roc_auc_class_0, test_selected_by_predictor_availability, all_observed

### Community 37 - "Cluster Validation Assignment Counts"
Cohesion: 0.39
Nodes (8): counts, counts, counts, counts, 0, 1, 2, 3

### Community 38 - "Test Metrics: Missing Features"
Cohesion: 0.29
Nodes (7): average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, roc_auc_class_0, at_least_one_missing

### Community 39 - "Classification Class-0 Evaluation"
Cohesion: 0.29
Nodes (7): f1-score, precision, recall, support, per_class, 0, accuracy

### Community 40 - "Holdout Classification Summary"
Cohesion: 0.29
Nodes (7): classification, average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, roc_auc_class_0

### Community 41 - "System Architecture & Split Policy"
Cohesion: 0.53
Nodes (5): Trusted Artifact Bundle and Manifest Contract, Follow-Up Summary and Priority Policy, Frozen 60/20/20 Stratified Split (split_id: 44a7bf61...), JalRakshak Water-Quality Screening Prototype, Train-Only Imputation and Scaling Policy

### Community 42 - "Holdout Verification Metadata"
Cohesion: 0.33
Nodes (5): demo_cases, evaluation_protocol, limitation, split_id, unchanged_disagreement_ids

### Community 43 - "Holdout Cluster Assignment Metrics"
Cohesion: 0.33
Nodes (6): cluster, counts, coverage, standard_space_silhouette, 0, 1

### Community 44 - "Robust K-Means k=2 Metrics"
Cohesion: 0.33
Nodes (6): alternate_seed_ari, coverage, robust_space_silhouette, standard_space_silhouette, robust_kmeans, 2

### Community 45 - "Class-0 Precision & Recall"
Cohesion: 0.40
Nodes (5): f1-score, precision, recall, support, 0

### Community 46 - "Macro Average Classification Metrics"
Cohesion: 0.40
Nodes (5): f1-score, precision, recall, support, macro avg

### Community 47 - "Class-1 Precision & Recall"
Cohesion: 0.40
Nodes (5): f1-score, precision, recall, support, 1

### Community 48 - "Holdout Anomaly Disagreement Counts"
Cohesion: 0.40
Nodes (5): anomaly, anomaly_without_classification, classification_without_anomaly, flagged, n

### Community 49 - "Holdout Macro Average Metrics"
Cohesion: 0.40
Nodes (5): f1-score, precision, recall, support, macro avg

### Community 50 - "Verified Incumbent Model Checksums"
Cohesion: 0.40
Nodes (5): model_hashes_verified, anomaly, classification, cluster, regression

### Community 51 - "Weighted Average Classification Metrics"
Cohesion: 0.40
Nodes (5): weighted avg, f1-score, precision, recall, support

### Community 52 - "Holdout Regression Summary"
Cohesion: 0.40
Nodes (5): regression, mae, n, r2, rmse

### Community 53 - "DBSCAN Evaluation (eps=0.25)"
Cohesion: 0.40
Nodes (5): counts, coverage, eps, standard_space_silhouette, 0.25

### Community 54 - "DBSCAN Evaluation (eps=0.50)"
Cohesion: 0.40
Nodes (5): counts, coverage, eps, standard_space_silhouette, 0.5

### Community 55 - "DBSCAN Evaluation (eps=0.75)"
Cohesion: 0.40
Nodes (5): coverage, eps, standard_space_silhouette, dbscan, 0.75

### Community 56 - "DBSCAN Evaluation (eps=0.90)"
Cohesion: 0.40
Nodes (5): counts, coverage, eps, standard_space_silhouette, 0.9

### Community 57 - "Robust K-Means k=3 Metrics"
Cohesion: 0.40
Nodes (5): alternate_seed_ari, coverage, robust_space_silhouette, standard_space_silhouette, 3

### Community 58 - "Robust K-Means k=4 Metrics"
Cohesion: 0.40
Nodes (5): alternate_seed_ari, coverage, robust_space_silhouette, standard_space_silhouette, 4

## Knowledge Gaps
- **453 isolated node(s):** `component`, `version`, `features`, `sklearn_version`, `split_id` (+448 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **1 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `training_statistics` connect `Training Stats: pH Summary` to `Training Stats: Organic Carbon Summary`, `Training Stats: Trihalomethanes Summary`, `Training Stats: Turbidity Summary`, `Dataset Audit Summary Metadata`, `Training Stats: Hardness Summary`, `Training Stats: Solids Summary`, `Training Stats: Chloramines Summary`, `Training Stats: Sulfate Summary`, `Training Stats: Conductivity Summary`?**
  _High betweenness centrality (0.095) - this node is a cross-community bridge._
- **Why does `evaluation/phase3/holdout.json` connect `Anomaly Evaluation & Demo Cases` to `Core ML Pipelines & Artifacts`, `Regression Metrics & Evaluation`, `Cluster Selection & Metrics Schema`, `Classification Evaluation Summary`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._
- **Why does `training_profiles` connect `Cluster 1 Profile Metadata` to `Cluster Selection & Metrics Schema`?**
  _High betweenness centrality (0.036) - this node is a cross-community bridge._
- **What connects `component`, `version`, `features` to the rest of the system?**
  _465 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Core ML Pipelines & Artifacts` be split into smaller, more focused modules?**
  _Cohesion score 0.07552758237689744 - nodes in this community are weakly interconnected._
- **Should `Anomaly Deviation Reference Quantiles` be split into smaller, more focused modules?**
  _Cohesion score 0.043478260869565216 - nodes in this community are weakly interconnected._
- **Should `Phase 3 Validation Comparison Schema` be split into smaller, more focused modules?**
  _Cohesion score 0.046511627906976744 - nodes in this community are weakly interconnected._