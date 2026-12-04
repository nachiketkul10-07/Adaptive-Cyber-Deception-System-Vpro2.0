# Adaptive Cyber Deception System (ADCS)

ADCS is an academic application-layer prototype that authenticates users, authorizes registered protected files, computes behavior/context risk and trust, and chooses an `ORIGINAL`, `MODIFIED`, or `DECOY` response. The repository is not a production security gateway. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the implementation flow, [docs/DELIVERY_AND_DEMO.md](docs/DELIVERY_AND_DEMO.md) for verified scope and demonstration notes, and [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) for the current execution handoff.

## Windows PowerShell quick start

Run from the project root. Use the Python version specified in `pyproject.toml` (Python 3.10 or newer) and Node.js 24 for the frontend.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
$demoRoot = Join-Path $env:LOCALAPPDATA 'ADCS-demo'
$demoDbPath = Join-Path $demoRoot 'adcs-demo.db'
$demoOriginalsPath = Join-Path $demoRoot 'originals'
$demoSecretPath = Join-Path $demoRoot 'adcs-demo.key'
$null = New-Item -ItemType Directory -Force -Path $demoRoot, $demoOriginalsPath -ErrorAction Stop
if ((Test-Path -LiteralPath $demoDbPath -PathType Leaf) -and -not (Test-Path -LiteralPath $demoSecretPath -PathType Leaf)) {
  throw 'The existing demo database has no matching key file. Restore its original key or choose a new demo directory; do not start against this database with a new key.'
}
$env:ADCS_DB_PATH = $demoDbPath
$env:ADCS_ORIGINALS_PATH = $demoOriginalsPath
$env:ADCS_ENV = 'development'
if (Test-Path -LiteralPath $demoSecretPath -PathType Leaf) {
  $env:ADCS_SECRET_KEY = (Get-Content -Raw -LiteralPath $demoSecretPath).Trim()
} else {
  $env:ADCS_SECRET_KEY = (python -c "import secrets; print(secrets.token_urlsafe(48))")
  Set-Content -NoNewline -LiteralPath $demoSecretPath -Value $env:ADCS_SECRET_KEY -ErrorAction Stop
}
if ([string]::IsNullOrWhiteSpace($env:ADCS_SECRET_KEY) -or ($env:ADCS_SECRET_KEY).Length -lt 32) { throw 'The local ADCS demo key is missing or too short; refusing to start.' }
$env:ADCS_COOKIE_SECURE = 'false' # local HTTP only
$demoSamplePath = Join-Path $demoOriginalsPath 'synthetic-personnel-record.txt'
if (-not (Test-Path -LiteralPath $demoSamplePath -PathType Leaf)) {
  Set-Content -LiteralPath $demoSamplePath -Encoding utf8 -ErrorAction Stop -Value @(
    'Synthetic ADCS demo record. Not a real person or credential.',
    'Employee: Alex Example',
    'Employee ID: ADCS-DEMO-001',
    'Department: Security Lab',
    'Salary: 50000'
  )
}
python -m adcs.cli create-admin
uvicorn adcs.api.main:app --reload
```

The commands above use `%LOCALAPPDATA%\ADCS-demo` for the disposable database, file store, and a stable local key. They do not use `data/adcs.db` or `data/adcs_backup.db`. The key stays stable across restarts so MFA secrets and audit history remain readable; keep the directory local to this Windows user and do not sync or share it. If the database exists but its key file is missing, the quick start stops instead of silently generating a replacement key. Create the administrator before starting the API, in this same PowerShell session, so the CLI and server share the same `ADCS_DB_PATH` and `ADCS_SECRET_KEY`. The CLI prompts for a new password, creates the administrator's TOTP secret, and verifies an enrollment code before storing it; do not reuse historical credentials. In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open the Vite URL printed in the terminal and sign in with the new administrator credentials you just created. The CLI completes administrator MFA enrollment; sign in with the current TOTP code when prompted before opening protected routes. In Protected Files, upload `synthetic-personnel-record.txt` with sensitivity `0.9` and access scope `ALL`. Uploads are limited to 25 MiB and TXT, CSV, DOCX, XLSX, or PDF, and are stored under the backend's `ADCS_ORIGINALS_PATH`. Create a disposable USER account and use My Files to request the file; the first sensitive access should return a modified response for that user. Never copy credentials from historical reports or notes.

Admins can upload and register supported files directly through Protected Files; the browser sends them to the backend host, where they are stored under `ADCS_ORIGINALS_PATH`. Keep this directory on storage controlled by the backend service and do not expose it directly to users.

Login optionally offers a consent checkbox to share the browser's location for this login. If selected and permitted by the browser, the encrypted coordinates are visible only in Admin → User Management for up to 30 days. They are client-reported and may be inaccurate or spoofed. A rapid change can create a review alert, but location is not authentication proof and does not automatically block access. Denying or skipping browser location does not prevent login.

### Guided isolated browser demo

For the already staged demonstration, the isolated database, stable key, and synthetic sample live under `.adcs-local\guided-demo-20261020`; this path is ignored by Git and excluded from the source handoff archive. In PowerShell from the project root, set the demo-only environment and run the interactive administrator bootstrap:

```powershell
$demoRoot = Join-Path (Get-Location) '.adcs-local\guided-demo-20261020'
$env:ADCS_DB_PATH = Join-Path $demoRoot 'adcs-demo.db'
$env:ADCS_ORIGINALS_PATH = Join-Path $demoRoot 'originals'
$env:ADCS_SECRET_KEY = (Get-Content (Join-Path $demoRoot 'adcs-demo.key') -Raw).Trim()
if (-not (Test-Path -LiteralPath $env:ADCS_DB_PATH)) { throw 'The isolated demo database is missing.' }
.\.venv-adcs-audit\Scripts\python.exe -m adcs.cli create-admin
```

The key assignment does not print the key. The CLI asks for a new password and TOTP enrollment; enter them only in the local terminal and verify enrollment with your authenticator. Never send the password, key, TOTP secret, or one-time code in chat. This uses only the `.adcs-local\guided-demo-20261020` database; do not set either environment path to `data\adcs.db` or `data\adcs_backup.db`. If the CLI terminal was closed, run these assignments again from the project root before repeating the bootstrap. The bootstrap does not need a second administrator when an active MFA-enabled admin already exists; check with the project owner before attempting to create a duplicate.

After the CLI reports successful MFA enrollment, run:

```powershell
.\scripts\start-guided-demo.ps1
```

The script verifies that the isolated database is intact and contains an active MFA-enabled admin, refuses busy ports, binds both services to `127.0.0.1`, checks their health, and does not pass `ADCS_SECRET_KEY` to Vite. Open `http://127.0.0.1:5173` and complete the login and TOTP challenge manually. Register the provided synthetic sample under Protected Files, create a disposable USER, and perform the documented file-access scenarios. Stop only the processes recorded by this script with:

