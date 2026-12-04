#!/usr/bin/env python3
"""Publish a finished episode to this channel, from a CI runner.

Everything the video needs has already been built by the other jobs. This one
takes the finished mp4, gives it the title from the episode spec, the category,
the playlist, and the AI-voice disclosure, and puts it on the channel.

The token comes in as a secret: `YT_TOKEN_JSON` holds the authorized user
credentials, and nothing credential-shaped is ever written to the repository.

    python tools/publish_episode.py --episode ep02 --out out/ep02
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
CATEGORY = "28"          # Science & Technology


def credentials() -> Credentials:
    raw = os.environ.get("YT_TOKEN_JSON", "").strip()
    if not raw:
        sys.exit("YT_TOKEN_JSON is not set - the channel token secret is missing")
    creds = Credentials.from_authorized_user_info(json.loads(raw), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return creds


def description(spec: dict, repo_url: str) -> str:
    """What the episode is, and what was real about it."""
    beats = [b for b in spec.get("beats", []) if b.get("say")]
    hook = beats[0]["say"] if beats else spec.get("title", "")
    what = beats[1]["say"] if len(beats) > 1 else ""
    lines = [
        hook,
        "",
        what,
        "",
        f"The repository: {repo_url}",
        "",
        "Every number and every line of output on screen came from the GitHub API:",
        "the terminal in the video runs the very commands that fetch them.",
        "The voice is a clone. No key, no token and no account ever appears on screen.",
    ]
    return "\n".join(lines).strip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", default="ep02")
    ap.add_argument("--out", default="")
    ap.add_argument("--repo-url", default="")
    ap.add_argument("--private", action="store_true", help="upload as private")
    args = ap.parse_args()

    out = Path(args.out) if args.out else ROOT / "out" / args.episode
    spec_path = out / "spec.json"
    if not spec_path.exists():
        spec_path = ROOT / "episodes" / args.episode / "spec.json"
    video = out / f"{args.episode}.mp4"
    if not video.exists():
        sys.exit(f"no finished video at {video}")

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    repo_url = args.repo_url or os.environ.get("YT_REPO_URL", "")

    youtube = build("youtube", "v3", credentials=credentials(), cache_discovery=False)
    title = spec.get("title", args.episode)
    if len(title) > 100:
        title = title[:97] + "..."

    request = youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": title,
                "description": description(spec, repo_url),
                "categoryId": CATEGORY,
            },
            "status": {
                "privacyStatus": "private" if args.private else "public",
                # the narration is a cloned voice, and that is declared here
                "containsSyntheticMedia": True,
                "selfDeclaredMadeForKids": False,
            },
        },
        media_body=MediaFileUpload(str(video), mimetype="video/mp4", resumable=True),
    ).execute()

    playlist = os.environ.get("YT_PLAYLIST_ID", "").strip()
    if playlist:
        youtube.playlistItems().insert(
            part="snippet",
            body={"snippet": {"playlistId": playlist,
                              "resourceId": {"kind": "youtube#video", "videoId": request["id"]}}},
        ).execute()

    print(json.dumps({
        "id": request["id"],
        "title": title,
        "url": f"https://youtu.be/{request['id']}",
        "playlist": playlist or "none",
        "privacy": "private" if args.private else "public",
    }, indent=1))

    log = ROOT / "episodes" / "published.jsonl"
    with log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"id": request["id"], "title": title,
                                 "episode": args.episode}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
