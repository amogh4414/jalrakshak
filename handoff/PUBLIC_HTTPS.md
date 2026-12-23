# Public HTTPS demo from the host laptop

Use **`jalrakshak.public_app:app`** for internet hosting. It serves Antigravity's existing frontend and API on one loopback port. The earlier `member4_api:app` entry point is the isolated, unauthenticated test fixture. Do not point a tunnel at it.

## 1. Prepare accounts and verify authorization

```powershell
Set-Location -LiteralPath 'C:\Users\Amogh B V\Documents\Hackathon\Muse'
python -m pip install -r requirements.txt
python -m pip install -r requirements-analyst.txt  # Optional, for Gemini
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m unittest -v test_public test_mvp test_analyst
python -m jalrakshak.workspace demo-admin admin
python -m jalrakshak.workspace operator-one operator
python -m jalrakshak.workspace operator-two operator
```

The account commands prompt for passwords without echo. Keep one unique account per person. Passwords must be 12–128 characters. Database files default to `Muse/.private/workspace.sqlite`, with WAL sidecars and foreign keys. Set `JALRAKSHAK_DB` before both provisioning and startup to use a different absolute path outside the static frontend. For Gemini use the hidden environment-variable setup in [AI Analyst](AI_ANALYST.md) and substitute the public app startup below.

## 2. Start the protected app

Stop any previous listener on port 8000 that belongs to the old demo before starting. If you intentionally use a different port, use the same port for Uvicorn and Dev Tunnels.

```powershell
Set-Location -LiteralPath 'C:\Users\Amogh B V\Documents\Hackathon\Muse'
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m uvicorn jalrakshak.public_app:app --host 127.0.0.1 --port 8000 --workers 1 --limit-concurrency 64 --no-proxy-headers
```

Confirm the loopback listener runs the correct app before enabling a tunnel. Both checks below must return **401** without a session. The status under `/health` is also session-protected.

```powershell
curl.exe -s -o NUL -w "%{http_code}" http://127.0.0.1:8000/api/v1/session
curl.exe -s -o NUL -w "%{http_code}" http://127.0.0.1:8000/api/v1/jobs/export
```

## 3. Expose only the protected app

In a second PowerShell window, install and sign in to Microsoft's host CLI. The host sign-in is for creating the tunnel. Participants authenticate with their individual JalRakshak accounts. [Microsoft installation guide](https://learn.microsoft.com/en-us/azure/developer/dev-tunnels/get-started?tabs=windows)

```powershell
winget install --id Microsoft.devtunnel --exact
devtunnel user login
devtunnel host -p 8000 --allow-anonymous --expiration 2h
```

If Winget is unavailable, use the x64 download in Microsoft's installation guide and invoke `.devtunnel.exe` from its directory. Only share the **HTTPS application URL** printed for port 8000. Keep the terminal open while presenting and stop it with Ctrl+C afterward. The listener remains on loopback and Windows Firewall remains enabled. The temporary tunnel allows unauthenticated connections to the web app, which then enforces its own login and job scopes. Use demo data for this temporary internet deployment. [Microsoft CLI reference](https://learn.microsoft.com/en-us/azure/developer/dev-tunnels/cli-commands)

## 4. Admin and operator workflow

1. Admin signs in, creates a job in the Job Workspace, copies the generated ID, and assigns each operator by user ID. The creator is assigned automatically. An admin also needs an assignment to screen or view records in another job.
2. Each participant signs in separately and opens an assigned Job ID. Manual screening and valid CSV rows save their inputs and outputs to that job.
3. The Analyst uses the exact saved sample ID and measurements in that job. Screen a new sample first. Job history and JSON export include samples and Analyst requests.
4. Sign out after the demo. Logout revokes that browser session. Sessions expire after eight hours.

The public API expects same-origin cookies, header `X-Jalrakshak-Request: 1` on writes, and `X-Jalrakshak-Job` on job-specific routes. The portal adds these for the existing Antigravity client. All private routes validate the session. Job routes query SQLite for the assignment on every request. Login limits apply per user ID and per process. Analyst requests are limited per signed-in user and per process, in addition to the Gemini provider limit. CSV limits remain 100 rows and 256 KiB, the Analyst limit is 64 KiB, and manual samples are limited to 4 KiB.

Local authorization tests cover unauthenticated access, role rejection, missing and wrong Job IDs, login limits, request headers, logout, concurrent screening, isolated history, and already-computed Analyst results. Repeat the job-assignment and access checks through the HTTPS URL before sending it to participants.
