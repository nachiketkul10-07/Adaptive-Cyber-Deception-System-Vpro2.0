param(
    [string]$WatchFolder = "$PSScriptRoot\..\Decoy_Canary_Vault"
)

$resolvedPath = [System.IO.Path]::GetFullPath($WatchFolder)
if (-not (Test-Path $resolvedPath)) {
    New-Item -ItemType Directory -Path $resolvedPath -Force | Out-Null
}

Write-Host "====================================================" -ForegroundColor Cyan
Write-Host "   ADCS File Explorer Honeytoken Folder Watcher     " -ForegroundColor Cyan
Write-Host "====================================================" -ForegroundColor Cyan
Write-Host "Watching folder: $resolvedPath" -ForegroundColor Yellow
Write-Host "Any file opened, double-clicked, or read in File Explorer"
Write-Host "will instantly fire a security alert to the ADCS portal!" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop.`n"

$watcher = New-Object System.IO.FileSystemWatcher
$watcher.Path = $resolvedPath
$watcher.IncludeSubdirectories = $false
$watcher.EnableRaisingEvents = $true
$watcher.NotifyFilter = [System.IO.NotifyFilters]::LastAccess -bor [System.IO.NotifyFilters]::FileName -bor [System.IO.NotifyFilters]::LastWrite

$action = {
    $path = $Event.SourceEventArgs.FullPath
    $name = $Event.SourceEventArgs.Name
    $changeType = $Event.SourceEventArgs.ChangeType

    if ($name -match '\.(tmp|lock|swp)$') { return }

    Write-Host "[!] File Explorer Access Detected: $name ($changeType)" -ForegroundColor Red
    try {
        $encodedName = [System.Uri]::EscapeDataString($name)
        $url = "http://127.0.0.1:8000/canary/trigger?filename=$encodedName&source=File+Explorer+Double-Click&username=workstation_insider"
        $res = Invoke-RestMethod -Uri $url -TimeoutSec 3 -UseBasicParsing
        Write-Host "    -> Alert recorded in ADCS Portal! Alert ID: $($res.alert_id) | Trace ID: $($res.trace_id)" -ForegroundColor Green
    } catch {
        Write-Host "    -> Could not contact ADCS API on http://127.0.0.1:8000" -ForegroundColor DarkGray
    }
}

Register-ObjectEvent $watcher 'Changed' -Action $action | Out-Null

try {
    while ($true) {
        Start-Sleep -Seconds 1
    }
} finally {
    $watcher.EnableRaisingEvents = $false
    $watcher.Dispose()
    Get-EventSubscriber | Where-Object { $_.SourceIdentifier -like "*FileSystemWatcher*" } | Unregister-Event
    Write-Host "`nFolder watcher stopped." -ForegroundColor Yellow
}
