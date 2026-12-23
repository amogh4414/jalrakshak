# 11 — Complete Investigation Report & Workflow Explanation

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

This guide covers **every report format, export, decision record, and tracking ID** actually implemented in JalRakshak (`Muse/jalrakshak/investigations.py`, `investigations_api.py`, `analyst_api.py`, `workspace.py`, and `operations-frontend/index.html`).

---

## 1. End-to-End Report & Tracking Architecture

```mermaid
flowchart LR
    C["Village Complaint\nCMP-XXXXXXXX"] -->|"Admin approves +\ncreate-job"| J["Blank Operational Job\n(is_demo=0, 0 samples)"]
    J -->|"Operator screens\nsamples / CSV"| S["SQLite samples\n(4 ML outputs)"]
    S -->|"AI Analyst\n(/api/v1/analyst)"| A["Saved Analyst Briefing\n(analyst_history)"]
    S -->|"Operator creates &\nsubmits draft"| R["Investigation Report\n(version 1,2,...)"]
    R -->|"Admin reviews"| D{"Admin Decision"}
    D -->|"return_for_revision /\nrequest_testing"| R
    D -->|"approve"| AP["Approved Report"]
    AP -->|"corrective_work_required"| W["Work Order\nWRK-000001\n(linked to CMP)"]
    AP -->|"publish"| P["Published Citizen Summary\n(plain language, NO ML scores)"]
    AP -->|"recommend_intervention\n+ referral"| RF["Internal Referral Record\n(NOT externally transmitted!)"]
```

---

## 2. Inventory of Every Actual Report Format in JalRakshak

| # | Report / Document Format | Source / Endpoint | Format & Export | Who Creates / Views | Transmitted Externally? |
| ---: | --- | --- | --- | --- | :---: |
| **1** | **Lab Follow-Up Report (AI Briefing)** | `POST /api/v1/analyst` (`mode: "lab_report"`) | JSON in UI + client `.md` download (`jalrakshak-lab-followup-report.md`) | Operator / Admin | No |
| **2** | **AI Investigation Briefing** | `POST /api/v1/analyst` (`mode: "investigation"` / `"batch"`) | JSON in UI (`analyst_history`) | Operator / Admin | No |
| **3** | **Operator Investigation Report** | `POST/PATCH/GET /api/v1/operator/report` + `/submit` | Versioned SQLite (`investigation_report_versions`) + client `.md` & browser Print/Save-as-PDF (`window.print()`) | Assigned operator (non-demo job only) | No |
| **4** | **Administrative Review Report** | `GET /api/v1/admin/reports/{report_id}` + `POST .../decisions` | JSON + audit trail (`investigation_events`) | Admin only | No |
| **5** | **Corrective Work Approval** | `POST /api/v1/admin/reports/{report_id}/corrective-work` | Atomic decision event + creates `investigation_work_orders` | Admin only | No |
| **6** | **Work Order (`WRK-XXXXXX`)** | `GET .../work-order` + `POST .../work-order/status` | SQLite (`sequence` → `WRK-000001`), linked 1:1 to `complaint_id` (`CMP-...`) | Admin (full), Village (public summary only) | No |
| **7** | **Citizen-Facing Published Summary** | `POST .../decisions` (`decision: "publish"`) or `POST /api/v1/admin/jobs/{id}/publish-summary` | Plain text (`jobs.admin_summary` where `summary_published=1`) | Village reporter (`GET /api/v1/village/complaints/{id}`) | Shown in Connect portal only |
| **8** | **Government Referral Record** | `POST /api/v1/admin/reports/{report_id}/referral` + `/status` | SQLite (`government_referrals`) + client `.md`/browser print | Admin only | **NO — internal record only!** |
| **9** | **Approved Report JSON Export** | `GET /api/v1/admin/reports/{report_id}/export` | `application/json` (`investigation-{report_id}.json`, approved only) | Admin only | Download |
| **10** | **Job Export (JSON & CSV)** | `GET /api/v1/jobs/export` (JSON) & client CSV builder (`export-csv`) | `jalrakshak-job.json` / `{job_id}-samples.csv` | Assigned operator / Admin | Download |

> **Important honesty note about PDF & Government Delivery:**
> - JalRakshak does **NOT** have a server-side PDF generator endpoint. Printing/PDF in `operations-frontend` uses browser `window.print()` (`printMarkdown()`).
> - JalRakshak does **NOT** automatically transmit referrals to any government department. The UI explicitly states: *"Referral record only. No verified government transmission channel exists; preparing a referral does not transmit anything to a government department."* (`operations-frontend/index.html:1712`).

