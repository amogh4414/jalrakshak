# Graph Report - .  (2026-12-23)

## Corpus Check
- Corpus is ~44,698 words - fits in a single context window. You may not need a graph.

## Summary
- 1064 nodes · 1655 edges · 67 communities (64 shown, 3 thin omitted)
- Extraction: 99% EXTRACTED · 1% INFERRED · 0% AMBIGUOUS · INFERRED: 19 edges (avg confidence: 0.8)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Core ML Pipelines & Artifacts|Core ML Pipelines & Artifacts]]
- [[_COMMUNITY_Classification Budget Threshold Metrics|Classification Budget Threshold Metrics]]
- [[_COMMUNITY_Anomaly Deviation Reference Quantiles|Anomaly Deviation Reference Quantiles]]
- [[_COMMUNITY_Phase 3 Validation Comparison Schema|Phase 3 Validation Comparison Schema]]
- [[_COMMUNITY_Analyst API & Security Guards|Analyst API & Security Guards]]
- [[_COMMUNITY_Authenticated Public App & Workspace|Authenticated Public App & Workspace]]
- [[_COMMUNITY_Cluster Selection & Metrics Schema|Cluster Selection & Metrics Schema]]
- [[_COMMUNITY_Regression Metrics & Evaluation|Regression Metrics & Evaluation]]
- [[_COMMUNITY_Cluster 0 Profile Metadata|Cluster 0 Profile Metadata]]
- [[_COMMUNITY_Cluster 1 Profile Metadata|Cluster 1 Profile Metadata]]
- [[_COMMUNITY_Frontend Dashboard App (app.js)|Frontend Dashboard App (app.js)]]
- [[_COMMUNITY_Cluster Artifact Manifest Fields|Cluster Artifact Manifest Fields]]
- [[_COMMUNITY_Dataset Audit Summary Metadata|Dataset Audit Summary Metadata]]
- [[_COMMUNITY_Phase 3 Dashboard Snapshot Schema|Phase 3 Dashboard Snapshot Schema]]
- [[_COMMUNITY_Grounded AI Analyst Backend|Grounded AI Analyst Backend]]
- [[_COMMUNITY_Collaboration Branches & Policy|Collaboration Branches & Policy]]
- [[_COMMUNITY_Regression Artifact Manifest Fields|Regression Artifact Manifest Fields]]
- [[_COMMUNITY_Classification Artifact Manifest Fields|Classification Artifact Manifest Fields]]
- [[_COMMUNITY_Auth & Job Workspace Portal (portal.js)|Auth & Job Workspace Portal (portal.js)]]
- [[_COMMUNITY_Authenticated HTTP API Surface|Authenticated HTTP API Surface]]
- [[_COMMUNITY_Anomaly Artifact Manifest Fields|Anomaly Artifact Manifest Fields]]
- [[_COMMUNITY_AI Analyst Drawer UI (analyst.js)|AI Analyst Drawer UI (analyst.js)]]
- [[_COMMUNITY_Screening Endpoints & Disagreements|Screening Endpoints & Disagreements]]
- [[_COMMUNITY_Interactive Charts (charts.js)|Interactive Charts (charts.js)]]
- [[_COMMUNITY_Classification Per-Class Summary|Classification Per-Class Summary]]
- [[_COMMUNITY_Anomaly Evaluation & Counts|Anomaly Evaluation & Counts]]
- [[_COMMUNITY_Classification Evaluation Summary|Classification Evaluation Summary]]
- [[_COMMUNITY_Gemini 3.5 Flash-Lite Integration|Gemini 3.5 Flash-Lite Integration]]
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
- [[_COMMUNITY_AI Analyst Test Suite (test_analyst.py)|AI Analyst Test Suite (test_analyst.py)]]
- [[_COMMUNITY_DBSCAN & Cluster Validation Counts|DBSCAN & Cluster Validation Counts]]
- [[_COMMUNITY_Phase 3 Clustering Comparison Schema|Phase 3 Clustering Comparison Schema]]
- [[_COMMUNITY_Test Metrics All Observed Features|Test Metrics: All Observed Features]]
- [[_COMMUNITY_Test Metrics Missing Features|Test Metrics: Missing Features]]
- [[_COMMUNITY_Holdout Classification Summary|Holdout Classification Summary]]
- [[_COMMUNITY_Classification Weighted Summary|Classification Weighted Summary]]
- [[_COMMUNITY_Robust K-Means k=2..3 Metrics|Robust K-Means k=2..3 Metrics]]
- [[_COMMUNITY_Robust K-Means k=3..4 Metrics|Robust K-Means k=3..4 Metrics]]
- [[_COMMUNITY_Holdout Verification Metadata|Holdout Verification Metadata]]
- [[_COMMUNITY_Holdout Cluster Assignment Metrics|Holdout Cluster Assignment Metrics]]
- [[_COMMUNITY_Robust K-Means k=2 Metrics|Robust K-Means k=2 Metrics]]
- [[_COMMUNITY_Dev Tunnels & LAN Deployment|Dev Tunnels & LAN Deployment]]
- [[_COMMUNITY_Class-0 Precision & Recall|Class-0 Precision & Recall]]
- [[_COMMUNITY_Macro Average Classification Metrics|Macro Average Classification Metrics]]
- [[_COMMUNITY_GeminiAnalyst Client Class|GeminiAnalyst Client Class]]
- [[_COMMUNITY_Holdout Class-0 Precision & Recall|Holdout Class-0 Precision & Recall]]
- [[_COMMUNITY_Holdout Class-1 Precision & Recall|Holdout Class-1 Precision & Recall]]
- [[_COMMUNITY_Holdout Anomaly Disagreement Counts|Holdout Anomaly Disagreement Counts]]
- [[_COMMUNITY_Holdout Macro Average Metrics|Holdout Macro Average Metrics]]
- [[_COMMUNITY_Verified Incumbent Model Checksums|Verified Incumbent Model Checksums]]
- [[_COMMUNITY_Holdout Regression Summary|Holdout Regression Summary]]
- [[_COMMUNITY_DBSCAN Evaluation (eps=0.50)|DBSCAN Evaluation (eps=0.50)]]
- [[_COMMUNITY_DBSCAN Evaluation (eps=0.75)|DBSCAN Evaluation (eps=0.75)]]
- [[_COMMUNITY_DBSCAN Evaluation (eps=0.90)|DBSCAN Evaluation (eps=0.90)]]
- [[_COMMUNITY_Core Inference Predictor Dispatch|Core Inference Predictor Dispatch]]
- [[_COMMUNITY_Package Initialization|Package Initialization]]