```powershell
.\scripts\stop-guided-demo.ps1
```

The database and key remain in the ignored demo directory for reproducibility. Delete that directory yourself only when you intentionally want to discard this isolated demo; it is separate from the two preserved project databases.

### Isolated live HTTP verification

With the project dependencies installed, run this from the repository root:

```powershell
.\.venv\Scripts\python.exe scripts\verify_live_http.py
```

The script starts a short-lived Uvicorn server bound to `127.0.0.1`, creates synthetic users, protected samples, and SQLite state under ignored `.adcs-local`, then checks session-derived identity, role/resource denial, ORIGINAL, first-access MODIFIED, and repeated-access DECOY outputs with persisted event and trace correlation. It also submits event-bound `MANUAL_SUSPICIOUS` feedback as a synthetic analyst, verifies persisted feedback and trust change, and confirms both duplicate and conflicting assessments are rejected. It then enrolls a synthetic administrator TOTP factor and tests session rotation, step-up-protected settings persistence, decision-snapshot use, audit-chain verification, and CSRF logout/session invalidation. It removes temporary artifacts. The generated test TOTP secret remains in process memory and is never printed. It never selects `data\adcs.db` or `data\adcs_backup.db`. This is an API integration check; it does not replace the human-operated React browser demonstration.

## Containerized integrated demo boundary

The optional `compose.yaml` profile runs the API as UID 10001 with a read-only container root, a read-only named protected-file volume, a separate writable named SQLite volume, a bounded temporary filesystem, and dropped Linux capabilities. The API is published only on `127.0.0.1:8000`; a static React frontend is published only on `127.0.0.1:8080`. The frontend proxies `/api` requests to FastAPI on the internal Compose network, so browser requests and session cookies stay same-origin. The protected volume is initialized with one fictional sample record; it does not copy or mount `data/originals`, `data/adcs.db`, or any project backup. This demonstrates that demo users receive files only through authenticated API decisions; the Docker host administrator remains trusted and can inspect Docker-managed volumes.

For a local-only demo, in PowerShell set a fresh secret and start the API:

```powershell
$env:ADCS_SECRET_KEY = (python -c "import secrets; print(secrets.token_urlsafe(48))")
docker compose up --build -d
docker compose exec api python -m adcs.cli create-admin
```

