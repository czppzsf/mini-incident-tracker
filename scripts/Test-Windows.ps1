[CmdletBinding()]
param([string]$PublicUrl, [string]$NetworkLabel = 'Host browser via public HTTPS')
$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot -Parent
$venv = Join-Path $project 'test-runs\venv'
$python = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $python)) {
    py -3.12 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Unable to create the Python test environment.' }
}
& $python -m pip install -r (Join-Path $project 'tests\requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Unable to install browser test dependencies.' }
& $python -m playwright install chromium
if ($LASTEXITCODE -ne 0) { throw 'Unable to install Chromium.' }
$evidence = Join-Path $project 'test-runs\latest'
$report = Join-Path $project 'test-runs\Mini_Incident_Tracker_Report.pdf'
$testArgs = @((Join-Path $project 'tests\verify.py'), '--output', $evidence)
if ($PublicUrl) { $testArgs += @('--public-url', $PublicUrl, '--network-label', $NetworkLabel) }
& $python @testArgs
$testResult = $LASTEXITCODE
& $python (Join-Path $project 'docs\make_report.py') --evidence $evidence --output $report
if ($LASTEXITCODE -ne 0) { throw 'Report generation failed.' }
if ($testResult -ne 0) { throw 'At least one test failed. Review test-runs\latest\summary.json.' }
