"""The comparison as a picture, 1200 by 675, the size most sites show in full."""

from __future__ import annotations

import unicodedata
from typing import Any, Union

from PIL import Image, ImageDraw, ImageFont

from .compare import rows

WIDE, HIGH = 1200, 675
PAPER, INK, SOFT, LINE = "#ffffff", "#1c2733", "#66788a", "#e4e9ee"
SIDES = ("#0b6e4f", "#b3261e")
PALE = ("#e3f1ec", "#f9e6e4")
Font = Union[ImageFont.FreeTypeFont, ImageFont.ImageFont]
# Letters that do not come apart into a plain letter and an accent.
PLAIN = str.maketrans({"ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ß": "ss", "æ": "ae", "Æ": "AE", "£": "GBP "})


class Pen:
    """Writes text in a font the computer has. Pillow's own font is the last resort, and knows no accents."""

    def __init__(self, image: Image.Image) -> None:
        self.on = ImageDraw.Draw(image)
        self.fonts: dict[int, Font] = {}
        self.name = next((n for n in ("arial.ttf", "Arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf") if self._has(n)), None)

    @staticmethod
    def _has(name: str) -> bool:
        try:
            ImageFont.truetype(name, 10)
            return True
        except OSError:
            return False

    def font(self, size: int) -> Font:
        if size not in self.fonts:
            self.fonts[size] = ImageFont.truetype(self.name, size) if self.name else ImageFont.load_default(size)
        return self.fonts[size]

    def text(self, x: float, y: float, words: str, size: int, colour: str, anchor: str = "mm", most: int = WIDE) -> None:
        if not self.name:
            words = "".join(c for c in unicodedata.normalize("NFKD", words.translate(PLAIN)) if ord(c) < 128)
        while size > 12 and self.on.textlength(words, font=self.font(size)) > most:
            size -= 1
        self.on.text((x, y), words, font=self.font(size), fill=colour, anchor=anchor)


def draw(d: dict[str, Any]) -> Image.Image:
    """Draws what ``compare`` gave back."""
    image = Image.new("RGB", (WIDE, HIGH), PAPER)
    pen, middle = Pen(image), WIDE // 2
    between = d["head_to_head"]
    for side, p in enumerate(d["players"]):
        left = side * middle
        pen.on.rectangle((left, 0, left + middle, 128), fill=PALE[side])
        pen.on.rectangle((left, 0, left + middle, 7), fill=SIDES[side])
        pen.text(40 if side == 0 else WIDE - 40, 54, p["name"], 40, INK, "lm" if side == 0 else "rm", 440)
        run = str((p["form"] or {}).get("run") or "")[:10]
        # Each of the last matches, newest first: full when won, empty when lost.
        for n, result in enumerate(run):
            x = 50 + 24 * n if side == 0 else WIDE - 50 - 24 * (len(run) - 1 - n)
            pen.on.ellipse((x - 8, 92, x + 8, 108), fill=SIDES[side] if result == "W" else PALE[side], outline=SIDES[side], width=2)
        if between and between["meetings"] and not between["window"]:
            pen.text(middle + (-52 if side == 0 else 52), 52, str(between["sides"][side]["wins"] or 0), 58, SIDES[side], "mm", 80)
    if between and between["meetings"] and not between["window"]:
        n = between["meetings"]
        pen.text(middle, 104, f"{n} meeting{'s' if n != 1 else ''}", 18, SOFT)
    table = rows(d)
    top, bottom = 146, 628
    step = min(80.0, (bottom - top) / max(1, len(table)))
    for n, (name, first, second, ahead) in enumerate(table):
        at = top + step * (n + 0.5)
        if n:
            pen.on.line((40, top + step * n, WIDE - 40, top + step * n), fill=LINE)
        pen.text(middle, at, name, 20, SOFT, most=300)
        for side, value in enumerate((first, second)):
            place = middle + (-300 if side == 0 else 300)
            if ahead == side:
                pen.on.rounded_rectangle((place - 85, at - step / 2 + 4, place + 85, at + step / 2 - 4), 10, fill=PALE[side])
            pen.text(place, at, value, 24, SIDES[side] if ahead == side else INK, most=165)
    pen.text(40, 652, f"Averages, 180s and checkouts since {d['since']}" if any(p["scoring"] for p in d["players"]) else "All-time records and the Order of Merit", 16, SOFT, "lm")
    pen.text(WIDE - 40, 652, "dartsapi.com", 16, SOFT, "rm")
    return image
