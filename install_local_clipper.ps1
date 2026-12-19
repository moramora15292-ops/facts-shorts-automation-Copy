# Installs the pinned, MIT-licensed Chopify local clipping engine.
# Run from the repository root in PowerShell. No secrets or cloud account are needed.
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$EngineDir = Join-Path $RepoRoot "tools/chopify"
$PinnedCommit = "9363aa42b447f098eb1be8fa46b80a3c9d8c7285"

function Fail($Message) {
    Write-Host "ERROR: $Message" -ForegroundColor Red
    exit 1
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Fail "Git is required. Install Git for Windows, reopen PowerShell, and retry."
}
$PythonExe = $null
$PythonArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
    foreach ($Version in @("3.11", "3.12")) {
        $Check = & py "-$Version" --version 2>$null
        if ($LASTEXITCODE -eq 0 -and $Check -match "Python 3\.$($Version.Split('.')[1])\.") {
            $PythonExe = "py"
            $PythonArgs = @("-$Version")
            break
        }
    }
}
if (-not $PythonExe -and (Get-Command python -ErrorAction SilentlyContinue)) {
    $Check = & python --version 2>$null
    if ($LASTEXITCODE -eq 0 -and $Check -match "Python 3\.(11|12)\.") {
        $PythonExe = "python"
    }
}
if (-not $PythonExe) {
    Fail "Python 3.11 or 3.12 is required. Install it from https://www.python.org/downloads/windows/"
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or
    -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    Fail "FFmpeg and ffprobe are required. Install a full FFmpeg build (for example: winget install Gyan.FFmpeg), then reopen PowerShell."
}

if (Test-Path (Join-Path $RepoRoot ".git")) {
    Push-Location $RepoRoot
    try {
        & git submodule update --init --depth 1 -- tools/chopify
        if ($LASTEXITCODE -ne 0) { Fail "Could not initialize the pinned Chopify submodule." }
    } finally { Pop-Location }
} elseif (-not (Test-Path (Join-Path $EngineDir ".git"))) {
    # GitHub ZIP downloads omit submodule contents; fetch the exact audited commit.
    New-Item -ItemType Directory -Force -Path (Split-Path $EngineDir) | Out-Null
    & git clone --filter=blob:none https://github.com/mehbul/chopify.git $EngineDir
    if ($LASTEXITCODE -ne 0) { Fail "Could not download the open-source clipping engine." }
    & git -C $EngineDir fetch --depth 1 origin $PinnedCommit
    if ($LASTEXITCODE -ne 0) { Fail "Could not fetch the pinned engine revision." }
    & git -C $EngineDir checkout --detach $PinnedCommit
    if ($LASTEXITCODE -ne 0) { Fail "Could not check out the pinned engine revision." }
}
$Actual = (& git -C $EngineDir rev-parse HEAD).Trim()
if ($Actual -ne $PinnedCommit) {
    & git -C $EngineDir fetch --depth 1 origin $PinnedCommit
    & git -C $EngineDir checkout --detach $PinnedCommit
    $Actual = (& git -C $EngineDir rev-parse HEAD).Trim()
}
if ($Actual -ne $PinnedCommit) { Fail "Engine revision mismatch. Expected $PinnedCommit, got $Actual" }

$VenvPython = Join-Path $EngineDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    & $PythonExe @PythonArgs -m venv (Join-Path $EngineDir ".venv")
    if ($LASTEXITCODE -ne 0) { Fail "Could not create the Python virtual environment." }
}
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { Fail "Could not update pip." }
& $VenvPython -m pip install -r (Join-Path $EngineDir "requirements.txt")
if ($LASTEXITCODE -ne 0) { Fail "Dependency installation failed. See the pip error above." }

Write-Host ""
Write-Host "Installation complete." -ForegroundColor Green
Write-Host "The speech model downloads on first processing (about 480 MB for the default Parakeet int8 model)."
Write-Host "Run .\start_local_clipper.ps1 to open the local dashboard."
