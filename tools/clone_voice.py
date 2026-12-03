#!/usr/bin/env python3
"""Speak a script in a cloned voice, on a machine with no GPU.

The reference clip is a repo secret, so the voice never sits in the repository.
It is decoded, the model reads it, and every sentence is spoken on its own and
measured on its own - which is what lets the captions land on the words they
belong to without any forced alignment.

    python tools/clone_voice.py --text "First line. Second line."
    python tools/clone_voice.py --file script.txt --out out/ep02/voice

Needs the VOICE_REF_B64 secret in the environment (base64 of a small opus file)
and chatterbox-tts installed.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def decode_reference(env: dict[str, str], work: Path) -> Path:
    """Turn the secret back into the wav the model reads."""
    raw = env.get("VOICE_REF_B64", "").strip()
    if not raw:
        sys.exit("VOICE_REF_B64 is not set - the voice reference secret is missing")
    blob = base64.b64decode(raw)
    opus = work / "reference.opus"
    opus.write_bytes(blob)
    wav = work / "reference.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(opus),
         "-ac", "1", "-ar", "24000", str(wav)],
        check=True,
    )
    return wav


def sentences(text: str) -> list[str]:
    parts = [p.strip() for p in SENTENCE_SPLIT.split(text.replace("\n", " ")) if p.strip()]
    return parts or [text.strip()]


def load_model(device: str = "cpu"):
    """The model, on the cpu. There is no gpu in this pipeline."""
    import torch
    from chatterbox.tts import ChatterboxTTS

    torch.manual_seed(0)
    print("loading the model on cpu", flush=True)
    return ChatterboxTTS.from_pretrained(device=device)


def speak(model, reference: Path, text: str, out_path: Path, temperature: float = 0.7) -> float:
    """Speak one line and write it. Returns its length in seconds."""
    wav = model.generate(text, audio_prompt_path=str(reference), temperature=temperature)
    audio = wav.squeeze().cpu().numpy() if hasattr(wav, "squeeze") else wav
    return write_wav(out_path, audio)


def write_wav(path: Path, samples, sample_rate: int = 24000) -> float:
    """Write one sentence's audio and return its length in seconds."""
    import numpy as np

    array = np.asarray(samples, dtype="float32").reshape(-1)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes((np.clip(array, -1.0, 1.0) * 32767.0).astype("<i2").tobytes())
    return len(array) / float(sample_rate)


def stamp(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default="", help="the script to speak")
    ap.add_argument("--file", default="", help="a file holding the script")
    ap.add_argument("--out", default=str(ROOT / "out" / "voice"), help="where the wavs land")
    ap.add_argument("--reference", default="", help="a wav to use instead of the secret")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    if args.file:
        script = Path(args.file).read_text(encoding="utf-8").strip()
    elif args.text:
        script = args.text.strip()
    else:
        sys.exit("pass --text or --file")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    work = out / "_work"
    work.mkdir(exist_ok=True)

    if args.reference:
        reference = Path(args.reference)
    else:
        reference = decode_reference(dict(os.environ), work)

    import torch

    torch.manual_seed(args.seed)
    model = load_model("cpu")
    print(f"reference: {reference.stat().st_size} bytes", flush=True)

    lines = sentences(script)
    captions: list[dict] = []
    clock = 0.0
    for i, line in enumerate(lines):
        length = speak(model, reference, line, out / f"line{i:02d}.wav", args.temperature)
        captions.append({"index": i, "text": line, "start": round(clock, 3),
                         "end": round(clock + length, 3),
                         "file": f"line{i:02d}.wav"})
        clock += length
        print(f"  [{i}] {length:.2f}s  {line[:60]}", flush=True)

    srt = []
    for i, cap in enumerate(captions, 1):
        srt.append(str(i))
        srt.append(f"{stamp(cap['start'])} --> {stamp(cap['end'])}")
        srt.append(cap["text"])
        srt.append("")
    (out / "captions.srt").write_text("\n".join(srt), encoding="utf-8")

    manifest = {
        "voice": "cloned from the repo secret reference",
        "device": "cpu",
        "sentences": len(captions),
        "duration": round(clock, 3),
        "lines": captions,
    }
    (out / "voice.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                                     encoding="utf-8")
    print(f"wrote {len(captions)} lines, {clock:.2f}s, {out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
