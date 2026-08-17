[CmdletBinding()]
param(
    [string]$Repository = "jesson-hh/wows-remote-agent",
    [string]$Ref = "v0.1.0",
    [string]$GamePath = "",
    [int]$Port = 8765,
    [switch]$SkipTailscale,
    [switch]$NoAutostart
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$temporaryRoot = Join-Path ([IO.Path]::GetTempPath()) ("wows-agent-" + [Guid]::NewGuid())
$zipPath = Join-Path $temporaryRoot "source.zip"
$extractPath = Join-Path $temporaryRoot "source"

try {
    New-Item -ItemType Directory -Path $temporaryRoot -Force | Out-Null
    $archiveUrl = "https://github.com/$Repository/archive/refs/heads/$Ref.zip"
    Write-Host "Downloading $archiveUrl"
    Invoke-WebRequest -UseBasicParsing -Uri $archiveUrl -OutFile $zipPath
    Expand-Archive -LiteralPath $zipPath -DestinationPath $extractPath -Force

    $installScript = Get-ChildItem -LiteralPath $extractPath -Filter "install.ps1" -File -Recurse |
        Where-Object { $_.Directory.Name -eq "scripts" } |
        Select-Object -First 1
    if (-not $installScript) {
        throw "The downloaded archive does not contain scripts/install.ps1"
    }

    $arguments = @{
        SourceRoot = $installScript.Directory.Parent.FullName
        GamePath = $GamePath
        Port = $Port
        SkipTailscale = $SkipTailscale
        NoAutostart = $NoAutostart
    }
    & $installScript.FullName @arguments
}
finally {
    if (Test-Path -LiteralPath $temporaryRoot) {
        Remove-Item -LiteralPath $temporaryRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
