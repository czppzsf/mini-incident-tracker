[CmdletBinding()]
param([switch]$Install, [switch]$Ubuntu)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Run this script on Windows.' }

$wsl = [version]'0.0'
if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
    $out = & wsl.exe --version 2>$null
    if ($LASTEXITCODE -eq 0) {
        $match = [regex]::Match(($out -join [Environment]::NewLine).Replace([string][char]0, ''), '\d+\.\d+\.\d+(?:\.\d+)?')
        if ($match.Success) { $wsl = [version]$match.Value }
    }
}
Write-Host "WSL package version: $wsl (Docker Desktop requires 2.1.5 or later)"
if ($Install -and $wsl -lt [version]'2.1.5') {
    if ($wsl -eq [version]'0.0') { wsl.exe --install --no-distribution } else { wsl.exe --update }
    if ($LASTEXITCODE -notin @(0, 3010)) { throw 'WSL installation failed. Use an approved administrator PowerShell.' }
    Write-Host 'Restart Windows if prompted, then rerun this script with -Install.'
    return
}
if ($Install) {
    wsl.exe --set-default-version 2
    if ($LASTEXITCODE -ne 0) { throw 'Enable Virtual Machine Platform and restart before retrying.' }
    if ($Ubuntu) {
        $distros = ((& wsl.exe --list --quiet 2>$null) -join [Environment]::NewLine).Replace([string][char]0, '')
        if ($distros -notmatch '(?im)^\s*Ubuntu\s*$') {
            wsl.exe --install -d Ubuntu
            if ($LASTEXITCODE -ne 0) { throw 'Ubuntu installation failed.' }
        }
    }
}
$packages = [ordered]@{
    'Docker.DockerDesktop' = 'docker'
    'Git.Git' = 'git'
    'Cloudflare.cloudflared' = 'cloudflared'
    'GitHub.cli' = 'gh'
    'Python.Python.3.12' = 'py'
}
if ($Install -and -not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw 'Install or enable Microsoft App Installer through your approved software channel.'
}
foreach ($package in $packages.Keys) {
    $command = $packages[$package]
    $available = [bool](Get-Command $command -ErrorAction SilentlyContinue)
    if ($available -and $command -eq 'py') {
        & py -3.12 --version 2>$null
        $available = $LASTEXITCODE -eq 0
    }
    Write-Host "$command available: $available"
    if ($available -or -not $Install) { continue }
    winget list --id $package --exact --source winget | Out-Null
    if ($LASTEXITCODE -eq 0) { continue }
    winget install --id $package --exact --source winget --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -notin @(0, 3010)) { throw "Installation failed for $package. Use approved software or an approved host." }
}
if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker info --format 'Docker server OS: {{.OSType}} / Swarm: {{.Swarm.LocalNodeState}}'
    if ($LASTEXITCODE -ne 0) { Write-Host 'Open Docker Desktop and wait for Engine running.' }
}
if ($Install) { Write-Host 'Open a new PowerShell, start Docker Desktop and select Use the WSL 2 based engine.' }
