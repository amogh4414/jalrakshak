# JalRakshak — Final Project Report

> **Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.**

## 1. Executive Summary

JalRakshak is an end-to-end, honest water-quality screening and investigation-management prototype designed for community reporting, operator screening, and administrative laboratory-prioritization workflows. Organized into four workstreams following the official Student Challenge Booklet, it combines **four distinct ML pipelines** (Ridge Regression, Random Forest Classification, Isolation Forest Anomaly Detection, and scaled K-Means Clustering) with a **FastAPI multi-role backend**, **SQLite transactional workflow engine**, **grounded Gemini AI Analyst**, **web portals (`Operations`, `Connect`, and `v3 Console`)**, and a **native Kotlin/Jetpack Compose Android application**.

A core engineering principle governs the entire project: **scientific honesty over inflated claims**. Weak predictive signals (`pH R² = 0.007`, `K-Means silhouette = 0.075`), missing hazards (no pathogens or heavy metals), unresolved source units, and unverified dataset redistribution rights are all documented plainly and surfaced directly inside the application UI and API responses.

## 2. Dataset & Methodology

- **Source:** *Water Quality / Water Potability* (Aditya Kadiwal, Kaggle; audited via pinned GitHub mirror, SHA-256 `904004bde729bfe3d2e195f46343bceead09e32a0eb95bb8184e7e20e029b2bf`).
- **Dimensions:** `3,276` rows × `10` columns (`9` numeric physicochemical measurements + binary `Potability`), `0` duplicates, `0` conflicting vectors, `0` negative/non-finite values.
- **Missingness:** `ph` `491` (`15.0%`), `Sulfate` `781` (`23.8%`), `Trihalomethanes` `162` (`4.9%`). Missingness-only shortcut check yielded ROC-AUC **`0.480`**.
- **Split:** Stratified 60/20/20 (`seed=42`): `1,965` train / `655` validation / `656` test (`split_id`: `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`).
- **Leakage controls:** Train-only `SimpleImputer(strategy="median")` and `StandardScaler` (for Ridge/Logistic/K-Means only); `ph` dropped (never imputed) as regression target; `Potability` strictly isolated from unsupervised Isolation Forest and K-Means; outliers intentionally preserved. Full 20-step documentation: [`Shared_Resources/DATA_PREPROCESSING.md`](Shared_Resources/DATA_PREPROCESSING.md).

## 3. Experimental Results (Holdout Set)

### Member 1 — pH Regression
- **Selected:** `Ridge(alpha=1.0)` (train-only median + `StandardScaler`, `n_train=1,678`).
- **Holdout (`n=548`):** MAE **`1.236`**, RMSE **`1.609`**, **R² `0.007`** (median baseline MAE `1.237`; RF comparator MAE `1.237`, R² `-0.018`).
- **Finding:** Cross-feature correlation with pH is very weak (`|Spearman r| <= 0.106`). Phase 3 Extra Trees and Gradient Boosting also failed to beat Ridge by the registered 2% MAE threshold.

### Member 2 — Classification & Anomaly Detection
- **Classifier:** `RandomForestClassifier(n_estimators=240, min_samples_leaf=5, random_state=42)` targeting class `0` (`event_class=0`) under a 40% validation review cap (`thr=0.6553`).
- **Holdout (`n=656`):** class-0 precision **`0.735`**, recall **`0.458`**, F1 **`0.564`**, AP **`0.731`**, ROC-AUC **`0.666`**, balanced accuracy `0.600`. Confusion matrix `[[183, 217], [66, 190]]`. Logistic comparator AP `0.605`.
- **Anomaly detector:** `IsolationForest(n_estimators=180, contamination='auto', random_state=42)` fitted strictly on the 9 measurement columns; 90th-pct validation cutoff `0.4884`.
- **Holdout (`n=656`):** **`71` flagged (`10.8%`)**. Flag rates describe rarity, not confirmed contamination.

### Member 3 — Clustering & Disagreement Analysis
- **Clustering:** `KMeans(n_clusters=2, init='k-means++', n_init=15, random_state=42)` with train-only median + `StandardScaler`.
- **Validation sweep (`k=2..6`):** `k=2` won on silhouette (`0.0743`, ARI `0.765`, counts `[291, 364]`). Holdout silhouette **`0.0747`** (`[295, 361]`). Note: `k=3` showed higher multi-seed stability (mean ARI `0.931`) in Member 3's extended EDA.
- **Profiles:** Cluster 0 `"Higher dissolved solids profile"` (median Solids `26,931`); Cluster 1 `"Lower dissolved solids profile"` (median Solids `16,717`). Post-hoc `Potability=0` rates flip across splits, proving clusters do not leak labels.
- **Verified Classification vs Anomaly Disagreement (`n=656`):**
  - Classifier only: **`235`** (`172` y=0, `63` y=1)
  - Anomaly only: **`57`** (`28` y=0, `29` y=1)
  - Both flagged: **`14`** (`11` y=0, `3` y=1)
  - Neither flagged: **`350`** (`189` y=0, `161` y=1)
  - Canonical demo cases: `WQ-0047` (classifier-only) and `WQ-0113` (anomaly-only).

### Member 4 — Integrated Platform
- **FastAPI Backend (`jalrakshak/`):** Loopback (`member4_api:app`) and authenticated (`public_app:app`) entry points; `load_models()` verifies `sklearn_version`, feature schemas, and matching `split_id`.
- **Security & RBAC:** `scrypt` password hashing, `__Host-jal_session` browser cookies, Keystore-encrypted Android Bearer tokens (`m1_...`), `X-Jalrakshak-Request: 1` CSRF guard, `X-Jalrakshak-Job` scoping, rate limits, and 3 isolated roles (`village`, `operator`, `admin`).
- **Transactional Investigation Lifecycle:** Complaint `CMP-...` → Admin approval → blank Job → Screening → Versioned Report → Admin Approval → Corrective-Work Decision (`WRK-XXXXXX`) / local Government Referral → Verification → Resolution & Public Summary, synchronized via SQLite WAL + `BEGIN IMMEDIATE` transactions.
- **Grounded AI Analyst:** 7 modes using optional Gemini 3.5 Flash strictly for section-ID selection; server templates render all numbers and disclaimers, with automatic deterministic fallback.
- **Clients:** Operations Portal (`8081`), Connect Portal (`8082`), v3 Editorial Console (`frontend/`), and native Kotlin/Jetpack Compose Android app (`android-app/`).

## 4. Verification Summary

- All 16 backend Python modules compile cleanly; Member 1–3 standalone runners verified via relative paths.
- All 13 scientific visualizations generated from actual dataset, predictions, and frozen artifacts (and copied to `Presentation/charts/`).
- All 4 production model SHA-256 hashes verified verbatim against Phase 3 `holdout.json`.
- Zero secrets, `.env` files, live SQLite DBs, raw datasets, or personal citizen records exist in this submission folder.
- Note: Native Android APK compilation requires Android Studio/SDK/Gradle (not present on this PC).

## 5. Future Work

1. Prospective field validation with site/date/region IDs and certified microbiological/heavy-metal laboratory labels.
2. Verified source units (`mg/L` vs `ppm`) before any real-world deployment.
3. Complaint photo attachment backend endpoint (noted by Connect portal).
4. Cross-job admin activity timeline endpoint and expanded `/api/v1/evaluation/metrics` payload.
5. Automated CI running Python tests + Android `testDebugUnitTest` + Graphify regeneration on every PR.
