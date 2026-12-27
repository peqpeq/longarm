#!/usr/bin/env python3
"""Generate every picture of the logo (Android vectors, SVG, icon and banner) from one set of shapes."""
from pathlib import Path

from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

LIGHT, PURPLE = "#EDEAF5", "#7C4DFF"


def box(x0, y0, x1, y1, r):
    return (f"M{x0 + r},{y0}H{x1 - r}A{r},{r} 0 0 1 {x1},{y0 + r}V{y1 - r}A{r},{r} 0 0 1 {x1 - r},{y1}"
            f"H{x0 + r}A{r},{r} 0 0 1 {x0},{y1 - r}V{y0 + r}A{r},{r} 0 0 1 {x0 + r},{y0}Z")


# (path, stroke or fill colour, stroke width or None for a filled shape), on a 1024x1024 canvas
SHAPES = [
    (box(239, 325, 385, 571, 33), LIGHT, 31),                                   # phone
    (box(501, 325, 785, 533, 34), LIGHT, 31),                                   # monitor
    ("M643,533V587M587,587H699", LIGHT, 31),                                    # stand
    ("M284,454C284,439 296,427 311,427C326,427 339,439 339,454C339,554 378,639 476,639C539,639 572,591 594,530"
     "C599,516 596,505 595,495C593,478 614,475 620,494L624,503L665,451A14,14 0 0 1 687,468L654,510"
     "Q673,510 673,525C686,536 675,549 660,554C646,558 635,558 630,566C598,647 551,694 477,694"
     "C354,694 284,594 284,454Z", PURPLE, None),                                # arm with the pointing hand
    ("M682,419a20,20 0 1 0 40,0a20,20 0 1 0 -40,0", PURPLE, 9),                 # tap
]
CENTRE = (512.5, 502)      # of the drawing, not of the canvas


def vector(width, height, view_w, view_h, scale, dx, dy):
    out = [f'<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="{width}dp" '
           f'android:height="{height}dp" android:viewportWidth="{view_w}" android:viewportHeight="{view_h}">',
           f'  <group android:scaleX="{scale}" android:scaleY="{scale}" android:translateX="{dx}" android:translateY="{dy}">']
    for path, colour, stroke in SHAPES:
        paint = (f'android:fillColor="{colour}"' if stroke is None else
                 f'android:strokeColor="{colour}" android:strokeWidth="{stroke}" android:strokeLineCap="round" '
                 f'android:strokeLineJoin="round"')
        out.append(f'    <path android:pathData="{path}" {paint}/>')
    return "\n".join(out + ["  </group>", "</vector>"]) + "\n"


def paths():
    return "".join(
        f'<path d="{p}" fill="{c}"/>' if w is None else
        f'<path d="{p}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
        for p, c, w in SHAPES)


def icon_svg():
    """Square icon of the computer app: the art centred on a rounded dark tile."""
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="192.5 182 640 640" width="256" height="256">'
            f'<rect x="192.5" y="182" width="640" height="640" rx="144" fill="#141119"/>{paths()}</svg>\n')


def svg():
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="207.5 292 610 420" width="610" height="420">'
            f'<rect id="background" x="207.5" y="292" width="610" height="420" fill="#141119"/>{paths()}</svg>\n')


def raster(art):
    """icon.png (the flat square) and the mark on the left of the banner, whose lettering stays."""
    flat = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">'
            f'<rect width="1024" height="1024" fill="#141119"/>{paths()}</svg>')
    icon = QImage(1024, 1024, QImage.Format.Format_ARGB32)
    painter = QPainter(icon)
    QSvgRenderer(flat.encode()).render(painter)
    painter.end()
    icon.save(str(art / "icon.png"))

    banner = QImage(str(art / "banner.png")).convertToFormat(QImage.Format.Format_ARGB32)
    painter = QPainter(banner)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.fillRect(0, 0, 720, banner.height(), QColor("#141119"))
    mark = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="207.5 292 610 420">{paths()}</svg>'
    QSvgRenderer(mark.encode()).render(painter, QRectF(371 - 305, 261 - 210, 610, 420))
    painter.end()
    banner.save(str(art / "banner.png"))


if __name__ == "__main__":
    art = Path(__file__).parent
    res = art.parent / "app/src/main/res/drawable"
    # adaptive icon: 108 dp canvas, the art stays inside the central safe circle
    (res / "ic_app_fg.xml").write_text(vector(108, 108, 108, 108, 0.1, 2.75, 3.8))
    (res / "logo.xml").write_text(vector(150, 103, 610, 420, 1, -207.5, -292))
    (art / "logo.svg").write_text(svg())
    (art / "icon.svg").write_text(icon_svg())
    raster(art)
