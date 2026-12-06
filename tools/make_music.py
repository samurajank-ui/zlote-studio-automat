"""Generuje spokojny podkład (akordy + delikatny rytm), bez praw autorskich osób trzecich."""
import subprocess, sys, wave
import numpy as np

SR = 44100
BPM = 84
beat = 60 / BPM
def note(f):
    return 440 * 2 ** ((f - 69) / 12)

def pad(freqs, dur):
    t = np.arange(int(SR * dur)) / SR
    s = sum(np.sin(2*np.pi*note(m)*t) + 0.3*np.sin(2*np.pi*note(m)*2*t) + 0.15*np.sin(2*np.pi*note(m)*0.5*t) for m in freqs)
    env = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.8)
    return s * env / len(freqs)

def kick(dur):
    t = np.arange(int(SR * dur)) / SR
    return np.sin(2*np.pi*(55 + 70*np.exp(-t*30))*t) * np.exp(-t*9)

def hat(dur, rng):
    t = np.arange(int(SR * dur)) / SR
    return rng.standard_normal(len(t)) * np.exp(-t*60) * 0.25

def song(chords, bars_repeat, seed):
    rng = np.random.default_rng(seed)
    bar = 4 * beat
    total = bar * len(chords) * bars_repeat
    out = np.zeros(int(SR * total) + SR)
    for r in range(bars_repeat):
        for i, ch in enumerate(chords):
            start = int(SR * bar * (r*len(chords) + i))
            p = pad(ch, bar + 0.4)
            out[start:start+len(p)] += 0.5 * p
            for b in range(4):
                s = start + int(SR*beat*b)
                if b in (0, 2):
                    k = kick(0.4); out[s:s+len(k)] += 0.45 * k
                for half in (0, 0.5):
                    h = hat(0.08, rng); hs = s + int(SR*beat*half); out[hs:hs+len(h)] += h * (0.6 if half else 0.35)
    # miękki filtr dolnoprzepustowy (średnia krocząca)
    out = np.convolve(out, np.ones(6)/6, mode="same")
    out = out / np.max(np.abs(out)) * 0.8
    fade = int(SR*2); out[-fade:] *= np.linspace(1, 0, fade)
    return out

TRACKS = {
    "spokojny": ([[60, 64, 67, 71], [57, 60, 64, 67], [53, 57, 60, 64], [55, 59, 62, 65]], 3, 1),
    "pozytywny": ([[62, 66, 69, 73], [59, 62, 66, 69], [55, 59, 62, 66], [57, 61, 64, 67]], 3, 2),
    "skupienie": ([[57, 60, 64, 67], [53, 57, 60, 64], [60, 64, 67, 71], [55, 59, 62, 67]], 3, 3),
}
for name, (ch, rep, seed) in TRACKS.items():
    y = (song(ch, rep, seed) * 32767).astype(np.int16)
    tmp = f"/tmp/{name}.wav"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-ac", "2", "-b:a", "128k", f"{sys.argv[1]}/{name}.mp3"], check=True)
    print(name, round(len(y)/SR, 1), "s")
