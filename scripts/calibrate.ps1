[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern("^[a-z][a-z0-9_]{1,63}$")]
    [string]$Name,
    [string]$ConfigPath = (Join-Path $env:ProgramData "WoWSRemoteAgent\config.json"),
    [int]$CountdownSeconds = 5
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms

if (-not (Test-Path -LiteralPath $ConfigPath)) {
    throw "Configuration file not found: $ConfigPath"
}
if ($CountdownSeconds -lt 1 -or $CountdownSeconds -gt 30) {
    throw "CountdownSeconds must be between 1 and 30."
}

Write-Host "Move the mouse over target '$Name'. Do not click."
for ($remaining = $CountdownSeconds; $remaining -ge 1; $remaining--) {
    Write-Host "Capturing in $remaining..."
    Start-Sleep -Seconds 1
}

$position = [Windows.Forms.Cursor]::Position
$config = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json
if (-not $config.targets) {
    $config | Add-Member -NotePropertyName targets -NotePropertyValue ([PSCustomObject]@{}) -Force
}
$target = [PSCustomObject]@{ x = $position.X; y = $position.Y }
$config.targets | Add-Member -NotePropertyName $Name -NotePropertyValue $target -Force
$config | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $ConfigPath -Encoding UTF8

$task = Get-ScheduledTask -TaskName "WoWS Remote Agent" -ErrorAction SilentlyContinue
if ($task) {
    Stop-ScheduledTask -TaskName "WoWS Remote Agent" -ErrorAction SilentlyContinue
    Start-ScheduledTask -TaskName "WoWS Remote Agent"
}

Write-Host "Saved target '$Name' at ($($position.X), $($position.Y))." -ForegroundColor Green
