"""Sound for the koi pilot: ElevenLabs narration + synthesized music bed (ducked under the
voice) + SFX synced to the scene's events (out/koi/meta.json).

    .venv/bin/python -m toonreel.koi_audio --meta out/koi/meta.json --voice out/koi/voice/voice.mp3 --out out/koi/mix.wav
"""
import argparse
import json
import subprocess

import numpy as np

from toonreel.audio import (SR, bass, env, hat, kick, lowpass, midi, place, pluck, rng, sfx_chime, sfx_pop,
                            sfx_thud, sfx_whoosh, t_axis, write_wav)


def load_voice(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


# ----------------------------------------------------------------- extra sfx
def noise(dur):
    return rng.standard_normal(int(dur * SR))


def sfx_splash():
    n = int(0.5 * SR)
    x = lowpass(noise(0.5), np.linspace(5000, 900, n)) * env(n, 0.004, 0.12) * 2.2
    for k in range(4):   # bubbles
        t = t_axis(0.07)
        f = rng.uniform(500, 900) * (1 + 2.5 * t / t[-1])
        b = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.002, 0.02) * 0.4
        i = int((0.08 + k * 0.06) * SR)
        x[i:i + len(b)] += b
    return x


def sfx_plip():
    t = t_axis(0.12)
    f = 380 + 1400 * (t / t[-1]) ** 2
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.002, 0.04) * 0.8


def sfx_dig():
    out = np.zeros(int(0.6 * SR))
    for k in range(3):
        n = int(0.16 * SR)
        c = lowpass(rng.standard_normal(n), 1400) * env(n, 0.002, 0.04) * 1.8
        i = int(k * 0.17 * SR)
        out[i:i + n] += c
    t = sfx_thud() * 0.6
    out[:len(t)] += t
    return out


def sfx_fill(dur=0.9):
    n = int(dur * SR)
    x = lowpass(noise(dur), 1800) * np.sin(np.linspace(0, np.pi, n)) ** 1.5
    for k in range(8):
        b = sfx_plip() * 0.35
        i = int(rng.uniform(0.05, dur - 0.15) * SR)
        x[i:i + len(b)] += b
    return x


def sfx_clang():
    t = t_axis(0.9)
    w = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((420, 1), (1130, 0.6), (1870, 0.4), (2960, 0.25)))
    out = w * env(len(t), 0.001, 0.22) * 0.6
    th = sfx_thud()
    out[: len(th)] += th * 0.7
    return out


def sfx_squish():
    n = int(0.12 * SR)
    return lowpass(rng.standard_normal(n), np.linspace(1500, 300, n)) * env(n, 0.004, 0.04) * 1.5


def sfx_fizz():
    n = int(0.9 * SR)
    x = rng.standard_normal(n)
    x = (x - lowpass(x, 3000)) * (rng.random(n) < 0.08)
    return lowpass(x, 7000) * np.sin(np.linspace(0, np.pi, n)) * 1.2


def sfx_hum():
    t = t_axis(1.4)
    w = np.sin(2 * np.pi * 120 * t) + 0.5 * np.sin(2 * np.pi * 240 * t) + 0.2 * np.sin(2 * np.pi * 360 * t)
    on = t_axis(0.12)
    blip = np.sin(2 * np.pi * np.cumsum(900 + 2000 * on / on[-1]) / SR) * env(len(on), 0.002, 0.04)
    w = w * 0.35 * np.minimum(1, t / 0.05) * np.exp(-t / 0.9)
    w[: len(blip)] += blip * 0.6
    return w


def sfx_zap():
    t = t_axis(0.1)
    f = 2400 - 1600 * t / t[-1]
    return np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * env(len(t), 0.001, 0.03) * 0.25


def sfx_trickle(dur=1.6):
    n = int(dur * SR)
    x = lowpass(noise(dur), 2600) * 0.5
    x *= np.minimum(1, np.arange(n) / (0.2 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.6 * SR))
    return x


def sfx_nope():
    out = np.zeros(int(0.45 * SR))
    for k, f in enumerate((330, 247)):
        t = t_axis(0.16)
        w = np.sign(np.sin(2 * np.pi * f * t)) * env(len(t), 0.004, 0.09) * 0.35
        i = int(k * 0.18 * SR)
        out[i:i + len(w)] += lowpass(w, 2500)
    return out


def sfx_crack():
    n = int(0.35 * SR)
    x = rng.standard_normal(n) * (rng.random(n) < 0.03)
    out = lowpass(x, 5000) * env(n, 0.001, 0.12) * 3
    th = sfx_thud()[:n]
    out[: len(th)] += th * 0.3
    return out


