# Research and Architecture Audit: Local-First AI Video Clipper

**Research snapshot:** 19 December 2026  
**Repository audited:** `moramora15292-ops/facts-shorts-automation-Copy`  
**Working base:** `performance/fast-podcast-pipeline` at `a651dad16bc334c8076b80f1d9ec17ce4939145d`  
**Purpose:** evidence-based plan for turning the existing automation into a free-to-use, local-first OpusClip competitor.

> Pricing, free-plan allowances, model versions and hosted product features change frequently. Treat commercial plan details below as a dated snapshot, not a guarantee.

## 1. Executive decision

**Do not build a cloud-only clipper and do not rewrite a complete editing engine from scratch.**

The best fit is a **local-first desktop application with a localhost browser UI**, with a static public website for documentation/downloads and an optional self-hosted remote mode. Use the existing repository's source handling, quality checks, YouTube OAuth publishing and automation as reusable modules. Evaluate **Chopify as the strongest low-resource product foundation** and **ShortsFlow as an optional higher-end editing/reframing engine**. Keep a replaceable engine interface so neither upstream project becomes a permanent architectural dependency.

The core workflow must work without an LLM API key. Use deterministic transcript/audio/visual scoring and local speech recognition as the baseline; allow an optional local LLM for semantic reranking on machines that can handle it. This is the only credible way to make the product free to users without hiding inference costs.

## 2. Existing repository audit

### Confirmed repository state

- Public GitHub repository; default branch: `main`; Python project.
- Repository has no declared top-level license. **Do not advertise the whole repository as MIT/open source until a repository-wide license and dependency audit is completed.**
- Existing main-branch files include:
  - `.github/workflows/podcast-shorts.yml`
  - `.github/workflows/podcast-shorts-local.yml`
  - `.github/workflows/validate-podcast-automation.yml`
  - `.github/workflows/publish.yml`
  - `process_podcast.py` (about 35 KB)
  - `create_video.py`, YouTube/TikTok publishing scripts
  - `requirements.txt`
  - `index.html` and `dashboard/status.json`
  - `README.md` and `PODCAST_CLIPPER.md`
- The existing dashboard is a small static status page. It is **not** a project editor, upload UI, timeline, caption editor or local processing application.
- Existing `requirements.txt` is primarily orchestration/publishing/download dependencies (Edge TTS, Pillow, requests, Google API libraries, yt-dlp, gdown). It does not install a complete local clipper stack.
- Current automation supports URL, GitHub Release asset and Google Drive/Dropbox inputs; source rights confirmation; a ShortsFlow/HotClip engine selection; five-clip validation; YouTube OAuth publishing; and Actions artifacts.
- Main-branch workflow currently defaults to a comparatively heavy Qwen3 8B local Ollama model and CPU-based processing on GitHub-hosted runners.
- The existing self-hosted Windows workflow can read a local PC path, but the repository is public. Its own documentation correctly warns not to connect a personal self-hosted runner while the repository is public.

### Existing performance branch / draft PR

Draft PR #1: https://github.com/moramora15292-ops/facts-shorts-automation-Copy/pull/1

Branch: `performance/fast-podcast-pipeline`  
Head: `a651dad16bc334c8076b80f1d9ec17ce4939145d`

It adds:
- `fast`, `balanced` and `quality` profiles.
- Fast profile uses Qwen3 1.7B, 8 candidates, medium quality, x264 `veryfast`, three render workers.
- Balanced uses Qwen3 4B, 10 candidates and `fast` preset.
- Quality retains Qwen3 8B, high quality and HQ enhancements.
- Actions caches for Ollama models, Whisper base and the Remotion renderer.
- Tests for profile mapping and existing source-mode behavior.

The validation workflow on this branch passed. This is **static/integration validation**, not proof of a faster end-to-end video render. PR #1 itself explicitly says a real fast-profile run is still required. Do not merge it solely on the strength of the validation test.

