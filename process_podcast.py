#!/usr/bin/env python3
"""Free, local YouTube-podcast clipping with HotClip + direct YouTube upload.

No OpenShorts Cloud, paid LLM API, paid clipping API, or third-party uploader.
The clipper and highlight-selection model run on this GitHub Actions runner.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys

import requests
from pathlib import Path
from urllib.parse import urlparse

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).resolve().parent
HOTCLIP_DIR = ROOT / "tools" / "hotclip"
SOURCE_DIR = ROOT / "output" / "podcast-source"
CLIPS_DIR = ROOT / "output" / "podcast-hotclip"
CLIP_STDOUT = ROOT / "output" / "hotclip-cli.json"
CLIP_STDERR = ROOT / "output" / "hotclip-cli.log"
YOUTUBE_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
MIN_CLIPS_REQUIRED = 5


def fail(message: str, exit_code: int = 1) -> None:
    print(f"::error::{message}", flush=True)
    raise SystemExit(exit_code)


def require_environment() -> str:
    source_url = os.environ.get("PODCAST_URL", "").strip()
    rights_confirmed = os.environ.get("CONFIRM_RIGHTS", "").strip().lower() == "true"

    parsed = urlparse(source_url)
    host = (parsed.hostname or "").lower()
    is_youtube = (
        host == "youtu.be"
        or host == "youtube.com"
        or host.endswith(".youtube.com")
    )
    is_https_page = parsed.scheme == "https" and bool(host)
    if not source_url or not is_https_page:
        fail(
            "Enter an HTTPS video-page URL from a website supported by yt-dlp, "
            "or an HTTPS direct video-file URL supplied by the rights-holder."
        )
    if not rights_confirmed:
        fail(
            "Rights confirmation is required. Only process videos you own or are "
            "authorized to download, edit, and republish."
        )

    missing = [
        key
        for key in (
            "YOUTUBE_CLIENT_ID",
            "YOUTUBE_CLIENT_SECRET",
            "YOUTUBE_REFRESH_TOKEN",
        )
        if not os.environ.get(key)
    ]
    if missing:
        fail("Missing existing YouTube Actions secrets: " + ", ".join(missing))

    for key in ("HOTCLIP_LLM_BASE_URL", "HOTCLIP_LLM_MODEL"):
        if not os.environ.get(key):
            fail(f"Local AI setting {key} is missing. Check the podcast workflow.")

    if not HOTCLIP_DIR.is_dir():
        fail("HotClip source checkout is missing. Check the pinned HotClip checkout step.")

    return source_url


def prepare_source_dir() -> None:
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    for item in SOURCE_DIR.iterdir():
        if item.is_file():
            item.unlink()
        elif item.is_dir():
            shutil.rmtree(item)


def download_direct_video(source_url: str) -> Path:
    """Fetch a rights-holder-provided HTTPS video file without account cookies."""
    parsed = urlparse(source_url)
    if parsed.scheme != "https" or not parsed.hostname:
        fail("Direct video sources must use HTTPS.")

    print("Downloading a direct HTTPS video file supplied by the rights-holder.")
    try:
        with requests.get(
            source_url,
            stream=True,
            timeout=(20, 120),
            allow_redirects=True,
            headers={"User-Agent": "FactsShortsAutomation/1.0"},
        ) as response:
            response.raise_for_status()
            if urlparse(response.url).scheme != "https":
                fail("The direct video URL redirected away from HTTPS; refusing the download.")

            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
            suffix = Path(urlparse(response.url).path).suffix.lower()
            extensions = {
                "video/mp4": ".mp4",
                "video/quicktime": ".mov",
                "video/webm": ".webm",
                "video/x-m4v": ".m4v",
                "video/x-matroska": ".mkv",
            }
            if suffix not in {".mp4", ".mov", ".webm", ".m4v", ".mkv"}:
                suffix = extensions.get(content_type, "")
            if not suffix or (not content_type.startswith("video/") and content_type != "application/octet-stream"):
                fail(
                    "The supplied HTTPS URL did not return a recognized video file. "
                    "Use a direct MP4, MOV, WebM, M4V or MKV file URL, not a web page."
                )

            total = 0
            max_bytes = 4 * 1024**3
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > max_bytes:
                fail("The direct video exceeds the 4 GB safety limit.")

            video_path = SOURCE_DIR / ("podcast" + suffix)
            with video_path.open("wb") as output:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > max_bytes:
                        output.close()
                        video_path.unlink(missing_ok=True)
                        fail("The direct video exceeded the 4 GB safety limit during download.")
                    output.write(chunk)
    except requests.RequestException as exc:
        fail(f"Could not download the direct HTTPS video file: {exc}")

    if total < 1_000_000:
        video_path.unlink(missing_ok=True)
        fail("The direct video file is unexpectedly small; refusing to process it.")
    print(f"Downloaded source: {video_path.name} ({total:,} bytes)")
    return video_path


def run_download(source_url: str) -> Path:
    """Download a direct video file, or use yt-dlp's normal public site extractors."""
    prepare_source_dir()
    parsed = urlparse(source_url)
    host = (parsed.hostname or "").lower()
    is_youtube = host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com")
    direct_extensions = {".mp4", ".mov", ".webm", ".m4v", ".mkv"}
    if not is_youtube and Path(parsed.path).suffix.lower() in direct_extensions:
        return download_direct_video(source_url)

    template = str(SOURCE_DIR / "podcast.%(ext)s")
    command = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--no-playlist",
        "--no-progress",
        "--retries", "8",
        "--fragment-retries", "8",
        "--extractor-retries", "3",
        "--js-runtimes", "deno",
        "--write-info-json",
        "--max-filesize", "4G",
        "-f", "bv*[height<=1080]+ba/b[height<=1080]",
        "--merge-output-format", "mp4",
        "-o", template,
        "--print", "after_move:filepath",
        source_url,
    ]

    print("Downloading the supplied video page with yt-dlp's standard public extractor.")
    print("This supports sites with yt-dlp extractors; no cookies, proxy, account session, or restriction bypass is configured.")
    completed = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if completed.stderr:
        print(completed.stderr[-12000:], flush=True)
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "yt-dlp returned an unknown error")[-6000:]
        if "Sign in to confirm you’re not a bot" in detail or "Sign in to confirm you're not a bot" in detail:
            fail(
                "YouTube blocked this GitHub cloud runner with bot verification. "
                "There is no reliable code-only fix for that server-side block. "
                "Use a direct HTTPS video-file URL supplied by the rights-holder, "
                "or another source that permits public downloading. No login, proxy, "
                "or access-control bypass was attempted."
            )
        fail(
            "The source website could not be downloaded through yt-dlp's normal public "
            "extractor. The site may be unsupported, the video may be unavailable, "
            "or access may require a login/DRM/restriction this workflow does not use. "
            "Try a direct HTTPS video-file URL supplied by the rights-holder. "
            "No access-control bypass was attempted.\n" + detail
        )

    candidates: list[Path] = []
    for line in completed.stdout.splitlines():
        candidate = Path(line.strip())
        if candidate.is_file() and candidate.parent.resolve() == SOURCE_DIR.resolve():
            candidates.append(candidate)

    if not candidates:
        candidates = [
            p for p in SOURCE_DIR.glob("podcast.*")
            if p.is_file() and not p.name.endswith(".info.json")
        ]
    if len(candidates) != 1:
        fail(
            "Could not identify exactly one downloaded podcast video. "
            f"Found {len(candidates)} candidate files."
        )

    video_path = candidates[0]
    if video_path.stat().st_size < 1_000_000:
        fail("Downloaded source is unexpectedly small; refusing to process it.")
    if video_path.stat().st_size > 4 * 1024**3:
        fail("The merged source exceeds the 4 GB safety limit for the free runner disk. Use a shorter or lower-bitrate authorized source.")
    info_path = video_path.with_suffix(".info.json")
    if not info_path.is_file():
        print("::warning::YouTube metadata sidecar was not created; replay heatmap/chapter hints may be unavailable.")
    print(f"Downloaded source: {video_path.name} ({video_path.stat().st_size:,} bytes)")
    return video_path


