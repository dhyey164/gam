"""Overlays for the koi pilot: word-synced captions, fast-forward chips, chamber labels,
check badge and hearts. Then encode (optionally muxing audio).

    .venv/bin/python -m toonreel.compose_koi --frames out/koi/frames --meta out/koi/meta.json \
        --words out/koi/voice/words.json --audio out/koi/mix.wav --out out/koi/koi_pilot.mp4
"""
import argparse
import glob
import json
import math
import os
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageDraw

from toonreel.compose import INK, draw_ff_chip, ease_pop, font

YELLOW = (255, 210, 63)
GREEN = (88, 196, 92)
PINK = (242, 98, 140)


# ------------------------------------------------------------------ captions
def chunk_words(words, voff, fps, max_words=3):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        brk = (len(cur) >= max_words or w["word"][-1] in ".,!?" or nxt is None
               or nxt["start"] - w["end"] > 0.25)
        if brk:
            chunks.append(cur)
            cur = []
    out = []
    for k, c in enumerate(chunks):
        f0 = int(round((c[0]["start"] + voff) * fps))
        if k + 1 < len(chunks):
            f1 = int(round((chunks[k + 1][0]["start"] + voff) * fps)) - 1
        else:
            f1 = int(round((c[-1]["end"] + voff + 0.6) * fps))
        out.append({"f0": f0, "f1": f1,
                    "words": [(w["word"], int(round((w["start"] + voff) * fps))) for w in c]})
    return out


def draw_caption(over, chunk, i, k):
    W, H = over.size
    t = (i - chunk["f0"]) / 6
    s = ease_pop(t)
    if s <= 0.01:
        return
    size = max(8, int(96 * k * s))
    f = font(size, black=True)
    words = [w for w, _ in chunk["words"]]
    active = max([j for j, (_, fw) in enumerate(chunk["words"]) if fw <= i] or [0])
    space = int(size * 0.28)
    widths = [f.getbbox(w)[2] - f.getbbox(w)[0] for w in words]
    total = sum(widths) + space * (len(words) - 1)
    if total > W * 0.9:      # shrink to fit
        size = int(size * W * 0.9 / total)
        f = font(size, black=True)
        space = int(size * 0.28)
        widths = [f.getbbox(w)[2] - f.getbbox(w)[0] for w in words]
        total = sum(widths) + space * (len(words) - 1)
    x = (W - total) // 2
    y = int(H * 0.74)
    d = ImageDraw.Draw(over)
    for j, w in enumerate(words):
        col = YELLOW if j == active else (255, 255, 255)
        d.text((x, y), w, font=f, fill=col, stroke_width=max(2, int(11 * k * s)), stroke_fill=INK, anchor="lm")
        x += widths[j] + space