## God Nodes (most connected - your core abstractions)
1. `Store` - 23 edges
2. `API_CONTRACT.md (v1 API & Auth Contract)` - 19 edges
3. `jalrakshak.public_app:app (Authenticated HTTPS Entry Point)` - 17 edges
4. `create_app()` - 14 edges
5. `load_partitions()` - 14 edges
6. `frontend/index.html (v3 Dashboard Shell)` - 13 edges
7. `frontend/portal.js` - 13 edges
8. `el()` - 12 edges
9. `missing` - 11 edges
10. `digest()` - 11 edges

## Surprising Connections (you probably didn't know these)
- `member4_api.load_models()` --shares_data_with--> `artifacts/anomaly.joblib`  [EXTRACTED]
  jalrakshak/member4_api.py → artifacts/anomaly.joblib
- `member4_api.load_models()` --shares_data_with--> `artifacts/classification.joblib`  [EXTRACTED]
  jalrakshak/member4_api.py → artifacts/classification.joblib
- `member4_api.load_models()` --shares_data_with--> `artifacts/cluster.joblib`  [EXTRACTED]
  jalrakshak/member4_api.py → artifacts/cluster.joblib
- `member4_api.load_models()` --shares_data_with--> `artifacts/regression.joblib`  [EXTRACTED]
  jalrakshak/member4_api.py → artifacts/regression.joblib
- `members/member-4-integration/README.md` --references--> `Branch: member-4-integration`  [EXTRACTED]
  members/member-4-integration/README.md → README.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Four-Member Collaboration & Frozen Split Contract** — branch_member_1, branch_member_2, branch_member_3, branch_member_4, concept_frozen_split, concept_schema_v1, concept_no_leakage_policy, jalrakshak_schema, jalrakshak_training [EXTRACTED 1.00]
