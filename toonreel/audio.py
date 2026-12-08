"""Procedural sound track for toon shorts. Everything is synthesized, so it's original and license-free.

- music bed: plucky major-key loop; a low-pass filter opens from night to day
- ambience: crickets at night cross-fade into birdsong after sunrise
- SFX synced to the scene's build events: pops, hammer taps, roof whoosh + thud,
  and a finishing chime

    .venv/bin/python -m toonreel.audio --events out/house/events.json --out out/house/audio.wav
"""
import argparse
import json
import wave

import numpy as np

SR = 44100
rng = np.random.default_rng(11)


# ----------------------------------------------------------------- helpers
def t_axis(dur):
    return np.arange(int(dur * SR)) / SR


def env(n, a=0.004, d=0.15):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) / d)
    return e


def place(buf, clip, at, gain=1.0, pan=0.0):
    i = int(at * SR)
    if i >= buf.shape[0] or i + len(clip) <= 0:
        return
    if i < 0:  # starts before t=0: keep only the audible part
        clip, i = clip[-i:], 0
    j = min(buf.shape[0], i + len(clip))
    c = clip[: j - i] * gain
    tail = min(len(c), int(0.006 * SR))  # de-click: fade the last few ms
    if tail:
        c = c.copy()
        c[-tail:] *= np.linspace(1, 0, tail)
    buf[i:j, 0] += c * (1 - max(0, pan))
    buf[i:j, 1] += c * (1 + min(0, pan))


def lowpass(x, cutoff_hz):
    """One-pole low-pass; cutoff may be an array (time-varying)."""
    cutoff = np.broadcast_to(np.asarray(cutoff_hz, float), x.shape)
    a = 1 - np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    s = 0.0
    for i in range(len(x)):  # 10 s @ 44.1k: fast enough
        s += a[i] * (x[i] - s)
        y[i] = s
    return y


def midi(n):
    return 440 * 2 ** ((n - 69) / 12)


# ----------------------------------------------------------------- instruments
def pluck(freq, dur=0.35, bright=1.0):
    t = t_axis(dur)
    w = (np.sin(2 * np.pi * freq * t) + 0.35 * bright * np.sin(4 * np.pi * freq * t)
         + 0.12 * bright * np.sin(6 * np.pi * freq * t))
    return w * env(len(t), 0.003, dur * 0.35)


def bass(freq, dur=0.5):
    t = t_axis(dur)
    w = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(4 * np.pi * freq * t)
    return w * env(len(t), 0.01, dur * 0.6)


def kick():
    t = t_axis(0.25)
    f = 110 * np.exp(-t * 25) + 45
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.002, 0.09)


def hat():
    n = int(0.05 * SR)
    x = rng.standard_normal(n)
    x = x - lowpass(x, 6000)  # crude high-pass
    return x * env(n, 0.001, 0.015)


# ----------------------------------------------------------------- sfx
def sfx_pop(pitch=1.0):
    t = t_axis(0.09)
    f = (520 + 900 * (t / t[-1])) * pitch
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.002, 0.03)


def sfx_hammer():
    n = int(0.08 * SR)
    t = np.arange(n) / SR
    click = lowpass(rng.standard_normal(n), 2500) * env(n, 0.0005, 0.008)
    tone = np.sin(2 * np.pi * 1850 * t) * env(n, 0.0005, 0.02) * 0.6
    knock = np.sin(2 * np.pi * 240 * t) * env(n, 0.001, 0.03) * 0.8
    return click * 0.8 + tone * 0.7 + knock


def sfx_whoosh(dur=0.27):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    cut = np.linspace(400, 3500, n)
    y = lowpass(lowpass(x, cut), cut)  # two poles: softer, less hiss
    shape = np.sin(np.linspace(0, np.pi, n)) ** 2
    return y * shape * 1.6


def sfx_thud():
    t = t_axis(0.35)
    f = 95 * np.exp(-t * 8) + 40
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.002, 0.12)
    dust = lowpass(rng.standard_normal(len(t)), 900) * env(len(t), 0.002, 0.05) * 1.5
    return body + dust


def sfx_chime():
    out = np.zeros(int(1.6 * SR))
    for k, n in enumerate((72, 76, 79, 84)):  # C major arpeggio
        t = t_axis(1.2)
        f = midi(n)
        w = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2.76 * t)) * env(len(t), 0.002, 0.45)
        i = int(k * 0.07 * SR)
        out[i:i + len(w)] += w
    return out


def sfx_creak():
    t = t_axis(0.35)
    f = 140 + 60 * np.sin(np.linspace(0, 3, len(t)))
    w = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.4
    return lowpass(w, 1200) * env(len(t), 0.05, 0.2)


def sfx_truck(dur=1.7):
    t = t_axis(dur)
    f = 62 - 10 * (t / dur)                 # pitch drops as it pulls away
    ph = 2 * np.pi * np.cumsum(f) / SR
    w = np.sin(ph) + 0.6 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph + 0.5)
    w *= 1 + 0.25 * np.sin(2 * np.pi * 9 * t)  # engine chug
    shape = np.minimum(1, t / 0.25) * np.exp(-np.maximum(0, t - 0.5) / 0.6)
    return lowpass(w, 500) * shape