The CLI interactively creates an administrator and verifies TOTP enrollment. Open `http://127.0.0.1:8080`, sign in manually, register `synthetic-personnel-record.txt` through the admin workflow, and exercise the user file-access screen. The API's development cookie mode is limited to this loopback demo; do not expose this Compose profile to a network. Production deployment requires HTTPS and a separately managed service host/volume policy. Keep the generated `ADCS_SECRET_KEY` stable while the volume contains MFA secrets or chained audit history. `docker compose down` stops the services and preserves both named volumes; do not add `-v` unless intentionally deleting the demo data.

### Database backup and restore

Use a new destination file for every backup or restore. The CLI opens the source read-only, uses SQLite's online backup API, runs `integrity_check` on both the source and copy, and refuses an existing destination or a destination named `adcs_backup.db`. It never replaces the source. Stop ADCS before operational backup/restore so the application does not continue accepting changes while you choose which snapshot to restore.

```powershell
$sourceDb = 'D:\ADCS\state\adcs.db'
$backupDb = 'D:\ADCS\backups\adcs-backup-20261020T120000Z.db'
python -m adcs.cli backup-database --source $sourceDb --output $backupDb

# Restore by creating a new file. The backup and existing database remain intact.
$restoreDb = 'D:\ADCS\state\adcs-restored-20261020T120000Z.db'
python -m adcs.cli restore-database --source $backupDb --output $restoreDb
$env:ADCS_DB_PATH = $restoreDb
```

Keep each database copy paired with the exact `ADCS_SECRET_KEY` that protected its encrypted MFA secrets and audit chain. Store that key separately in an approved secret store; do not put it in the backup directory, source archive, or repository. Start ADCS against the restored copy only after verifying the printed `integrity_check: ok`, confirming the intended key is configured, and reviewing the restored data. Do not rename a restore over an existing database. Never use either preserved project DB as a routine backup/restore test target.

To migrate an existing database intentionally, stop the application and run `python migrate_db.py PATH_TO_DATABASE`. This creates a separate timestamped pre-migration snapshot before additive migrations, including the session-scoped pending-MFA enrollment field. The script refuses to migrate a file named `adcs_backup.db`. Inspect and verify the snapshot before any live migration; do not use the preserved project DBs for routine tests or demos.

## Repository map

- `src/adcs/api` — FastAPI routes, server-side sessions, MFA, CSRF, RBAC, and resource authorization.
- `src/adcs/interceptor` — path-constrained application-layer file access.
- `src/adcs/risk`, `src/adcs/trust`, `src/adcs/policy`, `src/adcs/decision` — feature extraction, scoring, trust adjustment, and response selection.
- `src/adcs/deception` — generated modified and decoy artifacts.
- `src/adcs/feedback` — access, trace, alert, and feedback persistence.
- `src/adcs/storage` — SQLite stores and the shared database path configuration.
- `frontend/src` — role-based React workflows and API integration.
- `docs/api-contracts.md`, `docs/api/openapi.json`, and `docs/schema.sql` — session-aware API notes, runtime OpenAPI snapshot, and isolated SQLite schema reference. Regenerate snapshots with `python scripts/export_api_contract.py`.
- `docs/diagrams` — eight implementation-accurate Mermaid figure sources corresponding to the roadmap's Figures 1–8.
- `tests` — Python and frontend unit/integration tests. Python API tests use a disposable database and temporary protected-file directory.
- `migrate_db.py` — explicit, backup-first, additive migration. It refuses to target `data/adcs_backup.db`.
- `dump_schema.py` — read-only schema inspection; requires an explicit existing database path.

## Account provisioning and credential lifecycle

An administrator must complete MFA and recent step-up verification before creating, editing, disabling, enabling, or resetting an account. ADCS generates the initial/reset credential, stores only its password hash, expires it after 24 hours, and requires a password change before protected routes are available. The one-time credential is returned to the administrator workflow for delivery through an approved secure channel; do not put it in logs or chat. Administrators always require MFA. User edits and account disable/enable, password reset, and MFA reset commit session revocation with the audited state change. A user's password change atomically revokes prior sessions, creates one replacement session, and writes its audit record; an audit failure rolls the operation back.

## Supported deception file formats