def run_hotclip(video_path: Path) -> dict:
    """Run HotClip's published headless CLI against a local Ollama model."""
    if CLIPS_DIR.exists():
        shutil.rmtree(CLIPS_DIR)
    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    CLIP_STDOUT.parent.mkdir(parents=True, exist_ok=True)

    command = [
        "pnpm",
        "-s",
        "cli",
        "clip",
        str(video_path.resolve()),
        "--max-clips", "10",
        "--clip-length", "long",
        "--caption-style", "hormozi-kinetic",
        "--out", str(CLIPS_DIR.resolve()),
        "--json",
    ]
    print("Running HotClip locally: up to 10 candidates, podcast-length clips, 9:16 and animated captions.")
    print("Highlight model: " + os.environ["HOTCLIP_LLM_MODEL"] + " via local Ollama.")

    with CLIP_STDOUT.open("w", encoding="utf-8") as out_file, CLIP_STDERR.open("w", encoding="utf-8") as err_file:
        completed = subprocess.run(
            command,
            cwd=HOTCLIP_DIR,
            env=os.environ.copy(),
            stdout=out_file,
            stderr=err_file,
            check=False,
        )

    log_text = CLIP_STDERR.read_text(encoding="utf-8", errors="replace") if CLIP_STDERR.exists() else ""
    if log_text:
        print(log_text[-18000:], flush=True)
    if completed.returncode != 0:
        fail(
            "HotClip failed while downloading models, transcribing, selecting highlights, "
            "or rendering. See the HotClip log above."
        )

    try:
        raw_output = CLIP_STDOUT.read_text(encoding="utf-8")
        decoder = json.JSONDecoder()
        json_start = raw_output.find("{")
        if json_start < 0:
            raise json.JSONDecodeError("No JSON object found in HotClip output", raw_output, 0)
        cli_result, _ = decoder.raw_decode(raw_output[json_start:])
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"HotClip did not return valid JSON output: {exc}")

    out_dir = Path(cli_result.get("outDir") or CLIPS_DIR)
    manifest_path = out_dir / "clips.json"
    if not manifest_path.is_file():
        fail(f"HotClip did not create its clips.json quality report at {manifest_path}.")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"Could not read HotClip's clips.json: {exc}")

    manifest["outDir"] = str(out_dir)
    return manifest


