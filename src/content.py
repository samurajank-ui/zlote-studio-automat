"""Tworzy teksty posta: przez Gemini (darmowy klucz) albo z gotowych porad, gdy klucza brak."""
import json
import os
import re
import subprocess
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


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHUNK_WORDS = 900


def _open_wrapped(path, wrapped):
    """Nowsze ebooki: tekst zamknięty jednorazowym kluczem, a ten – kluczem publicznym automatu.
    Klucz prywatny (data/books/private.enc) jest zaszyfrowany sekretem BOOKS_KEY."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        priv, key = os.path.join(tmp, "p.pem"), os.path.join(tmp, "k")
        subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-in", os.path.join(ROOT, "data/books/private.enc"),
                        "-out", priv, "-pass", "env:BOOKS_KEY"], check=True, capture_output=True)
        subprocess.run(["openssl", "pkeyutl", "-decrypt", "-inkey", priv, "-in", wrapped, "-out", key,
                        "-pkeyopt", "rsa_padding_mode:oaep"], check=True, capture_output=True)
        return subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-in", path, "-pass", "file:" + key],
                              capture_output=True, check=True).stdout.decode("utf-8")


def book_chunks(ebook_id):
    """Fragmenty zaszyfrowanego ebooka (data/books/<id>.enc, klucz w sekrecie BOOKS_KEY)."""
    key = os.environ.get("BOOKS_KEY")
    path = os.path.join(ROOT, "data/books", ebook_id + ".enc")
    if not key or not os.path.exists(path):
        return []
    try:
        wrapped = os.path.join(ROOT, "data/books", ebook_id + ".key")
        if os.path.exists(wrapped):
            text = _open_wrapped(path, wrapped)
        else:
            text = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-in", path, "-pass", "env:BOOKS_KEY"],
                                  capture_output=True, check=True).stdout.decode("utf-8")
    except Exception as e:
        print("Nie udało się odszyfrować ebooka:", e)
        return []
    lines = text.splitlines()
    chunks, cur, n = [], [], 0
    for line in lines:
        cur.append(line)
        n += len(line.split())
        if n >= CHUNK_WORDS:
            chunks.append("\n".join(cur))
            cur, n = cur[-6:], 0  # mała zakładka, żeby nie ciąć myśli
    if n > 150:
        chunks.append("\n".join(cur))
    return chunks[1:] if len(chunks) > 3 else chunks  # pomiń stronę tytułową i spis treści


# Kierunek „pieniądze i praca”: stałe hashtagi, po których algorytm łączy konto z tematem.
CORE_TAGS = {
    "oszczedzanie": ["#finanseosobiste", "#pieniądze", "#praca"],
    "budzet": ["#finanseosobiste", "#pieniądze", "#praca"],
    "cv": ["#praca", "#kariera", "#pieniądze"],
    "stewardessa": ["#praca", "#kariera"],
    "nauka": ["#kariera"],
    "przemysliwanie": ["#praca"],
    "rozmowa": ["#praca", "#kariera", "#rekrutacja"],
    "gotowanie": ["#oszczędzanie", "#pieniądze", "#budżetdomowy"],
}
MAX_TAGS = 8
# Poradniki spoza głównego kierunku pokazujemy w kontekście pracy i pieniędzy.
SIDE_ANGLE = {
    "nauka": "pokaż temat w kontekście nauki do egzaminów, kursów i certyfikatów, które pomagają w pracy i karierze",
    "bieganie": "pokaż temat jako sposób na energię i odskocznię od pracy przy biurku, bez obietnic zdrowotnych",
    "przemysliwanie": "pokaż temat w kontekście stresu przed rozmową o pracę, decyzjami zawodowymi i finansowymi, bez obietnic zdrowotnych",
}


import katalog  # noqa: E402 – poradniki dodane przez Katalogowego
for _k, _v in katalog.extra("core_tags").items():
    CORE_TAGS.setdefault(_k, _v)
for _k, _v in katalog.extra("angle").items():
    if _k not in katalog.core([]):
        SIDE_ANGLE.setdefault(_k, _v)


def build_prompt(brand, ebook, tip, fmt, fragment=None, avoid=(), moment=None):
    return f"""Jesteś copywriterem marki "{brand['brand']}" sprzedającej poradniki PDF po polsku.