| Format | Current status | Behavior and limitation |
|---|---|---|
| TXT | Verified by format and API tests | MODIFIED masks recognized sensitive fields in source text. DECOY creates a deterministic synthetic report without reading source contents. |
| CSV | Verified by format tests | MODIFIED preserves row/column structure and transforms recognized sensitive fields. DECOY creates a synthetic CSV with generated records; source rows and values are not copied. |
| XLSX | Verified for simple cell-only MODIFIED workbooks; unsupported features fail closed | MODIFIED checks the OOXML package and workbook, rejects unsupported content, and transforms cell values. DECOY creates a simple synthetic workbook without copying source cells or workbook structure. |
| DOCX | MODIFIED has focused structural tests | MODIFIED handles body/table/nested-table text and primary/first/even-page headers and footers; unsupported complex content fails closed. DECOY creates a synthetic report rather than preserving the source layout or text. |
| PDF | MODIFIED has format and redaction tests | MODIFIED permanently redacts searchable sensitive values, preserves page geometry, and scrubs metadata. DECOY creates a synthetic PDF without copying source text or pages. |
| XLSM and other binary formats | Unsupported; fail closed for MODIFIED/DECOY | No safe transformation or synthetic decoy writer is registered. |

DECOY content is generated from deterministic synthetic templates keyed by the authenticated user and filename; the API does not read or copy the protected file contents. Sandboxed users keep their normal authorized file list, receive synthetic responses for file requests, and are monitored. High effective risk, strong anomaly policies, or a request for a known trap lure can block the account and revoke its sessions. This is application/API mediation, not operating-system isolation; processes that can read protected storage directly can bypass ADCS.

Generated MODIFIED artifacts contain format-specific trace markers. DECOY artifacts are correlated through server-side trace records; their content does not expose an ADCS marker. Generated files are written under `ADCS_DECOYS_PATH`; the API removes them after delivery in tests or when `ADCS_CLEANUP_DECOYS=1`. OS-level deletion failure remains an operational limitation. See `docs/DELIVERY_AND_DEMO.md` for evidence and open gaps.

## Verification

To run all automated verification gates (backend pytest, frontend oxlint, vitest, typescript checking, vite production build, and live loopback HTTP verification) in a single command from PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run-all.ps1
```

To additionally include the full 160-trial empirical scenario evaluation suite (8 roadmap scenarios × 20 trials):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run-all.ps1 -IncludeScenarios
```

Alternatively, you can run individual component verification steps:

```powershell
python -m pytest
cd frontend
npm run lint
npm run test
npm run build
```

The Python test harness sets `ADCS_DB_PATH` to a temporary test database before importing the app. Tests also use a temporary protected-file directory. The development setup above uses `%LOCALAPPDATA%\ADCS-demo`, not either preserved project database. The admin CLI requires an explicit `ADCS_DB_PATH` and refuses `adcs_backup.db`. Keep `ADCS_SECRET_KEY` out of source control. It protects encrypted TOTP secrets and authenticates the audit chain; do not rotate it until a documented procedure preserves/re-anchors audit history and re-enrolls MFA.

For a legacy database with audit rows but no keyed checkpoint, the API intentionally refuses silent adoption. After making and reviewing an independent backup, use `python -m adcs.cli adopt-audit-chain-copy --source PATH_TO_REVIEWED_DB --output PATH_TO_NEW_COPY`. The command opens the source read-only, requires a destination that does not exist, and performs the one-time legacy adoption only in the new copy. Review the printed `LEGACY_BACKFILL_UNANCHORED` result; it authenticates the chain from adoption onward and cannot prove the old history was untampered. Point `ADCS_DB_PATH` to the reviewed copy only after approval, and do not enable the migration flag in the normal runtime environment.

Optional trusted network location labels can be configured with `ADCS_TRUSTED_LOCATION_NETWORKS`, a JSON object mapping location names to CIDR ranges. ADCS compares the resolved network label with the user's administrator-registered location and ignores body-supplied location. By default it uses only the direct socket peer and ignores `X-Forwarded-For`. If deployed behind a proxy, set `ADCS_TRUSTED_PROXY_CIDRS` to a JSON list of exact proxy CIDR ranges; only then will ADCS parse the forwarding chain from right to left and select the first non-proxy hop. An absent or malformed chain from a trusted proxy yields unknown location. Configure this only when the proxy overwrites/appends `X-Forwarded-For` correctly; never trust all private networks without verifying the actual proxy topology.

Optional time-zone normalization uses `ADCS_LOCATION_TIMEZONES`, a server-owned JSON object mapping those location labels (including registered account locations) to IANA zone names, for example `{"Corporate-HQ":"Asia/Kolkata","Remote-VPN":"America/Los_Angeles"}`. A mapped network location takes precedence over the registered account location. Each access-event feature snapshot records the selected zone, its trusted source, and normalized local hour; historical events use that recorded hour for time-of-day baselines, while legacy rows fall back to their stored timestamp. DST conversion uses the IANA database. Unmapped labels leave the existing host-local behavior in place. This does not add GeoIP or independently validate that configured labels match real geography.
