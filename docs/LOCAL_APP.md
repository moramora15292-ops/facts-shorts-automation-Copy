# Local AI Clipper (Windows first)

This repository now includes a pinned integration of [Chopify](https://github.com/mehbul/chopify), an MIT-licensed local video clipper. Its source is included as a Git submodule at `tools/chopify`; the exact upstream commit is pinned in this repository. See `tools/chopify/LICENSE` for the upstream notice.

## What this gives you now

- Local browser dashboard at `http://127.0.0.1:8765`.
- Local MP4, MOV, MKV, WebM, M4V and AVI input.
- Local speech transcription and heuristic/audio/visual clip discovery.
- Clip review, caption correction, caption styling, MP4/SRT export and resumable projects.
- No mandatory API key, subscription, cloud upload or watermark for the local pipeline.

This is an integration of an existing open-source engine, not a claim that every OpusClip feature has been implemented. In particular, its podcast split-screen uses adjustable fixed crop centers; it is not automatic diarization or guaranteed speaker tracking. Virality scores are editing suggestions, not view predictions.

## 8 GB / older Intel CPU profile

See [LOW_SPEC_PROFILE.md](LOW_SPEC_PROFILE.md). The installer now applies a small patch that defaults Studio to Whisper Tiny on CPU, 9:16, a maximum of five clips and 20–120 second candidates. It installs core dependencies without optional sherpa-onnx/Parakeet and caps common math-library threads in the launch scripts.

**Compatibility warning:** CTranslate2's prebuilt x86-64 CPU wheels require SSE4.1. A first-generation Intel Core Duo, or an older Core 2 Duo without SSE4.1, may not run this transcription stack at all. The installer checks for 64-bit Python and SSE4.1 and stops with an explanation rather than repeatedly retrying. See [CTranslate2 hardware support](https://opennmt.net/CTranslate2/hardware_support.html). The Intel graphics adapter is not used for CUDA acceleration.

Before processing a long podcast, run `.check_local_clipper_hardware.ps1` and confirm the exact CPU model. If the installer reports missing SSE4.1, send the exact model name; a separate whisper.cpp backend compiled for that CPU would be required. Do not promise this version will run on an unspecified Core Duo.

## Windows setup

Requirements:
- Windows 10/11, Git, Python 3.11 or 3.12.
- A full FFmpeg build with `ffmpeg`, `ffprobe`, H.264/libx264, AAC and libass available on PATH.
- Internet for the one-time source/dependency/model downloads.

1. Clone this repository with submodules:

   ```powershell
   git clone --branch product/local-first-clipper-research --recurse-submodules https://github.com/moramora15292-ops/facts-shorts-automation-Copy.git
   cd facts-shorts-automation-Copy
   ```

   If you already cloned it without submodules, run `git submodule update --init --depth 1`.

2. Install FFmpeg if needed (example: `winget install Gyan.FFmpeg`), then reopen PowerShell.
3. Run:

   ```powershell
   .\install_local_clipper.ps1
   .\start_local_clipper.ps1
   ```

4. Open `http://127.0.0.1:8765`. Add a local video file and select **Find clips**.

The installer creates a virtual environment inside `tools/chopify/.venv` and installs its Python requirements. The default Parakeet int8 speech model is downloaded on first processing (upstream documents approximately 480 MB). It is cached locally for later/offline use. You can select a smaller Whisper model or skip ASR for gameplay/action footage in the engine's settings/CLI.

## macOS / Linux

Install Git, Python 3.11/3.12 and a full FFmpeg build first, then run:

```bash
git clone --branch product/local-first-clipper-research --recurse-submodules https://github.com/moramora15292-ops/facts-shorts-automation-Copy.git
cd facts-shorts-automation-Copy
./install_local_clipper.sh
./start_local_clipper.sh
```

## Low-end PC expectations

- **4 GB RAM:** constrained mode only; close other apps, process one project at a time, use a small speech model or `--asr none` for non-speech footage. Do not run a local 7B/8B LLM.
- **8 GB RAM:** practical starting point for CPU-only transcription and rendering, but speed depends heavily on CPU, source resolution and duration.
- **16 GB RAM:** more headroom for larger models and concurrent operations.

No performance guarantee is made for every 4 GB machine. The first installation needs internet and free disk space; after code, dependencies and model weights are cached, local-file processing can run offline.

## Security and rights

- The dashboard must remain bound to loopback (`127.0.0.1`). Do not expose port 8765 to the LAN or public internet.
- Only process media you own or are authorized to download, edit and publish.
- The local app does not need the existing YouTube OAuth secrets. Publishing remains a separate, explicit workflow.
- Do not upload private media to public GitHub Releases or commit source videos.

## Updating the engine

The submodule is intentionally pinned for reproducibility. Review upstream changes, licenses and tests before changing the pin. Do not run an automatic `git pull` of the engine on every launch.

## Release smoke-test checklist

Before marking this integration ready for general users, complete these checks on a real Windows machine:

- [ ] Clone with submodules and verify the pinned revision.
- [ ] Run the PowerShell installer from a clean Python 3.11 installation.
- [ ] Confirm FFmpeg reports H.264/libx264, AAC and libass support.
- [ ] Start Studio and verify it listens only on 127.0.0.1:8765.
- [ ] Import a rights-cleared 10-minute sample MP4.
- [ ] Complete first-run model download and transcription.
- [ ] Review at least three candidate clips and correct a caption.
- [ ] Export MP4 and SRT; verify duration, aspect ratio, resolution and audio with ffprobe.
- [ ] Restart Studio and confirm the project can be resumed/reopened.
- [ ] Repeat with an 8 GB CPU-only profile and record peak RAM and elapsed time.

Do not describe the app as production-ready until this manual checklist and a longer podcast test have passed. GitHub CI validates source checkout and syntax only; it does not run an AI transcription/render benchmark.
