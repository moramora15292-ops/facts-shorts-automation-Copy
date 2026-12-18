"""TikTok direct-post integration placeholder.

Do not enable until your TikTok app has Content Posting API access,
video.publish approval, OAuth authorization, and has passed the audit.
The official flow also requires fetching creator info and presenting
the creator's privacy/interaction settings and explicit consent.
"""
import os, sys
if os.getenv("ENABLE_TIKTOK","false").lower() != "true":
    print("TikTok disabled: enable only after app approval and audit.")
    sys.exit(0)
required=["TIKTOK_CLIENT_KEY","TIKTOK_CLIENT_SECRET","TIKTOK_ACCESS_TOKEN","TIKTOK_OPEN_ID"]
missing=[x for x in required if not os.getenv(x)]
if missing:
    raise SystemExit("Missing TikTok secrets: "+", ".join(missing))
raise SystemExit("TikTok credentials detected, but direct-post consent/creator-info UI is not implemented in this starter. Do not bypass TikTok's required creator settings and consent flow.")
