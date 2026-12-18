import json, os
from pathlib import Path
from datetime import datetime, timezone
p=Path("dashboard/status.json")
p.parent.mkdir(exist_ok=True)
try: data=json.loads(p.read_text())
except Exception: data={"runs":[]}
data["runs"].insert(0,{
 "time":datetime.now(timezone.utc).isoformat(),
 "status":os.getenv("RUN_STATUS","unknown"),
 "message":os.getenv("RUN_MESSAGE",""),
 "youtube_id":os.getenv("YOUTUBE_VIDEO_ID","")
})
data["runs"]=data["runs"][:100]
p.write_text(json.dumps(data,indent=2))
