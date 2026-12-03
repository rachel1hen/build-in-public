"""Edge TTS voice-over plus captions taken from the same word boundaries.

No API key and no account. The caption timings come from the boundary events that
drive the audio, so a caption cannot drift off the words it belongs to.
"""
from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


@dataclass
class Utterance:
    """One spoken line: its audio, and the sentence timings that made it."""
    text: str
    audio: bytes = b""
    sentences: list[dict] = field(default_factory=list)
    duration: float = 0.0


async def _speak(text: str, voice: str, rate: str = "+0%") -> Utterance:
    import edge_tts

    out = Utterance(text=text)
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="SentenceBoundary")
    chunks: list[bytes] = []
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
        elif chunk["type"] == "SentenceBoundary":
            out.sentences.append(
                {
                    "text": chunk.get("text", "").strip(),
                    "offset": chunk["offset"] / 10_000_000,   # 100ns ticks -> seconds
                    "duration": chunk["duration"] / 10_000_000,
                }
            )
    out.audio = b"".join(chunks)
    if out.sentences:
        last = out.sentences[-1]
        out.duration = last["offset"] + last["duration"]
    return out


def speak(text: str, voice: str, out_mp3: Path, rate: str = "+0%") -> Utterance:
    """Speak one line and write its mp3."""
    out = asyncio.run(_speak(text, voice, rate))
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    out_mp3.write_bytes(out.audio)
    if out.duration < probe_duration(out_mp3):
        out.duration = probe_duration(out_mp3)
    return out


def sentences(text: str) -> list[str]:
    parts = [p.strip() for p in SENTENCE_SPLIT.split(text) if p.strip()]
    return parts or [text.strip()]


def caption_timings(utterance: Utterance, offset: float) -> list[dict]:
    """Captions straight from the engine's own sentence boundaries.

    The speech engine hands back the text and the timing of each sentence, so a
    caption cannot drift off the words it belongs to: both come from the same
    event.
    """
    out: list[dict] = []
    for event in utterance.sentences:
        if not event["text"]:
            continue
        out.append(
            {
                "text": event["text"],
                "start": offset + event["offset"],
                "end": offset + event["offset"] + event["duration"],
            }
        )
    return out


def write_srt(captions: list[dict], path: Path) -> None:
    def stamp(seconds: float) -> str:
        ms = int(round(seconds * 1000))
        h, ms = divmod(ms, 3_600_000)
        m, ms = divmod(ms, 60_000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    lines = []
    for i, c in enumerate(captions, 1):
        lines.append(str(i))
        lines.append(f"{stamp(c['start'])} --> {stamp(c['end'])}")
        lines.append(c["text"])
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def merge_audio(paths: list[Path], out_path: Path) -> float:
    """Join per-line mp3s into one file with ffmpeg and return its duration."""
    import subprocess

    out_path.parent.mkdir(parents=True, exist_ok=True)
    listing = out_path.with_suffix(".concat.txt")
    listing.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in paths), encoding="utf-8"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(listing), "-c", "copy", str(out_path)],
        check=True,
    )
    return probe_duration(out_path)


def probe_duration(path: Path) -> float:
    import subprocess

    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(res.stdout.strip())


def save_manifest(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
