"""Magnifier callouts: one small part of the screen (a field, a button, a row of checkboxes) is enlarged
in place on a rounded card with a teal border and soft shadow, while the rest of the screen stays put.
Narration file line:  @magnify<TAB>start<TAB>end<TAB>x,y,w,h[<TAB>scale]   (recording time and pixels)
"""
from PIL import Image, ImageDraw, ImageFilter

PAD, LINE, RADIUS, SHADOW, FADE = 12, 3, 16, 16, 0.25
BORDER = (29, 75, 87)


def parse(f: list[str]):
    x, y, w, h = (int(v) for v in f[3].split(","))
    return float(f[1]), float(f[2]), (x, y, w, h), float(f[4]) if len(f) > 4 else 2.0


def layout(rect, k, iw, ih, panel) -> dict:
    """Card size and canvas position: centred over the field (screen at zoom 1), kept inside the panel."""
    x, y, w, h = rect; PX, PY, PW, PH = panel; sx, sy = PW / iw, PH / ih
    k = min(k, 0.8 * PW / (w * sx), 0.4 * PH / (h * sy))     # never more than 80% wide / 40% tall
    cw, ch = round(w * sx * k / 2) * 2, round(h * sy * k / 2) * 2
    W, H = cw + 2 * PAD, ch + 2 * PAD
    X = round(PX + (x + w / 2) * sx - W / 2); Y = round(PY + (y + h / 2) * sy - H / 2)
    m = LINE + 8
    X = min(max(X, PX + m), PX + PW - W - m); Y = min(max(Y, PY + m), PY + PH - H - m)
    return {"cw": cw, "ch": ch, "W": W, "H": H, "X": X, "Y": Y}


def drop_zooms_during(zooms, spans, margin=0.8):
    """A zoom and a magnifier at the same time is too much movement: the magnifier wins."""
    return [z for z in zooms if all(z["end"] + margin <= a or z["start"] - margin >= b for a, b, *_ in spans)]


def images(W, H, under_path, mask_path):
    """under: shadow + teal border plate drawn behind the card. mask: the card's rounded shape."""
    S = SHADOW + LINE
    size = (W + 2 * S, H + 2 * S)
    sh = Image.new("L", size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([S - LINE + 3, S - LINE + 7, S + W + LINE + 3, S + H + LINE + 7], RADIUS + LINE, fill=120)
    shadow = Image.new("RGBA", size, (40, 50, 55, 0)); shadow.putalpha(sh.filter(ImageFilter.GaussianBlur(9)))
    plate = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle([S - LINE, S - LINE, S + W + LINE - 1, S + H + LINE - 1], RADIUS + LINE, fill=BORDER + (255,))
    Image.alpha_composite(shadow, plate).save(under_path)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], RADIUS, fill=255)
    mask.save(mask_path)
    return S
