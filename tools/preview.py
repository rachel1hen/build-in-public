"""Print what is on screen at a moment in the episode.

A text preview of a frame, so the composition can be checked without opening the
video. Usage:
    python tools/preview.py --episode ep01 --at 0.5 4.2 12.0
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import episode  # noqa: E402
import termcap  # noqa: E402
import voice as voicelib  # noqa: E402


def load_captions(path: Path) -> list[dict]:
    # Read the shipped srt, so the preview shows what the video really carries.
    import re

    stamp = re.compile(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)")
    out = []
    block: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines() + [""]:
        if line.strip():
            block.append(line)
            continue
        if len(block) >= 3:
            m = stamp.search(block[1])
            if m:
                g = [int(x) for x in m.groups()]
                start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
                end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
                out.append({"text": "\n".join(block[2:]), "start": start, "end": end})
        block = []
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", default="ep01")
    ap.add_argument("--at", type=float, nargs="+", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    out_dir = Path(args.out) if args.out else ROOT / "out" / args.episode
    spec_path = ROOT / "episodes" / args.episode / "spec.json"
    ep = episode.Episode.load(spec_path, out_dir)
    raw = out_dir / "raw"
    for i, beat in enumerate(ep.beats):
        if not beat.cmd:
            continue
        path = raw / f"beat{i:02d}.ansi.txt"
        beat.outputs = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        beat.outputs.append("[exit 0]")

    # rebuild the timeline without speaking again
    captions = load_captions(out_dir / "captions.srt")
    beats = list(ep.beats)
    offset = 0.0
    for beat in beats:
        if beat.say:
            from importlib import import_module
            beat.duration = 0.0
    # use the manifest for the real beat lengths so the preview matches the build
    import json

    man = json.loads((out_dir / f"{args.episode}.json").read_text(encoding="utf-8"))
    for beat, m in zip(beats, man["beats"]):
        beat.start = m["start"]
        beat.duration = m["duration"]
        beat.type_end = min(beat.start + max(0.55, len(beat.cmd) * 0.012), beat.start + beat.duration * 0.5)
    ep.total = man["duration"]
    ep.beats = beats

    for t in args.at:
        rows, header, cursor = episode._visible_lines(ep, t)
        cap = episode._active_caption(captions, t)
        print(f"===== t = {t:.2f}s =====")
        print(f"header: {header}")
        print("-" * 62)
        for r in rows:
            line = "".join(s.text for s in r)
            print(line if line.strip() else "")
        print("-" * 62)
        print(f"caption: {cap if cap else '(none)'}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
