"""Overlay reference-style 2D graphics on rendered frames, then encode an MP4.

- fast-forward chip  ("▶▶ 4:30 AM")      top-left, like the koi video's "▶▶ July"
- moon / sun icon                        top-right, cross-fades at sunrise
- bold word captions with dark outline   lower-middle, pop in

    .venv/bin/python -m toonreel.compose --frames out/house/frames --out out/house/house_timelapse.mp4
"""
import argparse
import glob
import math
import os
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont

_FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts")   # bundled: works on Windows too
FONT = os.path.join(_FONTS, "InterDisplay-ExtraBold.otf")
FONT_BLACK = os.path.join(_FONTS, "InterDisplay-Black.otf")
INK = (28, 27, 34)
ORANGE = (244, 166, 52)

# (start, end, text) in frames
CAPTIONS = [(8, 92, "one night,"), (98, 182, "one builder,"), (190, 296, "one house.")]
CLOCK_START_MIN = 2 * 60      # 2:00 AM at frame 1
CLOCK_END_MIN = 12 * 60       # 12:00 PM at the last frame
SUNRISE_FRAME = (105, 125)    # moon -> sun cross-fade


def ease_pop(t):
    """0..1 -> scale with overshoot."""
    if t >= 1:
        return 1.0
    return 1 + 1.7 * (t - 1) ** 3 + 0.7 * (t - 1) ** 2 if t > 0 else 0.0


def font(size, black=False):
    return ImageFont.truetype(FONT_BLACK if black else FONT, size)


def clock_text(i, n):
    m = CLOCK_START_MIN + (CLOCK_END_MIN - CLOCK_START_MIN) * (i / max(1, n - 1))
    m = int(m // 10 * 10)
    h, mm = divmod(m, 60)
    ampm = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return f"{h12}:{mm:02d} {ampm}"


def draw_ff_chip(d, x, y, text, s=1.0):
    tri_h = int(34 * s)
    for k in range(2):  # two stacked play triangles, inked
        ox = x + k * int(24 * s)
        pts = [(ox, y), (ox, y + tri_h), (ox + int(26 * s), y + tri_h // 2)]
        d.polygon(pts, fill=ORANGE, outline=INK, width=max(2, int(4 * s)))
    f = font(int(46 * s))
    d.text((x + int(64 * s), y + tri_h // 2), text, font=f, fill="white",
           stroke_width=max(2, int(6 * s)), stroke_fill=INK, anchor="lm")


def draw_moon(d, cx, cy, r, alpha, bg):
    if alpha <= 0:
        return
    c = (250, 248, 235, int(255 * alpha))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c, outline=INK + (int(255 * alpha),), width=5)
    off = int(r * 0.55)
    d.ellipse([cx - r + off, cy - r - off // 3, cx + r + off, cy + r - off // 3], fill=(0, 0, 0, 0))


def draw_sun(d, cx, cy, r, alpha):
    if alpha <= 0:
        return
    a = int(255 * alpha)
    for k in range(10):
        ang = k / 10 * math.tau
        x1, y1 = cx + math.cos(ang) * r * 1.35, cy + math.sin(ang) * r * 1.35
        x2, y2 = cx + math.cos(ang) * r * 1.75, cy + math.sin(ang) * r * 1.75
        d.line([(x1, y1), (x2, y2)], fill=(248, 196, 48, a), width=7)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(250, 200, 50, a), outline=INK + (a,), width=5)


def caption_layer(size, text, t):
    W, H = size
    s = ease_pop(t)
    if s <= 0.01:
        return None
    f = font(max(8, int(92 * s)))
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((W // 2, int(H * 0.70)), text, font=f, fill="white",
                               stroke_width=max(2, int(10 * s)), stroke_fill=INK, anchor="mm")
    return layer


def compose_frame(img, i, n):
    W, H = img.size
    k = W / 1080
    base = img.convert("RGBA")
    over = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    draw_ff_chip(d, int(48 * k), int(70 * k), clock_text(i, n), 1.3 * k)

    a0, a1 = SUNRISE_FRAME
    sun_a = min(1, max(0, (i - a0) / (a1 - a0)))
    cx, cy, r = W - int(110 * k), int(105 * k), int(38 * k)
    # moon drawn on its own layer so the crescent cut-out stays transparent
    moon = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw_moon(ImageDraw.Draw(moon), cx, cy, r, 1 - sun_a, None)
    over = Image.alpha_composite(over, moon)
    draw_sun(ImageDraw.Draw(over), cx, cy, r, sun_a)

    for s, e, text in CAPTIONS:
        if s <= i <= e:
            fade_out = min(1, (e - i) / 4)
            layer = caption_layer(base.size, text, (i - s) / 8)
            if layer is not None:
                if fade_out < 1:
                    layer.putalpha(layer.getchannel("A").point(lambda v: int(v * fade_out)))
                over = Image.alpha_composite(over, layer)
    return Image.alpha_composite(base, over).convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--total", type=int, default=300, help="frame count of the full shot")
    ap.add_argument("--captions", default=None,
                    help='"start-end:text|start-end:text", e.g. "8-92:one night,|98-182:one crew,"')
    a = ap.parse_args()
    if a.captions:
        CAPTIONS[:] = []
        for part in a.captions.split("|"):
            rng_, text = part.split(":", 1)
            s0, e0 = rng_.split("-")
            CAPTIONS.append((int(s0), int(e0), text))
    files = sorted(glob.glob(os.path.join(a.frames, "[0-9]*.png")))
    assert files, "no frames found"
    n = a.total or len(files)
    with tempfile.TemporaryDirectory() as tmp:
        for k, fp in enumerate(files):
            i = int(os.path.basename(fp).split(".")[0]) - 1  # time overlays by frame number
            compose_frame(Image.open(fp), i, n).save(os.path.join(tmp, f"{k:04d}.png"))
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(a.fps),
                        "-i", os.path.join(tmp, "%04d.png"), "-c:v", "libx264",
                        "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", a.out], check=True)
    print("wrote", a.out, f"({len(files)} of {n} frames)")


if __name__ == "__main__":
    main()
