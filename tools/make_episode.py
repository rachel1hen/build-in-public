"""Build one episode end to end.

    python tools/make_episode.py --episode ep01

Steps: capture -> voice -> render -> assemble. Each writes its own output and reads
the previous step's. A failure at any step stops the run and prints what broke.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import assemble  # noqa: E402
import episode  # noqa: E402
import voice as voicelib  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True, help="episode id, e.g. ep01")
    ap.add_argument("--spec", default=None, help="path to the episode json")
    ap.add_argument("--out", default=None, help="output folder")
    ap.add_argument("--bgm", default=None, help="optional music bed")
    ap.add_argument("--band-style", default=None, choices=["bar", "rule"],
                    help="caption band style")
    ap.add_argument("--mascot", default=None, choices=["none", "dancer", "portrait"],
                    help="the small character in the corner of the terminal")
    ap.add_argument("--skip-capture", action="store_true",
                    help="reuse the output of an earlier capture run")
    args = ap.parse_args()

    spec_path = Path(args.spec) if args.spec else ROOT / "episodes" / args.episode / "spec.json"
    out_dir = Path(args.out) if args.out else ROOT / "out" / args.episode
    if not spec_path.exists():
        print(f"no spec at {spec_path}")
        return 2

    ep = episode.Episode.load(spec_path, out_dir)
    if args.band_style:
        ep.band_style = args.band_style
    if args.mascot:
        ep.mascot = args.mascot
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] capture: {sum(1 for b in ep.beats if b.cmd)} real commands")
    if not args.skip_capture:
        episode.capture_all(ep)
    else:
        raw = out_dir / "raw"
        for i, beat in enumerate(ep.beats):
            if not beat.cmd:
                continue
            path = raw / f"beat{i:02d}.ansi.txt"
            beat.outputs = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
            beat.outputs.append("[exit 0]")

    print(f"[2/4] voice: {sum(1 for b in ep.beats if b.say)} lines")
    captions = episode.voice_all(ep)
    episode.lay_out(ep)
    print(f"      total {ep.total:.1f}s, {len(captions)} caption lines")

    print(f"[3/4] render: {episode.FPS} fps")
    frames = episode.render_frames(ep, captions)
    print(f"      {frames} frames")

    print("[4/4] assemble")
    audio = out_dir / "audio" / "voice.mp3"
    try:
        result = assemble.assemble(
            out_dir / "frames", audio, out_dir / f"{ep.id}.mp4",
            bgm=Path(args.bgm) if args.bgm else None,
        )
    except assemble.Refusal as exc:
        print(f"REFUSED: {exc}")
        return 1

    sheet = assemble.contact_sheet(out_dir / "frames", out_dir / f"sheet-{ep.id}.png")
    man = episode.manifest(ep, captions, frames)
    voicelib.save_manifest(out_dir / f"{ep.id}.json", man)
    print(json.dumps(result, indent=2))
    print(f"sheet: {sheet}")
    if not result["ok"]:
        print("PROBLEMS:")
        for p in result["problems"]:
            print(f"  - {p}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
