# Viva Questions & Answers — Member 4 (Integration, Backend, Portals & Android)

28 concrete, JalRakshak-specific Q&A covering architecture, security, database transactions, ML integration, grounded AI Analyst, portals, mobile, testing, limitations, and future improvements.

---

### FastAPI Architecture & ML Integration

**Q1. Why does JalRakshak have two FastAPI entry points (`public_app:app` and `member4_api:app`)?**
`member4_api:app` is the core, stateless local screening app with no auth—handy for offline single-user demos and unit testing the ML math directly. `public_app:app` wraps the **exact same `create_app()` factory** with `Workspace` middleware, SQLite WAL persistence, `__Host-` cookie / `m1_` Bearer auth, CSRF, rate limits, investigation workflows, and outermost CORS. Zero prediction logic is duplicated.

**Q2. How do you guarantee the four loaded ML models came from the same dataset split and compatible library version?**
`load_models()` in `member4_api.py` checks every manifest (`<name>.json`) against `component`, `version == "1"`, `sklearn.__version__` (`1.9.1`), and exact feature column order (`PH_FEATURES` for regression, `FEATURES` for the other three), then checks `model.feature_names_in_`. Finally it checks `len({meta["split_id"] for _, meta in models.values()}) > 1`—if any manifest's SHA-256 `split_id` disagrees, it returns `{}` and refuses to mix models across splits.

**Q3. What happens if one of the four `.joblib` artifacts fails to load at startup?**
The server does **not** crash. `load_models()` logs the failure and loads the remaining components. `/health` reports `"status": "partial"` with per-component booleans. `screen()` returns `"status": "partial"` with `"unavailable"` for the missing model and adds a data quality flag. Only when **zero** components succeed does it return HTTP `503`.

**Q4. Why does `load_models()` explicitly call `model.set_params(model__n_jobs=1)`?**
Parallel tree accumulation can introduce tiny floating-point order differences between a single-row call and a batch CSV run. Forcing `model__n_jobs=1` guarantees exact score parity between `POST /api/v1/screen` and `POST /api/v1/screen-csv` (e.g. `0.7093660829230681 == 0.7093660829230681` verified in QA).

**Q5. How does the platform distinguish global model evaluation metrics from a live investigation's sample counts?**
They come from separate endpoints with explicit scope tags: `GET /api/v1/evaluation/metrics` returns offline holdout metrics tagged `scope: "global_model_evaluation"`, while `GET /api/v1/jobs/summary` aggregates strictly SQLite `samples` rows for `X-Jalrakshak-Job` tagged `scope: "job"`. Furthermore, every operational job starts with `0` samples (`is_demo: false`); the 5 reference samples live only inside `demo-default-water-screening` (`is_demo: true`).

---

### SQLite Database, WAL, Foreign Keys & Transactions

**Q6. Why did you choose SQLite with WAL mode and `PRAGMA busy_timeout = 5000`?**
For a single-worker (`--workers 1`) hackathon/field deployment, SQLite requires zero external DB daemon and provides full ACID transactions. `PRAGMA journal_mode = WAL` allows concurrent reads from residents, operators, and admins while writes execute, and `busy_timeout = 5000` (with `connect(..., timeout=10)`) absorbs short write bursts cleanly without throwing `SQLITE_BUSY`.

**Q7. How does JalRakshak prevent SQLite foreign-key corruption during startup migrations?**
`Store.db()` runs `PRAGMA foreign_keys = ON` on **every** connection. The only exception is the legacy pre-`village` `users` table rebuild inside `initialize()`, which wraps table drop/rename in `try: ... finally: conn.execute("PRAGMA foreign_keys = ON")`. Deployment backups also run `PRAGMA integrity_check` before migration and `PRAGMA foreign_key_check` afterward.

**Q8. Why does `investigations.py` use `BEGIN IMMEDIATE` instead of plain `BEGIN` on mutations?**
Plain `BEGIN` acquires a read lock and upgrades to a write lock later, which can deadlock or fail with `SQLITE_BUSY` when two admins click simultaneously. `BEGIN IMMEDIATE` acquires the reserved write lock at the start of the transaction so concurrent decisions, corrective-work approvals, and report submissions serialize cleanly in SQLite.

**Q9. How do you guarantee `CMP-...` complaints and `WRK-XXXXXX` work orders never go out of sync?**
There is no duplicate status table to drift. Inside one `BEGIN IMMEDIATE` transaction, `corrective_work()` writes the `investigation_events` row, inserts `investigation_work_orders` (`UNIQUE(complaint_id)` + monotonic `sequence` formatted as `WRK-000001`), and bumps `complaints.updated`. When a resident reads `GET /api/v1/village/complaints/{id}`, `public_progress()` and `public_work()` compute the timeline and work summary **live** from those authoritative tables inside a consistent `BEGIN` snapshot.

**Q10. How are duplicate clicks or retried requests on critical decisions handled?**
Every mutating investigation request requires the current integer `version`, and `investigation_events` has `UNIQUE(report_id, version, type)`. Inside `BEGIN IMMEDIATE`, if the exact same actor submits the exact same decision payload again, the backend **replays** the stored result idempotently (`200`). If the payload differs or `version` is stale, it raises HTTP `409 Conflict`.

