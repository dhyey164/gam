import json, subprocess, numpy as np, wave
lines = ["Every morning, the dog picks the route.", "Same street. Same three stops. 6 AM.",
         "He never argues. He can't see the street.", "She's not his pet. She's his eyes."]
starts = [0.05, 2.15, 5.35, 7.9]
SR, DUR = 48000, 10.5
def rd(p):
    w = wave.open(p); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    return a if w.getnchannels() == 1 else a.reshape(-1, 2).mean(1)
vo = np.zeros(int(SR * DUR), np.float32); words = []
for i, (l, s) in enumerate(zip(lines, starts)):
    a = rd(f"vo/t{i+1}.wav"); i0 = int(s * SR); vo[i0:i0 + len(a)] += a[:len(vo) - i0]
    d = len(a) / SR; ws = l.split(); tot = sum(len(w) + 1 for w in ws); c = s
    for w in ws:
        e = c + d * (len(w) + 1) / tot; words.append([w, c, e]); c = e
# group into 1-3 word caption chunks (break on punctuation)
chunks, cur = [], []
for w in words:
    cur.append(w)
    if len(cur) == 3 or w[0][-1] in ".,":
        chunks.append([" ".join(x[0] for x in cur), cur[0][1], cur[-1][2]]); cur = []
if cur: chunks.append([" ".join(x[0] for x in cur), cur[0][1], cur[-1][2]])
for k in range(len(chunks) - 1): chunks[k][2] = min(chunks[k][2], chunks[k + 1][1] - 0.12)
json.dump(chunks, open("captions.json", "w"), indent=0)
# music: low string drone in D minor + soft pulse, resolving to D major on the payoff
t = np.arange(len(vo)) / SR
def tone(f, amp):
    return amp * sum(np.sin(2 * np.pi * f * h * t + h) / h for h in (1, 2, 3, 4))
env = np.clip(t / 1.5, 0, 1) * np.clip((DUR - t) / 1.5, 0, 1)
minor = tone(73.42, .25) + tone(110, .16) + tone(174.61, .10) + tone(146.83, .1)
major = tone(73.42, .25) + tone(110, .16) + tone(185.0, .10) + tone(146.83, .1)
x = np.clip((t - 7.9) / 0.8, 0, 1)
mus = ((1 - x) * minor + x * major) * (0.85 + 0.15 * np.sin(2 * np.pi * 0.25 * t)) * env
beat = np.zeros_like(t)
for b in np.arange(0, DUR, 0.75):
    i0 = int(b * SR); n = int(0.25 * SR); k = np.arange(n) / SR
    seg = np.sin(2 * np.pi * 55 * k) * np.exp(-k * 18) * 0.6
    beat[i0:i0 + n] += seg[:len(beat) - i0]
mus = mus + beat * np.clip((t - 2) / 4, 0, 1) * env
mus /= np.abs(mus).max()
for name, a in (("voice.wav", vo), ("music.wav", mus.astype(np.float32))):
    w = wave.open(name, "w"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
print(json.dumps(chunks))
