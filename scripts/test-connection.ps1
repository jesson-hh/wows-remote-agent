[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$AgentIP,
    [int]$Port = 8765,
    [string]$Token = ""
)

$ErrorActionPreference = "Stop"
if (-not $Token) {
    $secureToken = Read-Host "Bearer token" -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureToken)
    try { $Token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
}

$health = Invoke-RestMethod -Uri "http://${AgentIP}:$Port/health" -TimeoutSec 10
Write-Host "Health: $($health.status)"
$headers = @{ Authorization = "Bearer $Token" }
$status = Invoke-RestMethod -Uri "http://${AgentIP}:$Port/v1/status" -Headers $headers -TimeoutSec 10
$status | ConvertTo-Json -Depth 5
