"""Lektor po polsku: Gemini TTS (darmowy klucz), a gdy nie działa – Piper (offline, głos pl_PL)."""
import base64
import json
import os
import subprocess
import sys
import urllib.request
import wave

API = "https://generativelanguage.googleapis.com/v1beta"
VOICE = os.environ.get("GEMINI_VOICE") or "Kore"
PIPER_VOICE = os.environ.get("PIPER_VOICE", "pl_PL-gosia-medium")
PIPER_DIR = os.path.expanduser("~/.cache/piper")


def _tts_models(key):
    names = [os.environ.get("GEMINI_TTS_MODEL", "")]
    try:
        req = urllib.request.Request(f"{API}/models?pageSize=200", headers={"x-goog-api-key": key})
        with urllib.request.urlopen(req, timeout=30) as r:
            names += sorted([m["name"].split("/")[-1] for m in json.load(r).get("models", []) if "tts" in m["name"]],
                            key=lambda n: ("flash" not in n, n), reverse=False)
    except Exception as e:
        print("Lista modeli TTS niedostępna:", e)
    return [n for n in dict.fromkeys(names) if n]


STYLE = "ciepło, wyraźnie i w naturalnym tempie"  # Złotek podmienia na wesoły, kreskówkowy


def _gemini(text, path, key):
    body = {
        "contents": [{"parts": [{"text": f"Przeczytaj po polsku, {STYLE}: {text}"}]}],
        "generationConfig": {"responseModalities": ["AUDIO"],
                             "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}},
    }
    for model in _tts_models(key):
        req = urllib.request.Request(f"{API}/models/{model}:generateContent", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                part = json.load(r)["candidates"][0]["content"]["parts"][0]["inlineData"]
            pcm = base64.b64decode(part["data"])
            rate = 24000
            for bit in part.get("mimeType", "").split(";"):
                if bit.strip().startswith("rate="):
                    rate = int(bit.split("=")[1])
            with wave.open(path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(pcm)
            return f"gemini:{model}"
        except Exception as e:
            print(f"TTS {model} niedostępny: {e}")
    return None


def _piper(text, path):
    model = os.path.join(PIPER_DIR, PIPER_VOICE + ".onnx")
    if not os.path.exists(model):
        os.makedirs(PIPER_DIR, exist_ok=True)
        lang, rest = PIPER_VOICE.split("-", 1)
        name, quality = rest.rsplit("-", 1)
        base = f"https://huggingface.co/rhasspy/piper-voices/resolve/main/{lang.split('_')[0]}/{lang}/{name}/{quality}/{PIPER_VOICE}"
        for ext in (".onnx", ".onnx.json"):
            urllib.request.urlretrieve(base + ext, model.replace(".onnx", ext))
    txt = path + ".txt"
    with open(txt, "w", encoding="utf-8") as f:
        f.write(text.replace("\n", " "))
    subprocess.run([sys.executable, "-m", "piper", "-m", model, "-i", txt, "-f", path], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(txt)
    return f"piper:{PIPER_VOICE}"


def speak(text, path):
    """Zapisuje mowę do pliku WAV 44,1 kHz mono. Zwraca nazwę silnika albo None."""
    raw = path + ".raw.wav"
    engine = None
    key = os.environ.get("GEMINI_API_KEY")
    if key and (os.environ.get("VOICE_ENGINE") or "auto") in ("auto", "gemini"):
        engine = _gemini(text, raw, key)
    if not engine:
        try:
            engine = _piper(text, raw)
        except Exception as e:
            print("Piper niedostępny:", e)
            return None
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af",
                    "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                    "-ar", "44100", "-ac", "1", path], check=True)
    os.remove(raw)
    return engine


def duration(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()
