# Member 4 — Dashboard Guide: Decision Logic, Job Isolation, AI Analyst & Reports

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

**Your viva responsibility:** Final screening decision precedence (`member4_api.py`), dashboard integration, Default Demo Job (`5` samples) vs empty operational jobs, AI Analyst Gemini guardrails, versioned investigation reports, `CMP`/`WRK` tracking, admin review & citizen publication boundary.

---

## Key Architecture Facts to Know Cold (Verified From Backend & UI)

### 1. Final Outcome Precedence (`member4_api.py:173-181`)
1. **`verify_measurements`** if ANY `data_quality_flags` (missing supported field, outside training min/max, or `ready < 4`). **Explains `WQ-0015` (`cls=0.799`, missing `Sulfate`)!**
2. **`review_for_followup`** if `flags == []` AND (`classification_flag OR anomaly_flag`). **Explains `WQ-0113` (`cls=0.532`, `ano=0.490`)!**
3. **`no_model_flag`** otherwise (always shown with `"not certified safe"`).

### 2. Default Demo Job Summary (`demo-default-water-screening`, `is_demo = 1`)
- **`5` samples:** **`3`** `review_for_followup` (`WQ-0047`, `WQ-0113`, `WQ-2750`), **`1`** `verify_measurements` (`WQ-0015`), **`1`** `no_model_flag` (`WQ-0315`).
- New operational jobs (`is_demo = 0`) always start **completely empty** (`0` samples, `0` history).

### 3. AI Analyst Evidence-Grounding (`analyst_api.py` + `gemini_analyst.py`)
- **Zero freeform generation:** Backend computes all prose and numbers deterministically; Gemini (`gemini-3.5-flash` default) **only returns a JSON enum list of section IDs** (`response_json_schema`).
- Without an API key or on timeout/429/error, gracefully falls back to **HTTP `200 deterministic`** — never HTTP `503`! (Only missing ML models trigger `503`.)
- `GEMINI_API_KEY` stays strictly server-side and is scrubbed (`"[redacted]"`) from questions.

### 4. Reports, `CMP`/`WRK` Tracking & Privacy Boundary
- `CMP-XXXXXXXX` → 1 blank job → 1 versioned report (`investigation_report_versions`, optimistic lock `version`, HTTP `409` on conflict) → at most 1 work order (`WRK-000001`).
- **Government referrals are INTERNAL RECORDS ONLY** — no external transmission channel exists.
- **Citizen view (`for_village=True`)** strips raw samples, ML scores, `job_id`, `reviewed_by`, and referrals; shows only `published_summary.text` after admin approval.
- **Exports:** Approved report JSON (`/api/v1/admin/reports/{id}/export`), job JSON (`/api/v1/jobs/export`), client CSV, Markdown (`.md`), and browser Print/Save-as-PDF (`window.print()`).

## Complete Reference Chapters
- [05 — Final Screening Decision Logic](../Dashboard_and_Report_Explanation/05_Screening_Decision_Logic.md)
- [09 — Five Demo Samples Explained](../Dashboard_and_Report_Explanation/09_Five_Demo_Samples_Explained.md)
- [10 — Job Summary Explained](../Dashboard_and_Report_Explanation/10_Job_Summary_Explained.md)
- [11 — Complete Report Explanation](../Dashboard_and_Report_Explanation/11_Complete_Report_Explanation.md)
- [12 — AI Analyst Explained](../Dashboard_and_Report_Explanation/12_AI_Analyst_Explained.md)
- [14 — 55 Dashboard Viva Q&As (Q45–Q55)](../Dashboard_and_Report_Explanation/14_Dashboard_Viva_Questions.md)
- [15 — Annotated Example Report (PDF)](../Dashboard_and_Report_Explanation/15_Annotated_Example_Report.pdf)
- [16 — Complete Dashboard Handbook (PDF)](../Dashboard_and_Report_Explanation/16_Complete_Dashboard_Handbook.pdf)
- [DASHBOARD_IMPROVEMENTS.md](../Dashboard_and_Report_Explanation/DASHBOARD_IMPROVEMENTS.md)
