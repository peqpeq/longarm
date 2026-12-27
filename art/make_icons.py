#!/usr/bin/env python3
"""Generate the launcher icon and the in-app logo (Android vector drawables) from one set of shapes."""
from pathlib import Path

LIGHT, PURPLE = "#EDEAF5", "#7C4DFF"


def box(x0, y0, x1, y1, r):
    return (f"M{x0 + r},{y0}H{x1 - r}A{r},{r} 0 0 1 {x1},{y0 + r}V{y1 - r}A{r},{r} 0 0 1 {x1 - r},{y1}"
            f"H{x0 + r}A{r},{r} 0 0 1 {x0},{y1 - r}V{y0 + r}A{r},{r} 0 0 1 {x0 + r},{y0}Z")


# (path, stroke or fill colour, stroke width or None for a filled shape), in the banner's coordinates
SHAPES = [
    (box(101, 86, 245, 329, 33), LIGHT, 30),                                    # phone
    (box(360, 86, 641, 292, 33), LIGHT, 30),                                    # monitor
    ("M501,300V345M470,345H556", LIGHT, 30),                                    # stand
    ("M172,214C172,345 235,424 336,424C410,424 450,375 482,290", PURPLE, 54),   # arm
    ("M484,283L530,224", PURPLE, 32),                                           # index finger
    ("M448,306C454,285 453,270 455,258C459,240 480,241 482,260L522,265C540,268 542,288 531,297"
     "L507,315C497,323 486,325 478,322Z", PURPLE, None),                        # hand
    ("M539,179a20,20 0 1 0 40,0a20,20 0 1 0 -40,0", PURPLE, 9),                 # tap
]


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
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="51 -59 640 640" width="256" height="256">'
            f'<rect x="51" y="-59" width="640" height="640" rx="144" fill="#141119"/>{paths()}</svg>\n')


def svg():
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="66 51 610 420" width="610" height="420">'
            f'<rect x="66" y="51" width="610" height="420" fill="#141119"/>{paths()}</svg>\n')


if __name__ == "__main__":
    art = Path(__file__).parent
    res = art.parent / "app/res/drawable"
    # adaptive icon: 108 dp canvas, the art stays inside the central safe circle
    (res / "ic_app_fg.xml").write_text(vector(108, 108, 108, 108, 0.1, 16.9, 27.9))
    (res / "logo.xml").write_text(vector(150, 103, 610, 420, 1, -66, -51))
    (art / "logo.svg").write_text(svg())
    (art / "icon.svg").write_text(icon_svg())
