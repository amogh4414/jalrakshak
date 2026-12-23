# 12 — JalRakshak AI Analyst Explained

> **Screening Disclaimer:** Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.

Source files: `Muse/jalrakshak/analyst_api.py` (372 lines) and `Muse/jalrakshak/gemini_analyst.py` (107 lines).

---

## 1. All Contextual Actions & Modes (`POST /api/v1/analyst`)

| UI Action Button | Request `mode` | Context Sent | Default Sections Included |
| --- | --- | --- | --- |
| **Explain with AI Analyst / Explain current result** | `"sample"` | `sample_id` (saved) or `sample` | `review`, `classification`, `anomaly`, `disagreement`, `regression`, `profile`, `performance`, `followup` |
| **Explain disagreement** | `"disagreement"` | `sample_id` or `sample` | `disagreement`, `classification`, `anomaly`, `performance` |
| **Lab follow-up report** | `"lab_report"` | `sample_id` or `sample` | `review`, `measurements`, `classification`, `anomaly`, `disagreement`, `regression`, `profile`, `performance`, `followup` |
| **Explain batch / Job-wide analysis** | `"batch"` / `"investigation"` | Up to 100 latest saved samples in active job | `batch`, `disagreement`, `regression`, `profile`, `performance`, `followup`, (+ `flagged`, `models`, `admin_review` in investigation mode) |
| **General investigation questions** | `"question"` | Free text `1–500` chars (+ optional `sample_id`) | Only sections chosen by Gemini (or keyword-matched in fallback) |
| **General assistant / Greeting** | `"general"` | No sample required | `capabilities`, `water_quality`, or `models` (+ `greeting` shortcut) |

*(Note: `operations-frontend` `analystPayload()` maps `"batch"` and unscoped `"lab_report"` to `mode: "investigation"` so the backend reads saved SQLite job rows instead of trusting client-sent arrays.)*

---

## 2. How Invented Scores Are Prevented (Zero Freeform Generation!)

**This is the single strongest architectural safeguard in JalRakshak — highlight it to judges!**

From `Muse/jalrakshak/gemini_analyst.py:1` docstring:
> *`"Optional Gemini evidence selection. Model-generated prose never reaches clients."`*

1. **All text and numbers are generated deterministically by Python (`analyst_api.py:159-231`):**
   - Server **ignores** any client-supplied ML scores/labels — it either loads saved records from SQLite for the active `X-Jalrakshak-Job`, or re-runs `validate()` + `screen()` on server-loaded `.joblib` models.
   - Python formats every approved evidence block (`review`, `measurements`, `classification`, `anomaly`, `disagreement`, `regression`, `profile`, `performance`, `followup`, etc.) with exact backend numbers.
2. **Gemini acts ONLY as a constrained section selector (`gemini_analyst.py:55-76`):**
   ```python
   schema = {"type": "object", "properties": {"sections": {
       "type": "array", "items": {"type": "string", "enum": list(sections)}
   }}, "required": ["sections"]}
   ```
   - `response_mime_type = "application/json"`, `response_json_schema = schema`, `max_output_tokens = 512`.
   - Strict enum validation rejects any unknown key, non-list, duplicate, or invalid JSON → triggers deterministic fallback!
   - **Result:** Gemini **cannot** fabricate a pH estimate, invent a fake WHO threshold, hallucinate *E. coli* presence, or claim water is safe to drink!
3. **Sample identifiers redacted outbound (`analyst_api.py:322-327`):** Outbound Gemini payload omits `sample_id` and limits examples to at most 5 samples. Any occurrence of `GEMINI_API_KEY` in the user's question is scrubbed to `"[redacted]"` before calling Gemini or saving to `analyst_history`.

---

## 3. Gemini Integration Configuration
- **Configured default model (`gemini_analyst.py:7`):** `DEFAULT_MODEL = "gemini-3.5-flash"` (overridable via env var `GEMINI_ANALYST_MODEL`).
- **API key env vars:** `GEMINI_API_KEY` or `GOOGLE_API_KEY` (server-side only — **never sent to browsers**).
- **Timeout & throttling:**
  - `TIMEOUT_SECONDS = 12` (`asyncio.timeout(12)` + SDK `HttpOptions(timeout=12000, retry_options=1)`).
  - Global/user rate limit in `public_app.py:157`: **30 req/min global**, **8 req/min per user** → otherwise HTTP `429`.
  - Single-flight guard (`self.busy` + `2s` cooldown between calls).
  - Failure backoff: `60s` on HTTP `429` (`gemini_rate_limited`), `30s` on other errors.
  - Low thinking budget (`thinking_level: "low"`) set for `gemini-3.5-flash` and `gemini-3.5-flash-lite`.

---

## 4. Live Response vs. Deterministic Fallback vs. HTTP `503`

| Scenario | HTTP Status | `source` | `model` | `fallback_reason` |
| --- | :---: | --- | --- | --- |
| Live Gemini succeeds & passes schema validation | **`200`** | `"gemini"` | e.g. `"gemini-3.5-flash"` | `null` |
| No API key set | **`200`** | `"deterministic"` | `null` | `"gemini_not_configured"` |
| `google-genai` not installed | **`200`** | `"deterministic"` | `null` | `"gemini_sdk_unavailable"` |
| Concurrent call or <2s cooldown | **`200`** | `"deterministic"` | `null` | `"gemini_busy"` |
| Request exceeds 12s | **`200`** | `"deterministic"` | `null` | `"gemini_timeout"` |
| Quota exceeded (provider 429) | **`200`** | `"deterministic"` | `null` | `"gemini_rate_limited"` |
| Auth failure (401/403) / bad model (404) / invalid JSON | **`200`** | `"deterministic"` | `null` | `"gemini_authentication_failed"` / `"gemini_model_unavailable"` / `"gemini_invalid_selection"` |
| `use_gemini: false` | **`200`** | `"deterministic"` | `null` | `"gemini_disabled_for_request"` |
| **All 4 ML screening models failed to load** | **`503`** | *(error)* | — | `"No screening component could return a result."` |

*(Notice: Gemini outages **never** cause HTTP `503` — only missing ML models do! AI Analyst degrades cleanly to `200 deterministic`.)*

---

## 5. Job-Specific Evidence Isolation
- Every scoped request enforces `X-Jalrakshak-Job` authorization in `public_app.py:201-214`.
- `store.sample_for_analyst(job_id, sample_id)` and `store.analyst_context(job)` query SQLite with `WHERE job=?` — an operator can **never** inspect another job's samples or history via the Analyst.
- Responses are saved in `analyst_history` **only** when `store`, `job`, and non-empty `results` exist (never mixing general greetings into job audit logs).

---

## 6. Why Gemini Does Not Replace the Four Trained ML Models
1. **Different roles:** Ridge, Random Forest, Isolation Forest, and K-Means perform **reproducible numerical inference** with measured holdout metrics (`MAE`, `P/R/F1`, `silhouette`). Gemini performs **relevance routing** over pre-computed evidence paragraphs.
2. **Auditability & determinism:** Regulators and laboratories need identical scores on identical inputs (`n_jobs=1` parity). An LLM cannot guarantee that.
3. **Offline resilience:** If the internet or Gemini quota fails during a field inspection or hackathon demo, all four ML models + deterministic Analyst keep working with zero downtime.
