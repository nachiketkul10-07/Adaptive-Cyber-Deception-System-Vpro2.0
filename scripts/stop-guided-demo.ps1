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
$manifestPath = Join-Path $demoRoot 'server-processes.json'
if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
    Write-Host 'No guided-demo process manifest exists; no process was stopped.'
    exit 0
}

$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
$remaining = @()
foreach ($name in @('frontend', 'api')) {
    $entry = $manifest.$name
    try {
        $process = Get-Process -Id ([int]$entry.id) -ErrorAction Stop
        $expectedStart = [long]$entry.startUtcTicks
        $actualStart = $process.StartTime.ToUniversalTime().Ticks
        $actualPath = $process.Path
        if ($actualStart -ne $expectedStart -or $actualPath -ne $entry.image) {
            Write-Warning "Process identity changed for $name; leaving PID $($entry.id) untouched."
            $remaining += $name
            continue
        }
        Stop-Process -Id $process.Id -Force
        Write-Host "Stopped guided-demo $name process (PID $($process.Id))."
    } catch [Microsoft.PowerShell.Commands.ProcessCommandException] {
        Write-Host "Guided-demo $name process is already stopped."
    } catch {
        if (Get-Process -Id ([int]$entry.id) -ErrorAction SilentlyContinue) {
            Write-Warning "Could not verify or stop guided-demo $name process: $($_.Exception.Message)"
            $remaining += $name
        } else {
            Write-Host "Guided-demo $name process is already stopped."
        }
    }
}
if ($remaining.Count -eq 0) {
    Remove-Item -LiteralPath $manifestPath -Force
} else {
    Write-Warning 'Some process identities did not match; the manifest was kept for review.'
}
