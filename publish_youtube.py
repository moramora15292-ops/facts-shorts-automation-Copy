import os, json
from pathlib import Path
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT=Path(__file__).resolve().parents[1]
item=json.loads((ROOT/"output/current.json").read_text(encoding="utf-8"))
creds=Credentials(
    token=None,
    refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["YOUTUBE_CLIENT_ID"],
    client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
    scopes=["https://www.googleapis.com/auth/youtube.upload"],
)
youtube=build("youtube","v3",credentials=creds)
body={
 "snippet":{"title":"Amazing Fact You Probably Didn't Know! #Shorts",
            "description":item["fact"]+"\n\nSource: "+item["source"]+"\n\n#shorts #facts #science",
            "tags":["facts","science","shorts"],"categoryId":"27"},
 "status":{"privacyStatus":"public","selfDeclaredMadeForKids":False}
}
media=MediaFileUpload(str(ROOT/"output/short.mp4"), mimetype="video/mp4", resumable=True)
response=youtube.videos().insert(part="snippet,status",body=body,media_body=media).execute()
print("YOUTUBE_VIDEO_ID="+response["id"])
