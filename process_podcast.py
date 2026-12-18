#!/usr/bin/env python3
"""Free, local YouTube-podcast clipping with HotClip + direct YouTube upload.

No OpenShorts Cloud, paid LLM API, paid clipping API, or third-party uploader.
The clipper and highlight-selection model run on this GitHub Actions runner.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from collections import deque

import requests
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlparse

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).resolve().parent
HOTCLIP_DIR = ROOT / "tools" / "hotclip"
SOURCE_DIR = ROOT / "output" / "podcast-source"
CLIPS_DIR = ROOT / "output" / "podcast-hotclip"
SHORTSFLOW_DIR = CLIPS_DIR / "shortsflow-session"
CLIP_STDOUT = ROOT / "output" / "hotclip-cli.json"
CLIP_STDERR = ROOT / "output" / "hotclip-cli.log"
YOUTUBE_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
MIN_CLIPS_REQUIRED = 5
MAX_SOURCE_BYTES = 8 * 1024**3
PROCESSING_DISK_RESERVE_BYTES = 6 * 1024**3
MIN_DISK_HEADROOM_BYTES = 1 * 1024**3


def fail(message: str, exit_code: int = 1) -> None:
    print(f"::error::{message}", flush=True)
    raise SystemExit(exit_code)


def require_environment(require_processing: bool = True, allow_local_source: bool = False) -> str:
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
        local_raw = os.environ.get("PODCAST_SOURCE_PATH", "").strip()
        local_path = Path(local_raw).expanduser() if local_raw else None
        if allow_local_source and local_path and local_path.is_file():
            allowed = {".mp4", ".mov", ".webm", ".m4v", ".mkv"}
            if local_path.suffix.lower() not in allowed:
                fail("Local video must be MP4, MOV, WebM, M4V or MKV.")
            if local_path.stat().st_size < 1_000_000:
                fail("The local video file is unexpectedly small; refusing to process it.")
            source_url = f"Local computer file: {local_path.name}"
            print(f"Using the video directly from this computer: {local_path.name}")
        else:
            fail(
                "Enter an HTTPS video-page URL / direct video-file URL, or supply an existing "
                "PODCAST_SOURCE_PATH when using the dedicated local-runner workflow."
            )
    if not rights_confirmed:
        fail(
            "Rights confirmation is required. Only process videos you own or are "
            "authorized to download, edit, and republish."
        )

    # Download is deliberately a separate, early stage so a blocked source fails
    # before the workflow spends time installing multi-gigabyte AI models.
    if not require_processing:
        return source_url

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

    engine = os.environ.get("CLIP_ENGINE", "shortsflow").strip().lower()
    if engine not in {"shortsflow", "hotclip"}:
        fail("CLIP_ENGINE must be either 'shortsflow' or 'hotclip'.")

    if engine == "hotclip":
        for key in ("HOTCLIP_LLM_BASE_URL", "HOTCLIP_LLM_MODEL"):
            if not os.environ.get(key):
                fail(f"Local AI setting {key} is missing. Check the podcast workflow.")
        if not HOTCLIP_DIR.is_dir():
            fail("HotClip source checkout is missing. Check the conditional HotClip checkout step.")
    elif shutil.which("shortsflow") is None:
        fail("ShortsFlow is not installed. Check the ShortsFlow installation step.")

    return source_url


def prepare_source_dir() -> None:
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    for item in SOURCE_DIR.iterdir():
        if item.is_file():
            item.unlink()
        elif item.is_dir():
            shutil.rmtree(item)




def run_streaming_command(
    command: list[str],
    *,
    cwd: Path,
    timeout_seconds: int,
    env: dict | None = None,
    stdout_path: Path | None = None,
    stderr_path: Path | None = None,
    watch_dir: Path | None = None,
    max_output_bytes: int | None = None,
    min_free_bytes: int = 0,
) -> tuple[int | None, str]:
    """Run a child process with live log output, a bounded runtime and a short error tail.

    When stdout_path is supplied, stdout is saved (HotClip emits JSON there) and
    stderr is streamed to the Actions log. Otherwise stdout and stderr are merged
    and streamed live (yt-dlp progress and diagnostics).
    A None return code means the timeout was reached.
    """
    tail = deque(maxlen=240)
    stdout_handle = None
    stderr_handle = None

    if stdout_path:
        stdout_path.parent.mkdir(parents=True, exist_ok=True)
        stdout_handle = stdout_path.open("w", encoding="utf-8")
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=stdout_handle,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        stream = process.stderr
    else:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        stream = process.stdout

    if stderr_path:
        stderr_path.parent.mkdir(parents=True, exist_ok=True)
        stderr_handle = stderr_path.open("w", encoding="utf-8")

    def drain():
        if stream is None:
            return
        for line in stream:
            tail.append(line)
            if stderr_handle:
                stderr_handle.write(line)
                stderr_handle.flush()
            print(line, end="", flush=True)

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    timed_out = False
    guard_reason = None
    started_at = time.monotonic()
    while process.poll() is None:
        if time.monotonic() - started_at > timeout_seconds:
            timed_out = True
            print(
                f"::warning::Process exceeded its {timeout_seconds // 60}-minute timeout; stopping it.",
                flush=True,
            )
            break
        if watch_dir is not None:
            current_bytes = sum(
                item.stat().st_size for item in watch_dir.rglob("*")
                if item.is_file() and not item.name.endswith(".part")
            )
            free_bytes = shutil.disk_usage(watch_dir).free
            if max_output_bytes is not None and current_bytes > max_output_bytes:
                guard_reason = (
                    f"Downloaded source exceeded the available safe budget of "
                    f"{max_output_bytes / 1024**3:.2f} GiB."
                )
                break
            if min_free_bytes and free_bytes < min_free_bytes:
                guard_reason = (
                    f"Download stopped to preserve disk space. Only "
                    f"{free_bytes / 1024**3:.2f} GiB remains free."
                )
                break
        time.sleep(3)

    if timed_out or guard_reason:
        if guard_reason:
            guard_line = f"DOWNLOAD_GUARD: {guard_reason}"
            tail.append(guard_line + "\n")
            print(f"::error::{guard_line}", flush=True)
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    reader.join(timeout=30)
    if stdout_handle:
        stdout_handle.close()
    if stderr_handle:
        stderr_handle.close()

    return (None if timed_out else int(process.returncode or 0)), "".join(tail)

def source_download_budget() -> int:
    """Allow a large source only when the runner can still reserve room for AI models and rendering."""
    free_bytes = shutil.disk_usage(ROOT).free
    budget = min(MAX_SOURCE_BYTES, free_bytes - PROCESSING_DISK_RESERVE_BYTES)
    if budget < 512 * 1024**2:
        fail(
            "This GitHub runner does not have enough free disk space for a large source video. "
            f"Current free space: {free_bytes / 1024**3:.2f} GiB; "
            f"required reserve for AI models/rendering: {PROCESSING_DISK_RESERVE_BYTES / 1024**3:.0f} GiB. "
            "Use a smaller/compressed source or process the large file on a computer with more disk space."
        )
    print(
        f"Large-file safety check: up to {budget / 1024**3:.2f} GiB can be downloaded "
        f"while preserving {PROCESSING_DISK_RESERVE_BYTES / 1024**3:.0f} GiB for processing."
    )
    return budget


def find_single_downloaded_video() -> Path:
    # Search recursively so a downloader that creates a nested folder cannot
    # leave a completed video invisible to the source detector.
    candidates = [
        item for item in SOURCE_DIR.rglob("*")
        if item.is_file()
        and not item.name.endswith((".part", ".info.json", ".json"))
        and item.stat().st_size > 1_000_000
    ]
    if len(candidates) != 1:
        inventory = [
            f"{item.relative_to(SOURCE_DIR)} ({item.stat().st_size:,} bytes)"
            for item in SOURCE_DIR.rglob("*")
            if item.is_file()
        ][:20]
        found = "; ".join(inventory) if inventory else "no files were created"
        fail(
            "Could not identify exactly one downloaded video in the cloud folder. "
            f"Found {len(candidates)} candidate files. Files found: {found}"
        )
    return candidates[0]


def download_google_drive_video(source_url: str, max_bytes: int) -> Path:
    """Download one public Google Drive file using its original Drive filename."""
    print("Downloading a Google Drive shared video with resumable gdown transfer.")
    # Let gdown resolve the real Drive filename (including its extension).
    # Using -O with a bare folder path was interpreted as a file destination
    # on this runner, so gdown completed the transfer where our scanner missed it.
    command = [
        sys.executable, "-m", "gdown",
        "--continue",
        "--fuzzy",
        "--no-cookies",
        source_url,
    ]
    returncode, diagnostic = run_streaming_command(
        command,
        cwd=SOURCE_DIR,
        timeout_seconds=3 * 60 * 60,
        watch_dir=SOURCE_DIR,
        max_output_bytes=max_bytes,
        min_free_bytes=MIN_DISK_HEADROOM_BYTES,
    )
    if returncode != 0:
        if "DOWNLOAD_GUARD:" in diagnostic:
            fail(
                "Google Drive download was safely stopped before filling the runner disk. "
                "This video is too large for the available GitHub runner storage. "
                "Use a smaller/compressed file or process it on your own computer."
            )
        fail(
            "Google Drive could not provide the shared file. Check that sharing is set to "
            "'Anyone with the link can view', that the link points to one video file, "
            "and that Google Drive has not temporarily limited downloads.\n" + diagnostic[-5000:]
        )
    video_path = find_single_downloaded_video()
    if video_path.stat().st_size > max_bytes:
        video_path.unlink(missing_ok=True)
        fail("Google Drive video exceeded the available safe download budget; file removed.")
    print(f"Downloaded Google Drive source: {video_path.name} ({video_path.stat().st_size:,} bytes)")
    return video_path


def download_dropbox_video(source_url: str, max_bytes: int) -> Path:
    """Turn a Dropbox share link into a direct-download link and stream it to disk."""
    parsed = urlparse(source_url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query["dl"] = "1"
    direct_url = parsed._replace(query=urlencode(query)).geturl()
    print("Downloading a Dropbox shared video using its direct-download link.")
    return download_direct_video(direct_url, max_bytes=max_bytes)


def download_direct_video(source_url: str, max_bytes: int | None = None) -> Path:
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
            if suffix not in {".mp4", ".mov", ".webm", ".m4v", ".mkv"}:
                disposition = response.headers.get("Content-Disposition", "")
                filename_match = re.search("filename[^=]*=(?:UTF-8'')?[\"]?([^;\"]+)", disposition, re.IGNORECASE)
                if filename_match:
                    suffix = Path(unquote(filename_match.group(1))).suffix.lower()
            if not suffix or (not content_type.startswith("video/") and content_type != "application/octet-stream"):
                fail(
                    "The supplied HTTPS URL did not return a recognized video file. "
                    "Use a direct MP4, MOV, WebM, M4V or MKV file URL, not a web page."
                )

            total = 0
            max_bytes = max_bytes or source_download_budget()
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > max_bytes:
                fail(
                    "The direct video is larger than the safe download budget for this runner: "
                    f"{max_bytes / 1024**3:.2f} GiB. Use a smaller/compressed source or local processing."
                )

            video_path = SOURCE_DIR / ("podcast" + suffix)
            with video_path.open("wb") as output:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > max_bytes:
                        output.close()
                        video_path.unlink(missing_ok=True)
                        fail(
                            "The direct video exceeded the runner's safe disk budget during download. "
                            "Use a smaller/compressed source or local processing."
                        )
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
    max_bytes = source_download_budget()

    if host in {"drive.google.com", "docs.google.com"}:
        return download_google_drive_video(source_url, max_bytes)
    if host == "dropbox.com" or host.endswith(".dropbox.com") or host.endswith(".dropboxusercontent.com"):
        return download_dropbox_video(source_url, max_bytes)

    direct_extensions = {".mp4", ".mov", ".webm", ".m4v", ".mkv"}
    if not is_youtube and Path(parsed.path).suffix.lower() in direct_extensions:
        return download_direct_video(source_url, max_bytes=max_bytes)

    template = str(SOURCE_DIR / "podcast.%(ext)s")
    command = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--no-playlist",
        "--progress",
        "--newline",
        "--retries", "3",
        "--fragment-retries", "8",
        "--extractor-retries", "3",
        "--js-runtimes", "deno",
        "--write-info-json",
        "--max-filesize", f"{max_bytes // (1024 * 1024)}M",
        "-f", "bv*[height<=1080]+ba/b[height<=1080]",
        "--merge-output-format", "mp4",
        "-o", template,
        "--print", "after_move:filepath",
        source_url,
    ]

    print("Downloading the supplied video page with yt-dlp's standard public extractor.")
    print("This supports sites with yt-dlp extractors; no cookies, proxy, account session, or restriction bypass is configured.")
    returncode, diagnostic = run_streaming_command(
        command,
        cwd=ROOT,
        timeout_seconds=60 * 60,
        watch_dir=SOURCE_DIR,
        max_output_bytes=max_bytes,
        min_free_bytes=MIN_DISK_HEADROOM_BYTES,
    )
    if returncode is None:
        fail(
            "The source download exceeded 60 minutes and was stopped. "
            "Use a shorter/lower-bitrate authorized source or a direct HTTPS video file."
        )
    if returncode != 0:
        if "DOWNLOAD_GUARD:" in diagnostic:
            fail(
                "The public source download was stopped to protect the GitHub runner's disk space. "
                "Use a smaller/compressed source or process the large video on your computer."
            )
        detail = (diagnostic or "yt-dlp returned an unknown error")[-6000:]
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
    if video_path.stat().st_size > max_bytes:
        fail(
            "The downloaded source exceeded the available safe runner disk budget. "
            "Use a smaller/compressed source or local processing."
        )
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

    returncode, diagnostic = run_streaming_command(
        command,
        cwd=HOTCLIP_DIR,
        env=os.environ.copy(),
        timeout_seconds=4 * 60 * 60,
        stdout_path=CLIP_STDOUT,
        stderr_path=CLIP_STDERR,
    )

    log_text = CLIP_STDERR.read_text(encoding="utf-8", errors="replace") if CLIP_STDERR.exists() else ""
    if returncode is None:
        fail("HotClip exceeded its four-hour processing timeout and was stopped.")
    if returncode != 0:
        fail(
            "HotClip failed while transcribing, selecting highlights or rendering. "
            "See the live HotClip output above.\n" + (diagnostic or log_text)[-6000:]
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




def run_shortsflow(video_path: Path) -> dict:
    """Use ShortsFlow for face-aware reframing, transcript clipping and styled captions."""
    if SHORTSFLOW_DIR.exists():
        shutil.rmtree(SHORTSFLOW_DIR)
    SHORTSFLOW_DIR.mkdir(parents=True, exist_ok=True)
    results_path = SHORTSFLOW_DIR / "results.json"

    model = os.environ.get("LLM_MODEL", "qwen3:1.7b")
    try:
        candidate_count = int(os.environ.get("SHORTSFLOW_CLIP_COUNT", "8"))
        max_workers = int(os.environ.get("SHORTSFLOW_MAX_WORKERS", "3"))
    except ValueError:
        fail("SHORTSFLOW_CLIP_COUNT and SHORTSFLOW_MAX_WORKERS must be integers.")
    quality = os.environ.get("SHORTSFLOW_QUALITY", "medium").strip().lower()
    preset = os.environ.get("SHORTSFLOW_PRESET", "veryfast").strip().lower()
    high_quality = os.environ.get("SHORTSFLOW_HQ", "false").strip().lower() == "true"
    if not 5 <= candidate_count <= 20:
        fail("SHORTSFLOW_CLIP_COUNT must be between 5 and 20.")
    if not 1 <= max_workers <= 4:
        fail("SHORTSFLOW_MAX_WORKERS must be between 1 and 4.")
    if quality not in {"low", "medium", "high", "ultra"}:
        fail("SHORTSFLOW_QUALITY must be low, medium, high or ultra.")
    if preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"}:
        fail("SHORTSFLOW_PRESET is not a supported FFmpeg x264 preset.")

    command = [
        "shortsflow", "clip", str(video_path.resolve()),
        "--count", str(candidate_count),
        "--captions",
        "--session_dir", str(SHORTSFLOW_DIR.resolve()),
        "--output_json", str(results_path.resolve()),
        "--target_duration", "45",
        "--min_duration", "30",
        "--layout", "auto",
        "--cold_open",
        "--hook_overlay",
        "--auto_edit", "podcast",
        "--edit_strength", "hyped",
        "--clean_audio",
        "--clip_report", "both",
        "--quality", quality,
        "--preset", preset,
        "--llm_provider", "ollama",
        "--llm_model", model,
        "--max_workers", str(max_workers),
    ]
    if high_quality:
        command.append("--hq")

    print(
        f"Running ShortsFlow: {candidate_count} candidates, {max_workers} render workers, "
        f"quality={quality}, preset={preset}, HQ enhancements={'on' if high_quality else 'off'}."
    )
    print("AI moment selection, 9:16 speaker-aware framing, animated Hormozi captions,")
    print("cold-open hooks, tightened pacing and audio cleanup.")
    print(f"Highlight model: local Ollama {model}.")
    returncode, diagnostic = run_streaming_command(
        command,
        cwd=ROOT,
        env=os.environ.copy(),
        timeout_seconds=4 * 60 * 60,
    )
    if returncode is None:
        fail("ShortsFlow exceeded its four-hour processing timeout and was stopped.")
    if returncode != 0:
        fail(
            "ShortsFlow failed during transcription, highlight selection, reframing or rendering. "
            "The live ShortsFlow output above contains the actual error.\n" + diagnostic[-6000:]
        )
    if not results_path.is_file():
        fail(f"ShortsFlow finished without its structured results file: {results_path}")

    try:
        payload = json.loads(results_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"ShortsFlow results.json is missing or invalid: {exc}")

    normalized = []
    for item in payload.get("clips", []):
        if not isinstance(item, dict):
            continue
        raw_path = str(item.get("video_path") or "").strip()
        if not raw_path:
            continue
        raw = Path(raw_path)
        candidates = (
            (raw,) if raw.is_absolute() else
            (raw, SHORTSFLOW_DIR / raw, SHORTSFLOW_DIR / raw.name, ROOT / raw)
        )
        actual = next((candidate.resolve() for candidate in candidates if candidate.is_file()), raw)
        normalized.append({
            "file": str(actual),
            "title": item.get("title") or f"Podcast highlight {item.get('clip_index', len(normalized) + 1)}",
            "hook": item.get("hook") or "",
            "score": item.get("viral_score", 0),
            "fallback": bool(item.get("fallback", False)),
            "notes": item.get("notes") or [],
            "reason": item.get("reason") or "",
        })

    print(f"ShortsFlow wrote {len(normalized)} candidate clips.")
    return {"outDir": str(SHORTSFLOW_DIR.resolve()), "clips": normalized}

def eligible_clips(manifest: dict) -> list[tuple[dict, Path]]:
    result: list[tuple[dict, Path]] = []
    out_dir = Path(manifest["outDir"])
    for clip in manifest.get("clips", []):
        if not isinstance(clip, dict):
            continue
        if clip.get("recommended") is False or clip.get("fallback") is True:
            continue

        qa = clip.get("qa") or {}
        if isinstance(qa, dict) and qa.get("status") in {"warn", "fail", "error"}:
            print(f"Skipping QA-warning clip: {clip.get('title', clip.get('file', 'untitled'))}")
            continue

        filename = clip.get("file")
        if not isinstance(filename, str) or not filename.strip():
            continue
        raw_path = Path(filename)
        path_candidates = (
            (raw_path,) if raw_path.is_absolute() else
            (raw_path, out_dir / raw_path, out_dir / raw_path.name, ROOT / raw_path)
        )
        path = next((candidate for candidate in path_candidates if candidate.is_file()), None)
        if path is None or path.suffix.lower() != ".mp4":
            continue

        try:
            probe = subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "format=duration:stream=codec_type,width,height",
                    "-of", "json",
                    str(path),
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=30,
            )
        except subprocess.TimeoutExpired:
            print(f"::warning::ffprobe timed out for {path.name}; skipping this clip.")
            continue
        if probe.returncode != 0:
            continue
        try:
            probe_data = json.loads(probe.stdout)
            duration = float(probe_data.get("format", {}).get("duration"))
            streams = probe_data.get("streams", [])
            video_stream = next(stream for stream in streams if stream.get("codec_type") == "video")
            has_audio = any(stream.get("codec_type") == "audio" for stream in streams)
            width = int(video_stream.get("width") or 0)
            height = int(video_stream.get("height") or 0)
            aspect_ratio = width / height if height else 0
        except (ValueError, TypeError, KeyError, StopIteration, json.JSONDecodeError):
            continue

        # Shorts must be genuinely vertical, not merely a landscape file that
        # happens to be a few pixels taller. Keep a tolerance for common 4:5
        # and 9:16 exports while rejecting square/landscape or tiny renders.
        valid_vertical = 0.45 <= aspect_ratio <= 0.70
        valid_resolution = width >= 360 and height >= 720
        if (
            path.stat().st_size < 100_000
            or not (10 <= duration <= 180)
            or not has_audio
            or not valid_vertical
            or not valid_resolution
        ):
            print(
                f"Skipping clip that failed MP4, audio, vertical aspect ratio, "
                f"minimum resolution or duration checks: {path.name} "
                f"({width}x{height}, {duration:.1f}s)."
            )
            continue

        clip = dict(clip)
        clip["_duration_seconds"] = duration
        clip["_width"] = width
        clip["_height"] = height
        clip["_aspect_ratio"] = round(aspect_ratio, 4)
        result.append((clip, path))

    result.sort(
        key=lambda pair: float(pair[0].get("score") or pair[0].get("viral_score") or 0),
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
    parser = argparse.ArgumentParser(description="Download and turn an authorized podcast into five YouTube Shorts.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--download-only", action="store_true", help="download and validate the source before installing/running the AI clipper")
    group.add_argument("--process-only", action="store_true", help="process the already-downloaded source at PODCAST_SOURCE_PATH")
    args = parser.parse_args()

    source_url = require_environment(
        require_processing=not args.download_only,
        allow_local_source=args.process_only,
    )
    if args.download_only:
        video_path = run_download(source_url)
        output_path = os.environ.get("GITHUB_OUTPUT")
        if output_path:
            with open(output_path, "a", encoding="utf-8") as output:
                output.write(f"source_path={video_path.resolve()}" + chr(10))
        print(f"Validated source ready for the clipping stage: {video_path.resolve()}")
        return

    if args.process_only:
        raw_source = os.environ.get("PODCAST_SOURCE_PATH", "").strip()
        video_path = Path(raw_source).expanduser() if raw_source else Path()
        if not raw_source or not video_path.is_file():
            fail("PODCAST_SOURCE_PATH is missing or does not point to the downloaded source file.")
    else:
        video_path = run_download(source_url)

    engine = os.environ.get("CLIP_ENGINE", "shortsflow").strip().lower()
    manifest = run_shortsflow(video_path) if engine == "shortsflow" else run_hotclip(video_path)
    usable = eligible_clips(manifest)

    print(f"{engine.capitalize()} produced {len(usable)} usable clips after quality checks.")
    if len(usable) < MIN_CLIPS_REQUIRED:
        fail(
            f"Only {len(usable)} clips passed the checks; five are required. "
            "No videos will be uploaded. Try a longer podcast or improve the source quality."
        )

    published = publish_five(usable, source_url)
    print(f"SUCCESS: published exactly {len(published)} podcast Shorts.")


if __name__ == "__main__":
    main()
