[CmdletBinding(SupportsShouldProcess)]
param([switch]$KeepConfig)

$ErrorActionPreference = "Stop"
$InstallRoot = Join-Path $env:ProgramData "WoWSRemoteAgent"
$resolvedProgramData = (Resolve-Path -LiteralPath $env:ProgramData).Path.TrimEnd('\')
$expectedRoot = Join-Path $resolvedProgramData "WoWSRemoteAgent"

Unregister-ScheduledTask -TaskName "WoWS Remote Agent" -Confirm:$false -ErrorAction SilentlyContinue
Remove-NetFirewallRule -DisplayName "WoWS Remote Agent (Tailscale only)" -ErrorAction SilentlyContinue

if ($KeepConfig) {
    foreach ($path in @(".venv", "source", "scripts")) {
        $target = Join-Path $InstallRoot $path
        if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
    }
    Write-Host "Agent removed; configuration and logs were kept at $InstallRoot"
}
elseif (Test-Path -LiteralPath $InstallRoot) {
    $resolvedInstallRoot = (Resolve-Path -LiteralPath $InstallRoot).Path.TrimEnd('\')
    if ($resolvedInstallRoot -ne $expectedRoot -or -not $resolvedInstallRoot.StartsWith($resolvedProgramData + '\')) {
        throw "Refusing to remove unexpected path: $resolvedInstallRoot"
    }
    Remove-Item -LiteralPath $resolvedInstallRoot -Recurse -Force
    Write-Host "Agent, configuration, and logs removed from $resolvedInstallRoot"
}
