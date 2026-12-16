# Thin wrapper.
#
# All launcher logic lives in scripts/launch.py (single implementation).
# This file only locates an interpreter able to run it.
#
# Usage:
#   .\start.ps1
#   .\start.ps1 -BackendOnly
#   .\start.ps1 -Stop
#   .\start.ps1 -DataDir D:\mkapp-dev

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

$Candidates = @(
  (Join-Path $Root ".venv\Scripts\python.exe"),
  $env:MKAPP_PYTHON,
  ("C", "D", "E", "F" | ForEach-Object { "$($_):\miniconda\python.exe" }),
  (Get-Command python -ErrorAction SilentlyContinue | Select-Object -First 1).Source
) | Where-Object { $_ -and (Test-Path $_) }

if (-not $Candidates) {
  Write-Host "[error] Python 3.11+ not found. Set MKAPP_PYTHON to a python.exe path."
  exit 1
}

& $Candidates[0] (Join-Path $Root "scripts\launch.py") @args
exit $LASTEXITCODE
