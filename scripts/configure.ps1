[CmdletBinding()]
param(
    [string]$ConfigPath = (Join-Path $env:ProgramData "WoWSRemoteAgent\config.json"),
    [string]$GamePath = "",
    [Nullable[bool]]$AllowDirectActions = $null
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $ConfigPath)) {
    throw "Configuration file not found: $ConfigPath"
}

$config = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json
if ($GamePath) {
    $resolved = (Resolve-Path -LiteralPath $GamePath).Path
    if (-not (Test-Path -LiteralPath $resolved -PathType Leaf)) {
        throw "GamePath must be an executable file."
    }
    $config.game.executable = $resolved
}
if ($null -ne $AllowDirectActions) {
    $config.safety.allow_direct_actions = [bool]$AllowDirectActions
}

$config | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $ConfigPath -Encoding UTF8
$task = Get-ScheduledTask -TaskName "WoWS Remote Agent" -ErrorAction SilentlyContinue
if ($task) {
    Stop-ScheduledTask -TaskName "WoWS Remote Agent" -ErrorAction SilentlyContinue
    Start-ScheduledTask -TaskName "WoWS Remote Agent"
}
Write-Host "Configuration updated. Direct actions: $($config.safety.allow_direct_actions)" -ForegroundColor Green
