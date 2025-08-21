param(
  [Parameter(Mandatory=$true)] [string]$Name,                              # e.g. IGSTV2_RunLoop
  [Parameter(Mandatory=$true)] [string]$PythonExe,                         # e.g. .venv\Scripts\python.exe
  [Parameter(Mandatory=$true)] [string]$RepoRoot,                          # e.g. $PWD
  [string]$ConfigPath = "config\default.toml",
  [int]$IntervalSec = 300,            # 5 minutes
  [int]$JitterSec = 30,
  [int]$MaxIters = 1,                  # safety: one iteration per trigger
  [switch]$Replace
)

$ErrorActionPreference = "Stop"

# Resolve paths
$RepoRoot = (Resolve-Path $RepoRoot).Path
$PythonExe = (Resolve-Path (Join-Path $RepoRoot $PythonExe)).Path

if (-not (Test-Path $PythonExe)) { throw "PythonExe not found: $PythonExe" }
if (-not (Test-Path $RepoRoot))  { throw "RepoRoot not found: $RepoRoot" }

# Task command
$Arguments = @(
  "-m", "src.app.cli",
  "run-loop",
  "--interval", $IntervalSec,
  "--jitter", $JitterSec,
  "--max-iterations", $MaxIters,
  "--stop-on-no-trade",
  "--config", $ConfigPath
) -join " "

# Use a tiny launcher to set working directory correctly
$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument $Arguments -WorkingDirectory $RepoRoot

# Trigger: starts now, repeats every $IntervalSec
$repeat = New-TimeSpan -Seconds $IntervalSec
# Long duration (approx 10 years)
$duration = New-TimeSpan -Days 3650
$Trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval $repeat -RepetitionDuration $duration

# Run under current user, only when logged on (no password prompt)
$Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType InteractiveToken -RunLevel LeastPrivilege

$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable `
  -AllowStartIfOnBatteries `
  -DisallowStartIfOnBatteries:$false `
  -MultipleInstances IgnoreNew `
  -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)

$Task = New-ScheduledTask -Action $Action -Trigger $Trigger -Principal $Principal -Settings $Settings

if ($Replace) {
  try { Unregister-ScheduledTask -TaskName $Name -Confirm:$false -ErrorAction SilentlyContinue } catch {}
}

Register-ScheduledTask -TaskName $Name -InputObject $Task | Out-Null

Write-Host "Installed task '$Name'."
Write-Host "Command: $PythonExe $Arguments"
Write-Host "WorkingDirectory: $RepoRoot"
Write-Host "Interval: $IntervalSec s  Jitter: $JitterSec s"
