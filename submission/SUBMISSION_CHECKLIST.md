# Final Submission Checklist — JalRakshak

- [x] Separate standalone `JalRakshak_Final_Submission/` folder created (original `Muse/` workspace, servers, live DB, and Git history preserved untouched)
- [x] Four member folders created: `Member_1/`, `Member_2/`, `Member_3/`, `Member_4/`
- [x] Member 1 complete: Ridge implementation (commented), `run_member1.py`, `regression.json`, 2 charts, 5 docs (`README`, `CODE_EXPLANATION`, `PREPROCESSING_EXPLANATION`, `MODEL_RESULTS`, `VIVA_QUESTIONS`)
- [x] Member 2 complete: RF + IF implementations (commented), `phase3_finalize.py`, `run_member2.py`, `classification.json`, `anomaly.json`, 4 charts, 5 docs
- [x] Member 3 complete: Data audit (with CRLF parity fix), K-Means (commented), `member3_eda.py`, `test_member3.py`, `run_member3.py`, verified `235/57/14/350` disagreement counts, 8 charts (+ `validation_profiles.png`), 5 docs
- [x] Member 4 complete: FastAPI backend (16 modules), 7 test suites, `operations-frontend/`, `connect-frontend/`, `frontend/`, native `android-app/` (from `origin/feature/android-app`), 7 docs (`README`, `CODE_EXPLANATION`, `SYSTEM_ARCHITECTURE`, `API_EXPLANATION`, `DATABASE_EXPLANATION`, `AI_ANALYST_EXPLANATION`, `VIVA_QUESTIONS`)
- [x] Mandatory `Shared_Resources/DATA_PREPROCESSING.md` (all 20 sections + 4-model comparison table)
- [x] `Shared_Resources/`: artifacts (4 production + 8 comparators), aggregate evaluations, `DATA_DICTIONARY.md`, `DATASET_ACQUISITION.md`, `MODEL_LIMITATIONS.md`, `REFERENCES.md`, `API_CONTRACT.md`, `MOBILE_API_CONTRACT.md`, `BACKEND_HANDOFF.md`, `DUAL_PORTAL_INTEGRATION.md`, `PHASE3_RESULTS.md`, `requirements*.txt`, `.env.example`, sanitized `GRAPH_REPORT.md`
- [x] All 13 actual scientific charts generated at 180 DPI (no fabricated data, no model retraining) and copied to `Presentation/charts/`
- [x] `Presentation/` populated read-only from `Muse/presentation/` (`PPTX`, `PDF`, `Presentation_Script.md`, `Judge_QA.md`, `charts/`)
- [x] Root docs created: `README.md`, `SETUP_GUIDE.md`, `PROJECT_REPORT.md`, `SUBMISSION_CHECKLIST.md`, `MEMBER_CONTRIBUTIONS.md`, `ARTIFACT_MANIFEST.md`
- [x] Zero secrets, API keys, passwords, `.env`, `.private/`, `*.sqlite*`, raw/unverified-license CSVs, `frontend/evaluation_snapshot.json`, `__pycache__`, `node_modules`, Gradle caches, or duplicate screenshots
- [x] Zero Git commits or pushes performed without approval
- [ ] **Manual item (external environment):** Build Android APK on a machine with Android Studio / SDK / Gradle (`android-app/` source is included verbatim from `origin/feature/android-app`)
- [ ] **Manual item (legal):** Verify live Kaggle license page before redistributing raw `water_potability.csv`
