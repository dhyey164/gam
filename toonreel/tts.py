"""Narration via ElevenLabs, with word timings for captions and shot planning.

The API key is never read here: requests go through the environment's proxy,
which injects it. Elsewhere, set ELEVENLABS_API_KEY.

    python -m toonreel.tts --text scripts_koi/pilot.txt --out out/koi/voice --voice <voice_id>

Writes voice.mp3 and words.json ([{"word", "start", "end"}], seconds).
"""
import argparse
import base64
import json
import os
import urllib.request

API = "https://api.elevenlabs.io/v1"


def _req(path, body=None):
    key = os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(API + path, data=data, method="POST" if data else "GET",
                               headers={"xi-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=180) as resp:
        return json.loads(resp.read())


def words_from_alignment(al):
    chars = al["characters"]
    st = al["character_start_times_seconds"]
    en = al["character_end_times_seconds"]
    words, cur, s0, e0 = [], "", None, None
    for ch, a, b in zip(chars, st, en):
        if ch.isspace():
            if cur:
                words.append({"word": cur, "start": s0, "end": e0})
            cur, s0 = "", None
            continue
        if s0 is None:
            s0 = a
        cur += ch
        e0 = b
    if cur:
        words.append({"word": cur, "start": s0, "end": e0})
    return words


def synth(text, voice, out_dir, model="eleven_multilingual_v2", stability=0.45, style=0.35):
    os.makedirs(out_dir, exist_ok=True)
    body = {"text": text, "model_id": model,
            "voice_settings": {"stability": stability, "similarity_boost": 0.8, "style": style,
                               "use_speaker_boost": True}}
    res = _req(f"/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128", body)
    mp3 = os.path.join(out_dir, "voice.mp3")
    with open(mp3, "wb") as fh:
        fh.write(base64.b64decode(res["audio_base64"]))
    words = words_from_alignment(res["alignment"])
    with open(os.path.join(out_dir, "words.json"), "w") as fh:
        json.dump(words, fh, indent=1)
    return mp3, words


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--model", default="eleven_multilingual_v2")
    a = ap.parse_args()
    mp3, words = synth(open(a.text).read().strip(), a.voice, a.out, a.model)
    print("wrote", mp3, f"{len(words)} words, {words[-1]['end']:.2f}s")


if __name__ == "__main__":
    main()
