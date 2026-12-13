"""Bright, soft sound for explainer shorts: a happy major-key marimba/ukulele bed (ducked under the
voice) + a gentle SFX palette (no square waves, no noise crackle, everything low-passed and faded).
Writes the mix plus music / fx stems so toonreel.qa can check them.

    .venv/bin/python -m toonreel.sunny_audio --meta out/koi3/meta.json --voice out/koi2/voice/voice.mp3 --out out/koi3/mix.wav

Rules (from viewer notes, see CLAUDE.md): never minor/sad progressions, no harsh highs, no clicks,
peaks <= -1 dBFS, music sits well under the voice, every SFX has a soft attack and release.
"""
import argparse
import json

import numpy as np

from toonreel.audio import SR, lowpass, midi, write_wav
from toonreel.koi_audio import load_voice

rng = np.random.default_rng(21)


def t_axis(dur):
    return np.arange(int(dur * SR)) / SR


def adsr(n, a=0.006, d=0.2, floor=0.0):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * (floor + (1 - floor) * np.exp(-np.maximum(0, t - a) / max(d, 1e-4)))
    r = min(n, int(0.012 * SR))
    e[-r:] *= np.linspace(1, 0, r)
    return e


def place(buf, clip, at, gain=1.0, pan=0.0):
    if clip.ndim == 1:
        clip = np.stack([clip * (1 - max(0, pan)), clip * (1 + min(0, pan))], 1)
    i = int(at * SR)
    if i >= len(buf) or i + len(clip) <= 0:
        return
    j0 = max(0, -i)
    c = clip[j0:len(buf) - i]
    buf[max(0, i):max(0, i) + len(c)] += c * gain


def soft(x, cut=5000):
    """gentle tone: low-pass + 3 ms fade in / 15 ms fade out"""
    x = lowpass(x, cut)
    a, r = min(len(x), int(0.003 * SR)), min(len(x), int(0.015 * SR))
    x[:a] *= np.linspace(0, 1, a)
    x[-r:] *= np.linspace(1, 0, r)
    return x


# ----------------------------------------------------------------- instruments
def marimba(freq, dur=0.5):
    t = t_axis(dur)
    w = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * freq * 4 * t) * np.exp(-t * 30)
    return w * adsr(len(t), 0.002, 0.22)


def uke(freq, dur=0.6):
    """Karplus-Strong pluck, warm"""
    n = int(dur * SR)
    p = max(2, int(SR / freq))
    buf = rng.uniform(-1, 1, p)
    buf = lowpass(buf, 3000)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = 0.5 * (buf[i % p] + buf[(i + 1) % p]) * 0.996
    return out * adsr(n, 0.002, 0.35)


def bass(freq, dur=0.4):
    t = t_axis(dur)
    w = np.sin(2 * np.pi * freq * t) + 0.2 * np.sin(4 * np.pi * freq * t)
    return w * adsr(len(t), 0.004, 0.25, 0.2)


def kick():
    t = t_axis(0.18)
    f = 120 * np.exp(-t * 28) + 48
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * adsr(len(t), 0.001, 0.08)


def shaker():
    n = int(0.06 * SR)
    x = rng.standard_normal(n)
    x = lowpass(x - lowpass(x, 2500), 5200)
    return x * adsr(n, 0.004, 0.02) * 0.5


def clap():
    n = int(0.12 * SR)
    x = lowpass(rng.standard_normal(n), 3200)
    return x * adsr(n, 0.002, 0.04) * 0.6


def music(total, bpm=116):
    """C - F - G - F (I IV V IV), bouncy, only major colours"""
    out = np.zeros((int(total * SR) + SR, 2))
    beat = 60 / bpm
    prog = [(48, (60, 64, 67, 69)), (53, (60, 65, 69, 72)), (55, (59, 62, 67, 71)), (53, (60, 65, 69, 74))]
    mel = [[76, None, 79, 76, 74, None, 72, 74], [77, None, 76, 72, 69, None, 72, None],
           [74, None, 79, 74, 71, None, 74, 79], [77, 76, 74, None, 72, None, None, None]]
    end = total - 1.0
    t0, bar = 0.0, 0
    while t0 < end:
        root, ch = prog[bar % 4]
        for k in range(8):                          # 8th notes
            t = t0 + k * beat / 2
            if k in (0, 3, 6):                      # uke strum on the syncopation
                for j, n in enumerate(ch[:3]):
                    place(out, uke(midi(n), 0.5), t + j * 0.012, 0.16, pan=-0.2)
            m = mel[bar % 4][k] if bar % 8 >= 2 else None    # melody enters after 2 bars
            if m:
                place(out, marimba(midi(m), 0.45), t, 0.22, pan=0.2)
            place(out, shaker(), t + beat / 4, 0.12, pan=0.3 * (1 if k % 2 else -1))
        for b in range(4):
            place(out, bass(midi(root - 12 + (12 if b == 3 else 0)), beat * 0.9), t0 + b * beat, 0.42)
            if b in (0, 2):
                place(out, kick(), t0 + b * beat, 0.35)
            else:
                place(out, clap(), t0 + b * beat, 0.16)
        t0 += 4 * beat
        bar += 1
    for n in (60, 64, 67, 72, 76):
        place(out, marimba(midi(n), 1.8), end + 0.05, 0.22)
    place(out, bass(midi(36), 1.6), end + 0.05, 0.4)
    out = out[:int(total * SR)]
    out[:, 0] = lowpass(out[:, 0], 6500)
    out[:, 1] = lowpass(out[:, 1], 6500)
    return out


