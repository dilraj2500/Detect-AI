param([switch]$SkipInstall)
$ErrorActionPreference='Stop'
# Prefer Python 3.11/3.12: scientific/local-AI wheels are broadly available there.
$PythonCmd = if (Get-Command py -ErrorAction SilentlyContinue) { 'py -3.11' } else { 'python' }
if (-not (Test-Path '.venv')) { Invoke-Expression "$PythonCmd -m venv .venv" }
& .\.venv\Scripts\Activate.ps1
if (-not $SkipInstall) { python -m pip install --upgrade pip; python -m pip install -r requirements.txt }
Copy-Item .env.example .env -ErrorAction SilentlyContinue
python -c "from workpulse.db import init_db; init_db(); print('Detect AI initialized')"
Write-Host "Run .\run_windows.ps1 then open http://localhost:8501"
