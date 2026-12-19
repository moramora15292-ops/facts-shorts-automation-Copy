# Installs the pinned local clipper with conservative defaults for older CPUs.
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$EngineDir = Join-Path $RepoRoot "tools/chopify"
$PatchFile = Join-Path $RepoRoot "patches/chopify-low-spec.patch"
$PinnedCommit = "9363aa42b447f098eb1be8fa46b80a3c9d8c7285"

function Fail($Message) {
    Write-Host "ERROR: $Message" -ForegroundColor Red
    exit 1
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Fail "Git is required." }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    Fail "FFmpeg and ffprobe are required. Install a full build (example: winget install Gyan.FFmpeg), then reopen PowerShell."
}

$PythonExe = $null
$PythonArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
    foreach ($Version in @("3.11", "3.12")) {
        $Check = & py "-$Version" --version 2>$null
        if ($LASTEXITCODE -eq 0 -and $Check -match "Python 3\.$($Version.Split('.')[1])\.") {
            $PythonExe = "py"; $PythonArgs = @("-$Version"); break
        }
    }
}
if (-not $PythonExe -and (Get-Command python -ErrorAction SilentlyContinue)) {
    $Check = & python --version 2>$null
    if ($LASTEXITCODE -eq 0 -and $Check -match "Python 3\.(11|12)\.") { $PythonExe = "python" }
}
if (-not $PythonExe) { Fail "Python 3.11 or 3.12 is required. A 32-bit first-generation Core Duo may not support this stack." }

if (Test-Path (Join-Path $RepoRoot ".git")) {
    Push-Location $RepoRoot
    try {
        & git submodule update --init --depth 1 -- tools/chopify
        if ($LASTEXITCODE -ne 0) { Fail "Could not initialize the pinned Chopify submodule." }
    } finally { Pop-Location }
} elseif (-not (Test-Path (Join-Path $EngineDir ".git"))) {
    New-Item -ItemType Directory -Force -Path (Split-Path $EngineDir) | Out-Null
    & git clone --filter=blob:none https://github.com/mehbul/chopify.git $EngineDir
    if ($LASTEXITCODE -ne 0) { Fail "Could not download Chopify." }
    & git -C $EngineDir fetch --depth 1 origin $PinnedCommit
    if ($LASTEXITCODE -ne 0) { Fail "Could not fetch the pinned revision." }
    & git -C $EngineDir checkout --detach $PinnedCommit
    if ($LASTEXITCODE -ne 0) { Fail "Could not check out the pinned revision." }
}
$Actual = (& git -C $EngineDir rev-parse HEAD).Trim()
if ($Actual -ne $PinnedCommit) { Fail "Engine revision mismatch. Expected $PinnedCommit, got $Actual" }

# Apply our small, auditable profile patch once. The upstream submodule remains pinned.
Push-Location $EngineDir
try {
    & git apply --reverse --check $PatchFile 2>$null
    if ($LASTEXITCODE -ne 0) {
        & git apply --check $PatchFile
        if ($LASTEXITCODE -ne 0) { Fail "Low-spec patch does not apply cleanly to the pinned engine." }
        & git apply $PatchFile
        if ($LASTEXITCODE -ne 0) { Fail "Could not apply the low-spec profile." }
    }
} finally { Pop-Location }

$VenvPython = Join-Path $EngineDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    & $PythonExe @PythonArgs -m venv (Join-Path $EngineDir ".venv")
    if ($LASTEXITCODE -ne 0) { Fail "Could not create the Python virtual environment." }
}
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { Fail "Could not update pip." }

# Deliberately omit optional sherpa-onnx/Parakeet to reduce installation size.
& $VenvPython -m pip install yt-dlp faster-whisper opencv-python numpy py-cpuinfo
if ($LASTEXITCODE -ne 0) { Fail "Core dependency installation failed." }

$Check = & $VenvPython -c "import struct,sys,cpuinfo; info=cpuinfo.get_cpu_info(); flags=set(info.get('flags') or []); print('CPU:',info.get('brand_raw','unknown')); print('Python bits:',struct.calcsize('P')*8); print('SSE4.1:', 'sse4_1' in flags); sys.exit(0 if struct.calcsize('P') == 8 and 'sse4_1' in flags else 3)"
if ($LASTEXITCODE -ne 0) {
    Fail "This faster-whisper build requires 64-bit x86 with SSE4.1. Your Core Duo may be too old. Send the exact CPU model from .\check_local_clipper_hardware.ps1 before proceeding; do not repeatedly reinstall."
}

Write-Host ""
Write-Host "Low-spec profile installed." -ForegroundColor Green
Write-Host "Studio defaults: Whisper Tiny, CPU, vertical 9:16, one serial job, maximum five clips."
Write-Host "The Tiny model downloads on first transcription and is cached for later offline use."
Write-Host "Run .\start_local_clipper.ps1"
