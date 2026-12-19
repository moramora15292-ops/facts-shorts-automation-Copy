$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$EngineDir = Join-Path $RepoRoot "tools/chopify"
$Python = Join-Path $EngineDir ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { Write-Host "Run .\install_local_clipper.ps1 first." -ForegroundColor Yellow; exit 1 }
# Prevent nested math libraries from oversubscribing a two-core CPU.
$env:OMP_NUM_THREADS = "2"
$env:MKL_NUM_THREADS = "2"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_WAIT_POLICY = "PASSIVE"
Push-Location $EngineDir
try { & $Python dashboard.py --port 8765 } finally { Pop-Location }
