"""
Upload status: which of the channel's videos are scheduled, live or private, with times and views.

With the OAuth login (youtube_auth.py --login) it reads your own channel, including scheduled and
private uploads. Without it, it reads the public upload feed (no key needed), which shows only
public videos; pass the channel ID (UC...) for that.

Usage:
    python execution/upload_status.py [CHANNEL_ID] [--count N] [--feed]
"""

import argparse
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "utils"))
from youtube_auth import CLIENT_SECRETS_PATH, TOKEN_PATH, get_oauth_service  # noqa: E402

NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "m": "http://search.yahoo.com/mrss/"}


def from_api(count):
    yt, err = get_oauth_service(api=("youtube", "v3"))
    if err:
        sys.exit(f"{err['error']}. {err.get('fix', '')}")
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    items = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=count).execute()["items"]
    ids = ",".join(i["contentDetails"]["videoId"] for i in items)
    rows = []
    for v in yt.videos().list(part="snippet,status,statistics", id=ids).execute()["items"]:
        st = v["status"]
        if st.get("publishAt"):
            state, when = "scheduled", st["publishAt"]
        else:
            state, when = st["privacyStatus"], v["snippet"]["publishedAt"]
        if st.get("uploadStatus") not in (None, "processed", "uploaded"):
            state += f" ({st['uploadStatus']})"
        rows.append((when, state, v["statistics"].get("viewCount", "0"), v["id"], v["snippet"]["title"]))
    return rows


def from_feed(channel_id, count):
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    root = ET.parse(urllib.request.urlopen(url, timeout=20)).getroot()
    rows = []
    for e in root.findall("a:entry", NS)[:count]:
        stats = e.find("m:group/m:community/m:statistics", NS)
        rows.append((e.find("a:published", NS).text, "public", stats.get("views") if stats is not None else "?",
                     e.find("yt:videoId", NS).text, e.find("a:title", NS).text))
    return rows


def main():
    p = argparse.ArgumentParser(description="Show scheduled and live uploads")
    p.add_argument("channel", nargs="?", help="Channel ID (UC...), needed for the public feed")
    p.add_argument("--count", type=int, default=10)
    p.add_argument("--feed", action="store_true", help="Use the public feed even if logged in")
    a = p.parse_args()
    if not a.feed and (TOKEN_PATH.exists() or CLIENT_SECRETS_PATH.exists()):
        rows = from_api(a.count)
    elif a.channel:
        rows = from_feed(a.channel, a.count)
    else:
        sys.exit("Not logged in (run utils/youtube_auth.py --login) and no channel ID given for the public feed.")
    for when, state, views, vid, title in sorted(rows, reverse=True):
        local = datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone()
        print(f"{local:%Y-%m-%d %H:%M %Z}  {state:<10} {views:>7} views  https://youtu.be/{vid}  {title}")


if __name__ == "__main__":
    main()
