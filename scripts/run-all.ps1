param(
    [switch]$IncludeScenarios = $false
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
Set-Location $projectRoot

# Ensure Node runtime from Antigravity is in session PATH
$antigravityBin = "C:\Users\Lenovo\AppData\Roaming\Antigravity\bin"
if ($env:PATH -notlike "*$antigravityBin*") {
    $env:PATH = "$antigravityBin;$env:PATH"
}

$python = Join-Path $projectRoot ".venv-adcs-audit\Scripts\python.exe"
$node = "agy-node.cmd"

Write-Host '====================================================' -ForegroundColor Cyan
Write-Host '  ADCS (Adaptive Cyber Deception System) Run-All     ' -ForegroundColor Cyan
Write-Host '====================================================' -ForegroundColor Cyan
Write-Host "Python: $python"
Write-Host "Node:   $node"
Write-Host ''

# 1. Backend Pytest
Write-Host '[1/4] Running Backend Pytest (200 Tests)...' -ForegroundColor Yellow
& $python -m pytest
if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed.' }
Write-Host 'Backend tests passed.' -ForegroundColor Green
Write-Host ''

# 2. Frontend Checks
Write-Host '[2/4] Running Frontend Gates (Oxlint, Vitest, Typecheck, Build)...' -ForegroundColor Yellow
Set-Location (Join-Path $projectRoot 'frontend')

Write-Host '  -> Oxlint...'
& $node ./node_modules/oxlint/bin/oxlint
if ($LASTEXITCODE -ne 0) { throw 'Oxlint failed.' }

Write-Host '  -> Vitest (45 tests)...'
& $node ./node_modules/vitest/vitest.mjs run
if ($LASTEXITCODE -ne 0) { throw 'Vitest failed.' }

Write-Host '  -> TypeScript Build (tsc -b)...'
& $node ./node_modules/typescript/bin/tsc -b
if ($LASTEXITCODE -ne 0) { throw 'TypeScript build failed.' }

Write-Host '  -> Vite Production Build...'
& $node ./node_modules/vite/bin/vite.js build
if ($LASTEXITCODE -ne 0) { throw 'Vite build failed.' }

Set-Location $projectRoot
Write-Host 'All frontend checks passed.' -ForegroundColor Green
Write-Host ''

# 3. Live HTTP Loopback Verifier
Write-Host '[3/4] Running Live Loopback HTTP Verifier...' -ForegroundColor Yellow
& $python scripts/verify_live_http.py
if ($LASTEXITCODE -ne 0) { throw 'Live HTTP verification failed.' }
Write-Host 'Live HTTP verification passed.' -ForegroundColor Green
Write-Host ''

# 4. Optional Scenario Evaluation (160 trials)
if ($IncludeScenarios) {
    Write-Host '[4/4] Running 160-Trial Roadmap Scenario Suite...' -ForegroundColor Yellow
    & $python experiments/run_scenario_evaluation.py --trials 20 --seed 20261021
    if ($LASTEXITCODE -ne 0) { throw 'Scenario evaluation failed.' }
    Write-Host 'Scenario evaluation passed.' -ForegroundColor Green
} else {
    Write-Host '[4/4] Scenario suite skipped (pass -IncludeScenarios to run all 160 trials).' -ForegroundColor Gray
}

Write-Host ''
Write-Host '====================================================' -ForegroundColor Cyan
Write-Host '  ALL CHECKS PASSED SUCCESSFULLY (PASS)             ' -ForegroundColor Green
Write-Host '====================================================' -ForegroundColor Cyan