def eligible_clips(manifest: dict) -> list[tuple[dict, Path]]:
    result: list[tuple[dict, Path]] = []
    out_dir = Path(manifest["outDir"])
    for clip in manifest.get("clips", []):
        if not isinstance(clip, dict):
            continue
        if clip.get("recommended") is False:
            continue

        qa = clip.get("qa") or {}
        if isinstance(qa, dict) and qa.get("status") in {"warn", "fail", "error"}:
            print(f"Skipping QA-warning clip: {clip.get('title', clip.get('file', 'untitled'))}")
            continue

        filename = clip.get("file")
        if not isinstance(filename, str) or not filename.strip():
            continue
        path = out_dir / Path(filename).name
        if not path.is_file() or path.suffix.lower() != ".mp4":
            continue

        probe = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        if probe.returncode != 0:
            continue
        try:
            duration = float(probe.stdout.strip())
        except ValueError:
            continue
        if path.stat().st_size < 100_000 or not (10 <= duration <= 180):
            continue

        clip = dict(clip)
        clip["_duration_seconds"] = duration
        result.append((clip, path))

    result.sort(
        key=lambda pair: float(pair[0].get("score") or 0),
        reverse=True,
    )
    return result


def create_youtube_client():
    credentials = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=YOUTUBE_SCOPES,
    )
    return build("youtube", "v3", credentials=credentials, cache_discovery=False)


def youtube_title(clip: dict, index: int) -> str:
    title = str(clip.get("title") or clip.get("hook") or f"Podcast highlight {index}").strip()
    title = re.sub(r"\s+", " ", title)
    if "#shorts" not in title.lower():
        title = title[:88].rstrip() + " #Shorts"
    return title[:100]


def publish_five(clips: list[tuple[dict, Path]], source_url: str) -> list[dict]:
    if len(clips) < MIN_CLIPS_REQUIRED:
        fail(
            f"HotClip produced only {len(clips)} usable, QA-acceptable clips; "
            "five are required. Nothing has been uploaded. Try a longer or clearer source."
        )
    selected = clips[:MIN_CLIPS_REQUIRED]
    for index, (clip, path) in enumerate(selected, start=1):
        if not path.is_file():
            fail(f"Clip {index} disappeared before upload: {path}")
        if not clip.get("title") and not clip.get("hook"):
            print(f"::warning::Clip {index} has no generated title; a fallback title will be used.")

    youtube = create_youtube_client()
    published: list[dict] = []

    for index, (clip, path) in enumerate(selected, start=1):
        title = youtube_title(clip, index)
        description = (
            "Podcast highlight edited into a vertical Short with captions.\n\n"
            f"Original podcast: {source_url}\n\n"
            "Published with the required rights-holder authorization.\n"
            "#Shorts #Podcast #PodcastClips"
        )
        body = {
            "snippet": {
                "title": title,
                "description": description[:5000],
                "tags": ["shorts", "podcast", "podcast clips"],
                "categoryId": "22",
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
            },
        }

        print(f"Uploading Short {index}/5: {title}")
        media = MediaFileUpload(
            str(path),
            mimetype="video/mp4",
            resumable=True,
            chunksize=8 * 1024 * 1024,
        )
        response = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
        ).execute(num_retries=3)

        video_id = response["id"]
        item = {
            "index": index,
            "title": title,
            "video_id": video_id,
            "url": f"https://www.youtube.com/shorts/{video_id}",
            "file": path.name,
            "duration_seconds": round(clip["_duration_seconds"], 2),
            "score": clip.get("score"),
        }
        published.append(item)
        print(f"Published: {item['url']}")

    report = {
        "source_url": source_url,
        "published_count": len(published),
        "clips": published,
    }
    report_path = CLIPS_DIR / "published.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write("# Podcast Shorts published\n\n")
            summary.write(f"Source: {source_url}\n\n")
            for item in published:
                summary.write(f"{item['index']}. [{item['title']}]({item['url']})\n")
    return published


def main() -> None:
    source_url = require_environment()
    video_path = run_download(source_url)
    manifest = run_hotclip(video_path)
    usable = eligible_clips(manifest)

    print(f"HotClip produced {len(usable)} usable clips after quality checks.")
    if len(usable) < MIN_CLIPS_REQUIRED:
        fail(
            f"Only {len(usable)} clips passed the checks; five are required. "
            "No videos will be uploaded. Try a longer podcast or improve the source quality."
        )

    published = publish_five(usable, source_url)
    print(f"SUCCESS: published exactly {len(published)} podcast Shorts.")


if __name__ == "__main__":
    main()
