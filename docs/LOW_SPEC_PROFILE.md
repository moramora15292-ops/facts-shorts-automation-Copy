# Low-spec profile: 8 GB RAM and older Intel CPUs

This profile is deliberately conservative. It changes Studio's defaults to vertical 9:16 output, faster-whisper Tiny on CPU, one serial job, 20–120 second candidates and a maximum of five clips per run. It does not promise real-time processing.

## Important CPU compatibility gate

The description "Intel Core Duo" is not an exact model. The first-generation Intel Core Duo and some older Core 2 Duo processors are 32-bit and/or lack SSE4.1. Current prebuilt CTranslate2 wheels used by faster-whisper require x86-64 with SSE4.1. An Intel graphics label does not make this pipeline CUDA-capable; the supported CUDA path is NVIDIA. See the upstream [CTranslate2 hardware support](https://opennmt.net/CTranslate2/hardware_support.html).

The Windows installer checks 64-bit Python and the CPU's SSE4.1 flag before recommending the transcription path. If the check fails, do not keep reinstalling packages. The current Chopify integration is not compatible with that CPU configuration. A future fallback would need a separately integrated whisper.cpp build compiled for the machine's supported instruction set; it is not silently substituted today.

## Why these settings

- **Tiny multilingual Whisper, CPU, INT8:** smaller model and lower RAM pressure than medium/large. Accuracy may be lower, particularly with noisy audio, multiple speakers, or Arabic. Review and correct captions.
- **One job at a time:** avoid competing transcriptions and renders on a dual-core processor.
- **Maximum five candidates:** limits export work and disk churn. You can raise it after measuring.
- **120-second maximum:** keeps review and rendering manageable; change it in Studio if needed.
- **9:16 output:** targets Shorts/Reels/TikTok. Export resolution remains controlled by the engine; do not assume this profile guarantees 720p.
- **No Ollama/LLM or semantic embeddings:** they consume too much memory and CPU for this hardware.
- **FFmpeg's upstream veryfast preset:** retain it; slower presets will increase render time.

## Install and run

Use the normal installation guide, but make sure to clone the integration branch with submodules. The installer applies patches/chopify-low-spec.patch idempotently, installs the core packages without the optional Parakeet runtime, and configures CPU thread caps for the launcher.

Before downloading a long podcast, test with a local 3–5 minute rights-cleared file. Record the exact CPU model, RAM usage, transcription time and export time. If the CPU check passes but performance is too slow, try --asr none only for speech-sparse/gameplay sources; it is not recommended for podcast highlight discovery.

## Get the exact CPU model

Run this in PowerShell:

```powershell
Get-CimInstance Win32_Processor | Select-Object -ExpandProperty Name
[Environment]::Is64BitOperatingSystem
```

Send both outputs before attempting installation if the CPU is genuinely a first-generation Core Duo.