- **Authenticated Dev Tunnels HTTPS API Surface** — concept_server_public_app, deploy_dev_tunnels, sec_session_cookie, sec_csrf_header, sec_job_header, sec_rbac_roles, sec_sqlite_persistence, api_auth_login, api_auth_session, api_auth_logout, api_admin_jobs, api_admin_assignments, api_jobs_scoped, api_screen, api_screen_csv, api_analyst [EXTRACTED 1.00]
- **AI Analyst Grounded Evidence Pipeline** — api_analyst, jalrakshak_analyst_api, jalrakshak_gemini_analyst, concept_gemini_analyst_model, concept_analyst_grounded_templates, concept_analyst_five_modes, concept_analyst_fallback, concept_hosted_analyst_lookup, sec_gemini_api_key, ui_analyst_drawer [EXTRACTED 1.00]
- **Hosted Auth, CSRF Guard & SQLite Job Isolation Flow** — frontend_portal_js, public_app_workspace, public_app_limits, workspace_store, workspace_password_hash, workspace_token_digest, workspace_canonical, sqlite_users, sqlite_sessions, sqlite_jobs, sqlite_assignments, sqlite_samples, sqlite_analyst_history [EXTRACTED 1.00]
- **Core 4-Model Inference & deviation_reference Pipeline** — member4_api_load_models, member4_api_screen, member4_api_predictors, member4_api_detect, artifact_regression_joblib, artifact_classification_joblib, artifact_anomaly_joblib, artifact_cluster_joblib, concept_deviation_reference [EXTRACTED 1.00]
- **Frontend-to-Backend v3 Screening & Grounded Analyst Integration** — frontend_portal_js, frontend_app_js, frontend_analyst_js, frontend_charts_js, endpoint_screen, endpoint_screen_csv, endpoint_analyst, analyst_api_attach, gemini_analyst_choose, snapshot_evaluation_json, snapshot_phase3_json [INFERRED 0.95]

## Communities (67 total, 3 thin omitted)

