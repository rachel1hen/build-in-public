"""Push the project to GitHub and run the workflow.

Needs `gh` to be logged in first. If it is not, this prints the one command to
run and stops.

    python tools/publish.py            # create if needed, push, trigger the build
    python tools/publish.py --private  # same, but a private repository
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_NAME = "build-in-public"


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    print(f"$ {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if res.stdout.strip():
        print(res.stdout.strip())
    if res.returncode != 0 and res.stderr.strip():
        print(res.stderr.strip()[:400])
    if check and res.returncode != 0:
        raise SystemExit(f"failed: {cmd[0]}")
    return res


def logged_in() -> bool:
    res = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True)
    return res.returncode == 0


def repo_exists() -> bool:
    res = subprocess.run(
        ["gh", "repo", "view", REPO_NAME], capture_output=True, text=True
    )
    return res.returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--private", action="store_true", help="make the repo private")
    ap.add_argument("--episode", default="ep01", help="episode to build in CI")
    ap.add_argument("--no-trigger", action="store_true", help="push without running CI")
    args = ap.parse_args()

    if not logged_in():
        print("gh is not logged in. Run this in your own terminal once:")
        print("    gh auth login --hostname github.com --git-protocol https --web")
        print("then run this script again.")
        return 2

    if repo_exists():
        print(f"{REPO_NAME} already exists on GitHub")
    else:
        visibility = "--private" if args.private else "--public"
        run(["gh", "repo", "create", REPO_NAME, visibility,
             "--description",
             "A developer-facing YouTube channel built from real work. Every episode shows a real terminal running real commands.",
             "--source", ".", "--remote", "origin", "--push"])
        print(f"created {REPO_NAME}")

    run(["git", "push", "-u", "origin", "main"])
    run(["gh", "workflow", "enable", "build-episode.yml"])
    if not args.no_trigger:
        run(["gh", "workflow", "run", "build-episode.yml",
             "-f", f"episode={args.episode}"])
        print(f"CI is building {args.episode}")
    print("\ndone")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