# ----------------------------------------------------------------- soft sfx
def s_pop(pitch=1.0):            # bubble pop
    t = t_axis(0.11)
    f = (420 + 520 * (t / t[-1]) ** 0.6) * pitch
    return soft(np.sin(2 * np.pi * np.cumsum(f) / SR) * adsr(len(t), 0.003, 0.04), 4000)


def s_whoosh(dur=0.32):
    n = int(dur * SR)
    x = lowpass(lowpass(rng.standard_normal(n), np.linspace(300, 1800, n)), 2000)
    return soft(x * np.sin(np.linspace(0, np.pi, n)) ** 2 * 1.4, 2500)


def s_thud():
    t = t_axis(0.2)
    f = 140 * np.exp(-t * 22) + 55
    return soft(np.sin(2 * np.pi * np.cumsum(f) / SR) * adsr(len(t), 0.002, 0.07), 1200)


def s_splash():
    n = int(0.45 * SR)
    x = lowpass(rng.standard_normal(n), np.linspace(3200, 700, n)) * adsr(n, 0.006, 0.12) * 1.6
    for k in range(3):
        b = s_pop(rng.uniform(0.9, 1.3)) * 0.35
        i = int((0.07 + k * 0.07) * SR)
        x[i:i + len(b)] += b
    return soft(x, 3500)


def s_plip():
    t = t_axis(0.12)
    f = 500 + 900 * (t / t[-1]) ** 2
    return soft(np.sin(2 * np.pi * np.cumsum(f) / SR) * adsr(len(t), 0.003, 0.04) * 0.7, 3500)


def s_dig():
    out = np.zeros(int(0.45 * SR))
    for k in range(2):
        n = int(0.14 * SR)
        c = lowpass(rng.standard_normal(n), 900) * adsr(n, 0.004, 0.04) * 1.6
        i = int(k * 0.16 * SR)
        out[i:i + n] += c
    th = s_thud() * 0.7
    out[:len(th)] += th
    return soft(out, 1500)


def s_fill(dur=0.9):
    n = int(dur * SR)
    x = lowpass(rng.standard_normal(n), 1300) * np.sin(np.linspace(0, np.pi, n)) ** 1.5 * 0.8
    for _ in range(5):
        b = s_plip() * 0.3
        i = int(rng.uniform(0.05, dur - 0.15) * SR)
        x[i:i + len(b)] += b
    return soft(x, 2500)


def s_trickle(dur=1.6):
    n = int(dur * SR)
    x = lowpass(rng.standard_normal(n), 1600) * 0.35
    x *= np.minimum(1, np.arange(n) / (0.25 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.6 * SR))
    return soft(x, 2000)


def s_bubbles(dur=1.0):
    out = np.zeros(int(dur * SR))
    for _ in range(7):
        b = s_plip() * rng.uniform(0.2, 0.4)
        i = int(rng.uniform(0, dur - 0.13) * SR)
        out[i:i + len(b)] += b
    return out


def s_tink():                    # ice forming: soft glassy "tink-tink"
    out = np.zeros(int(0.7 * SR))
    for k, n in enumerate((88, 93)):
        t = t_axis(0.5)
        w = (np.sin(2 * np.pi * midi(n) * t) + 0.3 * np.sin(2 * np.pi * midi(n) * 2.4 * t)) * adsr(len(t), 0.002, 0.12)
        i = int(k * 0.09 * SR)
        out[i:i + len(w)] += w * 0.5
    return soft(out, 5500)