### Recent failure evidence

The two recent main-branch clipper failures reached source preparation but did not reach AI clipping:
- One failed with: `Could not identify exactly one downloaded video in the cloud folder. Found 0 candidate files.`
- Another failed in source resolution because the required source-mode fields were not supplied.
- A later main-branch run was cancelled.

Therefore, those failures are not evidence that the AI clipper itself is broken. They are source-input/download failures. Add tests using real fixture files and mocked network responses, and log the selected source mode and sanitized host (never secrets or full signed URLs).

### What to preserve

- Source rights confirmation and HTTPS checks.
- Separate download and processing phases (fail before downloading large models).
- Disk budget and disk reserve guards.
- Live subprocess log streaming, timeout and cancellation behavior.
- Five-clip QA gate and aspect/resolution/audio/duration checks.
- YouTube upload implementation and OAuth secret names.
- Existing release asset / Drive / Dropbox input support, after fixing and testing the failure paths.
- GitHub Actions artifacts and status reporting.
- The original facts-video workflow only if it remains a wanted, separately maintained feature.

### What to refactor

- Separate source ingest, ASR, clip selection, reframing, captioning, rendering, project persistence and publishing into independent modules.
- Convert `process_podcast.py` from a large workflow script into a thin orchestration/CLI layer.
- Add a persistent project/job manifest, stage cache and resumable state.
- Add a local HTTP API and localhost dashboard, with strict loopback binding by default.
- Keep publishing optional and behind explicit user action.
- Add a hardware/model doctor command and low-memory profile.

## 3. Competitor landscape

Official product pages and current pricing pages were checked on 19 December 2026. Free tiers are lead-generation tiers, not equivalent to unlimited free local processing.

