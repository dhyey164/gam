"""Sound for scenes/horror_pov.py (10 s found footage). All synthesized: breaths are shaped noise with a little
voice under them, no recorded or cloned voices.

    .venv/bin/python -m toonreel.horror_audio --out out/horror_pov/mix.wav
"""
import argparse
import math
import wave

import numpy as np

SR = 44100
FPS = 30
DUR = 10.0
rng = np.random.default_rng(13)

# timeline, kept in step with scenes/horror_pov.py
APPEAR, TWITCH, RUN0, RUN1, REACH, DARK, DROP = 150, 184, 198, 282, 279, 287, 288
FY0, FY1, CAM_Y_END = 17.2, -2.25, -3.5


def fig_y(f):
    u = min(1.0, max(0.0, (f - RUN0) / (RUN1 - RUN0)))
    return FY0 + (FY1 - FY0) * u ** 1.45


def cam_y(f):
    return 0.3 if f < 204 else 0.3 + (CAM_Y_END - 0.3) * min(1.0, (f - 204) / 78)


def band(x, lo, hi, soft=0.25):
    """FFT band-pass with soft (log-frequency) skirts."""
    n = len(x)
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(n, 1 / SR) + 1e-3
    lf = np.log2(fr)
    m = np.clip((lf - math.log2(max(lo, 1))) / soft + 0.5, 0, 1) * np.clip((math.log2(hi) - lf) / soft + 0.5, 0, 1)
    return np.fft.irfft(X * m, n)


def env_ar(n, a, r, shape=2.0):
    t = np.arange(n) / SR
    att = np.clip(t / max(a, 1e-3), 0, 1) ** 1.5
    rel = np.clip((n / SR - t) / max(r, 1e-3), 0, 1) ** shape
    return att * rel


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


class Mix:
    def __init__(self):
        self.dry = np.zeros(int(SR * DUR) + SR)
        self.wet = np.zeros_like(self.dry)

    def add(self, t, x, gain=1.0, verb=0.35):
        i = int(t * SR)
        if i >= len(self.dry):
            return
        x = x[: len(self.dry) - i]
        self.dry[i:i + len(x)] += x * gain
        self.wet[i:i + len(x)] += x * gain * verb


