# JalRakshak proposed architecture

```mermaid
flowchart LR
  UI[Antigravity sample form] --> API[Local validation and inference API]
  API --> R[Member 1 regression]
  API --> A[Member 2 classifier and independent anomaly detector]
  API --> C[Member 3 clustering]
  R --> S[Follow-up summary]
  A --> S
  C --> S
  S --> UI
```

Use Python, pandas, scikit-learn and Joblib for the models, FastAPI for local inference, and a static responsive HTML/CSS/JS frontend served from the same application. Use simple CSS or canvas for charts and local assets for offline operation. Load trusted version-matched artifacts at startup. Model owners develop and evaluate independently against the same split manifest. Runtime has no external services or training dependency.

## Data and evaluation

- M3 audits data types, duplicate and near-duplicate samples, missingness, class proportions, distributions, plausible units and outliers. Preserve physically plausible extremes for the anomaly detector. Export cleaned numeric data with stable row IDs, verbatim labels and explicit nulls. No categorical inputs are expected.
- Use a fixed 60/20/20 stratified train/validation/test split after duplicate audit. Keep exact or suspected duplicate groups together, or deduplicate under a documented rule. Keep all samples from the same source together if source IDs become available. Fit transformations only on train, pick all settings on validation and open test once. Validate chronologically if using dated operational records. Kaggle provides no established time or location split.
- Use train-only median imputation per component. Scale inside Ridge, Logistic Regression and K-Means pipelines. Allow genuine extremes and flag extrapolation. Never impute the regression target, condition imputation on the label, pass Potability or row IDs into features, or use regression estimates to silently fill other model inputs. Compare performance with and without imputed inputs and document possible missingness bias.

| Output | Plan | Evidence and explanation |
|---|---|---|
| Parameter estimate | Compare Ridge and Random Forest Regressor to a median dummy. Start with pH as a candidate plus conductivity and turbidity. Choose by largest proportional validation MAE improvement on a common measured-target validation subset, provided support is adequate. If none improves, retain pH with a weak-baseline warning and show actual comparisons. | MAE and RMSE in native units and R² on held-out measured targets, with row counts and dummy scores. Estimate always excludes the target from its inputs. When observed, show measured minus estimated value. Use a validation reference for unusually large errors only if the model beats its baseline. |
| Dataset-label category | Compare Logistic Regression and Random Forest Classifier to a class-prior dummy. Explicitly use class 0 as the event for follow-up. Choose validation threshold against an agreed demo review budget, using recall and precision at that budget. | Confusion matrix and per-class precision/recall/F1, average precision, review fraction and class-0 recall. If score is displayed, call it a model score and state what it ranks. Use held-out permutation importance for interpretation after model selection, without retuning. |
| Unusual pattern | Fit Isolation Forest on training measurements only. Fix higher score as more unusual, and flag above a validation score quantile chosen against a stated review budget. | Report anomaly flag rate on unmodified holdout. Use held-out paired perturbation cases only as a labeled sensitivity demonstration. There is no anomaly ground truth. Show observed feature deviations from reference medians as context, without claiming they caused the detector's decision. |
| Similar profile | Fit scaled K-Means for k=2–6. Prefer validation silhouette with sensible cluster sizes and similar results across seeds. Use PCA only for visualization and fit it on train. | Test silhouette where defined, cluster counts, profile medians in original units and optional seed stability. Explain assignment through nearest centroid and representative characteristics. Label clusters descriptively after inspecting training profiles. |

Select regression target, classifier threshold, anomaly cutoff, cluster count and UI escalation eligibility without looking at test. A missingness-only classifier can reveal a dataset collection shortcut. Avoid label-driven cleaning, duplicate spillover, target proxies, pruning away valid unusual samples, and training-set metrics presented as holdout results. Keep demo fixtures separate from model selection.

## Integration contract to freeze by minute 45

- **Input** `POST /api/v1/screen` accepts a JSON object with optional `sample_id` and nine canonical measurement keys. Use fixed source units from the dictionary. `GET /health` exposes artifact readiness. No `Potability` input. Numbers must be finite, pH must be within 0–14, and other measurements must be nonnegative. Unknown keys, wrong unit declarations and invalid values return field-level 422 errors. pH bounds are a prototype input rule. Values outside training support prompt an extrapolation warning, not a regulatory failure.
- Allow nulls for fields with demonstrated missing-input support. Initially permit at most one missing field per request, including the regression target if in the allowlist. Expand only with validation evidence. If a component's required predictors are missing, mark it unavailable and give a reason. A missing regression target can still be estimated from observed predictors, while the residual is unavailable. If required inputs are broadly inadequate, return an incomplete screen and request measurements.
- **Output** versioned object with `sample_id`, `schema_version`, `status` (complete/partial/unavailable), and four blocks. `regression` gives target, unit, estimate, observed and residual. `classification` gives dataset label, class-0 score and decision threshold. `anomaly` gives score, cutoff and flag. `cluster` gives ID, profile label and salient median comparisons. Each block has status and artifact version, with nulls and a reason when unavailable. Top-level `summary` contains action, reasons and data-quality flags. Use 503 if no inference components can load. Preserve valid component results on partial failure.
- **Policy** if supported classifier or anomaly flags, show “Prioritize lab follow-up” and name the trigger. A high residual can prompt measurement verification where validated. If the inputs are incomplete or out of training support, prominently request verification or more measurements and report any available signals with that context. Otherwise show “No model flag in this screen.” Every result carries “Screening only. Confirm with appropriate laboratory testing. This tool cannot certify drinking water.” No cluster or unvalidated score can trigger a safety decision.
- **Owner bundle** Joblib pipeline(s), JSON manifest with ordered inputs/units/null policy, versions, split ID, model settings, thresholds, task metrics and profile or reference metadata as applicable, a short usage note, and one fixture with expected outputs and numeric tolerances. Owner inference uses the fitted pipeline and handles optional output fields consistently. M4 verifies golden fixture parity.

## Antigravity handoff and demo

Design an operator console with a compact labeled sample form, an action and reasons panel, and four compact evidence cards ordered by the question each answers. Use a clear typographic hierarchy, ample spacing, measured-versus-estimated annotation and text plus icon status. Use cautious neutral wording and reserve warning color for follow-up or validation. Keep limitation text visible alongside results. Build loading, incomplete, invalid and unavailable states. Use charts only when they help read a profile comparison.

Verify four fixtures end-to-end: ordinary held-out sample, classifier/detector disagreement, missing measurement, and invalid input. If a labeled disagreement example is engineered, identify the perturbation explicitly. M4 confirms cards reflect actual artifact outputs and the form works offline in the demo environment. If time remains, add a small review queue with reasons per sample and show how many samples would be referred. Claim label agreement and observed review volume only.