---

## 3. Data Provenance Tags (Origin of Every Field)

| Tag | Origin | Examples |
| --- | --- | --- |
| **`[Measured]`** | Raw sample inputs submitted by operator | `ph`, `Hardness`, `Solids`, `Chloramines`, `Sulfate`, `Conductivity`, `Organic_carbon`, `Trihalomethanes`, `Turbidity` |
| **`[ML]`** | Frozen scikit-learn models (`member4_api.py`) | Ridge pH estimate & residual, RF class-0 score & label, IF anomaly score/cutoff/flag/top-3 IQR offsets, K-Means cluster & medians, `summary.priority` |
| **`[AI]`** | `/api/v1/analyst` (`gemini` section selection OR `deterministic` fallback) | `sections` array text (**deterministic backend prose** — Gemini only selects section IDs, never writes freeform numbers!) |
| **`[Operator]`** | Entered manually by assigned field operator | `location`, `observations`, `recommendations`, optional operator requests (`REQ-...`) |
| **`[Admin]`** | Recorded by administrator with mandatory `>= 12`-char `justification` | Review decision (`approve`, `return_for_revision`, `request_testing`), `priority`, `recommended_action`, `work_description`, `responsible_authority`, `target_completion_date`, `public_summary`, `referral` confirmation |

**Rule:** AI recommendations **never** trigger approvals, work orders, published summaries, or referrals automatically. Every state change requires an explicit authenticated human admin action with `confirmed: true` (for corrective work & referrals) and audit logging in `investigation_events`.

---

## 4. Storage, Versioning, Review & Publication Lifecycle

1. **Snapshot immutability (`investigations.py:176-197`):** When an operator creates or saves a report draft, `_snapshot()` freezes `complaint_id`, `job_name`, `location`, **all screened `samples`**, the latest non-greeting `analyst_history` entry (`analysis`), and mandatory `limitations` as JSON inside `investigation_report_versions`.
2. **Integer versioning & optimistic locking:**
   - First draft = `version 1`. If admin returns `revision_required` or `additional_testing_requested`, creating a revised draft increments to `version 2`, `3`, etc. — preserving all older versions intact.
   - Every PATCH/submit/decision checks `row["version"] == data["version"]`; mismatches return **HTTP `409 Conflict`**.
3. **Report states:** `draft` → `submitted` → `in_review` → `approved` | `revision_required` | `additional_testing_requested`.
4. **Work order states (`WRK-XXXXXX`):** `awaiting_assignment` → `assigned` → `in_progress` → `completed` → `completion_verified` → `resolved`. **Note:** `resolve` is blocked until corrective work reaches `completion_verified` (or `no_corrective_work` is explicitly recorded)!
5. **Referral states (internal record only):** `prepared` → `awaiting_external_submission` → `submitted_through_verified_channel` → `acknowledged` → `action_pending` → `resolved`. (Resolving a report with a referral requires `acknowledged` or `action_pending` first.)
6. **Citizen privacy filter (`workspace.py:678-731`, `investigations.py:114-147`):** When a village reporter fetches `CMP-XXXXXXXX`, internal `job_id`, `reviewed_by`, raw `samples`, ML scores, `investigation_events` details, and `government_referrals` are **stripped server-side**. They see only milestone progress (`public_progress()`), `corrective_work` public summary + `WRK-XXXXXX`, and `published_summary.text`!

---

## 5. How `CMP-...` and `WRK-...` Tracking Identifiers Link
- Complaint created → `CMP-<8 hex>` (`workspace.py:63-64`, e.g., `CMP-A1B2C3D4`).
- Job created from complaint → `jobs.complaint_id = 'CMP-...'` and `complaints.job_id = '<job_id>'`.
- Investigation report created for job → `investigation_reports.job_id = '<job_id>'` (`UNIQUE`).
- Corrective work approved → `investigation_work_orders.sequence` (autoincrement SQLite integer) formatted as **`WRK-000001`** (`f"WRK-{row['sequence']:06d}"`), with `UNIQUE` FK to both `complaint_id` and `report_id`!
- So **1 complaint ↔ 1 job ↔ 1 versioned report ↔ at most 1 work order (`WRK-XXXXXX`)**!

*See **`15_Annotated_Example_Report.pdf`** for a complete worked report example with `[Measured]`, `[ML]`, `[AI]`, `[Operator]`, and `[Admin]` provenance annotations.*