# ---------------------------------------------------------------- sources
def breath(dur, kind, strength=1.0, voice=0.0, pitch=150.0):
    """kind 'in': rising airy gasp; 'out': falling, shakier, lower."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = rng.normal(0, 1, n)
    if kind == "in":
        x = band(noise, 900, 3600) * 0.9 + band(noise, 350, 900) * 0.4
        e = env_ar(n, dur * 0.35, dur * 0.45, 1.5) * (0.6 + 0.4 * t / dur)
    else:
        x = band(noise, 250, 1500) + band(noise, 1500, 3000) * 0.3
        e = env_ar(n, dur * 0.08, dur * 0.7, 2.0)
        e *= 1 + 0.35 * np.sin(2 * np.pi * 11 * t + rng.uniform(0, 6))      # shudder
    x = norm(x) * e
    if voice > 0:
        f0 = pitch * (1 + 0.04 * np.sin(2 * np.pi * 5.5 * t)) * (1.08 - 0.12 * t / dur if kind == "out" else 1.0)
        ph = 2 * np.pi * np.cumsum(f0) / SR
        v = sum(np.sin(k * ph) / k ** 1.2 for k in range(1, 12))
        v = band(v, 120, 3000)
        x += norm(v) * e * voice
    return x * strength


def thump(freq=55, dur=0.22, drop=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = freq * (1 + drop * np.exp(-t * 30))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR)
    return x * env_ar(n, 0.004, dur * 0.95, 3.0)


def slap(dur=0.12, lo=400, hi=3000):
    n = int(dur * SR)
    x = band(rng.normal(0, 1, n), lo, hi)
    return norm(x) * env_ar(n, 0.002, dur * 0.95, 4.0)


def drip():
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    f = rng.uniform(1300, 2200) * (1 + 0.6 * np.exp(-t * 40))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env_ar(n, 0.002, 0.24, 6.0)


def build():
    m = Mix()
    total = int(SR * DUR)
    t = np.arange(total) / SR

    # fluorescent hum + a far-off rumble, muffled until the eyes open
    hum = sum(np.sin(2 * np.pi * h * t + h) / (1 + i) for i, h in enumerate((100, 200, 300, 400)))
    hum = hum * (1 + 0.15 * band(rng.normal(0, 1, total), 2, 12))
    rumble = band(rng.normal(0, 1, total), 25, 120)
    amb = norm(hum) * 0.05 + norm(rumble) * 0.08
    wake = np.clip((t - 1.4) / 0.8, 0, 1)
    amb = band(amb, 20, 300) * (1 - wake) + amb * wake
    amb[t > DARK / FPS] *= np.exp(-(t[t > DARK / FPS] - DARK / FPS) * 30)
    m.add(0, amb, 1.0, 0.1)
    for tt in np.sort(rng.uniform(0.5, 9.4, 7)):
        m.add(tt, drip(), 0.05, 0.9)

    # waking: a gasp, a shaky exhale, two more ragged breaths
    m.add(0.32, breath(0.55, "in", 1.0, 0.35, 190), 0.55)
    m.add(0.9, breath(0.85, "out", 0.8, 0.25, 150), 0.45)
    m.add(1.8, breath(0.4, "in", 0.8, 0.15), 0.4)
    m.add(2.25, breath(0.6, "out", 0.7, 0.15), 0.35)
    # heavy breathing while looking around (every ~1.15 s, as the camera bob)
    for tt in np.arange(3.0, APPEAR / FPS - 0.2, 1.15):
        m.add(tt, breath(0.42, "in", 0.7), 0.3)
        m.add(tt + 0.47, breath(0.55, "out", 0.6, 0.08), 0.28)
    # it appears: a sharp small intake, then held breath
    m.add(APPEAR / FPS + 0.15, breath(0.3, "in", 1.0, 0.3, 230), 0.4)

    # tube flicker crackles (soft-edged)
    for f in (APPEAR, APPEAR + 1, APPEAR + 4, APPEAR + 8):
        x = band(rng.normal(0, 1, int(0.07 * SR)), 150, 2500) * env_ar(int(0.07 * SR), 0.004, 0.06)
        m.add(f / FPS, norm(x), 0.12, 0.4)
        m.add(f / FPS, thump(100, 0.1, 0.1), 0.06, 0.2)

    # heartbeat, climbing from ~80 to ~165 bpm
    tt = 4.3
    while tt < DARK / FPS:
        bpm = 80 + 85 * np.clip((tt - 4.3) / 4.7, 0, 1) ** 1.3
        g = 0.22 + 0.3 * np.clip((tt - 4.3) / 4.7, 0, 1)
        m.add(tt, thump(48, 0.2), g, 0.05)
        m.add(tt + 0.13, thump(44, 0.18), g * 0.7, 0.05)
        tt += 60 / bpm

    # the head twitch: a wet crack
    m.add(TWITCH / FPS, slap(0.05, 900, 4000), 0.25, 0.8)
    m.add(TWITCH / FPS, thump(90, 0.12, 0.3), 0.18, 0.6)

    # it runs: a clicking rattle in its throat, wet slaps getting closer, every dying tube pops
    n = int((DARK - RUN0) / FPS * SR)
    tr = np.arange(n) / SR
    rat = band(rng.normal(0, 1, n), 180, 1100) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 24 * tr)))
    rat = band(rat, 150, 2500)
    dist = np.array([fig_y(RUN0 + s * FPS) - cam_y(RUN0 + s * FPS) for s in tr])
    m.add(RUN0 / FPS, norm(rat) * np.clip(1.6 / np.maximum(dist, 0.8), 0, 1) * env_ar(n, 0.3, 0.02), 0.5, 0.4)
    dist_prev = 0.0
    for f10 in range(RUN0 * 10, RUN1 * 10):
        f = f10 / 10
        d = FY0 - fig_y(f)
        if int(d / 1.35) != int(dist_prev / 1.35):
            near = fig_y(f) - cam_y(f)
            g = min(1.0, 2.2 / max(near, 1.2))
            m.add(f / FPS, slap(0.1, 300, 2600), 0.55 * g, 0.6)
            m.add(f / FPS, thump(60, 0.15, 0.4), 0.5 * g, 0.4)
        dist_prev = d
    for ty in (10.4, 4.2, 1.2):
        u = ((FY0 - ty) / (FY0 - FY1)) ** (1 / 1.45)
        f = RUN0 + u * (RUN1 - RUN0) + 1
        for k in range(3):
            x = band(rng.normal(0, 1, int(0.05 * SR)), 300, 3500) * env_ar(int(0.05 * SR), 0.003, 0.045)
            m.add((f + k * 1.3 - 3) / FPS, norm(x), 0.1, 0.4)
        x = band(rng.normal(0, 1, int(0.3 * SR)), 1500, 4800) * env_ar(int(0.3 * SR), 0.003, 0.28, 5)
        m.add(f / FPS, norm(x), 0.2, 0.9)                          # glassy pop as it dies

    # panic: fast shallow breathing with a whimper, our own scuffing steps
    tt = RUN0 / FPS + 0.1
    while tt < REACH / FPS:
        m.add(tt, breath(0.18, "in", 1.0, 0.45, 260), 0.33)
        m.add(tt + 0.2, breath(0.2, "out", 1.0, 0.4, 240), 0.3)
        tt += 0.42
    for f in range(204, 284, 10):
        m.add(f / FPS, slap(0.09, 200, 1500), 0.18, 0.3)

    # the reach: a choked cry, a low dissonant swell; then dark, the camera hits the floor, hiss
    m.add(REACH / FPS + 0.05, breath(0.35, "in", 1.0, 0.7, 320), 0.5)
    n = int((DARK - REACH + 6) / FPS * SR)
    ts = np.arange(n) / SR
    sw = sum(np.sin(2 * np.pi * fr * ts) for fr in (55, 58.3, 82.4, 87.3)) \
        + 0.3 * np.sin(2 * np.pi * (700 + 900 * ts) * ts)
    m.add(REACH / FPS, norm(sw) * env_ar(n, 0.2, 0.03), 0.4, 0.5)
    m.add(295 / FPS, thump(80, 0.25, 0.6), 0.6, 0.5)
    m.add(295 / FPS, slap(0.08, 200, 2000), 0.35, 0.5)
    m.add(297 / FPS, thump(95, 0.15, 0.4), 0.3, 0.5)
    n = int(0.12 * SR)
    m.add(296 / FPS, norm(band(rng.normal(0, 1, n), 300, 4500)) * env_ar(n, 0.01, 0.1), 0.12, 0.0)

    # tunnel reverb: a 1.4 s dark tail
    ir_n = int(1.4 * SR)
    ir = band(rng.normal(0, 1, ir_n), 120, 3500) * np.exp(-np.arange(ir_n) / SR * 4.2)
    ir = ir / np.sqrt((ir ** 2).sum())
    L = len(m.wet) + ir_n
    wet = np.fft.irfft(np.fft.rfft(m.wet, L) * np.fft.rfft(ir, L), L)[: len(m.dry)]
    out = (m.dry + 0.6 * wet)[:total]
    out = band(out, 25, 5200, 0.35)
    fade = np.clip((DUR - t) / 0.05, 0, 1)
    out *= fade
    return out / np.abs(out).max() * 10 ** (-1.5 / 20)


def write(path, x):
    y = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(y.tobytes())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/horror_pov/mix.wav")
    write(ap.parse_args().out, build())
