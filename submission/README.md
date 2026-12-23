# JalRakshak — Final Hackathon Submission

**Intelligent Water Quality and Contamination Monitoring**<br>
*Social Cause: Clean water and public health · Machine Learning Hackathon (Student Challenge Booklet)*

> **Evidence boundary:** Screening prototype only. Confirm findings with appropriate laboratory testing. **This tool cannot certify drinking water.**

---

## Verified Problem Statement

From the official Student Challenge Booklet (*01. Project JalRakshak*):

> "Develop a Machine Learning-based water monitoring prototype that analyses water-quality measurements, predicts a selected water-quality indicator or potability category, detects unusual samples and groups samples with similar characteristics. The system must clearly communicate that its outputs are screening indicators and not official drinking-water certification."

## Four Workstreams

| Folder | Member | Primary Responsibility | Key Deliverables |
|---|---|---|---|
| [`Member_1/`](Member_1/README.md) | Member 1 | Water-parameter regression (`Ridge`) | `member1_regression.py`, `run_member1.py`, 2 evaluation charts, 5 docs, 22+ viva Q&A |
| [`Member_2/`](Member_2/README.md) | Member 2 | Classification (`RandomForest`) & anomaly detection (`IsolationForest`) | `member2_screening.py`, `phase3_finalize.py`, `run_member2.py`, 4 charts, 5 docs, 24+ viva Q&A |
| [`Member_3/`](Member_3/README.md) | Member 3 | Shared data audit, split, EDA & clustering (`KMeans`) + disagreement analysis | `member3_data.py`, `member3_clustering.py`, `member3_eda.py`, `test_member3.py`, 8 charts, 5 docs, 24+ viva Q&A |
| [`Member_4/`](Member_4/README.md) | Member 4 | Backend API, SQLite auth/RBAC/workflows, AI Analyst, 3 web portals, Android app & tests | FastAPI backend, `operations-frontend`, `connect-frontend`, `frontend`, `android-app`, 7 test suites, 7 docs, 24+ viva Q&A |

## System Architecture

```text
Citizen (village)         Operator                    Administrator
   │                         │                              │
   ├── Connect Portal (8082) ├── Operations Portal (8081)   ├── Operations Portal (8081)
   └── Android App (HTTPS)   └── Android App (HTTPS)        └── Android App (HTTPS)
            │                         │                              │
            └─────────────── Same-Origin Proxy / Dev Tunnels HTTPS ──┘
                                      ▼
                     FastAPI `jalrakshak.public_app:app` (port 8000)
          ┌───────────────────────────┼──────────────────────────────┐
          ▼                           ▼                              ▼
  Auth / RBAC / Jobs         4 Frozen ML Pipelines         Grounded AI Analyst
  SQLite WAL (.private)    (Ridge · RF · IF · K-Means)   (Gemini 3.5 Flash ID-select
  CMP → Job → Report →     Shared_Resources/artifacts/    + deterministic fallback)
  WRK / Referral txns
```

## Running the consolidated project

Use the [repository quickstart](../README.md#run-locally) or [member demonstrations](SETUP_GUIDE.md).
Source files, Android Studio project, shared artifacts and model evaluation live at the repository root.
This folder holds the academic handbooks, annotated reports and presentation.

## Headline Model Results (Holdout Test Set)

| Component | Algorithm | Key Holdout Metric | Honest Interpretation |
|---|---|---|---|
| pH Regression (M1) | `Ridge(alpha=1.0)` | MAE **`1.236`**, RMSE `1.609`, **R² `0.007`** (`n=548`) | Weak signal (median baseline MAE `1.237`); context only |
| Classification (M2) | `RandomForestClassifier` (`n=240`) | Class-0 P **`0.735`**, R **`0.458`**, F1 **`0.564`**, AP `0.731` (`n=656`) | Ranks dataset labels; misses 217/400 class-0 rows at 40% cap |
| Anomaly Detection (M2) | `IsolationForest` (`n=180`) | Flagged **`71 / 656`** (`10.8%`, cutoff `0.4884`) | Unsupervised rarity only; no anomaly ground truth |
| Clustering (M3) | `KMeans(k=2)` | Silhouette **`0.075`**, counts `295 / 361` | Weak overlap (`PC1+PC2 = 26.5%`); descriptive only |

**Verified Held-Out Signal Disagreement (`n=656`):** Classifier only **`235`** · Anomaly only **`57`** · Both **`14`** · Neither **`350`**.

## Application Workflow & Live Demonstration

1. **Citizen (`village`)** registers on Connect (`8082` or Android), awaits Admin verification, then submits a water concern (`CMP-...`).
2. **Admin** verifies the complaint and creates a blank linked investigation job, assigning an **Operator**.
3. **Operator** signs in, enters 9 measurements (or uploads CSV), screens through all 4 ML models, optionally asks the **Grounded AI Analyst**, drafts and submits a versioned investigation report.
4. **Admin** reviews and approves the report, records a **corrective-work decision** (creating `WRK-XXXXXX` atomically inside a SQLite transaction synced with the original `CMP-...` timeline), optionally prepares a local **government referral**, verifies completion, and resolves the complaint.
5. **Citizen** tracks progress on `CMP-...` and reads the reviewed public summary — raw job internals remain hidden.

## Known Limitations

See [`Shared_Resources/MODEL_LIMITATIONS.md`](Shared_Resources/MODEL_LIMITATIONS.md). The prototype cannot certify drinking water, lacks microbiological/heavy-metal data, carries unresolved source units, and exhibits weak pH/cluster signal. The original potability rows stay local pending license verification; see [`Shared_Resources/DATASET_ACQUISITION.md`](Shared_Resources/DATASET_ACQUISITION.md).
