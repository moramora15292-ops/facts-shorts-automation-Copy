# Free AI Podcast-to-5-Shorts Automation

This workflow turns an authorized source video into five captioned vertical Shorts and uploads them to your YouTube channel.

## Clipping engines

The workflow offers two engines in the **Run workflow** form:

- **ShortsFlow (default, v0.10.1):** MIT-licensed, local Whisper transcription, meaning-based highlight picking, speaker-aware portrait reframing, animated Hormozi captions, cold-open hooks, hook overlays, tighter pacing, clip reports and high-quality rendering. The workflow uses your local Ollama Qwen3 8B model for AI text and moment selection. It also enables ShortsFlow's podcast-specific high-energy auto-edit, clean audio, animated captions, hook overlays, cold-open treatment and high-quality rendering. It does not require an AI API key or a paid clipper subscription.
- **HotClip (original fallback):** the existing HotClip pipeline pinned to commit `91978a407518a3c4c53e159cac895cdafd4d95a7`. It remains available from the engine selector.

Both engines run in the GitHub Actions job. They use CPU-based speech processing on the standard hosted runner; long podcasts can take a substantial amount of time.

## Existing YouTube upload secrets

Keep these existing GitHub Actions secrets:

- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN`

They are used only for uploading finished Shorts. Never paste tokens into chat or commit them.

## Run it with a video URL

1. Open this repository's **Actions** tab.
2. Select **Free AI Podcast Clipper — 5 YouTube Shorts**.
3. Click **Run workflow**.
4. Set **Source mode** to `url`, then paste a public video-page URL supported by yt-dlp, or a direct HTTPS URL to an actual video file you are authorized to use (MP4, MOV, WebM, M4V or MKV).
5. Leave **ShortsFlow** selected for the new editing pipeline, or select **HotClip** to use the original pipeline.
6. Tick the rights confirmation only when you own the video or have permission to download, edit and republish it.
7. Start the workflow.

## Run it with a video file from your computer

GitHub's **Run workflow** form does not accept a local file-picker upload. This repository adds a computer-file route using a GitHub Release asset instead. Release assets are separate from Git history, so uploading a video this way does not commit a large video into the source repository.

1. Open this repository's **Releases** page: https://github.com/moramora15292-ops/facts-shorts-automation-Copy/releases
2. Click **Draft a new release**.
3. Create a new tag, for example `podcast-upload-01`.
4. In **Attach binaries by dropping them here or selecting them**, choose your video from your computer. Supported extensions: MP4, MOV, WebM, M4V or MKV.
5. Publish the release so its asset has a downloadable URL.
6. Open **Actions → Free AI Podcast Clipper — 5 YouTube Shorts → Run workflow**.
7. Set **Source mode** to `computer_file`.
8. Enter the exact release tag (for example `podcast-upload-01`) and exact uploaded filename (for example `my-podcast.mp4`).
9. Choose **ShortsFlow**, confirm you have the rights to process and republish the video, and start the workflow.

The workflow constructs the release-asset URL automatically, downloads and validates the file first, then installs the AI models and processes it. Do not paste a local path such as `C:\\Users\\...\\video.mp4`; the cloud runner cannot see files on your computer.

**Privacy warning:** this repository is public, so any file attached to one of its published releases is publicly downloadable by anyone. Do not use this upload route for confidential, private, or sensitive videos. GitHub release assets must be smaller than 2 GiB per file. For larger files, use the cloud-link mode below.

## Run it with a large video (Google Drive or Dropbox)

For a video larger than GitHub's 2 GiB release-asset limit, use a shared cloud file link instead of attaching the file to a GitHub Release.

1. Upload the source video to **Google Drive** or **Dropbox**.
2. For Google Drive, open **Share → General access → Anyone with the link → Viewer**, then copy the link. Google Drive's owner/account storage and download quotas still apply.
3. For Dropbox, create a shared link that allows the workflow to download the file.
4. Open **Actions → Free AI Podcast Clipper — 5 YouTube Shorts → Run workflow**.
5. Set **Source mode** to `cloud_link`.
6. Paste the Google Drive or Dropbox shared link into **Cloud file URL**.
7. Choose ShortsFlow, confirm you own or are allowed to republish the video, and start the workflow.

Google Drive links are downloaded using `gdown`, which handles Drive's large-file confirmation page and supports resuming interrupted downloads. Dropbox shared links are converted to direct-download links automatically. The source file is not committed to this public repository.

### The real maximum size

The download code has an 8 GiB hard ceiling, but it also checks free disk space before downloading and reserves 6 GiB for Ollama, Whisper, the clipper, and rendering. Therefore, the actual permitted size is **the smaller of 8 GiB or the runner's current free disk minus 6 GiB**. An interrupted Google Drive download can be resumed if the same run environment and partial file are still present; a new GitHub Actions run starts on a fresh machine.

The free `ubuntu-latest` runner has 14 GB of SSD in total, not 14 GB reserved for the source video. If the input is larger than the workflow's calculated safe budget, it stops before filling the disk and tells you to use a smaller/compressed file or process it on a computer with more free storage. A paid larger GitHub runner or a properly secured self-hosted runner is needed for inputs that exceed the standard runner's capacity. Do not expect a 20–50 GB source file to fit on the standard free runner.

## Run very large videos directly on your Windows PC

If the video is bigger than the cloud runner's available safe disk budget, use the separate **Large Podcast Clipper — Process Directly on My PC** workflow. It reads the file from your computer's disk; the original video is not uploaded to GitHub Releases or copied to a cloud storage service. Only the final clips and reports are uploaded as a GitHub Actions artifact, and the finished Shorts are published through your existing YouTube secrets.

**Security requirement:** this uses a self-hosted GitHub Actions runner on your computer. GitHub warns that self-hosted runners should almost never be used with public repositories because untrusted workflow code from public pull requests could compromise the machine. This repository is currently public, so **do not connect your personal computer as a self-hosted runner while the repository is public**. First change the repository visibility to **Private**, and only allow trusted collaborators to contribute/run workflows. GitHub's security guidance: https://docs.github.com/en/actions/reference/security/secure-use

### One-time setup

1. In GitHub, open **Settings → General → Danger Zone → Change repository visibility → Private**. This changes who can see the source repository; it is required before connecting a personal computer as a runner.
2. On your Windows PC, install **FFmpeg** (full build) and **Ollama**. Keep Ollama running. Node.js and Python are installed by the workflow's setup steps.
3. In the repository, open **Settings → Actions → Runners → New self-hosted runner**.
4. Select **Windows** and **x64**, then follow the exact download/configuration commands GitHub shows for this repository. Do not share the registration token.
5. During runner configuration, add the custom label **`podcast-local`**. The workflow only targets a Windows runner with that label.
6. Start the runner with `run.cmd` in the Windows account that can read your video folder. Keep the runner process open while the job runs. Avoid installing it as a service under a different account that cannot access your files.
7. Confirm FFmpeg, ffprobe and Ollama work in that same account (for example, run `ffmpeg -version`, `ffprobe -version` and `ollama list`).

### Run a local-file job

1. Open **Actions → Large Podcast Clipper — Process Directly on My PC → Run workflow**.
2. Enter the full Windows path, such as `D:\\Videos\\my-podcast.mp4`.
3. Confirm that you own the video or have permission to edit and republish it.
4. Run the workflow. It uses your computer's own disk and RAM to process the source, then uploads the five finished Shorts through your existing YouTube OAuth secrets.

The local runner still has a six-hour GitHub Actions job limit and is limited by your computer's disk, memory and CPU. A PC with 16 GB RAM or more is recommended for the local Qwen3 8B model. Keep the source on a local disk, not a disconnected external drive or an unavailable network/mapped drive.

If you do not want to make this repository private or configure a self-hosted runner, keep using **Source mode = cloud_link** for Google Drive/Dropbox files that fit the cloud runner's calculated disk budget. Do not register your personal PC as a runner to the current public repository.

The first processing stage downloads and checks the input before installing the large AI models. That means an unavailable or blocked source stops early instead of making the runner download Ollama and the speech models first.

## Download and source limitations (important)

The workflow uses yt-dlp's standard public extractors for supported websites. It does not use browser cookies, account sessions, proxy rotation, DRM circumvention or access-control bypasses.

YouTube sometimes blocks cloud-hosted GitHub runners with bot verification, including for videos that can be watched in a normal browser. Updating yt-dlp can fix some extractor bugs, but it cannot guarantee that YouTube will serve a file to a particular cloud runner. No legitimate downloader can promise to download every YouTube video: private, deleted, age-gated, members-only, region-restricted, DRM-protected, login-required or bot-blocked sources may not be downloadable by this workflow.

When YouTube blocks a page, use an actual direct HTTPS video-file URL provided by the rights-holder, or obtain the source file through the creator's authorized download/export route. A YouTube watch-page URL is not a direct video file. The direct-file downloader validates HTTPS, follows only HTTPS redirects, recognizes common video formats, streams the download, and enforces the available disk budget. Google Drive and Dropbox shared-file links are supported by the cloud-link input mode.

For **your own uploads**, YouTube's official supported path is YouTube Studio's Download action, or Google Takeout for a bulk export. YouTube Help says Studio downloads are MP4 and may be 720p or 360p; YouTube says you cannot download other users' videos through that feature. Upload the exported file to a permitted HTTPS file host or use a direct video-file URL in this workflow. See [YouTube's download instructions](https://support.google.com/youtube/answer/56100) and [Google Takeout](https://takeout.google.com/).

The YouTube Data API used by this project for publishing is not a video-file download API. YouTube's developer policies say API clients must not download or store audiovisual copies without YouTube's prior written approval. Do not treat a successful yt-dlp extraction as proof that the download is allowed; obtain the source through an authorized route.

Only process content you own, have permission to use, or are otherwise legally entitled to download and republish. Public visibility alone does not grant reuse rights.

## AI and editing pipeline

For the default ShortsFlow engine, the workflow:

- Transcribes locally with Whisper.
- Uses local Ollama Qwen3 8B to help select and describe moments.
- Requests ten candidates and selects the five highest-scoring valid outputs.
- Targets approximately 30–45 seconds per clip.
- Uses automatic speaker-aware portrait framing, 9:16 output, tighter pacing, animated Hormozi captions, a cold open and a hook overlay.
- Renders at the high-quality preset and checks that each candidate is a valid MP4 with audio, portrait dimensions and a reasonable duration.
- Uploads only five clips that pass the checks. If fewer than five pass, it uploads none.

AI highlight selection and automatic reframing are not perfect. Review the clips before using them in a commercial campaign; automated quality checks cannot judge every context, claim or editing preference.

## Outputs

After the run, open the workflow run's **Summary** for the five YouTube Shorts links. The workflow also uploads a GitHub Actions artifact named `podcast-shorts-N` containing available rendered MP4 clips and processing reports. Artifacts are retained for seven days. The original source video is not included in the artifact.

Uploads are public. Re-running the workflow can publish another set of Shorts, so avoid rerunning a successful source unless you intend to post a duplicate set.

## Free-use and service limits

- ShortsFlow and HotClip are open-source software; the workflow does not call OpusClip, Vizard or another paid clipper API.
- The standard GitHub-hosted runner has finite CPU, memory, disk and job-duration limits. The workflow has a six-hour job ceiling and may fail on very long or high-bitrate sources.
- Ollama and Whisper model downloads consume time and runner bandwidth. The workflow checks the input first to avoid those downloads when the source is already blocked.
- YouTube's Data API quota, upload restrictions, OAuth status and platform policies still apply.
- "Free" does not mean unlimited cloud compute or guaranteed access to every source website.
