$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$EngineDir = Join-Path $RepoRoot "tools/chopify"
$Python = Join-Path $EngineDir ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Host "The local clipper is not installed. Run .\install_local_clipper.ps1 first." -ForegroundColor Yellow
    exit 1
}
if (-not (Test-Path (Join-Path $EngineDir "dashboard.py"))) {
    Write-Host "The clipping engine is missing. Run .\install_local_clipper.ps1 again." -ForegroundColor Red
    exit 1
}
Start-Process "http://127.0.0.1:8765"
Push-Location $EngineDir
try {
    & $Python dashboard.py --host 127.0.0.1 --port 8765
} finally {
    Pop-Location
}
