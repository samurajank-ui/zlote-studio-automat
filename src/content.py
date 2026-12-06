"""Tworzy teksty posta: przez Gemini (darmowy klucz) albo z gotowych porad, gdy klucza brak."""
import json
import os
import urllib.request

MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
API = "https://generativelanguage.googleapis.com/v1beta"

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "hook": {"type": "STRING"},
        "points": {"type": "ARRAY", "items": {"type": "STRING"}},
        "caption": {"type": "STRING"},
        "hashtags": {"type": "ARRAY", "items": {"type": "STRING"}},
        "pin_title": {"type": "STRING"},
        "pin_description": {"type": "STRING"},
    },
    "required": ["hook", "points", "caption", "hashtags", "pin_title", "pin_description"],
}

FORMAT_HINT = {
    "post": "pojedyncza grafika z okładką ebooka",
    "carousel": "karuzela: slajd z hakiem, 3 slajdy z punktami, slajd z okładką",
    "reel": "krótki Reels 12 s: hak, potem 3 krótkie napisy po kolei",
    "offer": "post sprzedażowy z okładką i ceną",
}


def build_prompt(brand, ebook, tip, fmt):
    return f"""Jesteś copywriterem marki "{brand['brand']}" sprzedającej poradniki PDF po polsku.
Napisz treść na Instagram ({FORMAT_HINT[fmt]}) promującą ebook "{ebook['title']}" ({ebook['price']}).
Grupa docelowa: {ebook['audience']}.
Zawartość ebooka: {ebook['contents']}.
Temat tego posta (fakty z ebooka, trzymaj się ich): hak "{tip['hook']}", punkty: {'; '.join(tip['points'])}. Wniosek: {tip['insight']}

Zasady:
- naturalna polszczyzna, ton życzliwy i konkretny, zwracasz się na "Ty",
- hook: max 45 znaków, może być przeredagowany, ale ten sam sens,
- points: dokładnie 3, każdy max 42 znaki, tylko fakty podane wyżej,
- caption: 500-900 znaków; pierwsze zdanie to hak; potem problem, 3 punkty z emoji ✅, zdanie o ebooku, cena i "link w bio"; {'zachęć do zapisania posta' if fmt in ('carousel','reel') else 'zadaj pytanie do komentarzy'},
- bez wymyślonych liczb, opinii klientów, gwarancji efektów i obietnic, których nie ma w ebooku,
- hashtags: 7-9 polskich hashtagów pasujących do tematu, z #, zawsze dodaj {brand['brand_tag']},
- pin_title: max 90 znaków, fraza wpisywana w wyszukiwarkę Pinteresta,
- pin_description: 200-400 znaków, naturalnie wplecione frazy wyszukiwania, bez hashtagów.
"""


def _models(key):
    """Kandydaci: wybrany model, alias 'latest', potem aktualne modele flash z listy Google."""
    names = [MODEL, "gemini-flash-latest"]
    try:
        req = urllib.request.Request(f"{API}/models?pageSize=200", headers={"x-goog-api-key": key})
        with urllib.request.urlopen(req, timeout=30) as r:
            listed = [m["name"].split("/")[-1] for m in json.load(r).get("models", [])
                      if "generateContent" in m.get("supportedGenerationMethods", [])]
        flash = sorted([n for n in listed if "flash" in n and "lite" not in n and "image" not in n and "tts" not in n
                        and "preview" not in n and "exp" not in n], reverse=True)
        names += flash
    except Exception as e:
        print("Nie udało się pobrać listy modeli:", e)
    out = []
    for n in names:
        if n not in out:
            out.append(n)
    return out


def from_gemini(prompt):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": SCHEMA, "temperature": 0.9},
    }
    for model in _models(key):
        req = urllib.request.Request(f"{API}/models/{model}:generateContent", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.load(r)
            out = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
            out["points"] = [p.strip() for p in out["points"]][:3]
            if len(out["points"]) < 3 or len(out["hook"]) > 60:
                print(f"{model}: odpowiedź nie spełnia zasad, próbuję dalej")
                continue
            print(f"Tekst napisał model {model}")
            return out
        except Exception as e:
            print(f"{model} niedostępny: {e}")
    print("Gemini niedostępne, używam treści zapasowej")
    return None


def fallback(brand, ebook, tip, fmt):
    pts = "\n".join(f"✅ {p}" for p in tip["points"])
    ask = "Zapisz post, żeby do niego wrócić 📌" if fmt in ("carousel", "reel") else "Napisz w komentarzu, co jest dla Ciebie najtrudniejsze 👇"
    caption = (f"{tip['hook']}\n\n{tip['insight']}\n\n{pts}\n\n"
               f"Więcej w poradniku „{ebook['title']}”: plany, checklisty i konkretne kroki.\n\n"
               f"{ask}\n\n📘 {ebook['price']} → link w bio")
    return {
        "hook": tip["hook"],
        "points": tip["points"],
        "caption": caption,
        "hashtags": ebook["hashtags"] + [brand["brand_tag"]],
        "pin_title": f"{tip['hook']} – {ebook['title']}"[:95],
        "pin_description": f"{tip['insight']} {' '.join(p + '.' for p in tip['points'])} Poradnik PDF po polsku: {ebook['title']}.",
    }


def make(brand, ebook, tip, fmt):
    out = from_gemini(build_prompt(brand, ebook, tip, fmt)) or fallback(brand, ebook, tip, fmt)
    tags = []
    for t in out["hashtags"]:
        t = "#" + t.strip().lstrip("#").replace(" ", "")
        if t not in tags:
            tags.append(t)
    if brand["brand_tag"] not in tags:
        tags.append(brand["brand_tag"])
    out["hashtags"] = tags[:10]
    out["full_caption"] = out["caption"].strip() + "\n\n" + " ".join(out["hashtags"])
    return out
