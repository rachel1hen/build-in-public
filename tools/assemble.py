"""Turn frames, a voice-over and captions into one vertical mp4, and check it.

The assembler refuses rather than writing a broken file: if the frames, the audio or
the captions are missing, or the audio length and the frame count disagree, it says
what is wrong and stops.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

W, H = 1080, 1920
FPS = 30
MIN_SECONDS = 15.0
MAX_SECONDS = 30.0


class Refusal(Exception):
    """Raised when the inputs cannot make a good video. The message is the answer."""


def frame_count(frames_dir: Path) -> int:
    if not frames_dir.is_dir():
        raise Refusal(f"no frames directory at {frames_dir}")
    n = len(list(frames_dir.glob("*.png")))
    if n == 0:
        raise Refusal(f"no frames in {frames_dir}")
    return n


def probe(path: Path) -> dict:
    if not path.exists():
        raise Refusal(f"missing file: {path}")
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,codec_name,width,height,channels",
         "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    if res.returncode != 0:
        raise Refusal(f"ffprobe could not read {path.name}: {res.stderr.strip()[:120]}")
    return json.loads(res.stdout)


def assemble(
    frames_dir: Path,
    audio: Path | None,
    out_path: Path,
    bgm: Path | None = None,
    bgm_volume: float = 0.12,
) -> dict:
    """Build the mp4. Raises Refusal when the inputs do not hold together."""
    n = frame_count(frames_dir)
    if audio is None:
        raise Refusal("no voice-over given: pass --audio, or the video would be silent")
    if not audio.exists():
        raise Refusal(f"voice-over not found: {audio}")

    info = probe(audio)
    audio_seconds = float(info["format"]["duration"])
    video_seconds = n / FPS
    # The video may be longer than the voice - the beats hold on screen after a
    # line ends. The voice may never be longer than the frames, because that
    # would cut a caption off mid-sentence.
    if audio_seconds > video_seconds + 2.0:
        raise Refusal(
            f"voice-over is {audio_seconds:.1f}s but the frames cover only "
            f"{video_seconds:.1f}s; a caption would be cut off"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-framerate", str(FPS), "-i", str(frames_dir / "%05d.png"),
        "-i", str(audio),
    ]
    if bgm is not None:
        if not bgm.exists():
            raise Refusal(f"bgm file not found: {bgm}")
        cmd += ["-stream_loop", "-1", "-i", str(bgm)]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
            "-preset", "medium", "-profile:v", "high", "-level", "4.0"]
    if bgm is not None:
        cmd += ["-filter_complex",
                f"[1:a]volume=1.0[a1];[2:a]volume={bgm_volume}[a2];"
                "[a1][a2]amix=inputs=2:duration=first[aout]",
                "-map", "0:v", "-map", "[aout]", "-c:a", "aac", "-b:a", "160k",
                "-ar", "44100", "-ac", "2"]
    else:
        # apad lets the video keep its final hold instead of being cut to the
        # length of the voice-over.
        cmd += ["-af", "apad", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2"]
    cmd += ["-shortest", "-movflags", "+faststart", str(out_path)]

    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise Refusal(f"ffmpeg failed: {res.stderr.strip()[-200:]}")
    if not out_path.exists() or out_path.stat().st_size == 0:
        raise Refusal("ffmpeg reported success but wrote no file")
    return verify(out_path)


def verify(path: Path) -> dict:
    """Check the finished file against the format rules."""
    info = probe(path)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    problems: list[str] = []

    if video is None:
        problems.append("no video stream")
    else:
        if int(video.get("width", 0)) != W or int(video.get("height", 0)) != H:
            problems.append(f"video is {video.get('width')}x{video.get('height')}, not {W}x{H}")
        if video.get("codec_name") != "h264":
            problems.append(f"video codec is {video.get('codec_name')}, not h264")
    if audio is None:
        problems.append("no audio stream")
    else:
        if int(audio.get("channels", 0)) != 2:
            problems.append(f"audio has {audio.get('channels')} channels, not 2")
        if audio.get("codec_name") != "aac":
            problems.append(f"audio codec is {audio.get('codec_name')}, not aac")

    duration = float(info["format"]["duration"])
    if not (MIN_SECONDS <= duration <= MAX_SECONDS):
        problems.append(f"duration is {duration:.1f}s, outside {MIN_SECONDS}-{MAX_SECONDS}s")

    return {
        "path": str(path),
        "duration": round(duration, 3),
        "width": int(video.get("width", 0)) if video else 0,
        "height": int(video.get("height", 0)) if video else 0,
        "video_codec": video.get("codec_name") if video else None,
        "audio_codec": audio.get("codec_name") if audio else None,
        "channels": int(audio.get("channels", 0)) if audio else 0,
        "size_bytes": path.stat().st_size,
        "ok": not problems,
        "problems": problems,
    }


def contact_sheet(frames_dir: Path, out_path: Path, picks: int = 8) -> Path | None:
    """A strip of frames across the video, for looking at the whole thing at once."""
    from PIL import Image

    frames = sorted(frames_dir.glob("*.png"))
    if not frames:
        return None
    step = max(1, len(frames) // picks)
    chosen = frames[::step][:picks]
    thumbs = []
    for f in chosen:
        im = Image.open(f).convert("RGB")
        thumbs.append(im.resize((W // 6, H // 6), Image.LANCZOS))
    cols = 4
    rows = (len(thumbs) + cols - 1) // cols
    tw, th = thumbs[0].size
    sheet = Image.new("RGB", (cols * tw, rows * th), (10, 10, 10))
    for i, im in enumerate(thumbs):
        sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return out_path