---

### Authentication, Security & Role Isolation

**Q11. How are user passwords hashed, and how do you avoid user-enumeration timing leaks on login?**
`workspace.py` uses `hashlib.scrypt` with `n=2**15, r=8, p=3, dklen=32, maxmem=64*1024**2` and a random 16-byte salt per user. In `login_with_status()`, even if the `user_id` does not exist, it still executes `scrypt` against dummy `bytes(16)` and compares with `hmac.compare_digest()` against `bytes(32)`. Pending/rejected/disabled `403` statuses are returned **only after** password verification succeeds.

**Q12. Why did you add `login_slots = asyncio.Semaphore(4)` with an 8-second wait timeout?**
`scrypt` with `n=2**15` is deliberately CPU-heavy. Earlier QA caught a real bug where an old `Semaphore(2)` immediately rejected users 3–5 signing in concurrently with `429 Login is busy`. Increasing to `Semaphore(4)` with `asyncio.wait_for(..., timeout=8.0)` lets simultaneous demo logins queue smoothly while protecting the server from CPU exhaustion.

**Q13. Compare browser `__Host-jal_session` cookies vs Android `m1_` Bearer tokens.**
Both hash the raw token with SHA-256 (`sessions.digest`) with an 8-hour TTL (`SESSION_SECONDS = 28800`), so raw tokens are never stored in SQLite. Browsers receive `__Host-jal_session` (`HttpOnly`, `Secure`, `SameSite=Strict`, `Path=/`). Android calls `POST /api/v1/mobile/login`, receives an `"m1_" + secrets.token_urlsafe(32)` opaque Bearer token (no cookie), and encrypts it at rest in Android Keystore (`AES/GCM/NoPadding`). Middleware rejects `m1_` tokens if sent as cookies and non-`m1_` values if sent as Bearer headers.

**Q14. What does `X-Jalrakshak-Request: 1` protect against, and why require it even on login?**
It is a custom-header CSRF defense required on every `POST`, `PUT`, `PATCH`, and `DELETE`. Because browsers will not attach custom headers across origins without an explicit CORS preflight approval, cross-site form submissions cannot trigger state changes—including login CSRF or complaint creation.

**Q15. What happens immediately when an administrator disables an operator or rejects a village account?**
`set_user_status(..., "disabled")` and `review_registration(..., "reject")` execute `DELETE FROM sessions WHERE user_id=?` in the same transaction. Both active browser cookies and active Android `m1_` Bearer tokens stop working immediately with HTTP `401`—no waiting for the 8-hour TTL.

**Q16. How do you distinguish `403` vs `404` vs `409` across multi-role access?**
- **`403`**: Caller's role is forbidden, `X-Jalrakshak-Request: 1` is missing, `X-Jalrakshak-Job` is missing/unassigned, or a different operator tries to edit someone else's draft.
- **`404`**: Resource does not exist—and intentionally used when a `village` account requests another village's `CMP-...` ID so complaint existence is not leaked.
- **`409`**: Valid permission, conflicting state (e.g., stale report `version`, non-approved complaint job creation, duplicate `user_id`, disabling own admin account, legacy `publish-summary` after a report exists, or submitting the Demo Job for review).

---

### Grounded AI Analyst

**Q17. How is JalRakshak's AI Analyst different from a typical RAG or free-form chatbot?**
A free-form chatbot can hallucinate numbers, invent drinking-water standards, or assert a contamination cause. In JalRakshak, **all numeric statements, model caveats, and follow-up text are generated by deterministic Python templates** from real saved `samples` rows. Gemini (`gemini-3.5-flash`) is restricted by `response_json_schema` to return **only an ordered list of approved section IDs**. Even if the LLM tried to output prose, JSON validation rejects it.

