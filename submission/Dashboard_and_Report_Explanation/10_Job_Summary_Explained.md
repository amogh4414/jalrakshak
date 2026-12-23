# 10 — Job Summary Panel Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

This guide explains every field shown in the right-hand **"Job evidence"** panel of the Screening Workspace (`Muse/operations-frontend/index.html:1117-1133`), backed by `GET /api/v1/jobs/summary` (`workspace.py:553-605`) and `GET /api/v1/jobs/history`.

---

## 1. Field-by-Field Explanation (Using the Default Demo Job)

| Label in UI | Value on Default Demo Job | Exact Source & Computation |
| --- | --- | --- |
| **Samples** | **`5`** | `s.sample_count` = SQL `COUNT(*) FROM samples WHERE job=?` |
| **Analyst entries** | **`0`** *(initially; increments per saved Analyst call)* | `s.analyst_count` = SQL `COUNT(*) FROM analyst_history WHERE job=?` |
| **For lab follow-up** | **`3`** | Client-side count of loaded history samples where `priority === "review_for_followup"` (`WQ-0047`, `WQ-0113`, `WQ-2750`) |
| **Verify first** | **`1`** | Client-side count where `priority === "verify_measurements"` (`WQ-0015`) |
| *(No model flag — derived)* | **`1`** | `5 - 3 - 1 = 1` (`WQ-0315`) — not currently shown as its own row in the panel! |
| **Summary** | **`Not published`** | `job.summary_published` (`0` = not published, `1` = published to reporter) |
| **Scope** | **`Reference demo data`** | `isDemo(job)` (`jobs.is_demo == 1`, ID `demo-default-water-screening`) vs **`Isolated investigation`** (`is_demo == 0`) |

### Backend `/api/v1/jobs/summary` Also Returns (Not All Rendered in Right Panel)
- `dual_flagged_count`: **`1`** (`WQ-2750`)
- `classifier_only_count`: **`2`** (`WQ-0047`, `WQ-0015`)
- `anomaly_only_count`: **`1`** (`WQ-0113`)
- `below_cutoffs_count`: **`1`** (`WQ-0315`)
- `disagreement_count`: **`3`** (`2 + 1`)
- `flagged_count`: **`4`** (`1 + 2 + 1` — note this counts *model flags* including `WQ-0015`, even though `WQ-0015`'s top-level priority is `verify_measurements`!)
- `priority_counts`: `{"review_for_followup": 3, "verify_measurements": 1, "no_model_flag": 1}`
- `cluster_counts`: `{"0": 3, "1": 2}`
- `operator_request_count` / `open_operator_requests` / `last_screened_at`

---

## 2. Why Default Demo Job Shows `3` Lab Follow-Up, `1` Verify First, `1` No Model Flag
- **`3` `review_for_followup`:** `WQ-0047` (cls flag), `WQ-0113` (anomaly flag), `WQ-2750` (both flagged) — all complete and in-range.
- **`1` `verify_measurements`:** `WQ-0015` — missing `Sulfate` triggers `data_quality_flags`, taking precedence over its `0.799` classifier flag.
- **`1` `no_model_flag`:** `WQ-0315` — complete, in-range, neither threshold crossed.
- **Total:** `3 + 1 + 1 = 5` samples!

---

## 3. Investigation Scope & Job Isolation
- **Default Demo Job (`demo-default-water-screening`, `is_demo=1`):** Preloaded ONCE at startup (`workspace.py:293-315`) with the 5 real reference samples. **Blocked** from entering administrative review (`investigations.py:173-174`).
- **Operational Jobs (`is_demo=0`):** Every newly created job (`create_job()` or `create_job_from_complaint()`) starts **strictly empty**: `0` samples, `0` analyst entries, `0` history.
- **Switching jobs:** `setActiveJob()` in `operations-frontend` clears all previous job state before fetching the new job's summary/history, enforced server-side via the `X-Jalrakshak-Job` header.

---

## 4. "Summary Publication Status" & "Reviewed" Status
- **`Not published` → `Published to reporter`:** Only an **administrator** can write and publish `jobs.admin_summary` (`summary_published = 1`, `jobs.status = 'reviewed'`).
- **Strict citizen boundary:** Community Reporters (role `village`) on Connect (`:8082`) **never** see raw sample rows, ML scores, operator IDs, or unpublished drafts — they see **only** the admin-approved `published_summary.text` after publication.

---

## 5. Job-Level Metrics vs. Global Evaluation Metrics
| Aspect | Job Summary (`/api/v1/jobs/summary`) | Global Model Evaluation (`/api/v1/evaluation/metrics`) |
| --- | --- | --- |
| **Data covered** | Only samples inside the active job (`0`, `5`, `12`, …) | Frozen offline dataset (`n = 656` test / `655` val) |
| **Ground truth?** | **No** (live field samples are unlabelled) | **Yes** (historical CSV `Potability` label, except anomaly) |
| **Changes on new screening?** | **Yes — updates immediately** | **Never** |
| **Shows accuracy / precision / R²?** | **No** (impossible without lab truth!) | **Yes** |
