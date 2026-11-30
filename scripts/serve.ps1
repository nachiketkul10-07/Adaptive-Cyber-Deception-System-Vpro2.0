param(
    [string]$DemoRoot = "$PSScriptRoot\..\.adcs-local\guided-demo-20261020"
)

$demoRoot = [System.IO.Path]::GetFullPath($DemoRoot)
$projectRoot = [System.IO.Path]::GetFullPath("$PSScriptRoot\..")
$pythonPath = "$projectRoot\.venv-adcs-audit\Scripts\python.exe"
$frontendPath = "$projectRoot\frontend"
$nodePath = "C:\Users\Lenovo\AppData\Roaming\Antigravity\bin\agy-node.cmd"
$vitePath = "$frontendPath\node_modules\vite\bin\vite.js"

$keyPath = "$demoRoot\adcs-demo.key"
$key = (Get-Content $keyPath -Raw).Trim()

$env:ADCS_DB_PATH = "$demoRoot\adcs-demo.db"
$env:ADCS_ORIGINALS_PATH = "$demoRoot\originals"
$env:ADCS_SECRET_KEY = $key
$env:ADCS_ENV = 'development'
$env:ADCS_COOKIE_SECURE = 'false'
$env:ADCS_REQUIRE_MFA_ADMIN = 'true'
$env:ADCS_ALLOWED_ORIGINS = 'http://127.0.0.1:5173,http://localhost:5173'

# Start frontend in background process within this session
$fe = Start-Process -PassThru -FilePath $nodePath -ArgumentList @($vitePath, '--host', '127.0.0.1', '--port', '5173', '--strictPort') -WorkingDirectory $frontendPath

Write-Host "ADCS Frontend running on http://127.0.0.1:5173 (PID: $($fe.Id))"
Write-Host "ADCS API running on http://127.0.0.1:8000..."

try {
    # Keep uvicorn in the foreground to keep the daemon alive
    & $pythonPath -m uvicorn adcs.api.main:app --host 127.0.0.1 --port 8000
} finally {
    if ($fe -and -not $fe.HasExited) {
        Stop-Process -Id $fe.Id -Force -ErrorAction SilentlyContinue
    }
}
