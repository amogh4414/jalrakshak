# Artifact Manifest — JalRakshak Final Submission

All `.joblib` pipelines below are copied verbatim (zero retraining) from the verified Phase 3 bundle and share identical `sklearn_version: "1.9.1"` and frozen `split_id: "44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad"`.

> **Security notice:** Only load Joblib artifacts produced by this project and distributed through a trusted path.

## Production Pipelines (`artifacts/`)

| Artifact | Owner | Algorithm & Key Hyperparameters | Size (bytes) | Verified SHA-256 |
|---|---|---|---:|---|
| `regression.joblib` | Member 1 | `Pipeline(SimpleImputer(median), StandardScaler, Ridge(alpha=1.0))` | 1,296 | `7d29cb20aebab90be50aaf76769cd9d1cd88091a7b3e6d3c4932bdb28c68e39f` |
| `classification.joblib` | Member 2 | `Pipeline(SimpleImputer(median), RandomForestClassifier(n_estimators=240, min_samples_leaf=5, max_features='sqrt', class_weight=None, random_state=42))` | 1,644,638 | `9564ec51a4b6872b09c93a0a441577587ab084555621e066882f2b8abf7a26aa` |
| `anomaly.joblib` | Member 2 | `Pipeline(SimpleImputer(median), IsolationForest(n_estimators=180, contamination='auto', max_samples='auto', random_state=42))` | 561,370 | `7c13d66301fd907afdfa9114bbfab3c64e20d7cd71e9b494b32480b5ce65a50f` |
| `cluster.joblib` | Member 3 | `Pipeline(SimpleImputer(median), StandardScaler, KMeans(n_clusters=2, init='k-means++', n_init=15, random_state=42))` | 2,306 | `de616eefb9b1a719230330bb63b33e4c84cc20b645702d1d5dd88c2117285ff9` |

### Associated Manifests
- `regression.json` — `target: "ph"`, `unit: "pH"`, `features: PH_FEATURES (8)`, `validation_beats_median: true`, `validation_r2: 0.0180`
- `classification.json` — `event_class: 0`, `threshold: 0.655286688822873`, `features: FEATURES (9)`
- `anomaly.json` — `cutoff: 0.488370142331003`, `score_direction: "higher_is_more_unusual"`, includes Phase 3 `deviation_reference` (train Q1, median, Q3)
- `cluster.json` — `selected_k: 2`, `validation_silhouette: 0.0742779132353934`, `profiles`, `reference_medians`

## Comparator Pipelines (`artifacts/comparators/`)

| Artifact | Size (bytes) | Verified SHA-256 |
|---|---:|---|
| `classification-logistic.joblib` | 1,473 | `b7e23e939ea59aa474bccfccfed797f6ad91ab74e17aaaf3aa3bba6961740cba` |
| `classification-prior.joblib` | 888 | `cd2f20205685488fd9a1f1a9d7e2b8ffc3b641d292fa47c9fc4b069db4f7dd3c` |
| `cluster-3.joblib` | 2,669 | `ec2c98aecf589e2d34991ebae25be7fd9288c312ef9de155ab5ae1eea0abe555` |
| `cluster-4.joblib` | 2,933 | `774d38144c37cc67ea277795e01a90f70763b31dc2592629d85d3323dc220` |
| `cluster-5.joblib` | 3,136 | `d5494497575c61805b39d6fb3625ccde245e1aee67a17ab8f8431aa908791b6b` |
| `cluster-6.joblib` | 3,316 | `57f791e9268016f5fb08539fe10d8777823fb6faa2ba5a88799da1e3ab78a2c4` |
| `regression-median.joblib` | 798 | `9b64debe39178cab486343d763ef8d4043debe03281bd392a6d72cbf88c83d5b` |
| `regression-random_forest.joblib` | 878,936 | `340f481fd8f2c447de37458cb409137cbe634f7f749091ab871b8c74da44905d` |

## Dataset Reference Checksums (Not Redistributed)

| File | SHA-256 | Notes |
|---|---|---|
| `water_potability.csv` | `904004bde729bfe3d2e195f46343bceead09e32a0eb95bb8184e7e20e029b2bf` | Raw audited input (3,276 × 10) |
| `cleaned.csv` (`split_id`) | `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad` | Frozen 60/20/20 stratified split (CRLF) |