# ------------------------------------------------------------------ labels / badges
def draw_label(over, text, ax, ay, t, k):
    s = ease_pop(t)
    if s <= 0.01:
        return
    W, H = over.size
    d = ImageDraw.Draw(over)
    f = font(int(44 * k * s), black=True)
    bb = f.getbbox(text)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    px, py = int(22 * k * s), int(14 * k * s)
    x0 = max(int(16 * k), int(ax * W - 26 * k))
    y1 = int(ay * H - 18 * k)
    y0 = y1 - th - 2 * py
    x1 = x0 + tw + 2 * px
    if x1 > W - 16 * k:
        x0, x1 = x0 - (x1 - (W - int(16 * k))), W - int(16 * k)
    # pointer
    tip = (int(ax * W), int(ay * H))
    d.polygon([(tip[0] - 14 * k, y1 - 2), (tip[0] + 14 * k, y1 - 2), tip], fill="white", outline=INK)
    d.rounded_rectangle([x0, y0, x1, y1], radius=int(16 * k * s), fill="white", outline=INK, width=max(2, int(6 * k)))
    d.polygon([(tip[0] - 11 * k, y1 - 4), (tip[0] + 11 * k, y1 - 4), (tip[0], tip[1] - 6 * k)], fill="white")
    d.text(((x0 + x1) // 2, (y0 + y1) // 2), text, font=f, fill=INK, anchor="mm")


def draw_check(over, t, k):
    s = ease_pop(t)
    if s <= 0.01:
        return
    W, H = over.size
    d = ImageDraw.Draw(over)
    cx, cy, r = W // 2, int(H * 0.16), int(70 * k * s)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GREEN, outline=INK, width=max(2, int(8 * k)))
    pts = [(cx - 0.45 * r, cy + 0.02 * r), (cx - 0.12 * r, cy + 0.36 * r), (cx + 0.5 * r, cy - 0.34 * r)]
    d.line(pts, fill=INK, width=max(3, int(26 * k * s)), joint="curve")
    d.line(pts, fill="white", width=max(2, int(14 * k * s)), joint="curve")


def draw_cross(over, t, k):
    s = ease_pop(t)
    if s <= 0.01:
        return
    W, H = over.size
    d = ImageDraw.Draw(over)
    cx, cy, r = W // 2, int(H * 0.30), int(110 * k * s)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(232, 72, 72), outline=INK, width=max(2, int(9 * k)))
    a = r * 0.45
    for p, q in (((cx - a, cy - a), (cx + a, cy + a)), ((cx - a, cy + a), (cx + a, cy - a))):
        d.line([p, q], fill=INK, width=max(3, int(34 * k * s)))
        d.line([p, q], fill="white", width=max(2, int(20 * k * s)))


def heart(d, cx, cy, r, fill):
    pts = []
    for n in range(40):
        a = math.tau * n / 40
        x = 16 * math.sin(a) ** 3
        y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
        pts.append((cx + x * r / 16, cy - y * r / 16))
    d.polygon(pts, fill=fill, outline=INK, width=max(2, int(r / 7)))


def draw_hearts(over, i, f0, k):
    W, H = over.size
    d = ImageDraw.Draw(over)
    for n, (dx, delay, sz) in enumerate(((-0.18, 0, 1.0), (0.05, 6, 0.8), (0.22, 12, 0.9), (-0.02, 20, 0.65))):
        t = (i - f0 - delay) / 30
        if t < 0 or t > 1.6:
            continue
        s = ease_pop(t * 4)
        a = 1 - max(0, (t - 1.1) / 0.5)
        if a <= 0:
            continue
        cx = W * (0.5 + dx) + 18 * k * math.sin(t * 6 + n)
        cy = H * (0.45 - 0.12 * t)
        layer = Image.new("RGBA", over.size, (0, 0, 0, 0))
        heart(ImageDraw.Draw(layer), cx, cy, 46 * k * sz * s, PINK)
        if a < 1:
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        over.alpha_composite(layer)


# ------------------------------------------------------------------ frame
CTX = {}


def draw_goalbar(over, gb, i, k):
    """the video's GOAL as a progress bar down the right edge: a rail from the surface to the goal, a fill that
    follows the pebble, checkpoint ticks that light up as it passes them, and the goal flag at the bottom.
    gb = {"f0", "f1", "fill": {frame: 0..1}, "ticks": [[frac, text]], "goal": text, "title": text}"""
    if not gb["f0"] <= i <= gb["f1"]:
        return
    s = ease_pop(min(i - gb["f0"], gb["f1"] - i) / 8)
    if s <= 0.01:
        return
    W, H = over.size
    d = ImageDraw.Draw(over)
    u = gb["fill"].get(str(i), 0.0)
    x, y0, y1, w = int(70 * k), int(250 * k), int(1100 * k), int(26 * k * s)
    title = font(int(30 * k * s), black=True)
    d.text((x + int(10 * k), y0 - int(34 * k)), gb["title"], font=title, fill="white", stroke_width=max(2, int(5 * k)),
           stroke_fill=INK, anchor="mm")
    d.rounded_rectangle([x - w // 2, y0, x + w // 2, y1], radius=w // 2, fill=(28, 34, 58), outline=INK,
                        width=max(2, int(5 * k)))
    yf = int(y0 + (y1 - y0) * u)
    if yf > y0 + 4:
        d.rounded_rectangle([x - w // 2 + 5, y0 + 5, x + w // 2 - 5, max(y0 + 6, yf)], radius=w // 2 - 5, fill=YELLOW)
    tf = font(int(28 * k * s), black=True)
    for frac, text in gb["ticks"]:
        yt = int(y0 + (y1 - y0) * frac)
        lit = u >= frac
        d.ellipse([x - 13 * k, yt - 13 * k, x + 13 * k, yt + 13 * k], fill=GREEN if lit else (200, 205, 215),
                  outline=INK, width=max(2, int(4 * k)))
        d.text((x + 24 * k, yt), text, font=tf, fill="white" if lit else (190, 195, 210),
               stroke_width=max(2, int(5 * k)), stroke_fill=INK, anchor="lm")
    gl = u >= 0.999
    d.text((x + 24 * k, y1 + 6 * k), gb["goal"], font=font(int(34 * k * s), black=True), fill=YELLOW if gl else "white",
           stroke_width=max(2, int(6 * k)), stroke_fill=INK, anchor="rm")
    d.polygon([(x, y1 + 30 * k), (x, y1 - 10 * k), (x + 34 * k, y1 + 2 * k)], fill=PINK if gl else (220, 220, 230),
              outline=INK)


def compose_frame(args):
    fp, outp = args
    meta, chunks = CTX["meta"], CTX["chunks"]
    i = int(os.path.basename(fp).split(".")[0])
    img = Image.open(fp).convert("RGBA")
    W, H = img.size
    k = W / 1080
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    for chip in meta["chips"]:
        f0, f1, text = chip[:3]
        if f0 <= i <= f1:
            s = ease_pop((i - (chip[3] if len(chip) > 3 else f0)) / 6)   # 4th item: pop-in frame (a counting chip)
            if s > 0.01:
                draw_ff_chip(d, int(48 * k), int(80 * k), text, 1.35 * k * s)
    if "goalbar" in meta:
        draw_goalbar(over, meta["goalbar"], i, k)
    for lab in meta["labels"]:
        if lab["f0"] <= i <= lab["f1"]:
            ax, ay = lab["pos"][str(i)]
            ay = min(ay, 0.66)                 # never sit on the caption line (y ~0.74)
            if "goalbar" in meta:
                ax = max(ax, 0.2)              # nor on the GOAL bar at the left edge
            draw_label(over, lab["text"], ax, ay, (i - lab["f0"]) / 7, k)
    if "check" in meta and i >= meta["check"]:
        draw_check(over, (i - meta["check"]) / 8, k)
    if "hearts" in meta and i >= meta["hearts"]:
        draw_hearts(over, i, meta["hearts"], k)
    if "cross" in meta and meta["cross"][0] <= i <= meta["cross"][1]:
        draw_cross(over, (i - meta["cross"][0]) / 7, k)
    for c in chunks:
        if c["f0"] <= i <= c["f1"]:
            draw_caption(over, c, i, k)
    if "grade" in meta:
        img = grade(img, meta["grade"])
    Image.alpha_composite(img, over).convert("RGB").save(outp)
    return i


def grade(img, g):
    """anime-ish post: contrast + saturation, soft vignette, static paper grain"""
    import numpy as np
    a = np.asarray(img.convert("RGB"), np.float32) / 255.0
    H, W = a.shape[:2]
    a = (a - 0.5) * g.get("contrast", 1.0) + 0.5
    lum = (a @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]
    a = lum + (a - lum) * g.get("saturation", 1.0)
    if "vig" not in CTX or CTX["vig"].shape[:2] != (H, W):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx / W - 0.5) * 1.1) ** 2 + ((yy / H - 0.5) * 0.9) ** 2)
        CTX["vig"] = (1 - g.get("vignette", 0.0) * np.clip((r - 0.25) / 0.45, 0, 1) ** 1.6)[..., None]
        rs = np.random.default_rng(5)
        gr = rs.standard_normal((H // 2 + 1, W // 2 + 1)).astype(np.float32)
        gr = gr.repeat(2, 0).repeat(2, 1)[:H, :W]
        CTX["grain"] = (gr * g.get("grain", 0.0))[..., None]
    if g.get("bloom", 0) > 0:                  # soft glow around bright emissive bits (flame, flows, aurora)
        from PIL import ImageFilter
        thr = g.get("bloom_thr", 0.8)
        c = np.clip(a, 0, 1)
        mx, mn = c.max(-1, keepdims=True), c.min(-1, keepdims=True)
        sat = (mx - mn) / np.maximum(mx, 1e-3)          # saturated brights only: white snow never blooms
        hi = c * np.clip((mx - thr) / (1 - thr), 0, 1) * np.clip(sat * 2.0, 0, 1)
        im = Image.fromarray((hi * 255).astype(np.uint8), "RGB")
        sm = im.resize((max(1, W // 4), max(1, H // 4)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(W / 160))
        a = a + g["bloom"] * np.asarray(sm.resize((W, H), Image.BILINEAR), np.float32) / 255.0
    a = a * CTX["vig"] + CTX["grain"]
    out = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").convert("RGBA")
    return out


def _init(meta, chunks):
    CTX["meta"], CTX["chunks"] = meta, chunks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--words", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--audio", default=None)
    ap.add_argument("--only", default=None, help="comma list of frame numbers -> write PNGs next to --out")
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    meta = json.load(open(a.meta))
    chunks = chunk_words(json.load(open(a.words)), meta["voff"], meta["fps"])
    files = sorted(glob.glob(os.path.join(a.frames, "[0-9]*.png")))
    if a.only:
        want = {int(x) for x in a.only.split(",")}
        files = [f for f in files if int(os.path.basename(f).split(".")[0]) in want]
        os.makedirs(a.out, exist_ok=True)
        _init(meta, chunks)
        for fp in files:
            compose_frame((fp, os.path.join(a.out, "ov_" + os.path.basename(fp))))
        print("wrote", len(files), "previews to", a.out)
        return
    assert files, "no frames"
    with tempfile.TemporaryDirectory() as tmp:
        jobs = [(fp, os.path.join(tmp, f"{int(os.path.basename(fp).split('.')[0]):04d}.png")) for fp in files]
        with ProcessPoolExecutor(a.jobs, initializer=_init, initargs=(meta, chunks)) as ex:
            list(ex.map(compose_frame, jobs, chunksize=8))
        first = int(os.path.basename(files[0]).split(".")[0])
        cmd = ["ffmpeg", "-y", "-v", "error", "-framerate", str(meta["fps"]), "-start_number", str(first),
               "-i", os.path.join(tmp, "%04d.png")]
        if a.audio:
            cmd += ["-ss", f"{(first - 1) / meta['fps']:.3f}", "-i", a.audio, "-c:a", "aac", "-b:a", "192k", "-shortest"]
        cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out]
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        subprocess.run(cmd, check=True)
    print("wrote", a.out, f"({len(files)} frames)")


if __name__ == "__main__":
    main()
