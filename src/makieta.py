"""Makiety produktu: realistyczne zdjęcie (AI) z urządzeniem, na którego ekran wklejamy prawdziwą stronę poradnika.

python src/makieta.py modele   -> lista modeli obrazowych dostępnych dla klucza
python src/makieta.py test     -> scena testowa do data/makiety/
"""
import base64
import json
import os
import sys
import urllib.request

API = "https://generativelanguage.googleapis.com/v1beta"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _req(path, body=None):
    key = os.environ["GEMINI_API_KEY"]
    req = urllib.request.Request(f"{API}/{path}", data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


def image_models():
    out = []
    for m in _req("models?pageSize=200").get("models", []):
        name = m["name"].split("/")[-1]
        methods = m.get("supportedGenerationMethods", [])
        if "image" in name or "imagen" in name:
            out.append((name, methods))
    return out


def generate(prompt, model):
    if "imagen" in model:
        r = _req(f"models/{model}:predict", {"instances": [{"prompt": prompt}], "parameters": {"sampleCount": 1, "aspectRatio": "3:4"}})
        return base64.b64decode(r["predictions"][0]["bytesBase64Encoded"])
    r = _req(f"models/{model}:generateContent", {"contents": [{"parts": [{"text": prompt}]}],
                                                  "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}})
    for part in r["candidates"][0]["content"]["parts"]:
        if "inlineData" in part:
            return base64.b64decode(part["inlineData"]["data"])
    raise RuntimeError("model nie zwrócił obrazu: " + json.dumps(r)[:300])


SCENE = ("Photorealistic lifestyle photograph, natural window light, shallow depth of field. "
         "A woman's hands holding a modern tablet in landscape-free portrait orientation over a wooden table with a cup of coffee "
         "and a small plant. The tablet screen is completely filled with flat pure chroma-key green (#00FF00), "
         "no reflections, no text, no icons, all four screen corners clearly visible and not covered by fingers. "
         "Warm, calm, cozy mood. No logos.")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "modele"
    models = image_models()
    for name, methods in models:
        print("Model obrazowy:", name, methods)
    if cmd == "test":
        out = os.path.join(ROOT, "data", "makiety")
        os.makedirs(out, exist_ok=True)
        cands = [n for n, m in models if "generateContent" in m] + [n for n, m in models if "predict" in m]
        for name in cands:
            try:
                img = generate(SCENE, name)
                open(os.path.join(out, f"test-{name}.png"), "wb").write(img)
                print("OK:", name, len(img), "bajtów")
            except Exception as e:  # noqa: BLE001
                body = e.read().decode()[:400] if hasattr(e, "read") else ""
                print("Nie działa:", name, str(e)[:100], body.replace("\n", " "))
                break
