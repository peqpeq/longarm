#!/usr/bin/env python3
"""Cut the "longarm" wordmark out of banner.png and make its background transparent."""
from pathlib import Path
from PyQt6.QtGui import QColor, QImage

BACKGROUND, LIGHT, PURPLE = (0x14, 0x11, 0x19), (0xED, 0xEA, 0xF5), (0x7C, 0x4D, 0xFF)
LEFT, TOP, WIDTH, HEIGHT = 760, 146, 594, 158
SPLIT = 1076        # "long" is light left of this column, "arm" is purple


def main():
    art = Path(__file__).parent
    banner = QImage(str(art / "banner.png"))
    out = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32)
    for y in range(HEIGHT):
        for x in range(WIDTH):
            pixel = banner.pixelColor(LEFT + x, TOP + y)
            ink = LIGHT if LEFT + x < SPLIT else PURPLE
            span = [i - b for i, b in zip(ink, BACKGROUND)]
            got = [p - b for p, b in zip((pixel.red(), pixel.green(), pixel.blue()), BACKGROUND)]
            alpha = sum(g * s for g, s in zip(got, span)) / sum(s * s for s in span)
            alpha = 0 if alpha < 0.03 else min(alpha, 1)
            out.setPixelColor(x, y, QColor(*ink, round(alpha * 255)))
    target = art.parent / "app/src/main/res/drawable-nodpi"
    target.mkdir(exist_ok=True)
    out.save(str(target / "wordmark.png"))


if __name__ == "__main__":
    main()
