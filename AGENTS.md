# AGENTS.md — JalRakshak

Instructions for incoming AI coding agents collaborating on **JalRakshak** (a water-quality screening prototype that **cannot certify drinking water**).

## 1. Start With the Knowledge Graph

Before doing broad directory scans or reading many files, consult the persistent Graphify outputs in `graphify-out/`:

1. Read [`graphify-out/GRAPH_REPORT.md`](graphify-out/GRAPH_REPORT.md) first for god nodes, community hubs, cross-file relationships, and hyperedges.
2. Run targeted queries for specific questions (when `graphify` CLI is installed):
   ```powershell
   graphify query "How do public_app, workspace, analyst_api, and member4_api connect?"
   graphify path "jalrakshak_gemini_analyst" "jalrakshak_public_app"
   graphify explain "load_models"
   ```
3. **Verify against source files:** Treat the graph as a navigation map, not a substitute for source truth. Always confirm exact formulas, thresholds, API schemas, auth rules, and side effects in the actual Python/JS/Markdown/JSON files before editing.
4. **Keep the graph current:** Regenerate `graphify-out/` (`GRAPH_REPORT.md`, `graph.json`, `graph.html`) after major merges. Inspect regenerated outputs for local paths or secrets before committing, and never commit `graphify-out/.graphify_*`, `manifest.json`, `cost.json`, or `cache/`.

## 2. Core Invariants & Contracts

- **Evidence boundary:** Never claim outputs certify drinking water, diagnose contamination, or represent health-risk probabilities. Always preserve `summary.limitation` and avoid `"safe"` as a display label.
- **Two server entry points:**
  - `jalrakshak.public_app:app` — authenticated public/Dev Tunnels entry point (session cookie `__Host-jal_session`, `X-Jalrakshak-Request: 1` on writes, `X-Jalrakshak-Job` on job routes, SQLite persistence, role-based admin routes).
  - `jalrakshak.member4_api:app` — loopback-only development/test entry point. Do **not** expose it to a public tunnel.
- **Frozen shared split:** `split_id` = `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`. All four models and manifests are checked against this split at API startup. Do not alter it without coordinating across all four members.
- **API contract:** Preserve [`API_CONTRACT.md`](API_CONTRACT.md) (`schema_version: "1"`, `GET /health`, `POST /api/v1/screen`, `POST /api/v1/screen-csv`, `POST /api/v1/analyst`, auth/admin/job routes, error codes `401`/`403`/`409`/`413`/`415`/`422`/`429`/`503`).
- **No leakage / train-only fitting:**
  - `PH_FEATURES` excludes both `ph` and `Potability`.
  - Unsupervised `IsolationForest` and `KMeans` receive measurement features only—never `Potability`, classifier scores, or thresholds.
  - All imputers and scalers fit on the training partition only.
  - Re-running `python -m jalrakshak.member2_screening` omits `deviation_reference` from `artifacts/anomaly.json`; run `python -m jalrakshak.phase3_finalize` after validation to preserve the Phase 3 IQR explanation contract.
- **Grounded AI Analyst:** `jalrakshak/gemini_analyst.py` selects approved section IDs only; factual text and limitations come from backend templates in `jalrakshak/analyst_api.py`. Never pass API keys to frontend code, logs, or prompts, and never relay raw provider errors.
- **Datasets, DBs & secrets:** Never commit `data/*.csv`, row-level evaluation CSVs (`screening_predictions.csv`, `heldout_disagreements.csv`, `regression_predictions.csv`, `demo_samples.csv`), `frontend/evaluation_snapshot.json`, `.private/`, `*.sqlite*`, `*.db*`, `.env` files, API keys (`GEMINI_API_KEY`), passwords, virtual environments, or `node_modules/`. See [`data/README.md`](data/README.md) for dataset acquisition.

## 3. Team Branches & Git Workflow

- `main` is the stable shared baseline. Do **not** push directly to `main` or force-push shared branches.
- Work on your assigned branch (`member-1-regression`, `member-2-classification-anomaly`, `member-3-clustering`, `member-4-integration`) or a focused feature branch and submit changes via pull request.
- Commit only scoped, verified files (avoid blind `git add .`) under your own Git identity.
- Never interfere with other agents' or teammates' active edits or running processes.

## 4. Verification Commands

```powershell
# Install core (and optional Gemini Analyst) dependencies
python -m pip install -r requirements.txt
python -m pip install -r requirements-analyst.txt  # Optional

# Run full test suite (requires data/water_potability.csv + regenerated exports)
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m unittest -v test_public test_analyst test_mvp

# Start authenticated loopback server for Dev Tunnels
python -m uvicorn jalrakshak.public_app:app --host 127.0.0.1 --port 8000 --workers 1 --limit-concurrency 64 --no-proxy-headers
```