Napisz treść na Instagram ({FORMAT_HINT[fmt]}) promującą ebook "{ebook['title']}" ({ebook['price']}).
Grupa docelowa: {ebook['audience']}.
Zawartość ebooka: {ebook['contents']}.
{_topic(tip, fragment, avoid)}
{('TEMAT NA CZASIE (ten tydzień): ' + moment + '. Zacznij od tej sytuacji, a z ebooka weź pasującą, konkretną poradę. Hak ma nawiązywać do tej pory roku. Nie wymyślaj dat, przepisów ani statystyk.' + chr(10)) if moment else ''}{('KONTEKST: ' + SIDE_ANGLE[ebook['id']] + '.' + chr(10)) if ebook['id'] in SIDE_ANGLE else ''}
Zasady:
- naturalna polszczyzna, ton życzliwy i konkretny, zwracasz się na "Ty",
- hook: max 45 znaków, może być przeredagowany, ale ten sam sens,
- points: dokładnie 3, każdy max 42 znaki, tylko fakty podane wyżej,
- caption: 500-900 znaków, podzielony na krótkie akapity oddzielone pustą linią (\\n\\n), każdy punkt ✅ w osobnej linii; pierwsze zdanie to hak; potem problem, 3 punkty z emoji ✅, zdanie o ebooku, cena i "link w bio"; {'zachęć do zapisania posta' if fmt in ('carousel','reel') else 'zadaj pytanie do komentarzy'},
- bez wymyślonych liczb, opinii klientów, gwarancji efektów i obietnic, których nie ma w ebooku,
{('- WAŻNE: ' + ebook['rules'] + ',' + chr(10)) if ebook.get('rules') else ''}- hashtags: 7-9 polskich hashtagów pasujących do tematu, z #, zawsze dodaj {brand['brand_tag']},
- pin_title: max 90 znaków; zacznij od frazy, którą Polacy wpisują w wyszukiwarkę Pinteresta lub Google (np. "Jak napisać CV bez doświadczenia"), bez emoji,
- pin_description: 250-450 znaków; pierwsze zdanie powtarza główną frazę; wpleć naturalnie 3-4 pokrewne frazy wyszukiwania (np. "wzór CV", "CV dla studenta"); zakończ zachętą typu "Zapisz pina na później" i informacją o poradniku PDF; bez hashtagów (dodajemy je osobno).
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


def _topic(tip, fragment, avoid):
    avoid_txt = "\n".join(f"- {a}" for a in list(avoid)[-40:]) or "- (brak)"
    if fragment:
        return f"""Fragment ebooka (jedyne źródło faktów):
<<<
{fragment}
>>>
Wybierz z tego fragmentu JEDEN konkretny, praktyczny temat (porada, krok, błąd, liczba, przykład), który zaciekawi odbiorcę.
Temat musi być wyraźnie INNY niż te, które już były:
{avoid_txt}
Wszystkie informacje bierz tylko z fragmentu. Nie cytuj długich kawałków dosłownie i nie zdradzaj całej metody – zostaw powód, by kupić ebook."""
    return f"""Temat tego posta (fakty z ebooka, trzymaj się ich): hak "{tip['hook']}", punkty: {'; '.join(tip['points'])}. Wniosek: {tip['insight']}
Ujmij go inaczej niż wcześniejsze posty:
{avoid_txt}"""


def _post_ok(out):
    out["points"] = [p.strip() for p in out["points"]][:3]
    return len(out["points"]) == 3 and len(out["hook"]) <= 60


