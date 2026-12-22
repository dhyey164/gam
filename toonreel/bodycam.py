"""Bodycam Files compose pass: turns the clean blockout frames into chest-bodycam footage.

The 3D camera stays on clean eased moves (the QA gate measures those). This pass adds the bodycam look on top:
  - REC wake-up (frames 1-10: black, a light streak, then the picture)
  - chest-cam motion: a slow breathing sway always, plus a walk bob on the scene's walk spans (2D, from meta)
  - HUD: "● REC  BODYCAM 05", the date and a running 07:48 PM clock, a battery (2 bars, 1 bar after the cut)
  - a tape glitch on the cut (the story's time jump) and REC stopping on the last frames
  - subtitles (beat chips only when meta has "beat_chips": blockout review aid, never in finals) from the locked line timings, the scene's labels (e.g. "NO BASEMENT" on the plan)

    .venv/bin/python -m toonreel.bodycam --frames out/h1/block50_v1 --meta out/h1/meta_v1.json \
        --out out/h1/comp50_v1 [--audio out/h1/h1_mix.wav] --mp4 out/h1/h1_blockout_v1.mp4
"""
import argparse
import json
import math
import os
import random
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def noise(t, seed):
    """smooth 1D value noise in -1..1"""
    i = math.floor(t)
    r = lambda k: random.Random(seed * 7919 + k).uniform(-1, 1)
    u = t - i
    u = u * u * (3 - 2 * u)
    return r(i) * (1 - u) + r(i + 1) * u


def walking(f, walk):
    w = 0.0
    for a, b in walk:
        w = max(w, smooth((f - a) / 8) * smooth((b - f) / 8))
    return w


def sway(f, walk, fps):
    """chest-cam offset (dx, dy in fractions of the frame, roll in degrees)"""
    t = f / fps
    w = walking(f, walk)
    br = 0.004 * math.sin(2 * math.pi * t / 3.6)                     # breathing
    dx = 0.003 * noise(t * 0.7, 1) + w * 0.006 * math.sin(2 * math.pi * t * 0.95)
    dy = br + 0.002 * noise(t * 0.9, 2) + w * 0.009 * abs(math.sin(2 * math.pi * t * 0.95))
    roll = 0.4 * noise(t * 0.5, 3) + w * 0.9 * math.sin(2 * math.pi * t * 0.95)
    return dx, dy, roll


