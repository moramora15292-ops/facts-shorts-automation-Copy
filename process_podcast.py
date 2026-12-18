import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

API_BASE = "https://api.openshorts.app"
OUTPUT = Path("output/podcast_clips")
OUTPUT.mkdir(parents=True, exist_ok=True)


def fail(message):
    print(f"::error::{message}")
    raise SystemExit(1)


def is_youtube_url(value):
    host = (urlparse(value).hostname or "").lower()
    return host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com")


def api_request(method, path, **kwargs):
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {os.environ['OPENSHORTS_API_KEY']}"
    headers.setdefault("Accept", "application/json")
    response = requests.request(method, API_BASE + path, headers=headers, timeout=90, **kwargs)
    if not response.ok:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        fail(f"OpenShorts API returned HTTP {response.status_code}: {detail}")
    return response


def youtube_client():
    required = ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        fail("Missing GitHub Actions secrets: " + ", ".join(missing))
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    return build("youtube", "v3", credentials=creds)


def upload_clip(youtube, clip, index, source_url):
    download_url = clip.get("download_url") or clip.get("video_url")
    if not download_url:
        fail(f"Clip {index} has no downloadable video URL.")

    headers = {}
    if download_url.startswith("/"):
        download_url = API_BASE + download_url
        headers["Authorization"] = f"Bearer {os.environ['OPENSHORTS_API_KEY']}"
    elif download_url.startswith(API_BASE + "/"):
        headers["Authorization"] = f"Bearer {os.environ['OPENSHORTS_API_KEY']}"

    path = OUTPUT / f"podcast-short-{index:02d}.mp4"
    with requests.get(download_url, headers=headers, stream=True, timeout=(30, 300)) as response:
        if not response.ok:
            fail(f"Could not download clip {index}: HTTP {response.status_code}")
        with path.open("wb") as file:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    file.write(chunk)
    if path.stat().st_size < 100_000:
        fail(f"Downloaded clip {index} is unexpectedly small; refusing to upload.")

    title = (clip.get("video_title_for_youtube_short") or clip.get("youtube_title")
             or clip.get("title") or f"Podcast Highlight #{index}").strip()
    title = re.sub(r"\s+", " ", title)
    if "#shorts" not in title.lower():
        title = (title[:88].rstrip() + " #Shorts")[:100]
    description = (
        "Podcast highlight.\n\n"
        f"Original video: {source_url}\n\n"
        "This clip is shared with permission from the rights holder.\n"
        "#Shorts #Podcast #PodcastClips"
    )
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": ["shorts", "podcast", "podcast clips"],
            "categoryId": "22",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(path), mimetype="video/mp4", resumable=True)
    result = youtube.videos().insert(
        part="snippet,status", body=body, media_body=media
    ).execute()
    video_id = result["id"]
    print(f"Published clip {index}: https://www.youtube.com/shorts/{video_id}")


def main():
    source_url = os.environ.get("PODCAST_URL", "").strip()
    rights_confirmed = os.environ.get("CONFIRM_RIGHTS", "").lower() == "true"

    if not source_url or not is_youtube_url(source_url):
        fail("Enter a valid YouTube video URL in the workflow input.")
    if not rights_confirmed:
        fail("Before processing, confirm you own the podcast or have permission to download, edit, and republish it.")
    if not os.environ.get("OPENSHORTS_API_KEY"):
        fail("Add OPENSHORTS_API_KEY in GitHub Settings > Secrets and variables > Actions.")

    print("Submitting podcast to OpenShorts; target is five clips.")
    response = api_request("POST", "/api/process", json={
        "url": source_url,
        "acknowledged": True,
        "target_clips": 5,
        "clip_min_seconds": 15,
        "clip_max_seconds": 60,
        "layouts": ["auto"],
        "output_format": "auto",
        "auto_hook": True,
    })
    job = response.json()

    if job.get("needs_confirmation"):
        fail("OpenShorts rejected the source resolution quality gate. No clips were published. Review the source quality before retrying.")
    job_id = job.get("job_id")
    if not job_id:
        fail(f"OpenShorts did not return a job ID: {job}")

    print(f"OpenShorts job created: {job_id}")
    deadline = time.time() + 3 * 60 * 60
    status = "queued"
    job_data = {}

    while time.time() < deadline:
        time.sleep(45)
        job_data = api_request("GET", f"/api/status/{job_id}").json()
        status = job_data.get("status", "unknown")
        print(f"OpenShorts status: {status}")
        if status == "completed":
            break
        if status == "failed":
            fail("OpenShorts processing failed: " + str(job_data.get("error") or job_data.get("logs") or "See OpenShorts job logs."))
        if status not in ("queued", "processing"):
            fail(f"OpenShorts returned an unexpected job status: {status}")
    else:
        fail("OpenShorts did not finish within three hours. Check the job in OpenShorts before retrying to avoid duplicate processing.")

    clips = (job_data.get("result") or {}).get("clips") or []
    if len(clips) < 5:
        fail(f"OpenShorts returned only {len(clips)} clips; five are required. No clips were published. Try a longer podcast or another source.")
    clips = clips[:5]
    if any(not (clip.get("download_url") or clip.get("video_url")) for clip in clips):
        fail("One or more of the first five clips has no download URL. No clips were published.")
    print("OpenShorts returned at least five clips; publishing exactly five.")

    youtube = youtube_client()
    for index, clip in enumerate(clips, start=1):
        upload_clip(youtube, clip, index, source_url)

    print(f"Finished: published {len(clips)} podcast Short(s).")


if __name__ == "__main__":
    main()
