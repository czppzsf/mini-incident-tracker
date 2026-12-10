$ErrorActionPreference = 'Stop'
$null = Invoke-WebRequest -UseBasicParsing -Uri 'http://localhost:8080/' -TimeoutSec 10
Write-Host 'Keep this window open during the demo. To close the public URL afterward, press Ctrl+C.'
cloudflared tunnel --url http://localhost:8080
if ($LASTEXITCODE -ne 0) { throw 'The tunnel stopped with an error. Read the output above.' }
