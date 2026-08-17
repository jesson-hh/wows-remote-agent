[CmdletBinding()]
param(
    [string]$AgentIP = "",
    [int]$Port = 8765,
    [string]$ConnectionFile = "",
    [string]$ServerName = "wows-remote-agent"
)

$ErrorActionPreference = "Stop"

$token = ""
if ($ConnectionFile) {
    $connection = Get-Content -LiteralPath $ConnectionFile -Raw | ConvertFrom-Json
    $token = $connection.bearer_token
    if (-not $AgentIP -and $connection.mcp_url -match '^http://([^:/]+)') {
        $AgentIP = $Matches[1]
    }
}
if (-not $AgentIP) {
    $AgentIP = Read-Host "Tailscale IPv4 address of the gaming PC"
}
if (-not $token) {
    $secureToken = Read-Host "Bearer token from connection.json" -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureToken)
    try { $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
}
if ($token.Length -lt 32) { throw "The bearer token is too short." }
$parsedIp = $null
$isIp = [Net.IPAddress]::TryParse($AgentIP, [ref]$parsedIp)
if (-not $isIp -or $parsedIp.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) {
    throw "AgentIP must be the Tailscale IPv4 address of the gaming PC."
}

$codex = Get-Command codex.exe -ErrorAction SilentlyContinue
if (-not $codex) { $codex = Get-Command codex -ErrorAction SilentlyContinue }
if (-not $codex) { throw "Codex CLI is not installed or is not on PATH." }

$environmentName = "WOWS_REMOTE_AGENT_TOKEN"
[Environment]::SetEnvironmentVariable($environmentName, $token, "User")
$env:WOWS_REMOTE_AGENT_TOKEN = $token

& $codex.Source mcp remove $ServerName 2>$null | Out-Null
$url = "http://${AgentIP}:$Port/mcp"
& $codex.Source mcp add $ServerName --url $url --bearer-token-env-var $environmentName
if ($LASTEXITCODE -ne 0) { throw "Codex could not add the MCP server." }

Write-Host "Codex MCP server configured: $url" -ForegroundColor Green
Write-Host "Restart the ChatGPT/Codex desktop app, then type /mcp to verify the connection."
