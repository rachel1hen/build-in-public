"""The small character in the corner of the terminal.

Two options, both behind one switch:

  dancer     a small person, drawn in code, that dances while the command
             types. No asset, no network, identical in CI and on this
             machine, and it cannot go stale.
  portrait   a generated anime face, cut into a circle, bobbing in the same
             corner. Uses assets/mascot/portrait.png when it is there and
             falls back to the dancer when it is not.

The rule is the one the channel already follows: three colours, no emoji,
no decoration anywhere else in the frame. The character is small and lives in
its own card so terminal text never bleeds through it.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

from termcap import ACCENT, HAIR, INK, MUTE, PANEL

ROOT = Path(__file__).resolve().parent.parent
PORTRAIT = ROOT / "assets" / "mascot" / "portrait.png"

CARD_W = 210
CARD_H = 236
CARD_PAD = 16

MODES = ("none", "dancer", "portrait")


def _card(d: ImageDraw.ImageDraw, x: int, y: int) -> None:
    """The character's own panel: opaque, hairline border, one status dot."""
    d.rectangle([x, y, x + CARD_W, y + CARD_H], fill=PANEL)
    d.rectangle([x, y, x + CARD_W, y + CARD_H], outline=HAIR, width=1)
    d.ellipse([x + 14, y + CARD_H - 22, x + 22, y + CARD_H - 14], fill=ACCENT)


def _limb(d: ImageDraw.ImageDraw, a, b, width=7) -> None:
    d.line([a, b], fill=INK, width=width)
    r = width // 2
    for p in (a, b):
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=INK)


def _dancer(d: ImageDraw.ImageDraw, cx: int, base: int, phase: float) -> None:
    """A small person, dancing. Drawn from a handful of primitives."""
    bob = math.sin(phase * 2 * math.pi) * 5
    squash = 1.0 + 0.035 * math.sin(phase * 4 * math.pi)
    swing = math.sin(phase * 2 * math.pi) * 0.55

    head_r = 29
    head_cy = int(base - 130 + bob)
    shoulder_y = int(base - 92 + bob)
    hip_y = int(base - 50 + bob)
    foot_y = int(base)

    # legs, one forward one back
    _limb(d, (cx - 9, hip_y), (cx - 13 - int(swing * 8), foot_y))
    _limb(d, (cx + 9, hip_y), (cx + 13 + int(swing * 8), foot_y))

    # torso: a hoodie, outlined so the terminal behind it still reads
    tw = 20
    top = int(shoulder_y)
    bot = int(hip_y * squash + (1 - squash) * shoulder_y)
    d.rectangle([cx - tw, top, cx + tw, bot], fill=PANEL, outline=INK, width=3)
    d.line([(cx - 9, top + 2), (cx + 9, top + 2)], fill=ACCENT, width=4)

    # arms: they hang down and out at rest, then swing up and down
    arm_len = 42
    for side in (-1, 1):
        ang = 0.9 - swing * side * 1.2
        sx = cx + side * (tw - 3)
        ex = cx + side * (tw + int(arm_len * math.cos(ang)))
        ey = shoulder_y + 8 + int(arm_len * math.sin(ang))
        _limb(d, (sx, top + 10), (ex, ey), width=6)

    # hair: a solid cap with a fringe and two side locks
    d.ellipse([cx - head_r, head_cy - head_r - 2, cx + head_r, head_cy + head_r - 2],
              fill=INK)
    d.ellipse([cx - head_r - 5, head_cy - 4, cx - head_r + 7, head_cy + 26], fill=INK)
    d.ellipse([cx + head_r - 7, head_cy - 4, cx + head_r + 5, head_cy + 26], fill=INK)

    # face: an inset in the panel colour, so the hair frames it
    fr = 21
    fcy = head_cy + 7
    d.ellipse([cx - fr, fcy - fr, cx + fr, fcy + fr], fill=PANEL)

    # the fringe cuts across the top of the face
    d.polygon([(cx - fr, fcy - 4), (cx + fr, fcy - 4),
               (cx + fr - 3, fcy - 16), (cx - 4, fcy - 13), (cx - fr + 3, fcy - 3)],
              fill=INK)

    # eyes: the accent colour, the only bright thing on the character
    blink = (phase * 2 * math.pi) % 3.2 < 0.14
    if blink:
        d.line([(cx - 13, fcy), (cx - 5, fcy)], fill=ACCENT, width=3)
        d.line([(cx + 5, fcy), (cx + 13, fcy)], fill=ACCENT, width=3)
    else:
        d.rounded_rectangle([cx - 13, fcy - 7, cx - 5, fcy + 2], radius=3, fill=ACCENT)
        d.rounded_rectangle([cx + 5, fcy - 7, cx + 13, fcy + 2], radius=3, fill=ACCENT)
    # a small mouth
    d.arc([cx - 7, fcy + 4, cx + 7, fcy + 15], 20, 160, fill=MUTE, width=2)


def _portrait(img: Image.Image, d: ImageDraw.ImageDraw, cx: int, cy: int,
              phase: float, size: int) -> bool:
    """A generated anime face, cut into a circle. False when there is none."""
    if not PORTRAIT.exists():
        return False
    bob = math.sin(phase * 2 * math.pi) * 5
    try:
        src = Image.open(PORTRAIT).convert("RGB")
    except Exception:
        return False
    w, h = src.size
    if w and h:
        s = min(w, h)
        src = src.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    src = src.resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    top = int(cy - size / 2 + bob)
    img.paste(src, (int(cx - size / 2), top), mask)
    d.ellipse([cx - size // 2, top, cx + size // 2, top + size], outline=HAIR, width=2)
    return True


def draw(img: Image.Image, mode: str, phase: float,
         width: int, height: int) -> None:
    """Draw the character into the bottom-right of the terminal area."""
    if mode not in MODES or mode == "none":
        return
    d = ImageDraw.Draw(img)
    x = width - 32 - CARD_W
    y = height - 32 - CARD_H
    _card(d, x, y)
    cx = x + CARD_W // 2
    base = y + CARD_H - 34
    if mode == "portrait":
        if _portrait(img, d, cx, base - 78, phase, 132):
            d.text((x + 34, y + 14), "host", fill=MUTE)
            return
    _dancer(d, cx, base, phase)
