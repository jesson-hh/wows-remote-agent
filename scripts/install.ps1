[CmdletBinding()]
param(
    [string]$SourceRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$GamePath = "",
    [int]$Port = 8765,
    [switch]$SkipTailscale,
    [switch]$NoAutostart
)

$ErrorActionPreference = "Stop"
$TaskName = "WoWS Remote Agent"
$FirewallName = "WoWS Remote Agent (Tailscale only)"
$InstallRoot = Join-Path $env:ProgramData "WoWSRemoteAgent"
$SourceDestination = Join-Path $InstallRoot "source"
$VenvPath = Join-Path $InstallRoot ".venv"
$ConfigPath = Join-Path $InstallRoot "config.json"

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Resolve-Python {
    $candidates = @()
    foreach ($name in @("python.exe", "python3.exe")) {
        $command = Get-Command $name -ErrorAction SilentlyContinue
        if ($command) { $candidates += $command.Source }
    }
    $candidates += @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
        (Join-Path $env:ProgramFiles "Python313\python.exe"),
        (Join-Path $env:ProgramFiles "Python312\python.exe")
    )

    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        if (-not (Test-Path -LiteralPath $candidate)) { continue }
        try {
            $versionText = & $candidate -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            $parts = $versionText -split "\."
            if ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 11) {
                return $candidate
            }
        }
        catch { continue }
    }
    return $null
}

function New-AgentToken {
    $bytes = New-Object byte[] 48
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $random.GetBytes($bytes) } finally { $random.Dispose() }
    return [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
}

if (-not (Test-IsAdministrator)) {
    throw "Run PowerShell as Administrator, then run this installer again."
}
if ($Port -lt 1024 -or $Port -gt 65535) {
    throw "Port must be between 1024 and 65535."
}
if (-not (Test-Path -LiteralPath (Join-Path $SourceRoot "pyproject.toml"))) {
    throw "SourceRoot is not a WoWS Remote Agent checkout: $SourceRoot"
}

Write-Host "[1/7] Preparing installation directory"
New-Item -ItemType Directory -Path $SourceDestination -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $InstallRoot "logs") -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $SourceRoot "pyproject.toml") -Destination $SourceDestination -Force
Copy-Item -LiteralPath (Join-Path $SourceRoot "README.md") -Destination $SourceDestination -Force
Copy-Item -LiteralPath (Join-Path $SourceRoot "LICENSE") -Destination $SourceDestination -Force
Copy-Item -LiteralPath (Join-Path $SourceRoot "src") -Destination $SourceDestination -Recurse -Force
Copy-Item -LiteralPath (Join-Path $SourceRoot "scripts") -Destination $InstallRoot -Recurse -Force

Write-Host "[2/7] Locating Python 3.11+"
$python = Resolve-Python
if (-not $python) {
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if (-not $winget) {
        throw "Python 3.11+ is missing and winget is unavailable. Install Python 3.12, then retry."
    }
    Write-Host "Installing Python 3.12 with winget"
    & $winget.Source install --exact --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "winget could not install Python 3.12" }
    $python = Resolve-Python
    if (-not $python) { throw "Python was installed but could not be located. Open a new terminal and retry." }
}

Write-Host "[3/7] Creating isolated Python environment"
if (-not (Test-Path -LiteralPath (Join-Path $VenvPath "Scripts\python.exe"))) {
    & $python -m venv $VenvPath
}
$agentPython = Join-Path $VenvPath "Scripts\python.exe"
& $agentPython -m pip install --disable-pip-version-check --upgrade pip
& $agentPython -m pip install --disable-pip-version-check --upgrade $SourceDestination

Write-Host "[4/7] Writing constrained configuration"
if (Test-Path -LiteralPath $ConfigPath) {
    $config = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json
    $config.listen.port = $Port
    if ($GamePath) { $config.game.executable = $GamePath }
}
else {
    if (-not $GamePath) {
        $GamePath = Read-Host "World of Warships executable path (leave blank to configure later)"
    }
    $config = [ordered]@{
        listen = [ordered]@{ host = "0.0.0.0"; port = $Port }
        auth = [ordered]@{ token = (New-AgentToken) }
        game = [ordered]@{
            executable = $GamePath
            arguments = @()
            process_names = @("WorldOfWarships64.exe", "WorldOfWarships.exe")
            window_title_contains = @("World of Warships", "战舰世界")
        }
        safety = [ordered]@{
            allow_direct_actions = $false
            max_workflow_steps = 30
            max_wait_ms = 15000
            max_workflow_seconds = 120
        }
        targets = [ordered]@{}
        workflows = [ordered]@{
            open_game = [ordered]@{
                description = "启动游戏，等待游戏窗口出现并聚焦"
                requires_confirmation = $false
                steps = @(
                    [ordered]@{ action = "launch" },
                    [ordered]@{ action = "wait_for_game"; ms = 90000 }
                )
            }
            enter_coop = [ordered]@{
                description = "使用本机校准的位置选择合作模式"
                requires_confirmation = $false
                steps = @(
                    [ordered]@{ action = "focus" },
                    [ordered]@{ action = "click"; target = "battle_type_button" },
                    [ordered]@{ action = "wait"; ms = 1000 },
                    [ordered]@{ action = "click"; target = "coop_mode" },
                    [ordered]@{ action = "wait"; ms = 500 },
                    [ordered]@{ action = "click"; target = "confirm_mode" }
                )
            }
            start_battle = [ordered]@{
                description = "点击开始战斗；必须在用户当次明确确认后执行"
                requires_confirmation = $true
                steps = @(
                    [ordered]@{ action = "focus" },
                    [ordered]@{ action = "click"; target = "battle_button" }
                )
            }
        }
        audit_log = (Join-Path $InstallRoot "logs\audit.jsonl")
    }
}
$config | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $ConfigPath -Encoding UTF8

$currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
& icacls.exe $ConfigPath /inheritance:r /grant:r "*S-1-5-18:F" "*S-1-5-32-544:F" "*${currentSid}:F" | Out-Null

Write-Host "[5/7] Registering the interactive logon task"
if (-not $NoAutostart) {
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $action = New-ScheduledTaskAction -Execute $agentPython -Argument "-m wows_remote_agent --config `"$ConfigPath`"" -WorkingDirectory $InstallRoot
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $currentUser
    $principal = New-ScheduledTaskPrincipal -UserId $currentUser -LogonType Interactive -RunLevel Highest
    $taskSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Days 3650) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $taskSettings -Force | Out-Null
}

Write-Host "[6/7] Limiting Windows Firewall access to the Tailscale address range"
$existingRule = Get-NetFirewallRule -DisplayName $FirewallName -ErrorAction SilentlyContinue
if ($existingRule) {
    Remove-NetFirewallRule -DisplayName $FirewallName
}
New-NetFirewallRule -DisplayName $FirewallName -Direction Inbound -Action Allow -Protocol TCP -LocalPort $Port -RemoteAddress "100.64.0.0/10" -Profile Any | Out-Null

Write-Host "[7/7] Checking Tailscale"
$tailscaleCommand = Get-Command tailscale.exe -ErrorAction SilentlyContinue
$tailscaleExe = if ($tailscaleCommand) { $tailscaleCommand.Source } else { "" }
if (-not $tailscaleExe -and -not $SkipTailscale) {
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if (-not $winget) { throw "Tailscale is missing and winget is unavailable." }
    & $winget.Source install --exact --id Tailscale.Tailscale --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "winget could not install Tailscale" }
    $tailscalePath = Join-Path $env:ProgramFiles "Tailscale\tailscale.exe"
    if (Test-Path -LiteralPath $tailscalePath) { $tailscaleExe = $tailscalePath }
}

$tailscaleIp = ""
if ($tailscaleExe) {
    try { $tailscaleIp = (& $tailscaleExe ip -4 2>$null | Select-Object -First 1).Trim() } catch {}
    if (-not $tailscaleIp -and -not $SkipTailscale) {
        Write-Host "Tailscale is installed but not logged in. The following command will start sign-in."
        & $tailscaleExe up
        try { $tailscaleIp = (& $tailscaleExe ip -4 2>$null | Select-Object -First 1).Trim() } catch {}
    }
}

if (-not $NoAutostart) {
    Start-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 2
}

$endpointHost = if ($tailscaleIp) { $tailscaleIp } else { "TAILSCALE_IP" }
$connection = [ordered]@{
    mcp_url = "http://${endpointHost}:$Port/mcp"
    health_url = "http://${endpointHost}:$Port/health"
    bearer_token = $config.auth.token
    emergency_stop = "Ctrl+Alt+F12"
}
$connectionPath = Join-Path $InstallRoot "connection.json"
$connection | ConvertTo-Json | Set-Content -LiteralPath $connectionPath -Encoding UTF8
& icacls.exe $connectionPath /inheritance:r /grant:r "*S-1-5-18:F" "*S-1-5-32-544:F" "*${currentSid}:F" | Out-Null

Write-Host ""
Write-Host "Installation complete." -ForegroundColor Green
Write-Host "MCP URL: $($connection.mcp_url)"
Write-Host "Connection file: $connectionPath"
Write-Host "Calibrate menu targets next:"
Write-Host "  & '$InstallRoot\scripts\calibrate.ps1' -Name battle_type_button"
Write-Host "  & '$InstallRoot\scripts\calibrate.ps1' -Name coop_mode"
Write-Host "  & '$InstallRoot\scripts\calibrate.ps1' -Name confirm_mode"
Write-Host "  & '$InstallRoot\scripts\calibrate.ps1' -Name battle_button"
Write-Host "Run doctor: & '$InstallRoot\scripts\doctor.ps1'"
