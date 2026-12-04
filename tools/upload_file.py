#!/usr/bin/env python3
"""Put a file on this channel.

A resumable upload, because the film is nearly half a gigabyte and a single
request would not survive the trip.

    YT_TOKEN_FILE=/path/to/token.json python tools/upload_file.py \
        --file out/the-knock.mp4 --title "The Knock" --category 1

The channel's AI narration is declared in the upload, the same way the
episodes declare it.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).resolve().parent.parent

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.force-ssl"]


def credentials() -> Credentials:
    raw = os.environ.get("YT_TOKEN_JSON", "").strip()
    if raw:
        info = json.loads(raw)
    else:
        path = os.environ.get("YT_TOKEN_FILE", "").strip()
        if not path:
            sys.exit("set YT_TOKEN_JSON or YT_TOKEN_FILE")
        info = json.loads(Path(path).read_text(encoding="utf-8"))
    creds = Credentials.from_authorized_user_info(info, SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return creds


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--description", default="")
    ap.add_argument("--category", default="1", help="1 is Film & Animation")
    ap.add_argument("--privacy", default="unlisted", choices=["public", "unlisted", "private"])
    ap.add_argument("--playlist", default="", help="the playlist to add it to")
    args = ap.parse_args()

    video = Path(args.file)
    if not video.exists():
        sys.exit(f"no such file: {video}")
    title = args.title or video.stem
    size = video.stat().st_size

    youtube = build("youtube", "v3", credentials=credentials(), cache_discovery=False)
    print(f"uploading {video.name} ({size/1e6:.0f} MB) as {args.privacy}", flush=True)

    upload = MediaFileUpload(str(video), mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    request = youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": title,
                "description": args.description,
                "categoryId": args.category,
            },
            "status": {
                "privacyStatus": args.privacy,
                "containsSyntheticMedia": True,
                "selfDeclaredMadeForKids": False,
            },
        },
        media_body=upload,
    )
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"  {status.progress()*100:.0f}%", flush=True)

    print(json.dumps({
        "id": response["id"],
        "title": response["snippet"]["title"],
        "url": f"https://youtu.be/{response['id']}",
        "privacy": response["status"]["privacyStatus"],
    }, indent=1))

    playlist = args.playlist or os.environ.get("YT_PLAYLIST_ID", "").strip()
    if playlist:
        youtube.playlistItems().insert(
            part="snippet",
            body={"snippet": {"playlistId": playlist,
                          "resourceId": {"kind": "youtube#video", "videoId": response["id"]}}},
        ).execute()
        print(f"added to playlist {playlist}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
