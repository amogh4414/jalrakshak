# Member 4 — API Integration, Testing & Frontend Handoff

**Branch:** `member-4-integration`  
**Owned files:** [`jalrakshak/member4_api.py`](../../jalrakshak/member4_api.py), [`test_mvp.py`](../../test_mvp.py), [`API_CONTRACT.md`](../../API_CONTRACT.md), `frontend/`, [`handoff/LAN_ACCESS.md`](../../handoff/LAN_ACCESS.md)

## Assigned Task

Own the FastAPI inference service, strict input validation, partial-failure degradation, batch CSV screening, automated contract test suite, LAN deployment hygiene, and frontend integration against [`API_CONTRACT.md`](../../API_CONTRACT.md).

> **Note:** On `main`, the verified Phase 3 API contract is active with a minimal `frontend/index.html` shell. The redesigned Instrument v2 dashboard and optional Gemini AI Analyst integration are in active local development and should be submitted via PR on `member-4-integration` (or dedicated feature branches) once complete and tested.

## Required Inputs and Expected Outputs

- **Endpoints:**
  - `GET /health` → `{status: "ready"|"partial"|"unavailable", components: {...}, limitation}`
  - `POST /api/v1/screen` → single JSON sample (`sample_id` optional + 9 canonical numeric keys; at most one nullable field in `ph`, `Sulfate`, `Trihalomethanes`; no `Potability`). Returns `schema_version: "1"`, `status`, `regression`, `classification`, `anomaly`, `cluster`, `summary`.
  - `POST /api/v1/screen-csv` → raw UTF-8 `Content-Type: text/csv` body (max `100` rows, max `256 KiB`). Returns `{schema_version, rows: [{record, sample_id, result, errors}], limitation}`.
- **Error contract:** `422` field-level validation list, `413` payload too large, `415` unsupported media type, `503` when all components are unavailable.

## Model Artifact Names Loaded at Startup

Loaded read-only from `artifacts/` (all must match `sklearn_version`, `version: "1"`, feature schema, and identical `split_id`):
- `artifacts/regression.joblib` + `artifacts/regression.json`
- `artifacts/classification.joblib` + `artifacts/classification.json`
- `artifacts/anomaly.joblib` + `artifacts/anomaly.json`
- `artifacts/cluster.joblib` + `artifacts/cluster.json`

The API **never** calls `.fit()` and requires no internet access for core screening.

## Relevant Evaluation / Verification Metrics

All checks in [`test_mvp.py`](../../test_mvp.py) must pass (after acquiring `data/water_potability.csv` and regenerating `data/cleaned.csv` and row-level CSV exports):
- `test_dataset_and_partitions` — raw SHA-256 and duplicate-free split integrity
- `test_training_only_transformers` — train-only median/scaler parity across all 4 artifacts
- `test_screening_api_against_saved_predictions` — exact live API parity with saved predictions & disagreement cases
- `test_input_validation_and_missing_ph` — field-level 422 errors & missing-pH handling
- `test_comparison_pipelines_are_reusable` — all comparator artifacts load and predict cleanly
- `test_degraded_artifacts` — `503` unavailable and `partial` response behavior
- `test_batch_csv_keeps_good_rows_and_explains_errors` — row-order preservation, 413/415/422 enforcement
- `test_phase3_anomaly_explanation_matches_training_reference` — IQR deviations match training quartiles (`WQ-0113` vs `WQ-0047`) & PCA PNG serves cleanly
- `test_concurrent_requests_reuse_one_startup_bundle_without_fitting` — thread-safe reuse without refitting

## Execution Instructions

```powershell
python -m pip install -r requirements.txt

# Start API locally
python -m uvicorn jalrakshak.member4_api:app --host 127.0.0.1 --port 8000

# Run full MVP test suite (requires data/water_potability.csv + regenerated exports)
python -m unittest -v test_mvp
```

For multi-device Wi-Fi/hotspot testing, see [`handoff/LAN_ACCESS.md`](../../handoff/LAN_ACCESS.md).

## Integration Contract

- Preserve [`API_CONTRACT.md`](../../API_CONTRACT.md) (`schema_version: "1"`). Coordinate breaking changes with Members 1–3.
- Render `summary.limitation` (`"...cannot certify drinking water."`) in every result state and avoid `"safe"` as a display label.
- Keep optional external LLM keys (e.g., `GEMINI_API_KEY`) strictly in environment variables or gitignored `.env` files; never commit keys or leak raw provider errors to clients.
- Use same-origin relative routes (`/api/...`, `/health`) in static frontend assets; avoid hardcoded `localhost` / `127.0.0.1`.
- Commit your work on `member-4-integration` under your own Git identity and open a PR to `main` after tests pass.
