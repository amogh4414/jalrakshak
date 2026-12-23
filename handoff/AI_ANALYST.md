# JalRakshak AI Analyst

The Antigravity drawer uses the same-origin `POST /api/v1/analyst` endpoint. The contract covers sample explanations, sample questions, disagreements, batch summaries, and lab follow-up reports. The drawer can download a report as Markdown. Existing screening and health calls do not require Gemini.

## Enable Gemini for a server session

Install Google's official SDK in the same Python environment as Uvicorn. Enter the API key locally at the hidden prompt. The server reads it from the parent process environment, using GEMINI_API_KEY first or GOOGLE_API_KEY as a fallback.

```powershell
Set-Location -LiteralPath '.'
python -m pip install -r requirements-analyst.txt
$JalGeminiSecret = Read-Host 'Gemini API key' -AsSecureString
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', $JalGeminiSecret).Password
try {
    python -m uvicorn jalrakshak.member4_api:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
} finally {
    Remove-Item Env:GEMINI_API_KEY -ErrorAction SilentlyContinue
    Remove-Variable JalGeminiSecret -ErrorAction SilentlyContinue
}
```

For the hosted app, use [protected public startup](PUBLIC_HTTPS.md). Keep the key out of frontend code, files, logs, URLs, or shell commands that include its literal value. When the key is configured, an Analyst request can consume Gemini quota. The server allows one provider call at a time and starts them at most once every two seconds per worker. Use the `use_gemini: false` API option or run without the key for local-only use.

## Model and data boundary

Google lists **Gemini 3.5 Flash** (`gemini-3.5-flash`) as a stable text model with structured outputs. The server checks the configured project's model metadata for `generateContent` before its first generation. The first successful generation is the end-to-end access check for that key. A model can be overridden with `GEMINI_ANALYST_MODEL` if required. [Google model documentation](https://aistudio.google.com/docs/models/gemini-3.5-flash)

The hosted Analyst reads the measurements and genuine model results already saved in the authorized job. The backend supplies genuine measured input values, pH estimates, classification and anomaly scores, model cutoffs, clusters, explanatory deviations, and holdout metrics. For batches, deterministic aggregation covers every submitted row and the provider receives up to five example records. The backend removes sample identifiers from its structured provider payload. Online questions and the relevant sample evidence go to Google, so keep confidential identifiers out of question text.

Gemini returns only approved section IDs. Numeric statements, report instructions, and safety limitations come from backend templates. The API does not relay free-form provider text or use external search tools. A missing key or SDK, unsupported model, provider error, timeout, or rejected selection leaves local sections available. A provider call has an twelve-second total deadline with no retry. The existing screening results remain authoritative within the prototype. Neither the Analyst nor the underlying models can certify drinking water or establish a contamination cause.

[Wire contract](../API_CONTRACT.md#ai-analyst)

Operations sends chat questions without measurements and includes a saved sample ID only when one is selected. Investigation questions automatically use the active job's saved screenings, including CSV results. General questions work without a selected job.