def from_gemini(prompt, schema=None, check=_post_ok, temperature=0.9):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema or SCHEMA, "temperature": temperature},
    }
    import time
    models = _models(key)
    for attempt, model in enumerate(models + models[:2]):
        if attempt == len(models):
            print("Wszystkie modele zajęte – druga próba za 45 s")
            time.sleep(45)
        req = urllib.request.Request(f"{API}/models/{model}:generateContent", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.load(r)
            out = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
            if not check(out):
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


REVIEW_POST = {
    "type": "OBJECT",
    "properties": {"score": {"type": "INTEGER"}, "hook": {"type": "INTEGER"}, "value": {"type": "INTEGER"},
                   "problems": {"type": "ARRAY", "items": {"type": "STRING"}}},
    "required": ["score", "hook", "value", "problems"],
}
POST_MIN_SCORE = 7  # poniżej – post jest pisany od nowa (raz)


def _calibration():
    """Lekcja z prawdziwych wyników: które oceny redaktora się sprawdzały (kalibracja.py)."""
    try:
        import kalibracja
        n = kalibracja.note()
        return ("\n\n" + n) if n else ""
    except Exception:
        return ""


def _strict(r):
    """Czy post trzeba poprawić – przy ocenie, która u nas naprawdę przewiduje wynik, wymagamy pełnego progu."""
    try:
        import kalibracja
        f = kalibracja.focus()
    except Exception:
        f = None
    need = {"hook": POST_MIN_SCORE - 1, "value": POST_MIN_SCORE - 1}
    if f in need:
        need[f] = POST_MIN_SCORE
    return r["score"] < POST_MIN_SCORE or r["hook"] < need["hook"] or r["value"] < need["value"]


def review_post(out, fmt, fragment, ebook, examples=None):
    """Redaktor postów: czy hak zatrzymuje przewijanie, czy post daje konkret wart zapisania, czy fakty zgadzają się ze źródłem."""
    ex = examples or {}
    good = "\n".join(f"- {h}" for h in ex.get("good", [])) or "- (jeszcze brak danych)"
    weak = "\n".join(f"- {h}" for h in ex.get("weak", [])) or "- (jeszcze brak danych)"
    source = fragment or f"{ebook['contents']} Porady: " + "; ".join(t["hook"] + ": " + ", ".join(t["points"]) for t in ebook.get("tips", [])[:6])
    return from_gemini(f"""Jesteś wymagającym redaktorem polskiego Instagrama o pieniądzach i pracy. Oceń post ({FORMAT_HINT[fmt]}) przed publikacją.
Hak (pierwsze zdanie / tekst na grafice): {out['hook']}
Punkty na slajdach: {' | '.join(out['points'])}
Opis:
{out['caption'][:1500]}

Źródło faktów (poradnik):
<<<
{source[:6000]}
>>>
Haki, które u nas zadziałały najlepiej (więcej zapisań i zasięgu):
{good}
Haki, które zadziałały słabo:
{weak}

Oceń w skali 1–10:
- "hook": czy pierwsze zdanie zatrzymuje przewijanie – konkretny problem lub ciekawostka odbiorcy, nie ogólnik ani reklama,
- "value": czy post daje konkret, który chce się ZAPISAĆ (lista, kroki, przykład, kwota z poradnika), a nie tylko zachętę do zakupu,
- "score": ogólna ocena, czy wypuścić post.
"problems": konkretne poprawki (max 5), np. słaby hak – zaproponuj lepszy kierunek; punkty zbyt ogólne; fakt, liczba lub obietnica, której nie ma w źródle (zawsze zgłoś!); powtórzenia; błędy językowe.
Jeśli wszystko w porządku: problems = [].""" + _calibration(), schema=REVIEW_POST, temperature=0.2,
        check=lambda r: isinstance(r.get("problems"), list) and isinstance(r.get("score"), int))


def make(brand, ebook, tip, fmt, fragment=None, avoid=(), moment=None, examples=None, extra=None, keywords=None):
    prompt = (build_prompt(brand, ebook, tip, fmt, fragment, avoid, moment) + (("\n" + extra) if extra else "")
              + (("\n" + keywords) if keywords else ""))
    out = from_gemini(prompt)
    if out:
        r = review_post(out, fmt, fragment, ebook, examples)
        if r:
            print(f"Redaktor postów: ocena {r['score']}/10 (hak {r['hook']}, wartość {r['value']}), uwagi: {len(r['problems'])}")
            for x in r["problems"]:
                print("  –", x[:200])
            review = {"score": r["score"], "hook": r["hook"], "value": r["value"], "rewritten": False}
            if _strict(r):
                fixes = "\n".join(f"- {x}" for x in r["problems"]) or "- mocniejszy hak i więcej konkretu wartego zapisania"
                b = from_gemini(prompt + f"\nPoprzednia wersja (JSON): {json.dumps(out, ensure_ascii=False)}\n"
                                         f"Redaktor ocenił ją na {r['score']}/10 i zgłosił – popraw wszystko, zostaw to, co dobre:\n{fixes}",
                                temperature=0.7)
                if b:
                    r2 = review_post(b, fmt, fragment, ebook, examples)
                    if r2 and r2["score"] >= r["score"]:
                        print(f"Po poprawkach: ocena {r2['score']}/10 (hak {r2['hook']}, wartość {r2['value']})")
                        out, review = b, {"score": r2["score"], "hook": r2["hook"], "value": r2["value"], "rewritten": True}
                    else:
                        print("Poprawiona wersja nie była lepsza – zostaje pierwsza")
            out["review"] = review
    out = dict(out, source="ai") if out else dict(fallback(brand, ebook, tip, fmt), source="zapas")
    if out["hook"] in avoid and fragment is None and not extra:
        out["hook"] = tip["hook"]
    tags = list(CORE_TAGS.get(ebook["id"], []))
    for t in out["hashtags"]:
        t = "#" + t.strip().lstrip("#").replace(" ", "")
        if t not in tags:
            tags.append(t)
    tags = [t for t in tags if t != brand["brand_tag"]][:MAX_TAGS - 1] + [brand["brand_tag"]]
    out["hashtags"] = tags
    cap = out["caption"].replace("\\n", "\n").strip()
    if "\n" not in cap:  # AI oddało jeden blok – dzielimy na akapity
        cap = re.sub(r"\s*✅\s*", "\n✅ ", cap)
        cap = re.sub(r"([.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ📘👉])", r"\1\n\n", cap)
        cap = re.sub(r"\n✅ ", "\n✅ ", cap).replace("\n\n✅", "\n✅")
        first = cap.find("✅")
        if first > 0:
            cap = cap[:first].rstrip() + "\n\n" + cap[first:]
    out["caption"] = cap
    out["full_caption"] = out["caption"].strip() + "\n\n" + " ".join(out["hashtags"])
    return out
