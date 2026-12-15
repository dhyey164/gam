"""Film-style finish for a realistic still: lateral chromatic fringe, vignette, cool shadows, fine grain.

    .venv/bin/python -m toonreel.filmgrade IN.png OUT.png
"""
import sys

import numpy as np
from PIL import Image


def grade(src, dst, grain=0.022, vignette=0.45, ca=1.6, seed=3):
    im = np.asarray(Image.open(src).convert("RGB")).astype(np.float32) / 255.0
    h, w, _ = im.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = (w - 1) / 2, (h - 1) / 2
    # chromatic fringe: scale red out and blue in around the centre (stronger at the edges)
    out = im.copy()
    for ch, k in ((0, ca), (2, -ca)):
        s = 1 + k / max(w, h)
        sx = np.clip(cx + (xx - cx) / s, 0, w - 1).astype(np.int32)
        sy = np.clip(cy + (yy - cy) / s, 0, h - 1).astype(np.int32)
        out[..., ch] = im[sy, sx, ch]
    # vignette
    r = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2) / np.sqrt(2)
    out *= (1 - vignette * r ** 2.2)[..., None]
    # cool, green-teal shadows, keep highlights
    lum = out.mean(axis=2, keepdims=True)
    tint = np.array([0.93, 1.0, 1.04], np.float32)
    out = out * (tint + (1 - tint) * np.clip(lum * 2, 0, 1))
    # luminance grain, heavier in the mids
    rng = np.random.default_rng(seed)
    g = rng.normal(0, 1, (h, w, 1)).astype(np.float32)
    out += g * grain * (0.4 + 0.6 * np.sqrt(np.clip(lum, 0, 1)))
    Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)).save(dst)


if __name__ == "__main__":
    grade(sys.argv[1], sys.argv[2])