### Community 0 - "Core ML Pipelines & Artifacts"
Cohesion: 0.07
Nodes (49): artifacts/anomaly.joblib, artifacts/anomaly.json (Isolation Forest), artifacts/classification.joblib, artifacts/classification.json (random_forest), artifacts/cluster.joblib, artifacts/cluster.json (k=2 K-Means), artifacts/comparators/*.joblib, artifacts/regression.joblib (+41 more)

### Community 1 - "Classification Budget Threshold Metrics"
Cohesion: 0.10
Nodes (64): average_precision, cutoff, f1-score, precision, recall, review_fraction, average_precision, cutoff (+56 more)

### Community 2 - "Anomaly Deviation Reference Quantiles"
Cohesion: 0.04
Nodes (46): median, n_observed, q1, q3, median, n_observed, q1, q3 (+38 more)

### Community 3 - "Phase 3 Validation Comparison Schema"
Cohesion: 0.05
Nodes (42): classification, external_boosting_available, selected, selected_threshold, selection_rule, train_label_counts, extra_trees, forest_phase2 (+34 more)

### Community 4 - "Analyst API & Security Guards"
Cohesion: 0.06
Nodes (40): attach_analyst(), score_samples(), Same-origin header & job-scoping guard, Grounded section-ID selection & deterministic fallback, GEMINI_API_KEY redaction & 8s timeout, POST /api/v1/admin/assignments, POST /api/v1/admin/jobs, POST /api/v1/analyst (+32 more)

### Community 5 - "Authenticated Public App & Workspace"
Cohesion: 0.10
Nodes (14): members/member-4-integration/README.md, create_public_app(), Limits, Authenticated Dev Tunnel entry point. Bind this app to loopback., Workspace, canonical(), default_path(), main() (+6 more)

### Community 6 - "Cluster Selection & Metrics Schema"
Cohesion: 0.05
Nodes (37): alternate_seed_ari, counts, silhouette, alternate_seed_ari, counts, silhouette, alternate_seed_ari, counts (+29 more)

### Community 7 - "Regression Metrics & Evaluation"
Cohesion: 0.07
Nodes (35): mae, n, r2, rmse, mae, n, r2, rmse (+27 more)

### Community 8 - "Cluster 0 Profile Metadata"
Cohesion: 0.10
Nodes (31): label, medians, observed_counts, salient_features, training_count, label, medians, observed_counts (+23 more)

### Community 9 - "Cluster 1 Profile Metadata"
Cohesion: 0.10
Nodes (31): label, medians, observed_counts, salient_features, training_count, label, medians, observed_counts (+23 more)

### Community 10 - "Frontend Dashboard App (app.js)"
Cohesion: 0.14
Nodes (24): buildEntryForm(), el(), init(), loadSampleIntoEntry(), probeHealth(), readEntryPayload(), renderAnalytics(), renderAxisScale() (+16 more)

### Community 11 - "Cluster Artifact Manifest Fields"
Cohesion: 0.07
Nodes (28): component, features, limitation, reference_medians, Chloramines, Conductivity, Hardness, Organic_carbon (+20 more)

### Community 12 - "Dataset Audit Summary Metadata"
Cohesion: 0.07
Nodes (28): clean_rows, columns, conflicting_rows_removed, download_source, duplicates_removed, label_counts, 0, 1 (+20 more)

### Community 13 - "Phase 3 Dashboard Snapshot Schema"
Cohesion: 0.08
Nodes (25): models, review_budget, selected, selected_threshold, selection_rule, pca_pc1_pct, pca_pc2_pct, robust_k2_ari (+17 more)

### Community 14 - "Grounded AI Analyst Backend"
Cohesion: 0.11
Nodes (15): Core Python ML & FastAPI Stack, requirements.txt (Core Dependencies), attach_analyst(), Grounded explanations for genuine, server-computed screening results., Read published offline metrics once. Missing metrics never block inference., read_evaluation(), request_parts(), score_samples() (+7 more)

### Community 15 - "Collaboration Branches & Policy"
Cohesion: 0.11
Nodes (23): Branch: member-1-regression, Branch: member-2-classification-anomaly, Branch: member-4-integration, Server-Rendered Grounded Evidence Templates, Dataset Provenance & Licensing Limitations, Evidence Boundary (Cannot Certify Drinking Water), Workflow Follow-Up Priority Rules, Frozen Shared Split (split_id 44a7bf61...) (+15 more)

### Community 16 - "Regression Artifact Manifest Fields"
Cohesion: 0.10
Nodes (20): component, features, limitation, selected, sklearn_version, split_id, target, training_ranges (+12 more)

### Community 17 - "Classification Artifact Manifest Fields"
Cohesion: 0.10
Nodes (19): component, event_class, features, limitation, selected, sklearn_version, split_id, threshold (+11 more)

### Community 18 - "Auth & Job Workspace Portal (portal.js)"
Cohesion: 0.22
Nodes (17): api(), boot(), el(), exportAllJobHistory(), loadJobLog(), logout(), mountJobEntry(), mountLogin() (+9 more)

### Community 19 - "Authenticated HTTP API Surface"
Cohesion: 0.17
Nodes (19): POST /api/v1/admin/assignments, POST /api/v1/admin/jobs, POST /api/v1/login, POST /api/v1/logout, GET /api/v1/session, GET /health (Component Readiness), GET /api/v1/jobs/{current,history,export}, AI Analyst 5 Modes (+11 more)

### Community 20 - "Anomaly Artifact Manifest Fields"
Cohesion: 0.11
Nodes (18): component, cutoff, features, limitation, score_direction, sklearn_version, split_id, training_ranges (+10 more)

### Community 21 - "AI Analyst Drawer UI (analyst.js)"
Cohesion: 0.25
Nodes (17): appendQuery(), briefToMarkdown(), createLoadingBlock(), downloadReport(), el(), isOpen(), open(), renderBriefBlock() (+9 more)

### Community 22 - "Screening Endpoints & Disagreements"
Cohesion: 0.14
Nodes (18): POST /api/v1/screen (Single Sample), POST /api/v1/screen-csv (Batch CSV), Holdout Disagreements (WQ-0047 & WQ-0113), Phase 3 IQR Deviation Explanations, Validation PCA Projection (validation_profiles.png), Phase 3 Model Retention Criteria, handoff/FRONTEND_STATUS.md (v3 Frontend Status), PHASE3_RESULTS.md (Phase 3 Model Comparison) (+10 more)

### Community 23 - "Interactive Charts (charts.js)"
Cohesion: 0.25
Nodes (11): niceTicks(), positionTooltip(), renderClusterKChart(), renderClusterScatter(), renderDecisionScatter(), renderDeviationChart(), renderObservedVsPredicted(), renderRegressionBars() (+3 more)

### Community 24 - "Classification Per-Class Summary"
Cohesion: 0.18
Nodes (13): f1-score, precision, recall, support, per_class, per_class, 1, accuracy (+5 more)

### Community 25 - "Anomaly Evaluation & Counts"
Cohesion: 0.18
Nodes (10): anomaly_without_classification, classification_without_anomaly, cutoff, evaluation_limit, limitation, test_flag_fraction, test_flagged, test_n (+2 more)

### Community 26 - "Classification Evaluation Summary"
Cohesion: 0.18
Nodes (10): limitation, selected, selection, test, thresholds, logistic, prior, random_forest (+2 more)

### Community 27 - "Gemini 3.5 Flash-Lite Integration"
Cohesion: 0.22
Nodes (9): POST /api/v1/analyst (AI Analyst), Deterministic Fallback & Provider Resilience, Gemini 3.5 Flash-Lite Section Selector, google-genai==2.7.0 (Optional SDK), handoff/AI_ANALYST.md (AI Analyst Setup Guide), requirements-analyst.txt (Optional Gemini SDK), Optional Gemini evidence selection. Model-generated prose never reaches clients., GEMINI_API_KEY Hidden Environment Variable (+1 more)

### Community 28 - "Training Stats: pH Summary"
Cohesion: 0.20
Nodes (10): 25%, 50%, 75%, count, max, mean, min, std (+2 more)

### Community 29 - "Logistic Classifier Metrics"
Cohesion: 0.39
Nodes (9): average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, per_class, roc_auc_class_0, logistic (+1 more)

### Community 30 - "Prior Baseline Classifier Metrics"
Cohesion: 0.39
Nodes (9): average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, per_class, roc_auc_class_0, prior (+1 more)

### Community 31 - "Random Forest Classifier Metrics"
Cohesion: 0.39
Nodes (9): average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, per_class, roc_auc_class_0, random_forest (+1 more)

### Community 32 - "Training Stats: Hardness Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 33 - "Training Stats: Solids Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 34 - "Training Stats: Chloramines Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 35 - "Training Stats: Sulfate Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 36 - "Training Stats: Conductivity Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 37 - "Training Stats: Organic Carbon Summary"
Cohesion: 0.22
Nodes (9): 25%, 50%, 75%, count, max, mean, min, std (+1 more)

### Community 38 - "Training Stats: Trihalomethanes Summary"
Cohesion: 0.22
Nodes (9): Trihalomethanes, 25%, 50%, 75%, count, max, mean, min (+1 more)

### Community 39 - "Training Stats: Turbidity Summary"
Cohesion: 0.22
Nodes (9): Turbidity, 25%, 50%, 75%, count, max, mean, min (+1 more)

### Community 40 - "AI Analyst Test Suite (test_analyst.py)"
Cohesion: 0.39
Nodes (4): create_app(), AnalystTests, fake_provider(), Exercise the Analyst against fitted local models and a mocked Gemini transport.

### Community 41 - "DBSCAN & Cluster Validation Counts"
Cohesion: 0.28
Nodes (9): counts, coverage, eps, standard_space_silhouette, counts, counts, 0, 1 (+1 more)

### Community 42 - "Phase 3 Clustering Comparison Schema"
Cohesion: 0.22
Nodes (9): cluster, comparison_space, dbscan_assignment, incumbent, pca_explained_variance_ratio, visualized_robust_k, counts, coverage (+1 more)

### Community 43 - "Test Metrics: All Observed Features"
Cohesion: 0.25
Nodes (8): average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, roc_auc_class_0, test_selected_by_predictor_availability, all_observed

### Community 44 - "Test Metrics: Missing Features"
Cohesion: 0.29
Nodes (7): average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, roc_auc_class_0, at_least_one_missing

### Community 45 - "Holdout Classification Summary"
Cohesion: 0.29
Nodes (7): classification, average_precision_class_0, balanced_accuracy, confusion_matrix_labels_0_1, flag_fraction, n, roc_auc_class_0

### Community 46 - "Classification Weighted Summary"
Cohesion: 0.29
Nodes (7): per_class, accuracy, weighted avg, f1-score, precision, recall, support

### Community 47 - "Robust K-Means k=2..3 Metrics"
Cohesion: 0.29
Nodes (7): alternate_seed_ari, counts, coverage, robust_space_silhouette, standard_space_silhouette, 2, 3

### Community 48 - "Robust K-Means k=3..4 Metrics"
Cohesion: 0.29
Nodes (7): alternate_seed_ari, counts, coverage, robust_space_silhouette, standard_space_silhouette, 3, 4

### Community 49 - "Holdout Verification Metadata"
Cohesion: 0.33
Nodes (5): demo_cases, evaluation_protocol, limitation, split_id, unchanged_disagreement_ids

### Community 50 - "Holdout Cluster Assignment Metrics"
Cohesion: 0.33
Nodes (6): cluster, counts, coverage, standard_space_silhouette, 0, 1

### Community 51 - "Robust K-Means k=2 Metrics"
Cohesion: 0.33
Nodes (6): alternate_seed_ari, coverage, robust_space_silhouette, standard_space_silhouette, robust_kmeans, 2

### Community 52 - "Dev Tunnels & LAN Deployment"
Cohesion: 0.40
Nodes (5): jalrakshak.member4_api:app (Loopback Dev/Test Entry Point), VS Code / Microsoft Dev Tunnels HTTPS Workflow, Historical LAN Private Wi-Fi Workflow, handoff/LAN_ACCESS.md (Historical LAN Notes), handoff/PUBLIC_HTTPS.md (Public HTTPS Hosting Guide)

### Community 53 - "Class-0 Precision & Recall"
Cohesion: 0.40
Nodes (5): f1-score, precision, recall, support, 0

### Community 54 - "Macro Average Classification Metrics"
Cohesion: 0.40
Nodes (5): f1-score, precision, recall, support, macro avg

### Community 56 - "Holdout Class-0 Precision & Recall"
Cohesion: 0.40
Nodes (5): f1-score, precision, recall, support, 0

### Community 57 - "Holdout Class-1 Precision & Recall"
Cohesion: 0.40
Nodes (5): f1-score, precision, recall, support, 1

### Community 58 - "Holdout Anomaly Disagreement Counts"
Cohesion: 0.40
Nodes (5): anomaly, anomaly_without_classification, classification_without_anomaly, flagged, n

### Community 59 - "Holdout Macro Average Metrics"
Cohesion: 0.40
Nodes (5): f1-score, precision, recall, support, macro avg

### Community 60 - "Verified Incumbent Model Checksums"
Cohesion: 0.40
Nodes (5): model_hashes_verified, anomaly, classification, cluster, regression

### Community 61 - "Holdout Regression Summary"
Cohesion: 0.40
Nodes (5): regression, mae, n, r2, rmse

### Community 62 - "DBSCAN Evaluation (eps=0.50)"
Cohesion: 0.40
Nodes (5): counts, coverage, eps, standard_space_silhouette, 0.5

### Community 63 - "DBSCAN Evaluation (eps=0.75)"
Cohesion: 0.40
Nodes (5): counts, coverage, eps, standard_space_silhouette, 0.75

### Community 64 - "DBSCAN Evaluation (eps=0.90)"
Cohesion: 0.40
Nodes (5): coverage, eps, standard_space_silhouette, dbscan, 0.9

## Knowledge Gaps
- **476 isolated node(s):** `component`, `version`, `features`, `sklearn_version`, `split_id` (+471 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **3 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `classification` connect `Phase 3 Validation Comparison Schema` to `Classification Budget Threshold Metrics`?**
  _High betweenness centrality (0.011) - this node is a cross-community bridge._
- **Why does `cluster` connect `Phase 3 Clustering Comparison Schema` to `DBSCAN Evaluation (eps=0.90)`, `Robust K-Means k=2 Metrics`, `Phase 3 Validation Comparison Schema`?**
  _High betweenness centrality (0.011) - this node is a cross-community bridge._
- **Why does `comparison` connect `Classification Budget Threshold Metrics` to `Phase 3 Validation Comparison Schema`?**
  _High betweenness centrality (0.010) - this node is a cross-community bridge._
- **Are the 3 inferred relationships involving `Store` (e.g. with `Limits` and `Workspace`) actually correct?**
  _`Store` has 3 INFERRED edges - model-reasoned connections that need verification._
- **What connects `component`, `version`, `features` to the rest of the system?**
  _496 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Core ML Pipelines & Artifacts` be split into smaller, more focused modules?**
  _Cohesion score 0.07080745341614907 - nodes in this community are weakly interconnected._
- **Should `Classification Budget Threshold Metrics` be split into smaller, more focused modules?**
  _Cohesion score 0.10267857142857142 - nodes in this community are weakly interconnected._