# Free Local Podcast Clipper

This workflow turns an authorized podcast/video from a yt-dlp-supported public website, or a direct video file, into five vertical Shorts and uploads them to the connected YouTube channel.

## No clipper subscription or API key

- HotClip is checked out at the fixed upstream commit 91978a407518a3c4c53e159cac895cdafd4d95a7 (release v0.38.0).
- HotClip runs locally on the GitHub-hosted runner. It transcribes with a local speech model, selects moments with a local Ollama Qwen3 8B model, reframes to 9:16, adds animated captions, and exports MP4 files.
- There is no OpenShorts API key, hosted clipper, paid LLM endpoint, monthly clipping quota, or watermark in this workflow.
- The source video is downloaded to the temporary runner and processed there. It is not uploaded to a clipping SaaS.

HotClip is AGPL-3.0-only. The workflow uses the upstream project without copying its source into this repository; see HotClip's license: https://github.com/xixihhhh/hotclip/blob/main/LICENSE

## One-time requirements

Keep these existing GitHub Actions secrets:

- YOUTUBE_CLIENT_ID
- YOUTUBE_CLIENT_SECRET
- YOUTUBE_REFRESH_TOKEN

Do not create an OPENSHORTS_API_KEY. This workflow no longer uses it.

## Run it

1. Open this repository's Actions tab.
2. Choose Free Local Podcast Clipper — 5 YouTube Shorts.
3. Click Run workflow.
4. Paste a public video-page URL from a website supported by yt-dlp, or a direct HTTPS URL to a video file supplied by the rights-holder (MP4, MOV, WebM, M4V or MKV).
5. Tick the rights confirmation only when you own the content or have explicit permission to download, edit and republish it.
6. Run the workflow.

It asks HotClip for up to ten candidates, then picks the five highest-scoring clips that pass the available quality checks. It stops before publishing if fewer than five usable clips are available. Uploads are public, using the existing YouTube OAuth connection.

After the run, open the workflow run's Summary to see the five YouTube Shorts links. The video files are processed on the temporary runner and are not stored as GitHub artifacts, so there is no ongoing artifact-storage usage.

## What "free" means here

This repository is public, so standard ubuntu-latest GitHub-hosted runners are currently free and unlimited for public-repository jobs. The standard runner has finite resources (currently 4 CPU cores, 16 GB RAM and 14 GB SSD). GitHub also imposes a six-hour maximum per job. Very long or high-bitrate sources may exceed the 4 GB source-file safety limit, run out of disk, or exceed the six-hour job limit; the workflow fails rather than switching to a paid service. Keep the repository public and use only standard runners to preserve the no-runner-charge setup.

YouTube upload still uses Google's Data API and your existing OAuth project. Google's API quota and platform rules still apply. This workflow does not buy quota or use a third-party publishing service.

## Source-video rights and download restrictions

Public availability does not grant reuse rights. Use only your own content, Creative Commons content whose terms permit the intended use, or videos for which you have written permission / a valid creator clipping-program authorization. Follow YouTube's Terms and any applicable license. Video-page URLs use yt-dlp's ordinary public extractors for websites it supports, without cookies, proxies, account sessions or access-control bypasses. Support varies by website and can change. If a site blocks automated access, requires login, uses DRM, or is unsupported, the workflow stops with an error; no downloader can guarantee access to every video. YouTube may block GitHub-hosted runners with bot verification even when a video is publicly viewable in a browser. For those cases, use a direct HTTPS video-file URL supplied by the rights-holder (MP4, MOV, WebM, M4V or MKV); the workflow streams that file to the runner and enforces the same 4 GB cap. A normal watch-page URL is not a direct video file. This workflow does not attempt to bypass login or access restrictions.

## Output and quality rules

- Up to ten 40–90 second candidates are requested from HotClip.
- The workflow publishes exactly five only when at least five rendered MP4 clips are available and pass the basic output/quality checks.
- If fewer than five pass, it uploads none.
- Clips are uploaded as public Shorts. Re-running the workflow can publish another set, so avoid rerunning a successful podcast unless you intend to post it again.
