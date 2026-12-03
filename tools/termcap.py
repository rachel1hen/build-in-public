"""Capture real command output and render it as terminal frames.

World: Industrial terminal (bg #0A0A0A, panel #141414, ink #EDEDED, mute #8A8A8A,
accent #FF4D00, ok #39D98A, hairline #2A2A2A). Consolas only, zero radius, 1px borders.

The commands are run for real. Nothing here replays a recording.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------- palette ----
BG = (10, 10, 10)
PANEL = (20, 20, 20)
INK = (237, 237, 237)
MUTE = (138, 138, 138)
ACCENT = (255, 77, 0)
OK = (57, 217, 138)
HAIR = (42, 42, 42)
WHITE = (255, 255, 255)
RED = (255, 107, 90)
YELLOW = (212, 167, 44)
BLUE = (111, 177, 224)
MAGENTA = (192, 132, 252)

W, H = 1080, 1920
BAR_H = 56
PAD = 32
BAND_H = 168
BODY_TOP = BAR_H + PAD
BODY_FONT = 28
CMD_FONT = 34
LINE_H = 36
COLS = 62

FONT_DIR = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
# The bundled font travels with the repo, so a Linux CI run draws the same
# frames as a Windows one. Consolas is the fallback for a machine without it.
BUNDLED_FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    bundled = BUNDLED_FONTS / ("JetBrainsMono-Bold.ttf" if bold else "JetBrainsMono-Regular.ttf")
    if bundled.exists():
        return ImageFont.truetype(str(bundled), size)
    name = "consolab.ttf" if bold else "consola.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), size)


# ------------------------------------------------------------ ansi colour ----
ANSI_BASE = {
    30: (60, 60, 60), 31: RED, 32: OK, 33: YELLOW,
    34: BLUE, 35: MAGENTA, 36: (86, 182, 194), 37: INK,
    90: MUTE, 91: RED, 92: OK, 93: YELLOW,
    94: BLUE, 95: MAGENTA, 96: (86, 182, 194), 97: WHITE,
}
SGR = re.compile(r"\x1b\[([0-9;]*)m")


@dataclass
class Span:
    text: str
    color: tuple
    bold: bool = False


def ansi_to_spans(raw: str) -> list[Span]:
    """Split a line with ANSI colour codes into styled spans."""
    spans: list[Span] = []
    color, bold = INK, False
    pos = 0
    for match in SGR.finditer(raw):
        if match.start() > pos:
            spans.append(Span(raw[pos:match.start()], color, bold))
        codes = [int(c) for c in match.group(1).split(";") if c != ""] or [0]
        for code in codes:
            if code == 0:
                color, bold = INK, False
            elif code == 1:
                bold = True
            elif code == 2:
                color = MUTE
            elif code in (22, 21):
                bold = False
            elif code == 39:
                color = INK
            elif code in ANSI_BASE:
                color = ANSI_BASE[code]
        pos = match.end()
    if pos < len(raw):
        spans.append(Span(raw[pos:], color, bold))
    return [s for s in spans if s.text]


def visible_len(line: str) -> int:
    return len(SGR.sub("", line))


def wrap_spans(spans: list[Span], width: int) -> list[list[Span]]:
    """Wrap styled spans to a column width, keeping each span's colour."""
    lines: list[list[Span]] = [[]]
    used = 0
    for span in spans:
        text = span.text
        while text:
            room = width - used
            if room <= 0:
                lines.append([])
                used = 0
                room = width
            chunk, text = text[:room], text[room:]
            lines[-1].append(Span(chunk, span.color, span.bold))
            used += len(chunk)
            if text:
                lines.append([])
                used = 0
    return lines


# --------------------------------------------------------------- capture -----
@dataclass
class CmdStep:
    cmd: str
    cwd: str = ""
    lines: list[str] = field(default_factory=list)
    exit_code: int = 0
    stdout_path: str = ""


