"""Found-footage finish for scenes/horror_pov.py: waking eyelids, sensor noise, fringe, body-cam overlay,
glitches, then encode with the soundtrack.

    .venv/bin/python -m toonreel.found_footage --frames out/horror_pov/frames --audio out/horror_pov/mix.wav \
        --out out/horror_pov/horror_pov.mp4
"""
import argparse
import glob
import os
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
DARK, DROP = 287, 288
GLITCH = {241: 0.5, 262: 0.6, 276: 0.8, 283: 0.7, 289: 1.0, 293: 1.0, 296: 1.0, 297: 1.0, 298: 1.0}


def smooth(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def lids(f):
    """How far the eyes are open, 0..1 (waking: a crack, shut, half, a blink, open)."""
    keys = [(0, 0), (18, 0), (26, 0.35), (31, 0.3), (37, 0), (44, 0), (52, 0.7), (56, 0.7), (59, 0.1),
            (62, 0.15), (70, 1.0)]
    for (fa, a), (fb, b) in zip(keys, keys[1:]):
        if fa <= f <= fb:
            return a + (b - a) * smooth((f - fa) / (fb - fa))
    return 1.0


def lid_mask(o):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W / 2) / (W / 2)
    half = o * H * 0.62 * (1 - 0.45 * nx ** 2)       # the lid edge curves like an eye
    d = np.abs(yy - H * 0.5) - half
    return np.clip(0.5 - d / 70, 0, 1)


def glitch(a, k, rng):
    out = a.copy()
    for _ in range(int(6 + 14 * k)):
        y0 = rng.integers(0, H - 20)
        h = int(rng.integers(6, 90))
        out[y0:y0 + h] = np.roll(a[y0:y0 + h], int(rng.integers(-160, 160) * k), axis=1)
    ch = int(rng.integers(0, 3))
    out[..., ch] = np.roll(out[..., ch], int(12 * k), axis=1)
    if k >= 1:   # blocky colour-smear blocks
        for _ in range(8):
            x, y = rng.integers(0, W - 120), rng.integers(0, H - 80)
            out[y:y + 80, x:x + 120] = out[y:y + 80, x:x + 120].mean(axis=(0, 1))
    return out


def finish(src, f, font, small):
    rng = np.random.default_rng(1000 + f)
    im = Image.open(src).convert("RGB").resize((W, H), Image.LANCZOS)
    o = lids(f)
    if f < 80:   # eyes still adjusting: smeared, glowing
        blur = 14 * (1 - smooth((f - 20) / 55))
        if blur > 0.3:
            im = im.filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(im).astype(np.float32) / 255
    if f < 80:
        a = a * (1 + 0.6 * (1 - smooth((f - 30) / 45)))
    # cheap sensor: crushed blacks, a slight green cast, lifted noise floor
    a = np.clip((a - 0.025) / 0.975, 0, 1) ** 1.08
    a *= np.array([0.95, 1.0, 0.95], np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r2 = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2
    a *= (1 - 0.32 * r2 / 2)[..., None]
    # lateral colour fringe
    for ch, s in ((0, 1.004), (2, 0.996)):
        sx = np.clip(W / 2 + (xx - W / 2) / s, 0, W - 1).astype(np.int32)
        sy = np.clip(H / 2 + (yy - H / 2) / s, 0, H - 1).astype(np.int32)
        a[..., ch] = a[sy, sx, ch]
    lum = a.mean(axis=2, keepdims=True)
    a += rng.normal(0, 1, (H, W, 1)).astype(np.float32) * (0.035 + 0.05 * (1 - np.sqrt(np.clip(lum, 0, 1))))
    a += rng.normal(0, 1, (H // 4, W // 4, 3)).astype(np.float32).repeat(4, 0).repeat(4, 1) * 0.012  # chroma blotch
    if o < 1:
        a *= lid_mask(o)[..., None]
    if f in GLITCH:
        a = glitch(a, GLITCH[f], rng)
    if f >= 299:
        a *= 0
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))

    # body-cam overlay
    d = ImageDraw.Draw(im)
    sec = f / 30
    if (f // 15) % 2 == 0 and f < 299:
        d.ellipse((64, 92, 100, 128), fill=(220, 30, 30))
    d.text((116, 86), "REC", font=font, fill=(235, 235, 235))
    d.text((64, 150), f"00:00:{int(sec):02d}:{f % 30:02d}", font=small, fill=(220, 220, 220))
    d.rectangle((W - 170, 92, W - 80, 128), outline=(230, 230, 230), width=4)
    d.rectangle((W - 80, 102, W - 72, 118), fill=(230, 230, 230))
    d.rectangle((W - 162, 100, W - 140, 120), fill=(220, 60, 50))          # battery nearly gone
    ts = 47 + int(sec)
    d.text((64, H - 150), f"DEC 15 2026  03:12:{ts:02d} AM", font=small, fill=(225, 225, 225))
    d.text((W - 300, H - 150), "BODYCAM 02", font=small, fill=(225, 225, 225))
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="out/horror_pov/frames")
    ap.add_argument("--audio", default="out/horror_pov/mix.wav")
    ap.add_argument("--out", default="out/horror_pov/horror_pov.mp4")
    ap.add_argument("--only", default="", help="comma list of frames: write stills instead of a video")
    args = ap.parse_args()
    font, small = ImageFont.truetype(FONT, 46), ImageFont.truetype(FONT, 38)
    files = sorted(glob.glob(os.path.join(args.frames, "*.png")))
    if args.only:
        keep = {int(x) for x in args.only.split(",")}
        for p in files:
            f = int(os.path.basename(p)[:4])
            if f in keep:
                finish(p, f, font, small).save(os.path.join(os.path.dirname(args.out), f"ff_{f:04d}.png"))
        return
    with tempfile.TemporaryDirectory() as td:
        for p in files:
            f = int(os.path.basename(p)[:4])
            finish(p, f, font, small).save(os.path.join(td, f"{f:04d}.png"), compress_level=1)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(td, "%04d.png"),
                        "-i", args.audio, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "slow",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", args.out], check=True)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
