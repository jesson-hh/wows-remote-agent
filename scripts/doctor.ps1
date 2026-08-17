[CmdletBinding()]
param(
    [string]$ConfigPath = (Join-Path $env:ProgramData "WoWSRemoteAgent\config.json")
)

$ErrorActionPreference = "Continue"
$failures = 0

function Report([string]$Name, [bool]$Ok, [string]$Details) {
    if ($Ok) {
        Write-Host "[OK]   $Name - $Details" -ForegroundColor Green
    }
    else {
        Write-Host "[FAIL] $Name - $Details" -ForegroundColor Red
        $script:failures++
    }
}

$configExists = Test-Path -LiteralPath $ConfigPath
Report "Configuration" $configExists $ConfigPath
if (-not $configExists) { exit 1 }

try {
    $config = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json
    Report "Bearer token" ($config.auth.token.Length -ge 32) "length $($config.auth.token.Length)"
    Report "Game executable" (Test-Path -LiteralPath $config.game.executable -PathType Leaf) $config.game.executable
    foreach ($target in @("battle_type_button", "coop_mode", "confirm_mode", "battle_button")) {
        $present = $null -ne $config.targets.$target
        Report "Target $target" $present $(if ($present) { "$($config.targets.$target.x),$($config.targets.$target.y)" } else { "not calibrated" })
    }
}
catch {
    Report "Configuration parse" $false $_.Exception.Message
    exit 1
}

$task = Get-ScheduledTask -TaskName "WoWS Remote Agent" -ErrorAction SilentlyContinue
Report "Scheduled task" ($null -ne $task) $(if ($task) { $task.State } else { "not registered" })

try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:$($config.listen.port)/health" -TimeoutSec 5
    Report "Local health" ($health.status -eq "ok") "$($health.service) $($health.version)"
}
catch { Report "Local health" $false $_.Exception.Message }

$tailscale = Get-Command tailscale.exe -ErrorAction SilentlyContinue
if (-not $tailscale) {
    $path = Join-Path $env:ProgramFiles "Tailscale\tailscale.exe"
    if (Test-Path -LiteralPath $path) { $tailscale = Get-Item -LiteralPath $path }
}
Report "Tailscale executable" ($null -ne $tailscale) $(if ($tailscale) { $tailscale.FullName } else { "not found" })
if ($tailscale) {
    $exe = if ($tailscale.Source) { $tailscale.Source } else { $tailscale.FullName }
    try {
        $ip = (& $exe ip -4 2>$null | Select-Object -First 1).Trim()
        Report "Tailscale IPv4" ([bool]$ip) $ip
    }
    catch { Report "Tailscale IPv4" $false $_.Exception.Message }
}

if ($failures -gt 0) {
    Write-Host "$failures check(s) need attention."
    exit 1
}
Write-Host "All checks passed." -ForegroundColor Green
