"""The proof checks: claims the stages cannot see for themselves.

  1. The capture tool really runs commands, so the planted run must show the
     wrong number and the clean run the right one.
  2. The assembler refuses and says why when the inputs do not hold together.
  3. The caption count equals the number of sentences the speech engine spoke.

    python tools/proof.py --episode ep01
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
import termcap  # noqa: E402
import voice as voicelib  # noqa: E402


def proof_capture(out_dir: Path) -> dict:
    """A planted number and a clean number must come out different."""
    raw = out_dir / "raw"
    cases = [
        ("planted", "python -c \"print('credits used: 999')\"", "999"),
        ("clean", "python -c \"print('credits used: 0')\"", "0"),
    ]
    rows = []
    for tag, cmd, expected in cases:
        step = termcap.capture(cmd, str(ROOT), raw, f"proof-{tag}")
        text = "\n".join(step.lines)
        # the number must be in the captured text AND in the lines the renderer
        # would put on screen
        spans = []
        for line in step.lines:
            spans.extend(termcap.ansi_to_spans(line))
        on_screen = "".join(s.text for s in spans)
        rows.append(
            {
                "case": tag,
                "command": cmd,
                "expected_number": expected,
                "in_captured_text": expected in text,
                "in_rendered_lines": expected in on_screen,
                "on_screen": on_screen.strip(),
                "exit_code": step.exit_code,
            }
        )
    planted = rows[0]
    clean = rows[1]
    planted_ok = planted["in_rendered_lines"] and planted["expected_number"] == "999"
    clean_ok = clean["in_rendered_lines"] and clean["expected_number"] == "0"
    clean_free_of_plant = "999" not in clean["on_screen"]
    return {
        "cases": rows,
        "planted_shows_its_number": planted_ok,
        "clean_shows_its_number": clean_ok,
        "clean_does_not_show_the_planted_number": clean_free_of_plant,
        "ok": planted_ok and clean_ok and clean_free_of_plant,
    }


def proof_refusal(out_dir: Path) -> dict:
    """The assembler must refuse and explain, not write a silent file."""
    frames = out_dir / "ep01" / "frames"
    target = out_dir / "proof-assembler" / "should-not-exist.mp4"
    message = ""
    try:
        assemble.assemble(frames, None, target)
    except assemble.Refusal as exc:
        message = str(exc)
    except Exception as exc:  # a crash is not a refusal
        message = f"WRONG KIND OF FAILURE: {type(exc).__name__}: {exc}"
    return {
        "message": message,
        "refused": message.startswith("no voice-over"),
        "wrote_nothing": not target.exists(),
        "ok": message.startswith("no voice-over") and not target.exists(),
    }


def proof_captions(ep_id: str, out_dir: Path) -> dict:
    """The caption count must equal the sentences the engine spoke."""
    manifest = json.loads((out_dir / ep_id / f"{ep_id}.json").read_text(encoding="utf-8"))
    srt = (out_dir / ep_id / "captions.srt").read_text(encoding="utf-8")
    blocks = [b for b in srt.split("\n\n") if b.strip()]
    spoken = 0
    for beat in manifest["beats"]:
        spoken += beat.get("sentences", 0)
    captions = len(blocks)
    return {
        "captions_in_srt": captions,
        "manifest_caption_count": manifest["caption_count"],
        "spoken_sentences": spoken,
        "ok": captions == manifest["caption_count"] and (spoken == 0 or captions == spoken),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", default="ep01")
    args = ap.parse_args()
    out = ROOT / "out"
    out.mkdir(exist_ok=True)

    results = {
        "capture_runs_commands": proof_capture(out),
        "assembler_refuses": proof_refusal(out),
        "captions_match_speech": proof_captions(args.episode, out),
    }
    for name, res in results.items():
        (out / f"proof-{name.replace('_', '-')}.json").write_text(
            json.dumps(res, indent=2), encoding="utf-8"
        )
    print(json.dumps(results, indent=2))
    return 0 if all(r["ok"] for r in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
