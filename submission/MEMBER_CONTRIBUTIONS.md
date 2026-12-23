# Member Contributions & Ownership Map

Honest attribution matching the project's actual Git branches, scripts, and handoff records. No contributions are fabricated or reassigned.

| Member | Branch | Primary Files Owned | Shared Dependencies Used |
|---|---|---|---|
| **Member 1 — Regression** | `member-1-regression` | `jalrakshak/member1_regression.py`, `evaluation/regression.json`, `artifacts/regression.{joblib,json}` + `comparators/regression-*.joblib` | `jalrakshak/schema.py` (`PH_FEATURES`), `jalrakshak/training.py`, Member 3's frozen `data/cleaned.csv` (`split_id`) |
| **Member 2 — Classification & Anomaly** | `member-2-classification-anomaly` | `jalrakshak/member2_screening.py`, `jalrakshak/phase3_finalize.py`, `evaluation/{classification,anomaly}.json`, `artifacts/{classification,anomaly}.{joblib,json}` + `comparators/classification-*.joblib` | `jalrakshak/schema.py` (`FEATURES`), `jalrakshak/training.py`, Member 3's frozen `data/cleaned.csv` (`split_id`), `phase3_validate.py` |
| **Member 3 — Data Audit, EDA & Clustering** | `member-3-clustering` & `member-3-clustering-work` (`26320d8`, author `adithya23-glitch`) | `jalrakshak/member3_data.py` (incl. CRLF parity fix), `jalrakshak/member3_clustering.py`, `jalrakshak/member3_eda.py`, `jalrakshak/test_member3.py`, `Member_3/EXTENDED_EDA_REPORT.md`, `evaluation/{dataset_audit,cluster,member3_eda}.json`, `artifacts/cluster.{joblib,json}` + `comparators/cluster-*.joblib` | `jalrakshak/schema.py`, `jalrakshak/training.py`; provides the frozen `split_id` consumed by Members 1, 2, and 4 |
| **Member 4 — Integration, Backend, Portals & Android** | `member-4-integration`, `feature/mobile-api` (`512d5e3`), `feature/android-app` (`2609d1d`) | `jalrakshak/{member4_api,public_app,workspace,investigations,investigations_api,analyst_api,gemini_analyst,schema,training}.py`, `test_*.py`, `operations-frontend/`, `connect-frontend/`, `frontend/`, `android-app/`, `API_CONTRACT.md`, `MOBILE_API_CONTRACT.md`, `BACKEND_HANDOFF.md` | Loads all 4 trusted model artifacts from `artifacts/` without retraining |

## Shared Files & Coordination Notes

- `jalrakshak/schema.py` and `jalrakshak/training.py` are shared across all four members (stored once in `jalrakshak/` and imported cleanly by `Member_1`–`Member_3` runners).
- `jalrakshak/phase3_validate.py` and `jalrakshak/phase3_finalize.py` audit and verify all four members' incumbent artifacts together.
- `Presentation/` assets were generated in `Muse/presentation/` and copied read-only without modifying the originals.
- The scientific evaluation figures are stored once under the corresponding numbered member's `evaluation/` directory.
