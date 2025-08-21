param([switch]$Quiet)
$ErrorActionPreference = "Stop"

ruff check src
python -m compileall -q src
if (Test-Path "tests") { pytest -q } else { Write-Output "No tests/"; }
python -m src.app.cli --help | Out-Null

$ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$entry = @{ timestamp=$ts; status="ok"; step="run_checks" } | ConvertTo-Json -Compress
Add-Content -Path "change_log.txt" -Value $entry
if (-not $Quiet) { Write-Output "Checks OK at $ts" }