**Q18. What data is sent to Google Gemini, and how is the API key protected?**
For batches/investigations, deterministic aggregation covers up to 100 latest saved rows, while the outbound Gemini payload sends at most `5` example rows (`results[:5]`) with **`sample_id` stripped**. The key is read only from `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in the backend env, redacted to `"[redacted]"` in questions and saved `analyst_history`, and provider exceptions are never logged or returned to clients.

**Q19. What happens if Gemini times out, hits rate limits, or has no API key configured?**
`GeminiAnalyst` enforces a `12s` total deadline (`TIMEOUT_SECONDS = 12`) with `attempts = 1` (no hidden retries), a `busy` single-flight guard, 2-second minimum spacing, and cooldown backoff (`30s` default, `60s` on HTTP `429`). On any failure, `POST /api/v1/analyst` still returns **HTTP `200`** with `source: "deterministic"`, `model: null`, an explicit `fallback_reason`, and verified local sections.

**Q20. How can an operator ask conversational questions like `"Analyse my investigation and tell me what to do next"`?**
`analyst_api.py` runs `INVESTIGATION_QUESTION` regex matching on unscoped `question` mode requests. It automatically loads up to 100 latest saved screenings (manual + CSV) from `X-Jalrakshak-Job`, aggregates priorities and disagreements, and attaches `flagged`, `models`, and `admin_review` guidance sections. Greetings match `GREETING` and return a concise assistant intro without calling the DB.

---

### CSV, CORS, Proxies, Dev Tunnels & Android

**Q21. Why does the backend support both `POST /api/v1/screen-csv` (raw `text/csv`) and `POST /api/v1/screen-csv/upload` (`multipart/form-data`)?**
Web portals can post raw UTF-8 CSV directly with `Content-Type: text/csv`. Native Android / OkHttp file pickers naturally send `multipart/form-data` with a single `file` part. Both endpoints enforce the exact same 256 KiB file limit (plus 8 KiB multipart framing), `max_files=1, max_fields=0`, and call the identical `screen_csv()` function.

**Q22. Why do Operations (`8081`) and Connect (`8082`) run Python `server.py` proxies instead of calling port `8000` directly across VS Code Dev Tunnels?**
Because `__Host-jal_session` uses `Secure; HttpOnly; SameSite=Strict`. Separate Dev Tunnel subdomains (`<id>-8081.devtunnels.ms` vs `<id>-8000.devtunnels.ms`) are cross-site/cross-subdomain, so browsers withhold the cookie. Proxying `/api/*` and `/health` same-origin on ports `8081` and `8082` keeps cookies first-party and works identically over HTTPS Dev Tunnels.

**Q23. Why is `CORSMiddleware` registered *after* `attach_investigations()` in `public_app.py`?**
In FastAPI/Starlette, the last-added middleware wraps outermost. Registering `CORSMiddleware` outermost ensures preflight `OPTIONS` requests and even auth failures (`401`/`403` from `authenticate`) still include the appropriate `Access-Control-Allow-Origin` headers for allowed dev origins (`8081`, `8082`, and `JALRAKSHAK_ALLOWED_ORIGINS`).

**Q24. How does the native Android app handle network security and URL configuration?**
It has **zero** hardcoded tunnel URLs, zero on-device ML models, and zero Gemini keys. On Sign In, users configure the port `8000` Dev Tunnel URL. `ServerUrlPolicy` mandates `https://` for all remote hosts and permits plain `http://` only for loopback development (`127.0.0.1`, `localhost`, `10.0.2.2`).

---

### Testing, Limitations & Future Improvements

**Q25. What automated tests exist across backend and Android?**
- **Backend (`test_*.py`):** 7 unittest modules with **24 test methods** (`test_mvp`: 9, `test_platform`: 5, `test_analyst`: 4, `test_public`: 2, `test_investigations`: 2, `test_analyst_conversation`: 1, `test_mobile`: 1) covering parity, CSV partial failures, multi-role isolation, CSRF, rate limits, report/work-order/referral transactions, AI Analyst fallback, and mobile `m1_` Bearer tokens.
- **Android (`android-app/app/src/test/`):** 3 JVM/MockWebServer suites with **16 passing tests** (`ApiClientContractTest`: 6, `ScreeningValidationTest`: 6, `SessionManagerLogicTest`: 4).

**Q26. What are the honest technical limitations of this Member 4 submission?**
1. **No complaint photo storage endpoint yet:** `connect-frontend/` prepares EXIF-stripped photos and attempts `POST /api/v1/village/complaints/{id}/attachments`, which the backend does not yet implement (the UI honestly reports the photo was not saved).
2. **In-memory rate limiting:** `Limits` resets on restart and is per-process (`--workers 1`).
3. **Evaluation API scope:** `/api/v1/evaluation/metrics` exposes summary precision/recall/F1, regression MAE/R², anomaly count/limit, and cluster silhouette, not full confusion matrices or budget curves.
4. **External government referrals are manual records:** Preparing a referral stores a local auditable dossier; external submission/acknowledgement must be recorded manually with a channel and evidence reference.
5. **Screening-only boundary:** All outputs come from a historical prototype dataset and cannot certify drinking-water safety.

**Q27. What architectural limitation makes the system single-worker right now?**
Three things assume `--workers 1`: SQLite write contention (though WAL handles moderate concurrency), the in-memory `Limits` sliding-window rate limiter, and `GeminiAnalyst`'s in-process `busy`/`next_call`/`retry_after` guards.

**Q28. What concrete improvements would you prioritize for production deployment?**
1. Move state from SQLite to **PostgreSQL** and move rate limits / Gemini cooldowns to **Redis** to allow multi-worker horizontal scaling.
2. Add authenticated **complaint attachment uploads** with magic-byte validation, server-side EXIF stripping, size caps, and private object storage.
3. Add **refresh/device-bound session management** and **structured audit log shipping** (SIEM/OpenTelemetry) plus automated E2E Playwright & Android Compose instrumentation tests against a staging HTTPS server.
4. Replace manual referral logging with verified **government registry/webhook integrations** once formal authority APIs exist.
5. Add **role-scoped MFA** for administrators and **automated database backup + restore drills**.
