# JalRakshak backend deployment

The shared backend uses port 8000. Run the production commands only in a
coordinated maintenance window. The following test process uses a different
port and a newly named SQLite database.

```powershell
Set-Location -LiteralPath '.'
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m unittest -v test_investigations test_public test_mobile test_platform test_mvp test_analyst
$env:JALRAKSHAK_DB = Join-Path $env:TEMP ("jalrakshak-review-" + [guid]::NewGuid().ToString() + ".sqlite")
python -m jalrakshak.workspace local-admin admin
python -m uvicorn jalrakshak.public_app:app --host 127.0.0.1 --port 8767 --workers 1 --no-proxy-headers
```

## Gemini smoke test

Run from the same PowerShell process that will start the backend. The test
uses a synthetic greeting and prints the provider result.

```powershell
$jalSecret = Read-Host 'Gemini API key' -AsSecureString
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', $jalSecret).Password
$env:GEMINI_ANALYST_MODEL = 'gemini-3.5-flash'
@'
import asyncio
from jalrakshak.gemini_analyst import GeminiAnalyst

async def main():
    analyst = GeminiAnalyst()
    try:
        selection, reason = await analyst.choose(
            {}, {"greeting": "Hi! I can explain screening evidence."}, "Hi", "question"
        )
        print(f"model={analyst.model} source={'gemini' if selection else 'deterministic'} reason={reason}")
        raise SystemExit(0 if selection else 1)
    finally:
        await analyst.close()

asyncio.run(main())
'@ | python -
```

## Backup, migration and approved restart

Use the actual database path from the running deployment. The example assumes
the Muse default. Pause traffic and stop the existing Uvicorn process with
Ctrl+C in its owning terminal after restart approval.

```powershell
Set-Location -LiteralPath '.'
$env:JALRAKSHAK_DB = (Resolve-Path -LiteralPath '.private\workspace.sqlite').Path
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m pip install -r requirements.txt
python -m pip install -r requirements-analyst.txt
@'
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from jalrakshak.workspace import Store, default_path

source = default_path()
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
backup = source.with_name(f"{source.stem}.before-investigations-{stamp}.sqlite")
with source.open("rb"), backup.open("xb"):
    pass
with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
    with closing(sqlite3.connect(backup)) as backup_db:
        db.backup(backup_db)
        if backup_db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SystemExit("Backup integrity check failed; migration was not applied.")
print(f"Backup verified: {backup}")
store = Store(source)
store.initialize()
with store.db() as db:
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise SystemExit("Foreign-key violations found; investigate before restart.")
    print("Migration applied and foreign keys verified.")
'@ | python -
if ($LASTEXITCODE -ne 0) { throw 'Database backup or migration failed.' }
python -m uvicorn jalrakshak.public_app:app --host 127.0.0.1 --port 8000 --workers 1 --limit-concurrency 64 --no-proxy-headers
```

The additive migration runs idempotently on startup. Keep the verified backup
with equivalent database access restrictions. If rollback is necessary, point the
previous backend at a separate copy of that backup using `JALRAKSHAK_DB`.
Reconcile writes after the backup before switching databases.

Confirm that unauthenticated `GET /api/v1/session` returns 401, then sign in
and verify report submission and review through the existing HTTPS tunnel.
