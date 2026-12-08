"""
Upload a video, or change an uploaded video's privacy, with the OAuth login (youtube_auth.py --login).

The song has to be in the file: YouTube's in-app music can't be added through the API.

Usage:
    python execution/upload_video.py FILE --title T [--description D] [--tags a,b]
        [--privacy private|unlisted|public] [--publish-at 2026-12-08T17:45:00-07:00] [--category 2]
    python execution/upload_video.py --id VIDEO_ID --privacy private
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "utils"))
from youtube_auth import get_oauth_service  # noqa: E402


def main():
    p = argparse.ArgumentParser(description="Upload a video or change its privacy")
    p.add_argument("file", nargs="?")
    p.add_argument("--id", help="Change privacy of this existing video instead of uploading")
    p.add_argument("--title")
    p.add_argument("--description", default="")
    p.add_argument("--tags", default="", help="Comma-separated")
    p.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    p.add_argument("--publish-at", help="Schedule (ISO 8601 with offset); uploads as private until then")
    p.add_argument("--category", default="2", help="Category ID (2 = Autos & Vehicles)")
    a = p.parse_args()

    yt, err = get_oauth_service(api=("youtube", "v3"))
    if err:
        sys.exit(f"{err['error']}. {err.get('fix', '')}")

    if a.id:
        v = yt.videos().list(part="status", id=a.id).execute()["items"][0]
        status = {"privacyStatus": a.privacy, "selfDeclaredMadeForKids": v["status"].get("selfDeclaredMadeForKids", False)}
        yt.videos().update(part="status", body={"id": a.id, "status": status}).execute()
        print(f"{a.id}: {a.privacy}")
        return

    if not a.file or not a.title:
        p.error("FILE and --title are needed to upload")
    from googleapiclient.http import MediaFileUpload

    status = {"privacyStatus": "private" if a.publish_at else a.privacy, "selfDeclaredMadeForKids": False}
    if a.publish_at:
        status["publishAt"] = a.publish_at
    body = {
        "snippet": {"title": a.title, "description": a.description, "categoryId": a.category,
                    "tags": [t.strip() for t in a.tags.split(",") if t.strip()]},
        "status": status,
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(a.file, chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    print(f"https://youtu.be/{resp['id']}  {resp['status']['privacyStatus']}"
          + (f"  publishes {a.publish_at}" if a.publish_at else ""))


if __name__ == "__main__":
    main()
