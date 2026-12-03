"""Episode spec, timeline and frame rendering.

Order: capture (real commands run) -> voice -> render -> assemble.
The voice runs before the render because the caption band needs the word timings,
and the terminal animation is paced to fit inside each spoken beat.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

import termcap
import voice as voicelib

ROOT = Path(__file__).resolve().parent.parent

FPS = 30
TYPE_MS = 12          # world motion: type out at 12 ms per character
MIN_TYPING = 0.55
MAX_TYPING_SHARE = 0.5


@dataclass
class Beat:
    say: str = ""
    caption: str = ""
    cmd: str = ""
    cwd: str = ""
    label: str = ""
    dwell: float = 0.45
    # filled in during the build
    duration: float = 0.0
    start: float = 0.0
    type_end: float = 0.0
    outputs: list[str] = field(default_factory=list)
    audio: str = ""
    sentences: int = 0
    # a picture shown in the terminal while this beat plays: the screenshot of
    # the repository the episode is about
    image: str = ""


@dataclass
class Episode:
    id: str
    title: str
    voice_name: str
    band_style: str
    beats: list[Beat]
    out_dir: Path
    mascot: str = "dancer"

    @staticmethod
    def load(spec_path: Path, out_dir: Path) -> "Episode":
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        beats = [
            Beat(
                say=b.get("say", ""),
                caption=b.get("caption") or b.get("say", ""),
                cmd=b.get("cmd", ""),
                cwd=b.get("cwd", ""),
                label=b.get("label", ""),
                dwell=float(b.get("dwell", 0.45)),
                image=str((b.get("image") or "")),
            )
            for b in spec["beats"]
        ]
        return Episode(
            id=spec["id"],
            title=spec["title"],
            voice_name=spec.get("voice", "en-US-GuyNeural"),
            band_style=spec.get("band_style", "bar"),
            beats=beats,
            out_dir=out_dir,
            mascot=spec.get("mascot", "dancer"),
        )


def capture_all(ep: Episode) -> None:
    """Run every command for real. Nothing here is a recording."""
    raw = ep.out_dir / "raw"
    root = Path(__file__).resolve().parent.parent
    # The project's own interpreter answers to `python` during the capture, so
    # the command on screen reads the way a developer would type it. On CI the
    # system python already is the right one.
    venv = root / ".venv" / ("Scripts" if os.name == "nt" else "bin")
    path_prefix = str(venv) if venv.exists() else ""
    for i, beat in enumerate(ep.beats):
        if not beat.cmd:
            continue
        step = termcap.capture(
            beat.cmd, beat.cwd or str(root), raw, f"beat{i:02d}",
            path_prefix=path_prefix,
        )
        beat.outputs = step.lines
        beat.outputs.append(f"[exit {step.exit_code}]")


def voice_all(ep: Episode) -> list[dict]:
    """Speak every line and collect the captions from the engine's own boundaries."""
    if os.environ.get("EPISODE_VOICE") == "clone":
        return voice_all_cloned(ep)
    audio_dir = ep.out_dir / "audio"
    captions: list[dict] = []
    parts: list[Path] = []
    offset = 0.0
    for i, beat in enumerate(ep.beats):
        if not beat.say:
            continue
        mp3 = audio_dir / f"beat{i:02d}.mp3"
        utt = voicelib.speak(beat.say, ep.voice_name, mp3)
        beat.audio = str(mp3)
        parts.append(mp3)
        beat_captions = voicelib.caption_timings(utt, offset)
        captions.extend(beat_captions)
        beat.sentences = len(beat_captions)
        beat.duration = max(utt.duration, voicelib.probe_duration(mp3))
        offset += beat.duration
    if parts:
        voicelib.merge_audio(parts, audio_dir / "voice.mp3")
    voicelib.write_srt(captions, ep.out_dir / "captions.srt")
    return captions


def voice_all_cloned(ep: Episode) -> list[dict]:
    """Speak every line in the cloned voice.

    The same contract as the stock voice: one file per line, one merged track,
    and one caption per line that starts when the line starts. The difference
    is where the voice comes from - a reference clip held in the secrets rather
    than a stock engine.
    """
    import subprocess

    import clone_voice

    audio_dir = ep.out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    work = audio_dir / "_work"
    work.mkdir(exist_ok=True)

    reference = clone_voice.decode_reference(dict(os.environ), work)
    model = clone_voice.load_model("cpu")

    captions: list[dict] = []
    parts: list[Path] = []
    offset = 0.0
    for i, beat in enumerate(ep.beats):
        if not beat.say:
            continue
        wav = audio_dir / f"beat{i:02d}.wav"
        length = clone_voice.speak(model, reference, beat.say, wav)
        beat.audio = str(wav)
        parts.append(wav)
        captions.append({"text": beat.say, "start": round(offset, 3),
                         "end": round(offset + length, 3)})
        beat.sentences = 1
        beat.duration = length
        offset += length
        print(f"      line {i}: {length:.2f}s  {beat.say[:52]}", flush=True)

    if parts:
        listing = audio_dir / "concat.txt"
        listing.write_text("\n".join(f"file '{p.as_posix()}'" for p in parts), encoding="utf-8")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
             "-i", str(listing), "-c:a", "libmp3lame", "-b:a", "192k",
             str(audio_dir / "voice.mp3")],
            check=True,
        )
    voicelib.write_srt(captions, ep.out_dir / "captions.srt")
    return captions