| Product | Main strengths to study | Free/paid positioning observed | Product lesson |
|---|---|---|---|
| [OpusClip](https://www.opus.pro/) | ClipAnything across video genres, virality score, AI captions, reframe/object tracking, B-roll, audio enhancement, editor, publishing/API | Free tier: 60 credits/month, watermark, no editing and short export window; Starter observed at $15/month, Pro $29/month monthly | Benchmark for highlight UX and end-to-end workflow; free plan is limited |
| [Vizard](https://vizard.ai/) | AI clipping, full editor, subtitles/translation, social scheduling, Vizard Agent | Free: 60 credits/month, 720p, 3-day storage, one social account; paid credit plans | Study editor and repurposing workflow; short retention is a key limitation |
| [Klap](https://klap.app/) | Virality score, active-speaker reframing, animated captions, 99+ languages, scheduler/analytics, editor/B-roll/hooks | No usable free export tier on pricing page; Basic 100 clips/month, annual equivalent $14.50/month | Strong per-clip packaging and social publishing |
| [Reap](https://reap.video/) | Multi-signal and genre-aware clipping, prompt-first topics, custom timestamps, transcript editor, 100+ languages, dubbing, API/MCP | Free: 60 credits/month (one hour), watermarked 720p, 7-day project expiry; Creator annual equivalent $9.99/month | Study detailed workflow controls and API/MCP; avoid expiry-based lock-in |
| [Submagic](https://www.submagic.co/) | Animated captions, B-roll, auto zoom, silence/bad-take removal, audio cleanup, brand kits, social publishing | Starter observed at $19/month with limited credits; higher plans add editing and publishing features | Caption quality and polished finishing matter as much as clip discovery |
| [Quso](https://quso.ai/) | Clipping plus social planner, scheduler, analytics, captions and AI assistant integrations | Free availability/allowances vary by country; paid plans are credit-based | Social calendar is a differentiator, not a core clipping requirement |
| [Choppity](https://www.choppity.com/) | AI clips, transcript/text editing, active speaker, recording, social scheduler | Free analysis allowance; paid plans for more hours and exports | Transcript-first editing and recording-to-clips workflow |
| [StreamLadder](https://streamladder.com/) | Twitch/gaming stream clips, vertical layouts, ClipGPT | Free entry tools; paid Creator offering reported for higher-volume clipping | Gaming/live-stream workflows need full-frame and facecam layouts |
| [2short.ai](https://2short.ai/) | YouTube-first clip extraction, face tracking, captions | Free trial/allowance; paid minutes | A lightweight URL-first competitor |
| [Riverside](https://www.riverside.fm/) | Recording studio plus Magic Clips and podcast workflow | Recording and editing plans, usage restrictions vary | Import/recording workflow integration |
| [Descript](https://www.descript.com/) | Transcript-based video/audio editing, text editing, captions, filler removal, collaboration | Free entry with paid usage/AI limits | Strong transcript editing UX; not just auto-clipping |
| [VEED](https://www.veed.io/) | Browser video editor, subtitles, AI clips and templates | Free export/AI limitations and paid plans | Browser convenience, but cloud processing costs remain |
| [Kapwing](https://www.kapwing.com/) | Browser editor, subtitles, resizing, repurposing and collaboration | Free export limits/watermark/AI restrictions vary | Simple collaborative web editing |
| [CapCut](https://www.capcut.com/) | Full editor, auto captions, auto reframe, effects, templates and AI tools | Free desktop/mobile entry; selected features are paid or region-dependent | Strong manual editor and template ecosystem |
| [Captions](https://www.captions.ai/) | AI-first creator editing, captions, dubbing, eye-contact and talking-head tools | Feature availability and plans vary by platform/region | Talking-head polish and dubbing |
| [Munch](https://www.munchstudio.com/) | Content repurposing and social/marketing-oriented clip selection | Credit/plan limits vary | Metadata and content strategy can add value beyond rendering |

**Important:** Several commercial competitor pages are marketing pages. Treat features as confirmed only where the product or official documentation exposes them. Do not copy claims such as “viral” or “99% accurate” as engineering acceptance criteria.

## 4. Open-source projects: inspect before reinventing

### A. Chopify — recommended low-resource foundation to evaluate first

Repository: https://github.com/mehbul/chopify  
License reported by upstream: MIT (verify and retain its LICENSE file if code is reused).

What it already provides:
- Local browser dashboard and Python CLI.
- Local video files and supported URL ingest.
- Batch queue, persistent projects, stage caching and resume.
- Local Parakeet/sherpa-onnx int8 ASR path (reported model download around 480 MB), with faster-whisper fallback.
- Heuristic clip scoring without requiring an LLM; optional local Ollama embeddings/LLM.
- Audio/visual signals for speech-sparse and gaming footage.
- Long-source audio-first processing and chunked transcription.
- Caption Studio with 13 presets, transcript correction and SRT.
- Brand presets, semantic search, draft previews and podcast split-screen.
- Live HLS/RTMP clipping and gaming facecam layouts.
- Extensive tests across ingestion, projects, transcription, captions, rendering and UI.

Known limits from its own documentation:
- Fixed-center podcast split-screen is not speaker diarization or automatic two-face tracking.
- No built-in cloud collaboration or hosted processing.
- No automatic social publishing in the described core product.
- Heuristic cue lists are English-oriented; translation/dubbing is not built in.
- A localhost app must not be exposed publicly without authentication.

**Why it is the first candidate:** its default path does not require a paid API or a local chat model, and its small Parakeet model is a better low-memory starting point than an 8B LLM. Run its tests and benchmark it against the existing ShortsFlow path before selecting it.

### B. ShortsFlow — optional high-quality engine

Repository: https://github.com/ghost1412/shortsflow  
License: MIT, but it uses Remotion for animated captions.

Strengths:
- Local Whisper, AI moment selection, face tracking and active-speaker cuts.
- Multiple video modes, animated captions, hooks, B-roll, audio cleanup and more advanced editing.
- Windows installer, CLI, local Web UI/API/MCP and Docker options.

Limitations:
- Upstream documentation reports first-run model/setup downloads around 2 GB (about 5 GB with NVIDIA setup); unsuitable as the default for limited internet/low disk.
- Upstream admits speaker selection can pick the wrong person and its own small benchmark reports imperfect top-8 moment recall. Human review is still necessary.
- Remotion's current licensing page says the free license is for individuals and companies with up to three people (plus qualifying non-profits/evaluation); automated video products for organizations outside eligibility can require $0.01/render with a $100/month minimum. **Do not build a permanent no-cost commercial product around Remotion without a license decision.** Replace that caption-rendering layer with FFmpeg/libass or another license-compatible renderer if needed.

### C. AutoClip

Repository: https://github.com/artbyjazi/autoclip  
License: MIT (verify current upstream license).

Strengths:
- Local-first app, API and React interface.
- Whisper + Ollama option, speaker tracking, 9:16 clips, captions and review UI.
- Automated tests for API, pipeline, rendering, reframing and system checks.

Limitations:
- LLM selection generally expects a provider or a substantial local model; optional diarization can add large PyTorch/WhisperX dependencies.
- MediaPipe Python wheel availability constrains Python versions (upstream documents Python 3.11/3.12).
- Avoid assuming its speaker-tracking quality is production-grade without a fixed evaluation set.

### D. Clipyyy

Repository: https://github.com/T3-Venture-Labs-Limited/clipyyy  
License: MIT (verify current LICENSE).

Strengths:
- Local browser app and CLI, local Whisper, sentence-boundary clipping, face reframing, animated captions, B-roll, batch/resume and publishing integrations.

Critical mismatch with the zero-cost requirement:
- Its documented default highlight selection asks for an OpenRouter API key; its own FAQ describes model use as a cost (around one cent/hour for a fast model). Do not use that as the mandatory default. Its optional integrations also depend on external providers/storage.

### Research conclusion

Use Chopify as the first codebase/pipeline candidate for a low-resource local product; borrow or integrate selected ShortsFlow capabilities only after checking dependency and license costs. Do not merge multiple large projects wholesale. Keep the existing YouTube uploader as an optional publishing adapter.

## 5. Technology and license decisions

| Layer | Preferred candidate | Reason / caution |
|---|---|---|
| Desktop/local UI | Localhost web dashboard (reuse/extend Chopify UI or build a small React UI) | Browser is the interface; local backend owns files and processing |
| Backend | Python 3.11/3.12; FastAPI only if needed | Align with current Python project and MediaPipe wheel support |
| Media | FFmpeg/ffprobe | Fast, mature, stream-copy when possible; verify exact build flags and codecs |
| ASR low-memory | sherpa-onnx Parakeet int8; Whisper.cpp tiny/base quantized fallback | Avoid large model as mandatory default |
| ASR quality | faster-whisper int8 CPU / CUDA where available | Upstream reports up to 4x vs original Whisper in its benchmark; hardware-dependent |
| Clip selection | Heuristic scoring + optional local embeddings/LLM | Core pipeline works without cloud/API cost |
| Face/reframe | OpenCV/MediaPipe or YuNet-based detector; optional tracker | Run at reduced sample FPS/resolution and cache detections |
| Captions | FFmpeg/libass/ASS with editable word timing | Avoid mandatory Remotion licensing for commercial automated rendering |
| Persistence | SQLite + per-project JSON/manifests | No external database or server needed |
| Frontend hosting | Static website for docs/downloads; app runs locally | Static hosting does not pay for heavy inference |
| Optional remote | User-run self-hosted server | User pays their own compute/bandwidth; no central unlimited free tier |

### Licensing warnings

- FFmpeg's core is LGPL 2.1+; optional GPL components change the license obligations. The official FFmpeg legal page specifically warns that build options matter. Some common H.264 builds include GPL-licensed x264. Decide the exact distribution/build strategy and include required notices; obtain legal review before distributing binaries.
- Whisper.cpp is MIT and supports CPU inference and integer quantization. Its published approximate memory table: tiny ~273 MB RAM, base ~388 MB, small ~852 MB, medium ~2.1 GB, large ~3.9 GB. These are model/runtime estimates, not whole-app RAM requirements.
- Faster-whisper uses CTranslate2 and documents up to 4x speed with lower memory than original Whisper in its own benchmark; 8-bit quantization can reduce memory further. Actual speed varies by CPU, language and audio.
- MediaPipe source is Apache 2.0, but check each downloaded model's separate license and terms.
- Remotion is not a safe assumption for an unlimited, no-cost commercial rendering service. Its current Automators terms show $0.01/render and $100/month minimum for companies outside the free-license eligibility.
- Check every bundled font, music track, B-roll clip, model weight, Python/npm dependency and binary separately. A permissive source-code license does not automatically license model weights, media or codecs.

## 6. Low-end hardware policy

Do not promise that all advanced AI features run well on 4 GB RAM. Make a usable baseline and gracefully disable expensive features.

| Hardware | Default mode | Recommended behavior |
|---|---|---|
| 4 GB RAM, CPU-only | Lite | Parakeet int8 or Whisper.cpp tiny/base quantized; no resident LLM; one render at a time; sample video at low FPS/resolution; preview at 480p; captions via FFmpeg |
| 8 GB RAM, CPU-only | Balanced | Parakeet or faster-whisper int8 small/base; optional small local embedding model; one/two workers based on benchmark; avoid 7B/8B LLM |
| 16 GB RAM | Enhanced | faster-whisper small/medium int8 if measured; optional 1.5B–4B local model; face tracking and parallelism with memory guard |
| Dedicated GPU | Accelerated | Select CUDA/DirectML/Metal backend after capability detection; GPU support must remain optional |

First-run downloads should be explicit, resumable and selectable. Show model sizes before downloading; permit users to choose tiny/base models and continue with a CPU-only installation. Cache models by exact version/hash. Never auto-download multi-gigabyte models without confirmation.

A 4 GB Windows PC also needs memory for Windows, browser, FFmpeg and the video itself. Treat 4 GB as a constrained mode, not a promise of fast processing.

## 7. Recommended product architecture

```
Static public website (docs, release notes, installer)
                    |
          Local desktop launcher
                    |
          Localhost web interface
                    |
       Local API + job manager
                    |
       SQLite project/job database
                    |
    -------------------------------
    | ingest | ASR | selection     |
    | reframe | captions | render  |
    -------------------------------
                    |
        local cache + output folder
                    |
       optional publishing adapters
       (YouTube OAuth / user opt-in)
```

Core principles:
1. Bind the local API to `127.0.0.1` by default; do not expose it to LAN/Internet without authentication, CSRF protection and explicit configuration.
2. Keep all source media, transcripts, project files and exports local by default.
3. Treat each stage as a resumable job with an input fingerprint, settings hash, output manifest and explicit status.
4. Reuse cached transcript/analysis when only captions or crop settings change.
5. Process audio and low-resolution visual samples first; fetch/render only the necessary segments for long URLs where rights and source access permit.
6. Use an engine adapter: `prepare_source`, `transcribe`, `propose_clips`, `reframe`, `render`, `validate`, `publish`.
7. Human review remains part of the workflow; virality scores are heuristics, not predictions.
8. A website-only mode can provide local browser capabilities, but it cannot guarantee performant heavy AI inference on low-end devices. The reliable path is a localhost backend.

## 8. Product scope and roadmap

### Stage 0 — Stabilize existing automation
- Keep PR #1 separate until a real end-to-end fast-profile run is measured.
- Fix and test source mode resolution and Google Drive/Dropbox download discovery.
- Add mock network tests and a small, redistributable video fixture.
- Record duration, peak RAM, CPU time, download size, model cold-start and render quality.

### Stage 1 — Local product MVP
- Add local file import and localhost dashboard.
- Use Chopify candidate pipeline after upstream test/license audit.
- Project list, job progress, cancellation, recovery, clip review, caption correction and MP4/SRT export.
- No LLM key and no cloud account for core processing.
- Keep current YouTube publishing as an optional user-triggered adapter.

### Stage 2 — Better AI quality
- Compare heuristic vs optional local LLM selection using a human-labelled golden set.
- Add speaker diarization only where the machine can support it.
- Improve multi-person crop switching, hook quality, context-complete boundaries and duplicate detection.
- Add Arabic RTL captions and test fonts, shaping, punctuation and timing with native speakers.

### Stage 3 — Professional editor
- Timeline, word-level caption editor, brand presets, layouts, audio normalization, silence/filler removal, intro/outro, B-roll suggestions and multiple aspect ratios.
- Use rights-cleared user media or properly licensed stock only.

### Stage 4 — Optional website and live workflows
- Static website, install packages, update channel and documentation.
- Optional user-hosted remote deployment.
- HLS/RTMP live clipping and gaming modes after stable recorded-video pipeline.

### Stage 5 — Sustainable operations
- Donations, grants, sponsorships, clearly disclosed affiliate links and optional paid support.
- No sale of footage, transcripts or private user data.
- Do not offer unlimited hosted AI processing without a funded compute budget.

## 9. Acceptance tests / definition of done

A release is not complete until:
- A user can install on Windows without API keys and open a localhost UI.
- A local MP4/MOV/MKV/WebM can be imported and processed offline after model setup.
- A 60-minute podcast produces candidate clips, with clip boundaries that preserve complete thoughts.
- The user can edit transcript words/timestamps and rerender without retranscribing.
- Captions are synchronized; SRT and MP4 outputs agree.
- 9:16, 16:9 and 1:1 exports pass ffprobe checks.
- Failed jobs resume without losing completed stages.
- Cancel terminates child processes and cleans temporary files safely.
- 4 GB Lite mode does not load an LLM by default; model downloads are user-selected.
- No secrets, user videos, transcripts or outputs are committed.
- Tests run on a clean environment and actual end-to-end benchmark reports are saved.
- License inventory and notices ship with the installer.

## 10. Research sources

### Commercial products
- OpusClip product: https://www.opus.pro/
- OpusClip pricing: https://www.opus.pro/pricing
- Vizard pricing: https://vizard.ai/pricing
- Klap pricing: https://klap.app/pricing
- Reap pricing: https://reap.video/pricing
- Submagic pricing: https://www.submagic.co/pricing
- Quso: https://quso.ai/
- Choppity: https://www.choppity.com/
- StreamLadder: https://streamladder.com/
- 2short.ai: https://2short.ai/
- Riverside: https://www.riverside.fm/
- Descript: https://www.descript.com/
- VEED: https://www.veed.io/
- Kapwing: https://www.kapwing.com/
- CapCut: https://www.capcut.com/
- Captions: https://www.captions.ai/
- Munch: https://www.munchstudio.com/

### Open-source code
- Chopify: https://github.com/mehbul/chopify
- ShortsFlow: https://github.com/ghost1412/shortsflow
- AutoClip: https://github.com/artbyjazi/autoclip
- Clipyyy: https://github.com/T3-Venture-Labs-Limited/clipyyy
- whisper.cpp: https://github.com/ggml-org/whisper.cpp
- faster-whisper: https://github.com/SYSTRAN/faster-whisper

### Technical/legal documentation
- FFmpeg licensing: https://www.ffmpeg.org/legal.html
- FFmpeg license file: https://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md
- Remotion licensing/pricing: https://www.remotion.dev/pricing
- Remotion terms: https://www.remotion.dev/docs/terms
- MediaPipe Face Detector source/license: https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/python/vision/face_detector.py

---
**Status:** Research and architecture audit only. No application code, production workflow, secrets or existing main-branch behavior was changed by this report.
