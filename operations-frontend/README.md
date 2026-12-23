# JalRakshak Operations (port 8081)

Professional scientific operations workspace for administrators, water-quality
analysts and field operators. Vanilla HTML/CSS/JS, no dependencies. Shares the
existing FastAPI backend, authentication and database on port 8000. The public
community portal is JalRakshak Connect on port 8082 (separate directory).

## Run (PowerShell)

Start the [authenticated backend](../README.md#run-locally) on port 8000. In a separate terminal at the repository root run

```powershell
Set-Location -LiteralPath '.\operations-frontend'
python server.py
# open http://127.0.0.1:8081/
```

For phones / LAN / VS Code port forwarding, bind all interfaces:

```powershell
$env:HOST = '0.0.0.0'; python server.py
```

`server.py` (stdlib only) serves these files and proxies `/api/*` and `/health`
to `127.0.0.1:8000`, preserving session cookies and the
`X-Jalrakshak-Request` / `X-Jalrakshak-Job` headers, so authentication stays
same-origin and server-authoritative.

## Files

- `index.html` — application shell with inline script (the PC blocks writing
  separate `.js` files).
- `styles.css` — LIMS-style design system: white/charcoal/muted teal/grey,
  tabular numerals, dense tables, amber/red reserved for review states.
- `server.py` — static server + API proxy.
- `README.md` — this file.

## Behaviour

- Admin navigation: Overview, Complaints, Investigation Jobs, Screening
  Workspace, Operator Requests, Model Evaluation, Reports, Management,
  AI Analyst.
- Operator navigation: Assigned Jobs, Screening Workspace, My Requests,
  Model Evaluation, AI Analyst. No administrator functionality is rendered,
  and the backend remains the authority on every permission.
- Community Reporter (internal `village`) accounts are refused here and
  directed to JalRakshak Connect on port 8082.
- Screening workspace is three-part: jobs/sample navigation (left), manual
  entry, CSV preview and results (centre), contextual evidence and AI Analyst
  (right). Switching jobs clears all job-specific state before loading, so
  stale results from another job are never shown.
- New investigation jobs start completely empty. Only the explicitly labelled
  **Default Demo Job** (`demo-default-water-screening`) contains preloaded
  reference records.
- Global model-evaluation metrics are shown separately from job-specific
  results and are never merged.
- Every statistic, model output and status comes from the backend API. Nothing
  is mocked or manufactured; loading, empty, unauthorized and error states are
  explicit.
- All ML outputs are screening indicators, not drinking-water certification.
  The limitation notice is shown in the shell and on every result.
- The Gemini API key never reaches the frontend; the AI Analyst calls the
  backend `/api/v1/analyst` endpoint only.
