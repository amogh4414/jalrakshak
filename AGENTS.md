# AGENTS.md — JalRakshak

Instructions for incoming AI coding agents collaborating on **JalRakshak** (a water-quality screening prototype that **cannot certify drinking water**).

## 1. Start With the Knowledge Graph

Before doing broad directory scans or reading many files, consult the persistent Graphify outputs in `graphify-out/`:

1. Read [`graphify-out/GRAPH_REPORT.md`](graphify-out/GRAPH_REPORT.md) first for god nodes, community hubs, cross-file relationships, and hyperedges.
2. Run targeted queries for specific questions (when `graphify` CLI is installed):
   ```powershell
   graphify query "How do member4_api, artifacts, and deviation_reference connect?"
   graphify path "jalrakshak_member2_screening" "jalrakshak_member4_api_detect"
   graphify explain "load_models"
   ```
3. **Verify against source files:** Treat the graph as a navigation map, not a substitute for source truth. Always confirm exact formulas, thresholds, API schemas, and side effects in the actual Python/Markdown/JSON files before editing.
4. **Keep the graph current:** Regenerate `graphify-out/` (`GRAPH_REPORT.md`, `graph.json`, `graph.html`) after major merges—especially after integrating the in-progress Instrument v2 frontend and optional Gemini AI Analyst PR. Inspect regenerated outputs for local paths or secrets before committing, and never commit `graphify-out/.graphify_*`, `manifest.json`, `cost.json`, or `cache/`.

## 2. Core Invariants & Contracts

- **Evidence boundary:** Never claim outputs certify drinking water, diagnose contamination, or represent health-risk probabilities. Always preserve `summary.limitation` and avoid `"safe"` as a display label.
- **Frozen shared split:** `split_id` = `44a7bf61ee90a80f498421e4d46af285b3b122e084063a31089fa28298a4e6ad`. All four models and manifests are checked against this split at API startup. Do not alter it without coordinating across all four members.
- **API contract:** Preserve [`API_CONTRACT.md`](API_CONTRACT.md) (`schema_version: "1"`, `GET /health`, `POST /api/v1/screen`, `POST /api/v1/screen-csv`, error codes `413`/`415`/`422`/`503`).
- **No leakage / train-only fitting:**
  - `PH_FEATURES` excludes both `ph` and `Potability`.
  - Unsupervised `IsolationForest` and `KMeans` receive measurement features only—never `Potability`, classifier scores, or thresholds.
  - All imputers and scalers fit on the training partition only.
  - Re-running `python -m jalrakshak.member2_screening` omits `deviation_reference` from `artifacts/anomaly.json`; run `python -m jalrakshak.phase3_finalize` after validation to preserve the Phase 3 IQR explanation contract.
- **Datasets & secrets:** Never commit `data/*.csv`, row-level evaluation CSVs (`screening_predictions.csv`, `heldout_disagreements.csv`, `regression_predictions.csv`, `demo_samples.csv`), `frontend/evaluation_snapshot.json`, `.env` files, API keys (e.g., `GEMINI_API_KEY`), credentials, virtual environments, or `node_modules/`. See [`data/README.md`](data/README.md) for dataset acquisition.

## 3. Team Branches & Git Workflow

- `main` is the stable shared baseline. Do **not** push directly to `main` or force-push shared branches.
- Work on your assigned branch (`member-1-regression`, `member-2-classification-anomaly`, `member-3-clustering`, `member-4-integration`) or a focused feature branch and submit changes via pull request.
- Commit only scoped, verified files (avoid blind `git add .`) under your own Git identity.
- Never interfere with other agents' or teammates' active edits or running processes.

## 4. Verification Commands

```powershell
# Install core runtime dependencies
python -m pip install -r requirements.txt

# Start API locally
python -m uvicorn jalrakshak.member4_api:app --host 127.0.0.1 --port 8000

# Run full MVP contract suite (requires data/water_potability.csv + regenerated exports)
python -m unittest -v test_mvp
```
