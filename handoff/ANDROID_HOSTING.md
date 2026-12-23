# Android backend host and web portal handoff

The protected backend is `jalrakshak.public_app:app`. Use the existing database; provision accounts only if new accounts are needed. The Windows listener stays on loopback. Native clients use bearer tokens, and the two web portals continue using their existing session cookies.

## PowerShell on the host laptop

Stop the previous JalRakshak listener from its original terminal before rebinding port 8000. If a teammate owns that process, coordinate the restart first.

```powershell
Set-Location -LiteralPath '.'
python -m pip install -r requirements.txt
$env:JALRAKSHAK_DB = (Resolve-Path -LiteralPath '.private/workspace.sqlite').Path
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m uvicorn jalrakshak.public_app:app --host 127.0.0.1 --port 8000 --workers 1 --limit-concurrency 64 --no-proxy-headers
```

If the running deployment uses an alternate `JALRAKSHAK_DB`, use its existing path instead. Gemini reads its existing backend environment variable. To enable it on a new terminal, follow the [hidden prompt instructions](AI_ANALYST.md) and launch the command above. No model training is involved.

If needed, start the existing Operations or community frontend in separate terminals using their current launchers on 8081 and 8082. They should proxy locally to `127.0.0.1:8000` and forward `GET`, `POST`, `PATCH`, `DELETE`, cookies and job headers. The tracked Muse proxy is role-aware and can serve either local test port:

```powershell
# Operations shell. Use a separate shell and PORT='8082' for a community test instance.
$env:PORT = '8081'
$env:JALRAKSHAK_BACKEND_PORT = '8000'
python .\muse-frontend\server.py
```

## VS Code HTTPS forwarding

1. Open the local workspace in VS Code. In the Command Palette, use **Ports: Focus on Ports View**.
2. Forward **8000**. Complete the host account sign-in if prompted, then select **Port Visibility → Public** for port 8000. Copy the HTTPS Forwarded Address.
3. Set that address in the Android app's base URL setting. An unauthenticated request to `/api/v1/session` should return the app's JSON 401. Then verify native login and a read of the assigned job. Do not forward the SQLite file, 8081, 8082, or any other port.

The forwarding link can change. Cache tokens per origin, and clear the previous session when switching hosts. [VS Code Port Forwarding](https://code.visualstudio.com/docs/debugtest/port-forwarding)

Local integration verification:

```powershell
python -m unittest -v test_mobile test_platform test_public test_mvp test_analyst
```

[Android API contract](../MOBILE_API_CONTRACT.md) · [Web API reference](../API_CONTRACT.md)
