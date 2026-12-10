[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-z0-9][a-z0-9./:_-]*[a-z0-9]$')][string]$RegistryNamespace,
    [ValidatePattern('^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$')][string]$Tag = '1.0.0',
    [string]$AdvertiseAddr,
    [switch]$SkipPublish
)
$ErrorActionPreference = 'Stop'
$gitPath = (Get-Command git.exe).Source
$gitRoot = Split-Path (Split-Path $gitPath -Parent) -Parent
$bash = Join-Path $gitRoot 'bin\bash.exe'
if (-not (Test-Path $bash)) { throw 'Git Bash was not found. Use the Git for Windows installation.' }
$env:REGISTRY_NAMESPACE = $RegistryNamespace
$env:IMAGE_TAG = $Tag
$env:SKIP_PUBLISH = [int]$SkipPublish.IsPresent
$swarmArgs = @()
if ($AdvertiseAddr) { $swarmArgs += @('--advertise-addr', $AdvertiseAddr) }
Push-Location (Join-Path $PSScriptRoot '..')
try {
    & $bash ./scripts/deploy.sh @swarmArgs
    if ($LASTEXITCODE -ne 0) { throw 'Deployment failed. Read the Docker command output above.' }
} finally { Pop-Location }
