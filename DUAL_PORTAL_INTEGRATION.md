# JalRakshak Dual Portal Integration

## Architecture

- Backend: existing FastAPI `jalrakshak.public_app:app`, port 8000.
- Operations: `operations-frontend/`, port 8081, administrators/operators.
- Connect: `connect-frontend/`, port 8082, Community Reporters/residents.
- Antigravity `frontend/` and legacy `muse-frontend/` are untouched.
- Internal role/API remains `village`; visible terminology is Community Reporter, Community and Locality.
- Both portal servers are Python standard-library static servers with same-origin `/api/*` and `/health` proxies to `127.0.0.1:8000`, preserving session cookies, `X-Jalrakshak-Request`, and `X-Jalrakshak-Job`. This is compatible with VS Code HTTPS port forwarding when each portal port is forwarded.

## Startup (PowerShell)

Backend is already running manually at `http://127.0.0.1:8000` with public HTTPS forwarding for Android integration. Do not stop, restart, or launch another backend on port 8000. Both frontends proxy same-origin API calls to the existing local backend; the public tunnel URL is not hardcoded in either frontend.

Operations terminal:

```powershell
Set-Location -LiteralPath '.\operations-frontend'
python server.py
# http://127.0.0.1:8081/
```

Connect terminal:

```powershell
Set-Location -LiteralPath '.\connect-frontend'
python server.py
# http://127.0.0.1:8082/
```

For phones on a trusted LAN, set `$env:HOST='0.0.0.0'` before each portal server and use the PC LAN address. Prefer VS Code HTTPS forwarding for secure cookies outside localhost. The backend itself should remain loopback-bound behind forwarding/proxies.

## Verified workflow

Isolated test workspace, temporary SQLite DB, backend on temporary port 18000, portals on 8081/8082. Artifact SHA-256 values recorded during testing:

- regression `7d29cb20aebab90be50aaf76769cd9d1cd88091a7b3e6d3c4932bdb28c68e39f`
- classification `9564ec51a4b6872b09c93a0a441577587ab084555621e066882f2b8abf7a26aa`
- anomaly `7c13d66301fd907afdfa9114bbfab3c64e20d7cd71e9b494b32480b5ce65a50f`
- cluster `de616eefb9b1a719230330bb63b33e4c84cc20b645702d1d5dd88c2117285ff9`

Passed: reporter registration, admin verification, reporter login/complaint, under-review/approval, operator creation, blank complaint job, operator assignment/login, zero-record job summary, manual screening, CSV valid+invalid rows, deterministic AI Analyst, operator lab request, admin response, summary publication, reporter published-summary access, second reporter 404, separate blank job zero records, Default Demo Job 5 reference samples, reporter/operator admin denial, reporter screening denial.

UI tested at 1440, 1024, 390 and 360 px with zero horizontal overflow on tested routes. Manual result, CSV preview/submission, Analyst disagreement drawer, overview, evaluation, complaint queue, Connect landing/tracking/detail were screenshot-inspected.

## Backend issues / limitations found

1. The copied `jalrakshak/member4_api.py` had a syntax error in the `/api/v1/screen-csv/upload` decorator: an extra comma after the `openapi_extra` dict. The isolated test copy was corrected only to run tests; the live backend was not modified by Muse. Backend owner should remove that comma and run `python -m py_compile jalrakshak/member4_api.py`.
2. `/api/v1/evaluation/metrics` exposes classification precision/recall/F1, regression MAE/R² and cluster silhouette only. It does not expose signal-agreement counts, confusion matrix, review-budget sensitivity, anomaly metrics or cluster profiles, so Operations states this rather than inventing values.
3. `/api/v1/admin/overview` exposes status counts and sample totals, but no recent-action or cross-job recent-screening feed. Operations labels that limitation.
4. Gemini generation was not exercised with a live key; deterministic grounded Analyst fallback was verified. No key is present in either frontend.
5. Secure `__Host-` cookies require HTTPS or localhost. Use VS Code HTTPS forwarding for phones; plain LAN HTTP may not retain sessions in every browser.

## Graphify

Repository Graphify report was read. Regeneration was not run against the live PC workspace to avoid interfering with other agents; after merging these directories, run the team's Graphify regeneration and inspect output for local paths/secrets before committing.