def crickets(dur):
    t = t_axis(dur)
    out = np.zeros_like(t)
    for _ in range(3):
        f = rng.uniform(4200, 5200)
        rate = rng.uniform(2.2, 3.4)
        phase = rng.uniform(0, 1)
        gate = ((t * rate + phase) % 1 < 0.22).astype(float)
        trill = (np.sin(2 * np.pi * 38 * t) > 0).astype(float)
        out += np.sin(2 * np.pi * f * t) * gate * trill * 0.3
    return lowpass(out, 7000)


def bird(f0):
    t = t_axis(0.14)
    f = f0 * (1 + 0.5 * np.sin(np.linspace(0, np.pi, len(t))))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.01, 0.05)


# ----------------------------------------------------------------- mix
def build(events, fps, frames, sunrise=(105, 125), bpm=112, chime_frame=272):
    dur = frames / fps + 1.2
    n = int(dur * SR)
    music = np.zeros((n, 2))
    beat = 60 / bpm
    prog = [(60, 64, 67), (55, 59, 62), (57, 60, 64), (53, 57, 60)]  # C G Am F
    bar = 4 * beat
    k = 0
    tt = 0.0
    while tt < frames / fps:
        chord = prog[(k // 8) % 4]
        note = chord[[0, 1, 2, 1][k % 4]] + (12 if k % 8 >= 4 else 0)
        place(music, pluck(midi(note) * 2, 0.4), tt, 0.16, pan=0.25 * np.sin(k))
        if k % 8 == 0:
            place(music, bass(midi(chord[0] - 12), bar * 0.95), tt, 0.32)
        if k % 2 == 0:
            place(music, kick(), tt, 0.5 if tt > sunrise[0] / fps else 0.25)
        tt += beat / 2
        k += 1

    # night -> day: open a low-pass filter across the sunrise
    s0, s1 = sunrise[0] / fps, sunrise[1] / fps
    tm = np.arange(n) / SR
    cutoff = np.interp(tm, [0, s0, s1 + 1.0, dur], [500, 900, 9000, 12000])
    for c in range(2):
        music[:, c] = lowpass(music[:, c], cutoff)
    # hats only once it's day
    k = 0
    tt = s1
    while tt < frames / fps:
        place(music, hat(), tt, 0.12, pan=-0.3)
        tt += beat / 2
        k += 1

    amb = np.zeros((n, 2))
    cr = crickets(dur)
    night = np.interp(tm, [0, s0, s1, dur], [1, 1, 0, 0])
    amb[:, 0] += cr * night * 0.10
    amb[:, 1] += np.roll(cr, 900) * night * 0.10
    tb = s1 + 0.2
    while tb < frames / fps:
        place(amb, bird(rng.uniform(2800, 4200)), tb, 0.10, pan=rng.uniform(-0.7, 0.7))
        tb += rng.choice([0.16, 0.18, 0.9, 1.3])

    fx = np.zeros((n, 2))
    last = {}
    dense = sum(e["kind"] == "pop" for e in events) > 120   # busy scenes: thin out pops

    def free(kind, frame, gap):
        if frame - last.get(kind, -99) < gap:
            return False
        last[kind] = frame
        return True

    for e in events:
        at = (e["frame"] - 1) / fps
        k, fr = e["kind"], e["frame"]
        if k == "pop" and free("pop", fr, 2 if dense else 1):
            pitch = 0.8 + 0.6 * (fr / frames)  # rises as the house grows
            place(fx, sfx_pop(pitch), at, 0.22 if dense else 0.30, pan=rng.uniform(-0.4, 0.4))
        elif k == "hammer" and free("hammer", fr, 2):
            place(fx, sfx_hammer(), at, 0.2, pan=rng.uniform(-0.3, 0.3))
        elif k == "whoosh":
            place(fx, sfx_whoosh(), at, 0.5)
        elif k == "drop" and free("drop", fr, 2):
            place(fx, sfx_whoosh(0.18), at, 0.22)
        elif k == "thud" and free("thud", fr, 2):
            place(fx, sfx_thud(), at, 0.35 if dense else 0.6)
        elif k == "raise":
            place(fx, sfx_creak(), at - 0.2, 0.35)
            place(fx, sfx_thud(), at, 0.75)
        elif k == "truck":
            place(fx, sfx_truck(), at, 0.55)
    place(fx, sfx_chime(), chime_frame / fps, 0.35)

    mix = music + amb + fx
    # gentle fade in/out, then normalise
    fade = np.ones(n)
    fi, fo = int(0.15 * SR), int(0.6 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    end = int(frames / fps * SR)
    fade[end - fo:end] = np.linspace(1, 0, fo)
    fade[end:] = 0
    mix *= fade[:, None]
    mix = np.tanh(mix * 1.2)  # soft clip
    mix /= max(1e-6, np.abs(mix).max()) / 0.89
    return mix[:end]


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chime", type=int, default=272, help="frame of the finishing chime")
    a = ap.parse_args()
    d = json.load(open(a.events))
    write_wav(a.out, build(d["events"], d["fps"], d["frames"], chime_frame=a.chime))
    print("wrote", a.out)


if __name__ == "__main__":
    main()