def sfx_bubbles(dur=1.0):
    out = np.zeros(int(dur * SR))
    for _ in range(10):
        b = sfx_plip() * rng.uniform(0.2, 0.45)
        i = int(rng.uniform(0, dur - 0.13) * SR)
        out[i:i + len(b)] += b
    return out


def sfx_rewind(dur=0.9):
    """tape-rewind: reversed rising whoosh + a fast warble"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = lowpass(noise(dur), np.linspace(600, 5200, n))
    w = np.sin(2 * np.pi * np.cumsum(np.linspace(300, 1400, n)) / SR) * 0.25
    shape = np.linspace(0, 1, n) ** 2 * (1 - np.exp(-(dur - t) * 30))
    return (x * 1.4 + w) * shape


SFX = {
    "rewind": (sfx_rewind, 0.5),
    "nope": (sfx_nope, 0.5), "crack": (sfx_crack, 0.5), "bubbles": (sfx_bubbles, 0.35), "chime": (sfx_chime, 0.3),
    "flap": (lambda: sfx_whoosh(0.2), 0.4),
    "pop": (lambda: sfx_pop(rng.uniform(0.85, 1.25)), 0.28), "whoosh": (sfx_whoosh, 0.45), "thud": (sfx_thud, 0.6),
    "clang": (sfx_clang, 0.5), "splash": (sfx_splash, 0.35), "plip": (sfx_plip, 0.3), "dig": (sfx_dig, 0.55),
    "fill": (sfx_fill, 0.4), "squish": (sfx_squish, 0.3), "fizz": (sfx_fizz, 0.25), "hum": (sfx_hum, 0.45),
    "zap": (sfx_zap, 0.25), "trickle": (sfx_trickle, 0.3),
}


# ----------------------------------------------------------------- music
def music(total, bpm=104):
    out = np.zeros((int(total * SR), 2))
    beat = 60 / bpm
    prog = [(60, (60, 64, 67)), (57, (57, 60, 64)), (53, (53, 57, 60)), (55, (55, 59, 62))]  # C Am F G
    bar = 0
    t0 = 0.0
    end = total - 1.2
    while t0 < end:
        root, tri = prog[bar % 4]
        arp = [tri[0] + 12, tri[1] + 12, tri[2] + 12, tri[1] + 12, tri[0] + 24, tri[2] + 12, tri[1] + 12, tri[2] + 12]
        for k in range(8):
            place(out, pluck(midi(arp[k]), 0.3, 0.8) * (0.32 if k % 2 else 0.4), t0 + k * beat / 2, pan=0.25 * ((k % 2) * 2 - 1))
            place(out, hat() * 0.12, t0 + k * beat / 2 + beat / 4)
        for b in (0, 2):
            place(out, bass(midi(root - 24), beat * 1.6) * 0.5, t0 + b * beat)
            place(out, kick() * 0.45, t0 + b * beat)
        t0 += 4 * beat
        bar += 1
    for n in (60, 64, 67, 72):   # final chord rings out
        place(out, pluck(midi(n), 1.6, 0.6) * 0.35, end + 0.05)
    place(out, bass(midi(36), 1.6) * 0.5, end + 0.05)
    return out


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
    v = load_voice(a.voice)
    i0 = int(meta["voff"] * SR)
    m = min(n - i0, len(v))
    voice[i0:i0 + m] = v[:m]

    # duck the music under the voice (smoothed envelope)
    e = np.abs(voice).mean(1)
    win = int(0.12 * SR)
    e = np.convolve(e, np.ones(win) / win, "same")
    e = np.clip(e / (np.percentile(e[e > 0], 80) + 1e-9), 0, 1)
    duck = 1 - 0.55 * np.convolve(e, np.ones(int(0.3 * SR)) / int(0.3 * SR), "same")
    mus = music(total) * duck[:, None] * 0.26

    fx = np.zeros((n, 2))
    last = {}
    for ev in meta["events"]:
        kind, f = ev["kind"], ev["frame"]
        if kind not in SFX:
            continue
        if kind in ("pop", "zap", "plip", "squish") and f - last.get(kind, -99) < 2:
            continue
        last[kind] = f
        fn, g = SFX[kind]
        place(fx, fn(), (f - 1) / fps, g, pan=float(rng.uniform(-0.3, 0.3)))
    if "check" in meta:
        place(fx, sfx_chime(), (meta["check"] - 1) / fps, 0.35)

    voice_gain = 0.9 / max(1e-6, np.abs(voice).max())
    mix = voice * voice_gain + mus + fx * 0.8
    mix = np.tanh(mix * 1.1) / np.tanh(1.1)
    mix /= max(1e-6, np.abs(mix).max()) / 0.95
    fade = int(0.4 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
    write_wav(a.out, mix)
    print("wrote", a.out, f"{total:.2f}s")


if __name__ == "__main__":
    main()
