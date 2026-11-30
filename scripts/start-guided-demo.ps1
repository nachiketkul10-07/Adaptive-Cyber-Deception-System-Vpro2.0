param([string]$DemoRoot)

$ErrorActionPreference = 'Stop'

$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if ([string]::IsNullOrWhiteSpace($DemoRoot)) {
    $DemoRoot = Join-Path $projectRoot '.adcs-local\guided-demo-20261020'
} elseif (-not [IO.Path]::IsPathRooted($DemoRoot)) {
    $DemoRoot = Join-Path $projectRoot $DemoRoot
}
$demoRoot = [IO.Path]::GetFullPath($DemoRoot)
$localDemoRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot '.adcs-local'))
if (-not $demoRoot.StartsWith($localDemoRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'DemoRoot must be a child directory under .adcs-local.'
}
$databasePath = Join-Path $demoRoot 'adcs-demo.db'
$keyPath = Join-Path $demoRoot 'adcs-demo.key'
$originalsPath = Join-Path $demoRoot 'originals'
$samplePath = Join-Path $originalsPath 'synthetic-personnel-record.txt'
$demoTxtPath = Join-Path $originalsPath 'demo.txt'
if (-not (Test-Path -LiteralPath $demoTxtPath -PathType Leaf)) {
    Set-Content -LiteralPath $demoTxtPath -Encoding utf8 -Value @(
        'ADCS Confidential Financial Overview',
        'Classification: Confidential',
        'Department: Finance',
        'Author: Alex Example',
        'Quarter: Q3-2026',
        'Budget: $1,250,000',
        'Salary: $95,000',
        'Email: alex.example@company.internal',
        'Notes: Confidential financial projections and strategic investment summary.'
    )
}
$demoCsvPath = Join-Path $originalsPath 'q3-financial-report.csv'
if (-not (Test-Path -LiteralPath $demoCsvPath -PathType Leaf)) {
    Set-Content -LiteralPath $demoCsvPath -Encoding utf8 -Value @(
        'EmployeeID,FullName,Department,Salary,PerformanceRating,Email',
        'EMP-101,John Smith,Finance,85000,4.5,john.smith@company.internal',
        'EMP-102,Sarah Connor,Finance,92000,4.8,sarah.connor@company.internal',
        'EMP-103,Michael Brown,Executive,145000,4.2,michael.brown@company.internal'
    )
}
$pythonPath = Join-Path $projectRoot '.venv-adcs-audit\Scripts\python.exe'
$frontendPath = Join-Path $projectRoot 'frontend'
$vitePath = Join-Path $frontendPath 'node_modules\vite\bin\vite.js'
$processManifestPath = Join-Path $demoRoot 'server-processes.json'

foreach ($requiredPath in @($databasePath, $keyPath, $samplePath, $pythonPath, $vitePath)) {
    if (-not (Test-Path -LiteralPath $requiredPath -PathType Leaf)) {
        throw "Required demo file is missing: $requiredPath"
    }
}

$protectedPaths = @(
    (Join-Path $projectRoot 'data\adcs.db'),
    (Join-Path $projectRoot 'data\adcs_backup.db')
) | ForEach-Object { [IO.Path]::GetFullPath($_) }
if ([IO.Path]::GetFullPath($databasePath) -in $protectedPaths) {
    throw 'Refusing to start the demo against a protected project database.'
}
if (Test-Path -LiteralPath $processManifestPath) {
    throw "A guided demo process manifest already exists: $processManifestPath. Run scripts\stop-guided-demo.ps1 first."
}

$adminCheckCmd = "import sqlite3, sys; conn = sqlite3.connect(sys.argv[1]); integrity = conn.execute('PRAGMA integrity_check').fetchone(); admins = conn.execute('SELECT COUNT(*) FROM users WHERE role=\'ADMIN\' AND account_status=\'ACTIVE\' AND mfa_enabled=1').fetchone(); sys.exit(0 if (integrity and integrity[0] == 'ok' and admins and admins[0] > 0) else 2)"
& $pythonPath -c $adminCheckCmd $databasePath
if ($LASTEXITCODE -ne 0) {
    throw 'The isolated demo database is not integrity-checked with an active MFA-enabled admin. Complete the CLI bootstrap first.'
}

$nodeCommand = Get-Command node.exe, node.cmd, node, agy-node.cmd -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $nodeCommand) {
    $fallbackNode = "C:\Users\Lenovo\AppData\Roaming\Antigravity\bin\agy-node.cmd"
    if (Test-Path $fallbackNode) {
        $nodePath = $fallbackNode
    } else {
        throw 'Node.js is unavailable. Use the configured workspace Node.js runtime before starting the frontend.'
    }
} else {
    $nodePath = $nodeCommand.Source
}

