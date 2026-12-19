# YouTube Shorts Automation

A GitHub Actions project for creating narrated facts Shorts and turning authorized YouTube podcast videos into captioned vertical Shorts. It can run without your PC.

## What is included
- Legacy facts-video workflow is retained for manual testing; its automatic schedule is disabled.
- Original short fact scripts from a starter fact bank (not scraped/reposted clips).
- Free, open-source rendering with FFmpeg and Edge TTS.
- YouTube upload using the official YouTube Data API.
- TikTok Content Posting API integration scaffold. TikTok requires a registered/audited app and OAuth authorization; it is deliberately disabled until configured.
- A simple GitHub Pages dashboard fed by a JSON status file.
- Retry-friendly workflow and per-run logs.

## Run the local AI video clipper (Windows first)

This repository now integrates a pinned, MIT-licensed local clipping engine. It has a browser dashboard, local transcription and clip discovery, caption editing, project recovery and MP4/SRT exports. The app runs on your own computer; no AI API key or cloud account is required for its core workflow.

**Quick start:** clone with submodules, install Git + Python 3.11/3.12 + a full FFmpeg build, then run:

```powershell
git clone --branch product/local-first-clipper-research --recurse-submodules https://github.com/moramora15292-ops/facts-shorts-automation-Copy.git
cd facts-shorts-automation-Copy
.\install_local_clipper.ps1
.\start_local_clipper.ps1
```

Open `http://127.0.0.1:8765`. The first processing run downloads the Whisper Tiny model; it is cached for later offline processing. See [Local App Setup](docs/LOCAL_APP.md) for requirements, Linux/macOS instructions, low-memory guidance and limitations.

This integration includes a hardware-aware profile for 8 GB systems. The installer selects Whisper Tiny on CPU, limits each run to five clips, caps common CPU math threads and skips the optional Parakeet runtime. **Important:** bundled faster-whisper/CTranslate2 wheels require 64-bit x86 with SSE4.1; some older Core Duo CPUs are incompatible. Run `.\check_local_clipper_hardware.ps1` and read [Low-spec profile](docs/LOW_SPEC_PROFILE.md) before installing. The installer performs an SSE4.1 check and stops if the processor is unsupported.

The engine is pinned to a reviewed upstream commit; update it deliberately after testing. The local dashboard binds to loopback only. Do not expose it to the internet. This integration is not a claim that every OpusClip feature is implemented: its split-screen uses adjustable fixed crop centers, not automatic speaker diarization.

## Important reality about "free"
GitHub Actions is free for standard runners in public repositories; private repositories have monthly included minutes and limits. Podcast clipping uses substantial CPU, memory and temporary disk; the public runner is currently free but has finite resources and a six-hour per-job limit. Keep this repository public only if you are comfortable exposing source code (never secrets). Do not commit credentials, tokens, or generated private media.
AI voice uses the Edge TTS service through an unofficial client. Availability and terms can change. This project does not include a paid AI video-generation API. It creates motion-graphic videos with narration, captions and backgrounds.
TikTok direct publishing is not guaranteed until your developer app and `video.publish` scope are approved and audited. An unaudited app's direct posts are restricted to private viewing.

## Setup
1. Create a GitHub repository and upload these files.
2. In **Settings → Pages**, set deployment source to **GitHub Actions**.
3. In **Settings → Secrets and variables → Actions**, add:
   - `YOUTUBE_CLIENT_ID`
   - `YOUTUBE_CLIENT_SECRET`
   - `YOUTUBE_REFRESH_TOKEN`
   - Optional: `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_ACCESS_TOKEN`, `TIKTOK_OPEN_ID`
4. Enable Actions for the repository.
5. Run the legacy facts workflow manually for a facts-video test, or run the podcast workflow described below.
6. Configure TikTok only after completing TikTok developer registration, OAuth consent, `video.publish` approval, creator-info/consent UX, and app audit. Set repository variable `ENABLE_TIKTOK=true` only then.

## Free AI podcast clipping

The `Free AI Podcast Clipper — 5 YouTube Shorts` workflow now defaults to [ShortsFlow](https://github.com/ghost1412/shortsflow) (MIT) with local Whisper, speaker-aware 9:16 framing, animated captions, hook overlays, podcast auto-editing and local Ollama Qwen3 8B. The original [HotClip](https://github.com/xixihhhh/hotclip) engine remains selectable as a fallback. It checks/downloads the source before fetching large AI models, publishes five quality-checked Shorts through the existing YouTube OAuth secrets, and saves available outputs as a seven-day Actions artifact.

**Use a video from your computer:** create a [GitHub Release](https://github.com/moramora15292-ops/facts-shorts-automation-Copy/releases), attach your MP4/MOV/WebM/M4V/MKV file, publish it, then run the workflow with **Source mode = computer_file**, the release tag and exact asset filename. Release assets on this public repository are public downloads; do not upload confidential videos. GitHub release assets must be smaller than 2 GiB each.

**Use a larger video:** upload it to Google Drive or Dropbox, create a share link, and run with **Source mode = cloud_link**. Google Drive downloads use resumable `gdown`; Dropbox links are converted to direct-download links. The download has an 8 GiB hard ceiling and a live free-disk guard that reserves 6 GiB for AI and rendering. The standard GitHub Ubuntu runner has only 14 GB total SSD, so larger inputs may require a local or larger runner. See `PODCAST_CLIPPER.md` for the exact steps.

**For files too large for GitHub's cloud disk:** there is a separate `Large Podcast Clipper — Process Directly on My PC` workflow that reads the file from a secured Windows self-hosted runner, so the original video does not need uploading. **Do not connect a personal runner while this repository is public.** Make the repository private first and follow the security/setup instructions in `PODCAST_CLIPPER.md`.

**YouTube download limitation:** no tool can guarantee that every YouTube page can be downloaded. YouTube may block GitHub cloud runners with bot verification; updating yt-dlp cannot remove a server-side block. Use a direct HTTPS video-file URL supplied by the rights-holder when the public page is unavailable to the runner. Read `PODCAST_CLIPPER.md` for exact instructions and limitations.

## YouTube OAuth
Create an OAuth client in Google Cloud, enable YouTube Data API v3, authorize your own channel, and obtain a refresh token with the YouTube upload scope `https://www.googleapis.com/auth/youtube.upload`. Store the refresh token as a GitHub secret. Never paste it into chat or commit it.

## Scheduling
The legacy facts-video workflow is manual-only; no scheduled jobs are currently enabled. The podcast workflow is started manually from the Actions tab.

## Dashboard
After the first successful Pages deployment, open the repository's GitHub Pages URL. Status is stored in `dashboard/status.json`. The dashboard is intentionally simple and static.

## Safety and quality
- Fact bank entries include a source URL. Review facts before publishing; automated fact generation is not enabled by default because an unrestricted LLM endpoint cannot be guaranteed free or reliable.
- Add only facts you have rights to use; do not reuse other creators' videos or copyrighted audio without explicit permission or another valid reuse right.
- Neither workflow guarantees successful publishing on every run: service outages, API quotas, source restrictions, OAuth expiry and platform policy can block publishing.
