import numpy as np, wave
SR, DUR = 48000, 10.5
N = int(SR * DUR); t = np.arange(N) / SR
rng = np.random.default_rng(1)
def midi(m): return 440 * 2 ** ((m - 69) / 12)
def piano(m, start, dur=3.0, vel=0.5):
    f = midi(m); n = int(dur * SR); k = np.arange(n) / SR
    s = sum((vel / h ** 1.3) * np.sin(2 * np.pi * f * h * np.sqrt(1 + 0.0004 * h * h) * k) * np.exp(-k * (1.2 + 0.7 * h)) for h in range(1, 7))
    s *= np.minimum(1, k / 0.004)
    out = np.zeros(N); i0 = int(start * SR); out[i0:i0 + n] = s[:N - i0]; return out
def strings(ms, a, b, amp):
    env = np.clip((t - a) / 1.2, 0, 1) * np.clip((b - t) / 1.0, 0, 1)
    s = np.zeros(N)
    for m in ms:
        for det in (-0.12, 0, 0.12):
            f = midi(m + det * 0.1); vib = 1 + 0.003 * np.sin(2 * np.pi * 5 * t)
            ph = 2 * np.cumsum(np.pi * f * vib) / SR
            s += sum(np.sin(ph * h) / h for h in (1, 2, 3)) / 3
    return s * env * amp / len(ms)
mus = np.zeros(N)
# F - Am - Bb - C(sus) - F ; 8th-note arpeggios, melody blooms on the payoff
chords = [(0.0, [53, 60, 65, 69]), (2.4, [57, 64, 69, 72]), (4.8, [58, 65, 70, 74]), (6.6, [60, 65, 67, 72]), (8.4, [53, 60, 65, 69, 77])]
for ci, (s0, notes) in enumerate(chords):
    e = chords[ci + 1][0] if ci + 1 < len(chords) else DUR
    mus += piano(notes[0] - 12, s0, 3.5, 0.45)
    k = 0; x = s0
    while x < e - 0.05:
        mus += piano(notes[1 + k % (len(notes) - 1)], x, 2.0, 0.22 if ci < 4 else 0.28)
        x += 0.3; k += 1
for m, st in ((81, 8.45), (79, 9.05), (77, 9.5), (77, 9.7)):
    mus += piano(m, st, 2.5, 0.35)
mus += strings([53, 57, 60], 0.0, 6.8, 0.25)
mus += strings([48, 55, 60, 65], 6.2, 8.6, 0.25)
mus += strings([53, 60, 65, 69], 8.2, 10.5, 0.5)
mus = mus / np.abs(mus).max() * 0.6
# ambience: birds, light breeze, footsteps
amb = np.convolve(rng.standard_normal(N), np.ones(400) / 400, "same") * 0.05
for _ in range(9):
    st = rng.uniform(0.2, 9.5); n = int(0.09 * SR); k = np.arange(n) / SR
    for rep in range(rng.integers(2, 4)):
        f0 = rng.uniform(3200, 4800)
        chirp = np.sin(2 * np.pi * (f0 * k + rng.uniform(6000, 14000) * k * k)) * np.sin(np.pi * k / k[-1]) * 0.05
        i0 = int((st + rep * 0.13) * SR)
        if i0 + n < N: amb[i0:i0 + n] += chirp
def man_x(tt):
    V = 1.05; ts, te = 6.64, 7.64
    if tt < ts: return V * tt
    L = te - ts; u = min(tt, te) - ts; return V * ts + V * (u - u * u / (2 * L))
last = -1
for i in range(0, N, 480):
    st = int(man_x(i / SR) / 0.62)
    if st != last and i > 0:
        n = int(0.06 * SR); k = np.arange(n) / SR
        thud = rng.standard_normal(n) * np.exp(-k * 70) * 0.12
        thud = np.convolve(thud, np.ones(30) / 30, "same")
        amb[i:i + n] += thud[:N - i]
    last = st
mix = mus * 0.9 + amb
mix *= np.clip((DUR - t) / 1.2, 0, 1) * np.clip(t / 0.05, 0, 1)
mix = mix / np.abs(mix).max() * 0.8
w = wave.open("audio.wav", "w"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((mix * 32767).astype(np.int16).tobytes()); w.close()
