# IG Sentiment Trader — scheduled run wrapper
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Project paths
$repo   = 'C:\dev\IG\IG Sentiment Trader V2'
$py     = Join-Path $repo '.venv\Scripts\python.exe'
$logDir = Join-Path $repo 'data\logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

# Always run from repo root so 'src.app.cli' is importable
Set-Location $repo
$env:PYTHONPATH = $repo

# CLI ARGS — use an ARRAY (not one big string)
$args = @(
  '-m','src.app.cli','run-loop',
  '--interval','300',
  '--jitter','30',
  '--max-runs','1',
  '--stop-on-skip',
  '--epic','IX.D.SPTRD.IFS.IP',
  '--config','config\default.toml',
  '--json'
)

# Logging
$d   = Get-Date -Format 'yyyy-MM-dd'
$log = Join-Path $logDir ("run_loop_{0}.log" -f $d)
"$(Get-Date -Format 'HH:mm:ss') start" | Tee-Object -FilePath $log -Append | Out-Null

try {
  & $py @args 2>&1 | Tee-Object -FilePath $log -Append
  "$(Get-Date -Format 'HH:mm:ss') end ok" | Tee-Object -FilePath $log -Append | Out-Null
}
catch {
  "$(Get-Date -Format 'HH:mm:ss') ERROR: $($_.Exception.Message)" | Tee-Object -FilePath $log -Append | Out-Null
  exit 1
}
