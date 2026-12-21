"""H1 thumbnail (9:16 Shorts cover): the plan in our hand over the hatch, the same kitchen waiting below.

    .venv/bin/python tools/h1_thumbnail.py --frame <dir>/0718.png --out out/h1/final/H1_thumbnail.jpg
Frame 718 of the owner's Cycles render: sharp, the plan held, the hatch open on the lit kitchen.
"""
import argparse
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANTON = os.path.join(ROOT, "assets/fonts/Anton-Regular.ttf")
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
RED = (226, 30, 26)


def grade(im, glow_at):
    a = np.asarray(im, np.float32) / 255.0
    H, W = a.shape[:2]
    # contrast + crush: an S-curve, shadows pushed to blue-black
    a = np.clip((a - 0.5) * 1.25 + 0.47, 0, 1)
    a = a * a * (3 - 2 * a) * 0.55 + a * 0.45
    lum = a.mean(axis=2, keepdims=True)
    a = a * 0.8 + lum * 0.2                                    # a touch desaturated, like a bodycam
    a = a * (1 - 0.25 * (1 - lum)) + np.array([0.0, 0.02, 0.06]) * (1 - lum)
    # the warm kitchen light rising out of the hatch (theirs is warm, ours is cold)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    gx, gy = glow_at
    r = np.sqrt(((xx - gx) / 380) ** 2 + ((yy - gy) / 300) ** 2)
    g = np.exp(-r * r * 1.6)[..., None]
    a = 1 - (1 - a) * (1 - g * np.array([0.55, 0.22, 0.08]))  # screen
    # heavy vignette, darker at the top for the title
    v = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H * 0.52) / (H * 0.55)) ** 2)
    vig = np.clip(1.15 - v * 0.75, 0, 1) ** 1.6
    top = np.clip((yy - 80) / 420, 0, 1) ** 0.8
    a *= (vig * (0.35 + 0.65 * top))[..., None]
    # fine grain
    a += np.random.default_rng(3).normal(0, 0.012, a.shape).astype(np.float32)
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def text_c(d, y, s, font, fill, W, stroke=10, shadow=None):
    tw = d.textlength(s, font=font)
    x = (W - tw) / 2
    d.text((x, y), s, font=font, fill=fill, stroke_width=stroke, stroke_fill=(8, 6, 10))
    return x, tw


def scribble_circle(d, c, rx, ry, width, seed=2):
    """a hand-drawn red ring: two loose passes, a little overshoot"""
    rnd = random.Random(seed)
    for p in range(2):
        pts = []
        a0 = rnd.uniform(-0.6, 0.0)
        for i in range(90):
            t = a0 + (2 * math.pi + 0.5) * i / 89
            w = 1 + 0.05 * math.sin(3 * t + p) + rnd.uniform(-0.01, 0.01)
            pts.append((c[0] + rx * w * math.cos(t), c[1] + ry * w * math.sin(t) - 6 * p))
        d.line(pts, fill=RED, width=width - 4 * p, joint="curve")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    im = Image.open(a.frame).convert("RGB").resize((1080, 1920), Image.LANCZOS)
    W, H = im.size
    z, cx, cy = 1.2, 520, 980                                  # push in: the kitchen below reads bigger
    im = im.resize((int(W * z), int(H * z)), Image.LANCZOS)
    ox, oy = int(cx * z - W / 2), int(cy * z - H / 2)
    im = im.crop((ox, oy, ox + W, oy + H))
    stove = (500 * z - ox, 830 * z - oy)
    im = grade(im, (stove[0], stove[1] + 40))
    # a glow layer under the text so it lifts off the picture
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    scribble_circle(d, stove, 250, 180, 16)
    # arrow from the ring's edge toward the question
    big = ImageFont.truetype(ANTON, 192)
    mid = ImageFont.truetype(ANTON, 118)
    ask = ImageFont.truetype(ANTON, 112)
    hud = ImageFont.truetype(MONO, 40)
    text_c(d, 150, "THIS HOUSE HAS", mid, (245, 242, 236, 255), W, 9)
    text_c(d, 268, "NO BASEMENT", big, RED + (255,), W, 12)
    text_c(d, 1590, "SO WHO'S DOWN", ask, (245, 242, 236, 255), W, 9)
    text_c(d, 1720, "THERE?", ask, (245, 242, 236, 255), W, 9)
    # bodycam HUD: genre in one glance
    d.ellipse((40, 52, 72, 84), fill=RED + (255,))
    d.text((84, 46), "REC", font=hud, fill=(240, 240, 240, 255))
    s = "BODYCAM 05"
    d.text((W - 40 - d.textlength(s, font=hud), 46), s, font=hud, fill=(240, 240, 240, 255))
    shadow = over.split()[3].filter(ImageFilter.GaussianBlur(18))
    base = im.convert("RGBA")
    base.alpha_composite(Image.merge("RGBA", (*[Image.new("L", (W, H), 0)] * 3, shadow.point(lambda v: v * 0.8))))
    base.alpha_composite(over)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    base.convert("RGB").save(a.out, quality=95)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