def s_nope():                    # friendly "uh-uh": two soft descending marimba notes
    out = np.zeros(int(0.5 * SR))
    for k, n in enumerate((67, 64)):
        w = marimba(midi(n), 0.3)
        i = int(k * 0.15 * SR)
        out[i:i + len(w)] += w * 0.8
    return soft(out, 3000)


def s_chime():
    out = np.zeros(int(1.4 * SR))
    for k, n in enumerate((72, 76, 79, 84)):
        w = marimba(midi(n), 0.9)
        i = int(k * 0.07 * SR)
        out[i:i + len(w)] += w * 0.6
    return soft(out, 5000)


def s_rewind(dur=0.85):          # tape spin-back, warm
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = lowpass(rng.standard_normal(n), np.linspace(400, 2200, n)) * 0.8
    w = np.sin(2 * np.pi * np.cumsum(np.linspace(220, 660, n)) / SR) * 0.25 * (1 + 0.3 * np.sin(2 * np.pi * 9 * t))
    return soft((x + w) * np.sin(np.linspace(0, np.pi, n)) ** 1.2, 2500)


def s_flap():
    return s_whoosh(0.22) * 0.8


SFX = {
    "rewind": (s_rewind, 0.55), "nope": (s_nope, 0.55), "crack": (s_tink, 0.4), "bubbles": (s_bubbles, 0.35),
    "chime": (s_chime, 0.35), "flap": (s_flap, 0.4), "pop": (lambda: s_pop(rng.uniform(0.9, 1.2)), 0.3),
    "whoosh": (s_whoosh, 0.45), "thud": (s_thud, 0.6), "splash": (s_splash, 0.4), "plip": (s_plip, 0.3),
    "dig": (s_dig, 0.55), "fill": (s_fill, 0.45), "trickle": (s_trickle, 0.35),
}


def limiter(x, ceiling_db=-1.5, release=0.08):
    c = 10 ** (ceiling_db / 20)
    a = np.abs(x).max(1)
    g = np.minimum(1, c / np.maximum(a, 1e-9))
    # smooth: instant attack (with 3 ms look-ahead), slow release
    look = int(0.003 * SR)
    g = np.minimum.accumulate(np.lib.stride_tricks.sliding_window_view(np.pad(g, (0, look), constant_values=1), look + 1),
                              axis=1)[:, -1]
    rel = np.exp(-1 / (release * SR))
    out = np.empty_like(g)
    cur = 1.0
    for i, v in enumerate(g):
        cur = v if v < cur else v + (cur - v) * rel
        out[i] = cur
    return x * out[:, None]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    meta = json.load(open(a.meta))
    fps, total = meta["fps"], meta["frames"] / meta["fps"]
    n = int(total * SR)
    voice = np.zeros((n, 2))
    if a.voice != "none":                            # "none": music + sfx only (a blockout before the voice take)
        v = load_voice(a.voice)
        i0 = int(meta["voff"] * SR)
        m = min(n - i0, len(v))
        voice[i0:i0 + m] = v[:m]
        voice *= 0.62 / max(1e-6, np.abs(voice).max())

    e = np.abs(voice).mean(1)
    win = int(0.12 * SR)
    e = np.convolve(e, np.ones(win) / win, "same")
    e = np.clip(e / (np.percentile(e[e > 0], 80) + 1e-9), 0, 1) if (e > 0).any() else e
    duck = 1 - 0.5 * np.convolve(e, np.ones(int(0.3 * SR)) / int(0.3 * SR), "same")
    mus = music(total)
    mus *= 0.2 / max(1e-6, np.abs(mus).max()) * duck[:, None] * 1.4

    fx = np.zeros((n, 2))
    last = {}
    for ev in meta["events"]:
        kind, f = ev["kind"], ev["frame"]
        if kind not in SFX:
            continue
        if kind in ("pop", "plip") and f - last.get(kind, -99) < 3:
            continue
        last[kind] = f
        fn, g = SFX[kind]
        place(fx, fn(), (f - 1) / fps, g * 0.5, pan=float(rng.uniform(-0.25, 0.25)))
    mix = voice + mus + fx
    fade = int(0.5 * SR)
    for arr in (mix, mus, fx):
        arr[-fade:] *= np.linspace(1, 0, fade)[:, None]
    mix = limiter(mix)
    write_wav(a.out, mix)
    write_wav(a.out.replace(".wav", "_music.wav"), limiter(mus))
    write_wav(a.out.replace(".wav", "_fx.wav"), limiter(fx))
    print("wrote", a.out, f"{total:.2f}s  peak {20 * np.log10(np.abs(mix).max()):.2f} dBFS")


if __name__ == "__main__":
    main()
