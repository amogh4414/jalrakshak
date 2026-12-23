# Phase 3 model comparison and explainability

**Decision:** Retain the Phase 2 classifier, pH regressor, Isolation Forest and K-Means pipelines, with their original thresholds and split. Phase 3 adds measurement-deviation context and a validation PCA view. All results are screening indicators. JalRakshak cannot certify drinking water.

## Classification and review budget

Class 0 is the majority in training (1,198 of 1,965 rows) and is the class of interest for follow-up. Compared unweighted, balanced, and explicitly class-0-weighted configurations on the frozen validation set. LightGBM, XGBoost and CatBoost were absent from the environment. Used scikit-learn histogram gradient boosting as the dependency-free boosting comparison within the project stack.

| Model | Class-0 precision | Class-0 recall | Average precision |
|---|---:|---:|---:|
| Random Forest incumbent | 0.7395 | 0.4825 | 0.7411 |
| Logistic Regression | 0.6221 | 0.4075 | 0.6033 |
| Balanced Logistic Regression | 0.6221 | 0.4075 | 0.6052 |
| Balanced Random Forest | 0.7519 | 0.4925 | 0.7392 |
| Class-0-weighted Random Forest | 0.7405 | 0.4850 | 0.7475 |
| Histogram Gradient Boosting | 0.7290 | 0.4775 | 0.7305 |
| Balanced Histogram Gradient Boosting | 0.7328 | 0.4800 | 0.7297 |

The table uses the 40% validation review cap. The incumbent uses its persisted cutoff. The selection rule required at least a one-point recall gain, no more than two points of precision loss, and no average-precision decline. Balanced Random Forest gained four class-0 detections and improved precision at this operating point, with the average precision falling slightly. Class-0 weighting improved average precision by 0.0064 with one additional detected validation row. Keep these as sensitivity observations.

| Incumbent validation review cap | Precision | Recall |
|---:|---:|---:|
| 30% | 0.755 | 0.370 |
| 40% (current policy) | 0.739 | 0.483 |
| 50% | 0.725 | 0.593 |
| 60% | 0.705 | 0.693 |

The 50% option recovered 44 more class-0 validation rows while sending 66 more total samples for review relative to the persisted policy. The deployment retains the agreed review workload. These figures describe the validation labels and the cost of changing thresholds. They do not quantify lab yield or health risk.

## pH and clustering

| Regression model | Validation MAE | Validation RMSE |
|---|---:|---:|
| Median | 1.225 | 1.568 |
| Ridge incumbent | 1.215 | 1.553 |
| Random Forest | 1.238 | 1.597 |
| Gradient Boosting | 1.231 | 1.583 |
| Extra Trees | 1.216 | 1.561 |

pH targets were left missing and those rows excluded from regression evaluation. The two new estimators were tested for nonlinear signal from the other eight measurements. Neither cleared Ridge's error, much less the 2% MAE improvement criterion with no RMSE increase. Held-out Ridge R² remains 0.007.

Robust scaling improved K-Means k=2 alternate-seed agreement (ARI 0.899 vs 0.765), but silhouette in the same standard-scaled comparison space fell from 0.0743 to 0.0675. Robust K-Means scored 0.0950 in its own geometry. Scores across different geometries are not directly comparable. Every evaluated DBSCAN radius yielded one assigned group plus noise on validation. Its assigned coverage ranged from 53.3% to 98.3%, leaving silhouette undefined for the assigned points. The [PCA figure](frontend/validation_profiles.png) projects the two K-Means assignments into a common train-fitted view. PC1 and PC2 capture 26.5% of training variance.

## What changed in the dashboard

Flagged samples now show up to three observed measurements most distant from their training medians in training interquartile ranges. The explanation includes the original measurement, reference median and direction. Missing inputs and zero-width reference ranges do not contribute. These are descriptive comparisons. The independent detector still decides rarity from the joint pattern. The model analytics view includes the PCA figure.

## Audit

- [Validation results](evaluation/phase3/validation.json) include all models, threshold points, clustering settings and registered criteria. The validation script uses the frozen training and validation partitions. Matplotlib 3.11.0 generated the figure and is needed only to rerun the exploratory plot.
- [Holdout verification](evaluation/phase3/holdout.json) checks the four original model hashes and the unchanged split. Phase 2 already reported this holdout. Phase 3 chose settings without using it and reran the retained pipelines after selection.
- [Demo samples](evaluation/demo_samples.csv) still replay both directions of disagreement. WQ-0047 is classifier-only and WQ-0113 is anomaly-only. All 292 previously published disagreement IDs were reproduced.
- Dataset provenance and source-unit limitations remain as documented in the [Phase 2 README](README.md). Clustering separation and pH predictive signal remain weak. There is no lab-confirmed anomaly label or external holdout.