def wrap(text, font, width, draw):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if draw.textlength(trial, font=font) > width and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def frame(src, f, meta, fonts, rng):
    fps, n, cut = meta["fps"], meta["frames"], meta["cut"]
    im = Image.open(src).convert("RGB")
    W, H = im.size
    k = W / 540.0
    # chest-cam motion: overscan 6 %, shift and roll
    if meta.get("shake3d"):
        # the 3D camera already carries the body's sway, steps and whips (C29); a fast turn smears across the
        # frames the shutter saw (blend toward the previous frames by how far the view turned)
        bl = meta.get("blur", [])
        deg = bl[f - 1] if f - 1 < len(bl) else 0.0
        w = max(0.0, min(0.7, (deg - 2.5) / 14.0))
        if w > 0 and f > 1 and f != cut:
            for back, share in ((1, 0.6), (2, 0.4)):
                pf = os.path.join(os.path.dirname(src), f"{max(1, f - back):04d}.png")
                if os.path.exists(pf) and not (cut and f - back < cut <= f):
                    im = Image.blend(im, Image.open(pf).convert("RGB").resize((W, H)), w * share)
    else:
        dx, dy, roll = sway(f, meta.get("walk", []), fps)
        z = 1.06
        big = im.resize((int(W * z), int(H * z)), Image.BICUBIC).rotate(roll, Image.BICUBIC)
        ox = int((big.width - W) / 2 + dx * W)
        oy = int((big.height - H) / 2 + dy * H)
        im = big.crop((ox, oy, ox + W, oy + H))
    # cheap sensor look: slight desaturation and a vignette
    im = Image.blend(im, im.convert("L").convert("RGB"), 0.25)
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse((-W * 0.25, -H * 0.12, W * 1.25, H * 1.12), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(60 * k))
    im = Image.composite(im, Image.new("RGB", (W, H), (0, 0, 0)), vig)
    # glitch on the cut: rows torn sideways for 3 frames
    if cut and cut - 1 <= f <= cut + 2:
        a = im.copy()
        for _ in range(9):
            y0 = rng.randrange(0, H - 20)
            h = rng.randrange(6, int(60 * k))
            band = a.crop((0, y0, W, y0 + h))
            a.paste(band, (rng.randrange(-60, 60), y0))
        im = Image.blend(a, Image.new("RGB", (W, H), (200, 200, 200)), 0.15 if f == cut else 0.05)
    # REC wake-up: black, a light streak, picture
    if f <= 10:
        u = smooth((f - 3) / 7)
        blk = Image.new("RGB", (W, H), (0, 0, 0))
        im = Image.blend(blk, im, u)
        if 2 <= f <= 7:
            d = ImageDraw.Draw(im)
            yy = H // 2
            d.rectangle((0, yy - int(3 * k), W, yy + int(3 * k)), fill=(235, 240, 255))
    d = ImageDraw.Draw(im)
    big_f, small_f, sub_f, chip_f, lab_f = fonts
    stopped = f > n - 6
    # HUD
    pad = int(22 * k)
    if not stopped:
        if (f // 15) % 2 == 0:
            d.ellipse((pad, pad + 4 * k, pad + 22 * k, pad + 26 * k), fill=(230, 40, 35))
        d.text((pad + 30 * k, pad), "REC", font=big_f, fill=(245, 245, 245))
    else:
        d.rectangle((pad, pad + 4 * k, pad + 20 * k, pad + 24 * k), fill=(245, 245, 245))
        d.text((pad + 30 * k, pad), "STOP", font=big_f, fill=(245, 245, 245))
    d.text((W - pad - d.textlength("BODYCAM 05", font=big_f), pad), "BODYCAM 05", font=big_f, fill=(245, 245, 245))
    secs = 48 * 60 + 12 + int((f - 1) / fps) + (34 * 60 if f >= cut else 0)    # the van is half an hour later
    hh, mm, ss = 7 + secs // 3600, (secs // 60) % 60, secs % 60
    stamp = f"DEC 15 2026  {hh:02d}:{mm:02d}:{ss:02d} PM"
    d.text((pad, H - pad - 30 * k), stamp, font=small_f, fill=(235, 235, 235))
    bars = 2 if f < cut else 1
    bx, by = W - pad - 46 * k, H - pad - 26 * k
    d.rectangle((bx, by, bx + 40 * k, by + 18 * k), outline=(235, 235, 235), width=max(1, int(2 * k)))
    d.rectangle((bx + 40 * k, by + 5 * k, bx + 44 * k, by + 13 * k), fill=(235, 235, 235))
    for i in range(bars):
        col = (235, 235, 235) if bars > 1 else (230, 60, 50)
        d.rectangle((bx + (4 + 12 * i) * k, by + 4 * k, bx + (13 + 12 * i) * k, by + 14 * k), fill=col)
    # beat chip and subtitles
    t = (f - 1) / fps
    for ln in meta["lines"]:
        spans = ln.get("split") or [[ln["t0"], ln["t1"]]]
        if ln["t0"] - 0.1 <= t <= ln["t1"] + 0.35:
            # beat chips (HOOK / BUILD / ...) are a blockout review aid only: never in a final (owner, Dec 22)
            chip = ln.get("beat", "").upper() if meta.get("beat_chips") else ""
            if chip:
                cw = d.textlength(chip, font=chip_f) + 24 * k
                d.rounded_rectangle((pad, pad + 48 * k, pad + cw, pad + 84 * k), radius=10 * k, fill=(20, 22, 38))
                d.text((pad + 12 * k, pad + 53 * k), chip, font=chip_f, fill=(120, 230, 255))
            words = ln["text"]
            if len(spans) > 1:                     # the held-back last word appears on its own beat
                cut_at = spans[1][0]
                if t < cut_at - 0.05:
                    words = words.rsplit(" ", 1)[0]
            lines = wrap(words, sub_f, W - 2 * pad - 20 * k, d)
            y = H * 0.74
            for s in lines:
                tw = d.textlength(s, font=sub_f)
                x = (W - tw) / 2
                d.text((x, y), s, font=sub_f, fill=(255, 255, 255), stroke_width=max(2, int(4 * k)),
                       stroke_fill=(10, 10, 14))
                y += 46 * k
            break
    # labels the scene projected (e.g. the plan's printed NO BASEMENT)
    for lab in meta.get("labels", []):
        p = lab["pos"].get(str(f))
        if p and lab["f0"] + 6 <= f <= lab["f1"]:
            s = lab["text"]
            tw = d.textlength(s, font=lab_f)
            x, y = p[0] * W - tw / 2, p[1] * H - 20 * k
            d.rectangle((x - 10 * k, y - 6 * k, x + tw + 10 * k, y + 40 * k), fill=(240, 236, 220), outline=(180, 30, 25),
                        width=max(2, int(3 * k)))
            d.text((x, y), s, font=lab_f, fill=(180, 30, 25))
    if stopped:
        im = Image.blend(im, Image.new("RGB", (W, H), (0, 0, 0)), smooth((f - (n - 6)) / 5) * 0.85)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--audio", default=None)
    ap.add_argument("--mp4", default=None)
    a = ap.parse_args()
    meta = json.load(open(a.meta))
    os.makedirs(a.out, exist_ok=True)
    first = Image.open(os.path.join(a.frames, "0001.png"))
    k = first.width / 540.0
    fonts = (ImageFont.truetype(FONT, int(26 * k)), ImageFont.truetype(FONT, int(22 * k)),
             ImageFont.truetype(SANS, int(36 * k)), ImageFont.truetype(SANS, int(22 * k)),
             ImageFont.truetype(SANS, int(30 * k)))
    rng = random.Random(5)
    for f in range(1, meta["frames"] + 1):
        src = os.path.join(a.frames, f"{f:04d}.png")
        frame(src, f, meta, fonts, rng).save(os.path.join(a.out, f"{f:04d}.png"))
    if a.mp4:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(meta["fps"]), "-i", os.path.join(a.out, "%04d.png")]
        if a.audio:
            cmd += ["-i", a.audio, "-c:a", "aac", "-b:a", "192k", "-shortest"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", a.mp4]
        subprocess.run(cmd, check=True)
        print("wrote", a.mp4)


if __name__ == "__main__":
    main()