$listeningPorts = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalPort -in @(8000, 5173) })
if ($listeningPorts.Count -gt 0) {
    $busyPorts = ($listeningPorts.LocalPort | Sort-Object -Unique) -join ', '
    throw "Refusing to start because demo port(s) are already in use: $busyPorts"
}

$demoKey = (Get-Content -LiteralPath $keyPath -Raw).Trim()
if ($demoKey.Length -lt 32) { throw 'The isolated demo key is missing or too short.' }
$env:ADCS_DB_PATH = $databasePath
$env:ADCS_ORIGINALS_PATH = $originalsPath
$env:ADCS_SECRET_KEY = $demoKey
$env:ADCS_ENV = 'development'
$env:ADCS_COOKIE_SECURE = 'false'
$env:ADCS_REQUIRE_MFA_ADMIN = 'true'
$env:ADCS_ALLOWED_ORIGINS = 'http://127.0.0.1:5173,http://localhost:5173'

$apiLog = Join-Path $demoRoot 'api.log'
$apiErrorLog = Join-Path $demoRoot 'api-error.log'
$frontendLog = Join-Path $demoRoot 'frontend.log'
$frontendErrorLog = Join-Path $demoRoot 'frontend-error.log'
$apiProcess = $null
$frontendProcess = $null
try {
    $apiProcess = Start-Process -WindowStyle Hidden -PassThru -FilePath $pythonPath `
        -ArgumentList @('-m', 'uvicorn', 'adcs.api.main:app', '--host', '127.0.0.1', '--port', '8000') `
        -WorkingDirectory $projectRoot -RedirectStandardOutput $apiLog -RedirectStandardError $apiErrorLog

    # Do not pass the database encryption/audit key into the Vite process.
    $env:ADCS_SECRET_KEY = $null
    $frontendProcess = Start-Process -WindowStyle Hidden -PassThru -FilePath $nodePath `
        -ArgumentList @($vitePath, '--host', '127.0.0.1', '--port', '5173', '--strictPort') `
        -WorkingDirectory $frontendPath -RedirectStandardOutput $frontendLog -RedirectStandardError $frontendErrorLog

    $apiReady = $false
    $frontendReady = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 2 -UseBasicParsing
            if ($health) { $apiReady = $true }
        } catch { }
        try {
            $page = Invoke-WebRequest -Uri 'http://127.0.0.1:5173/' -TimeoutSec 2 -UseBasicParsing
            if ($page.StatusCode -eq 200) { $frontendReady = $true }
        } catch { }
        if ($apiReady -and $frontendReady) { break }
        Start-Sleep -Seconds 1
    }
    if (-not ($apiReady -and $frontendReady)) {
        throw "Demo did not become ready. Inspect $apiErrorLog and $frontendErrorLog."
    }

    $manifest = @{
        api = @{ id = $apiProcess.Id; image = $apiProcess.Path; startUtcTicks = $apiProcess.StartTime.ToUniversalTime().Ticks }
        frontend = @{ id = $frontendProcess.Id; image = $frontendProcess.Path; startUtcTicks = $frontendProcess.StartTime.ToUniversalTime().Ticks }
    } | ConvertTo-Json -Depth 4
    Set-Content -LiteralPath $processManifestPath -Value $manifest -Encoding utf8
    Write-Host 'ADCS guided demo is ready.'
    Write-Host 'Frontend: http://127.0.0.1:5173'
    Write-Host 'API health: http://127.0.0.1:8000/health'
    Write-Host 'Sign in manually with the admin credentials and current TOTP code you created.'
    Write-Host 'Stop the demo with: .\scripts\stop-guided-demo.ps1'
} catch {
    foreach ($process in @($frontendProcess, $apiProcess)) {
        if ($null -ne $process -and -not $process.HasExited) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue }
    }
    throw
} finally {
    $env:ADCS_SECRET_KEY = $null
}
