$ErrorActionPreference='Stop'
$PythonExe = if (Test-Path '.venv\Scripts\python.exe') { Resolve-Path '.venv\Scripts\python.exe' } elseif (Test-Path "$env:USERPROFILE\anaconda3\python.exe") { "$env:USERPROFILE\anaconda3\python.exe" } else { 'python' }
& $PythonExe -c "from workpulse.db import init_db,SessionLocal; from workpulse.demo import seed_demo; init_db(); s=SessionLocal(); seed_demo(s)"
$OllamaExe = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
if (Test-Path $OllamaExe) { & $OllamaExe list } else { Write-Warning 'Ollama executable not found. Detect AI will use deterministic local fallback.' }
& $PythonExe -m streamlit run app.py --server.address localhost --server.port 8501