def lay_out(ep: Episode) -> None:
    """Place every beat on the timeline and pace the typing inside it."""
    t = 0.0
    for beat in ep.beats:
        beat.start = t
        cmd_time = len(beat.cmd) * TYPE_MS / 1000 if beat.cmd else 0.0
        need = beat.duration + beat.dwell
        if beat.cmd:
            typing = min(max(cmd_time, MIN_TYPING), need * MAX_TYPING_SHARE)
            beat.type_end = beat.start + typing
            reveal = max(0.25, need - typing)
            per_line = reveal / max(1, len(beat.outputs))
            beat.duration = need
        else:
            beat.duration = max(beat.duration, 0.9) + beat.dwell
        t += beat.duration
    ep.total = t


def _visible_lines(ep: Episode, t: float) -> tuple[list[list[termcap.Span]], str, bool]:
    """The terminal state at time t: the lines, the header, and cursor state."""
    rows: list[list[termcap.Span]] = []
    header = "terminal"
    cursor = True
    # A dim breadcrumb sits at the top from the first frame, so the window never
    # reads as an empty black screen before the first command arrives.
    rows.append([termcap.Span(f"{ep.id} - {ep.title}", termcap.MUTE)])
    rows.append([termcap.Span("-" * termcap.COLS, (42, 42, 42))])
    for beat in ep.beats:
        if t < beat.start:
            break
        if beat.label:
            header = beat.label
        if beat.cmd:
            typed = ""
            if t < beat.type_end:
                k = int((t - beat.start) / (TYPE_MS / 1000))
                typed = beat.cmd[:k]
            else:
                typed = beat.cmd
            rows.append([termcap.Span(f"$ ", termcap.ACCENT, True),
                         termcap.Span(typed, termcap.INK, True)])
            shown = 0
            if t >= beat.type_end:
                elapsed = t - beat.type_end
                per_line = 0.0
                if beat.outputs:
                    per_line = max(0.12, (beat.duration - beat.dwell) / len(beat.outputs))
                shown = min(len(beat.outputs), int(elapsed / per_line) + 1)
            for line in beat.outputs[:shown]:
                for wrapped in termcap.wrap_spans(termcap.ansi_to_spans(line), termcap.COLS):
                    rows.append(wrapped)
        elif beat.say and t < beat.start + beat.duration:
            pass
    # keep the last lines that fit
    max_rows = (termcap.H - termcap.BAND_H - termcap.BODY_TOP - 40) // termcap.LINE_H
    rows = rows[-max_rows:]
    return rows, header, cursor


def _active_caption(captions: list[dict], t: float) -> str | None:
    for cap in captions:
        if cap["start"] - 0.06 <= t <= cap["end"] + 0.18:
            return cap["text"]
    return None


def _active_image(ep: Episode, t: float) -> str | None:
    """The picture on screen at time t, if the beat playing has one."""
    for beat in ep.beats:
        if not beat.image:
            continue
        if beat.start <= t < beat.start + beat.duration:
            path = Path(beat.image)
            if not path.is_absolute():
                path = ROOT / path
            return str(path) if path.exists() else None
    return None


def render_frames(ep: Episode, captions: list[dict]) -> int:
    """Write one PNG per frame and the timing manifest beside them."""
    frames_dir = ep.out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("*.png"):
        old.unlink()
    total = int(math.ceil(ep.total * FPS))
    for n in range(total):
        t = n / FPS
        lines, header, cursor = _visible_lines(ep, t)
        cap = _active_caption(captions, t)
        img = termcap.draw_frame(
            lines, cursor, header, cap, band_style=ep.band_style,
            mascot=ep.mascot, mascot_phase=t, image=_active_image(ep, t)
        )
        img.save(frames_dir / f"{n:05d}.png")
    return total


def manifest(ep: Episode, captions: list[dict], frames: int) -> dict:
    words = sum(len(c["text"].split()) for c in captions)
    return {
        "id": ep.id,
        "title": ep.title,
        "duration": round(ep.total, 3),
        "frames": frames,
        "fps": FPS,
        "caption_count": len(captions),
        "caption_words": words,
        "beats": [
            {
                "cmd": b.cmd,
                "start": round(b.start, 3),
                "duration": round(b.duration, 3),
                "output_lines": len(b.outputs),
                "exit": b.outputs[-1] if b.outputs else None,
                "sentences": b.sentences,
            }
            for b in ep.beats
        ],
    }
