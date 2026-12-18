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

## Free local podcast clipping

The `Podcast to 5 YouTube Shorts` workflow uses [HotClip](https://github.com/xixihhhh/hotclip) pinned to a fixed release commit, local Ollama AI, local speech recognition, FFmpeg, and the existing YouTube OAuth secrets. It does not require OpenShorts, a clipping-service account, an AI API key, or monthly credits. Read `PODCAST_CLIPPER.md` for exact setup, limitations, and the required rights confirmation.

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