def capture(
    cmd: str,
    cwd: str,
    raw_dir: Path,
    tag: str,
    timeout: int = 120,
    path_prefix: str = "",
) -> CmdStep:
    """Run a real command and keep its output. Streams, so slow output stays slow.

    `path_prefix` is prepended to PATH, so a command can say `python` and mean
    the project's own interpreter.
    """
    raw_path = raw_dir / f"{tag}.ansi.txt"
    raw_dir.mkdir(parents=True, exist_ok=True)
    step = CmdStep(cmd=cmd, cwd=cwd, stdout_path=str(raw_path))
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    if path_prefix:
        env["PATH"] = path_prefix + os.pathsep + env.get("PATH", "")
    proc = subprocess.Popen(
        cmd,
        shell=True,
        cwd=cwd or None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    collected: list[str] = []
    try:
        for line in proc.stdout:  # type: ignore[union-attr]
            collected.append(line.rstrip("\n"))
            step.lines.append(line.rstrip("\n"))
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        step.lines.append("[timed out]")
    step.exit_code = proc.returncode
    raw_path.write_text("\n".join(step.lines), encoding="utf-8")
    return step


# --------------------------------------------------------------- drawing -----
def draw_frame(
    lines: list[list[Span]],
    cursor_on: bool,
    header: str,
    caption: str | None,
    band_style: str = "bar",
    mascot: str = "none",
    mascot_phase: float = 0.0,
    image: str | None = None,
) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # terminal window
    d.rectangle([0, 0, W, H - BAND_H], fill=PANEL)
    d.rectangle([0, 0, W, BAR_H], fill=(16, 16, 16))
    d.line([(0, BAR_H), (W, BAR_H)], fill=HAIR, width=1)
    d.line([(0, BAR_H - 1), (W, BAR_H - 1)], fill=HAIR, width=1)

    # header: a solid accent square is the only decoration, plus a label
    d.rectangle([PAD, 24, PAD + 8, 32], fill=ACCENT if cursor_on else HAIR)
    d.text((PAD + 20, 15), header, font=font(20), fill=MUTE)

    # body
    y = BODY_TOP
    body_font = font(BODY_FONT)
    for row in lines:
        x = PAD
        for span in row:
            f = font(BODY_FONT, bold=span.bold)
            d.text((x, y), span.text, font=f, fill=span.color)
            x += f.getlength(span.text)
        y += LINE_H

    # cursor
    if cursor_on:
        d.rectangle([PAD + f_end_x(lines), y - 4, PAD + f_end_x(lines) + 14, y + BODY_FONT - 4], fill=INK)

    # a picture in the terminal: the screenshot of the repository, sitting in
    # the window the footage is drawn in
    if image:
        try:
            shot = Image.open(image).convert("RGB")
        except Exception:
            shot = None
        if shot:
            top = BODY_TOP
            bottom = H - BAND_H - 150
            box_w, box_h = W - 2 * PAD, bottom - top
            shot.thumbnail((box_w, box_h), Image.LANCZOS)
            px = (W - shot.width) // 2
            py = top + max(0, (box_h - shot.height) // 2)
            d.rectangle([px - 10, py - 10, px + shot.width + 10, py + shot.height + 10],
                        fill=(8, 8, 8), outline=HAIR, width=1)
            img.paste(shot, (px, py))

    # the small character, in its own card in the corner of the terminal
    if mascot and mascot != "none":
        from mascot import draw as draw_mascot  # lazy: mascot imports termcap
        draw_mascot(img, mascot, mascot_phase, W, H - BAND_H)

    # caption band - the one rule broken on purpose
    if caption is not None:
        top = H - BAND_H
        d.rectangle([0, top, W, H], fill=(13, 13, 13))
        d.line([(0, top), (W, top)], fill=HAIR, width=1)
        if band_style == "bar":
            d.rectangle([0, top, 4, H], fill=ACCENT)
            x = 40
        else:
            d.rectangle([40, top + 24, 40 + 5, top + BAND_H - 24], fill=ACCENT)
            x = 68
        cap_font = font(34, bold=True)
        words = caption.split()
        rows: list[str] = []
        line = ""
        for word in words:
            trial = (line + " " + word).strip()
            if cap_font.getlength(trial) > W - x - 40:
                rows.append(line)
                line = word
            else:
                line = trial
        if line:
            rows.append(line)
        rows = rows[:2]
        cy = top + (BAND_H - len(rows) * 46) // 2
        for row in rows:
            d.text((x, cy), row, font=cap_font, fill=INK)
            cy += 46
    return img


def f_end_x(lines: list[list[Span]]) -> float:
    if not lines:
        return 0
    last = lines[-1]
    return sum(font(BODY_FONT, bold=s.bold).getlength(s.text) for s in last)
