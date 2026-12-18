"""Katalogowy – nowe poradniki w całym automacie z jednego miejsca.

1) Dane: każdy poradnik w data/ebooks.json może mieć pole "auto" (wypełnia je ten bot). Pozostałe moduły dopisują
   z niego swoje ustawienia (emoji, kategoria, strona tematu, scenki makiet, hasła Warsztatu i Wydawcy…) przez
   extra()/core()/order() – obecne poradniki mają te ustawienia wpisane w kodzie i nic się dla nich nie zmienia.
2) Bot: `python src/katalog.py <link EcomFly>` (workflow katalog.yml, uruchamiany zgłoszeniem „Dodaj poradnik”):
   czyta stronę produktu (tytuł, cena, opis, okładka), szuka pasującej propozycji Wydawcy (wtedy podpina jej treść
   zaszyfrowaną jak pozostałe poradniki), prosi model o dane marketingowe i checklistę, zapisuje wszystko
   i robi darmową checklistę PDF. Resztę (strona główna, strona tematu, kanały pinów, mapa strony) buduje
   `python src/main.py strona` w tym samym workflow.
"""
import datetime as dt
import difflib
import html
import io
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")
EBOOKS = os.path.join(DATA, "ebooks.json")
STORE = os.path.join(DATA, "katalog.json")
SHOP = "zlote-studio-2.ecomfly.store"
UA = {"User-Agent": "Mozilla/5.0 (compatible; ZloteStudioBot/1.0; +https://zlotestudio.pl)"}

# kategorie strony głównej (nazwa → kolor) i ich odpowiedniki u Wydawcy
CATS = {"Pieniądze": "#1b7a52", "Praca": "#2f5fb8", "Spokojna głowa": "#6b4bc4", "Nauka": "#b5651d", "Ruch": "#c2416b", "Dom": "#8a5a2b"}
WYD_CAT = {"Pieniądze": "pieniądze", "Praca": "praca", "Spokojna głowa": "rozwój", "Nauka": "rozwój", "Ruch": "rozwój", "Dom": "dom"}
CORE_CATS = {"Pieniądze", "Praca"}      # kierunek główny konta: pieniądze i praca
CORE_MAX = 7                            # więcej niż 7 poradników głównych nie zmieści się w tygodniu po 1 poście
FMTS = ["tabela", "lista", "plan", "tracker", "karta"]


# ------------------------------------------------------------------ 1. dane dla pozostałych modułów

def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def books():
    return (load(EBOOKS, {}) or {}).get("ebooks", [])


def extra(key):
    """{id poradnika: wartość} z pola "auto" – tylko poradniki dodane przez Katalogowego."""
    out = {}
    for e in books():
        v = (e.get("auto") or {}).get(key)
        if v not in (None, "", [], {}):
            out[e["id"]] = v
    return out


def core(base):
    """Lista poradników z kierunku głównego: wpisane w kodzie + dodane z "core": true."""
    return list(base) + [i for i, v in extra("core").items() if v and i not in base]


def order(base):
    return list(base) + [e["id"] for e in books() if e["id"] not in base]


# ------------------------------------------------------------------ 2. strona produktu

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(2_000_000)


def _meta(page, prop):
    for pat in (rf'<meta[^>]+(?:property|name)=["\']{re.escape(prop)}["\'][^>]*content=["\']([^"\']*)["\']',
                rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]*(?:property|name)=["\']{re.escape(prop)}["\']'):
        m = re.search(pat, page, re.I)
        if m:
            return html.unescape(m.group(1)).strip()
    return ""


def _ld_products(page):
    out = []
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
        for x in (d if isinstance(d, list) else d.get("@graph", [d]) if isinstance(d, dict) else []):
            if isinstance(x, dict) and "Product" in str(x.get("@type", "")):
                out.append(x)
    return out


def parse_price(text):
    """Pierwsza cena w złotych z tekstu: „39 zł”, „39,00 zł”, „PLN 39”. Zwraca liczbę albo None."""
    m = re.search(r"(?<![\d,.])(\d{1,4}(?:[.,]\d{2})?)\s*(?:zł|pln)\b", text, re.I) or re.search(r"\bPLN\s*(\d{1,4}(?:[.,]\d{2})?)", text)
    if not m:
        return None
    v = float(m.group(1).replace(",", "."))
    return v if 1 <= v <= 2000 else None


def fmt_price(v):
    return (f"{v:.2f}".replace(".", ",").replace(",00", "")) + " zł"


def product(url, page=None):
    """Tytuł, cena, opis i okładka ze strony produktu EcomFly."""
    if page is None:
        page = fetch(url).decode("utf-8", "replace")
    ld = _ld_products(page)
    title = (ld[0].get("name") if ld else "") or _meta(page, "og:title")
    if not title:
        m = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S | re.I) or re.search(r"<title>(.*?)</title>", page, re.S | re.I)
        title = re.sub(r"<[^>]+>", "", m.group(1)) if m else ""
    title = re.sub(r"\s*[|–-]\s*(Złote Studio|EcomFly).*$", "", html.unescape(title).strip(), flags=re.I)
    price = None
    if ld:
        offers = ld[0].get("offers") or {}
        offers = offers[0] if isinstance(offers, list) and offers else offers
        try:
            price = float(str(offers.get("price", "")).replace(",", ".")) or None
        except (ValueError, AttributeError):
            price = None
    text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I))))
    if price is None:
        price = parse_price(_meta(page, "product:price:amount") + " zł") if _meta(page, "product:price:amount") else parse_price(text)
    desc = (ld[0].get("description") if ld else "") or _meta(page, "og:description") or _meta(page, "description")
    # dłuższy opis z treści strony: fragment od tytułu w dół
    i = text.find(title[:30]) if title else -1
    body = text[i:i + 4000] if i >= 0 else text[:4000]
    img = (ld[0].get("image") if ld else "") or _meta(page, "og:image")
    if isinstance(img, list):
        img = img[0] if img else ""
    if isinstance(img, dict):
        img = img.get("url", "")
    if not img:  # bez og:image – pierwsze duże zdjęcie z treści (pomijamy logo i ikony)
        for m in re.finditer(r'<img[^>]+src=["\']([^"\']+\.(?:jpe?g|png|webp)[^"\']*)["\']', page, re.I):
            if not re.search(r"logo|icon|favicon|avatar", m.group(1), re.I):
                img = html.unescape(m.group(1))
                break
    if img and img.startswith("//"):
        img = "https:" + img
    elif img and img.startswith("/"):
        img = "https://" + SHOP + img
    return {"title": title.strip(), "price": price, "desc": html.unescape(desc or "").strip(), "body": body.strip(), "image": img}


# ------------------------------------------------------------------ 3. identyfikatory i dopasowania

def ascii_slug(s):
    s = unicodedata.normalize("NFKD", s.replace("ł", "l").replace("Ł", "L")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


STOP = {"jak", "na", "w", "i", "z", "do", "dla", "po", "od", "bez", "ktore", "ktory", "ktora", "cały", "caly", "sie", "o", "a", "the"}


def new_id(title, taken):
    words = [w for w in ascii_slug(title).split("-") if w and w not in STOP and not w.isdigit()]
    for cand in ([words[0]] if words else []) + (["".join(words[:2])] if len(words) > 1 else []) + ["poradnik"]:
        cand = re.sub(r"[^a-z]", "", cand)[:16]
        if cand and cand not in taken:
            return cand
    n = 2
    while f"poradnik{n}" in taken:
        n += 1
    return f"poradnik{n}"


def _norm(s):
    return " ".join(ascii_slug(s).split("-"))


def find_proposal(title, store=None):
    """Propozycja Wydawcy o tym samym (lub prawie tym samym) tytule – wtedy mamy pełną treść poradnika."""
    store = store if store is not None else load(os.path.join(DATA, "wydawca.json"), {})
    best, score = None, 0.0
    for p in store.get("proposals", []):
        r = difflib.SequenceMatcher(None, _norm(title), _norm(p.get("title", ""))).ratio()
        if r > score:
            best, score = p, r
    return best if score >= 0.82 else None


# ------------------------------------------------------------------ 4. treść z propozycji Wydawcy (zaszyfrowana)

def proposal_text(slug):
    """Odszyfrowany tekst propozycji (potrzebny klucz BOOKS_KEY – działa w GitHub Actions)."""
    folder = os.path.join(DATA, "books", "propozycje")
    enc, key = os.path.join(folder, slug + ".enc"), os.path.join(folder, slug + ".key")
    if not (os.environ.get("BOOKS_KEY") and os.path.exists(enc) and os.path.exists(key)):
        return None
    import content
    try:
        raw = content._open_wrapped(enc, key)
        return json.loads(raw)
    except Exception as e:
        print("Katalogowy: nie udało się odszyfrować propozycji:", e)
        return None


def seal_book(text, eid):
    """Treść poradnika do data/books/<id>.enc + .key – ten sam format co reszta (odczyta ją content.book_chunks)."""
    import tempfile
    folder = os.path.join(DATA, "books")
    with tempfile.TemporaryDirectory() as tmp:
        src, key = os.path.join(tmp, "t"), os.path.join(tmp, "k")
        open(src, "w", encoding="utf-8").write(text)
        subprocess.run(["openssl", "rand", "-hex", "-out", key, "32"], check=True)
        subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-in", src, "-out", os.path.join(folder, eid + ".enc"),
                        "-pass", "file:" + key], check=True)
        subprocess.run(["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", os.path.join(folder, "public.pem"), "-in", key,
                        "-out", os.path.join(folder, eid + ".key"), "-pkeyopt", "rsa_padding_mode:oaep"], check=True)


# ------------------------------------------------------------------ 5. dane od modelu

def _arr(items, mn=None, mx=None):
    d = {"type": "ARRAY", "items": items}
    if mn is not None:
        d["minItems"] = mn
    if mx is not None:
        d["maxItems"] = mx
    return d


S = {"type": "STRING"}
SCHEMA = {"type": "OBJECT", "properties": {
    "id": S, "audience": S, "contents": S, "rules": S, "hashtags": _arr(S, 8, 8),
    "tips": _arr({"type": "OBJECT", "properties": {"hook": S, "points": _arr(S, 3, 3), "insight": S}, "required": ["hook", "points", "insight"]}, 5, 5),
    "pin_title": S, "pin_description": S, "keywords": _arr(S, 10, 16),
    "emoji": S, "category": {"type": "STRING", "enum": list(CATS)}, "seed": S, "core_tags": _arr(S, 2, 3), "angle": S,
    "hooks": _arr(_arr(S, 2, 2), 2, 2),
    "places": _arr(_arr(S, 3, 3), 1, 2),
    "topic": {"type": "OBJECT", "properties": {"slug": S, "name": S, "h1": S, "desc": S, "intro": _arr(S, 2, 2)},
              "required": ["slug", "name", "h1", "desc", "intro"]},
    "druk_topics": _arr(S, 3, 3), "druk_seeds": _arr({"type": "OBJECT", "properties": {"phrase": S, "fmt": {"type": "STRING", "enum": FMTS}},
                                                       "required": ["phrase", "fmt"]}, 3, 3),
    "druk_fmt": {"type": "STRING", "enum": FMTS}, "extra_rules": S, "health": S,
    "wyd_seeds": _arr(S, 3, 4),
    "checklist": {"type": "OBJECT", "properties": {"title": S, "sub": S, "groups": _arr(
        {"type": "OBJECT", "properties": {"name": S, "items": _arr(S, 3, 6)}, "required": ["name", "items"]}, 2, 3)},
        "required": ["title", "sub", "groups"]},
}, "required": ["id", "audience", "contents", "rules", "hashtags", "tips", "pin_title", "pin_description", "keywords", "emoji", "category",
                "seed", "core_tags", "angle", "hooks", "places", "topic", "druk_topics", "druk_seeds", "druk_fmt", "extra_rules", "health",
                "wyd_seeds", "checklist"]}

BANNED = re.compile(r"\d+([,.]\d+)?\s?%|badani[aue] (pokazuj|wykazał)|statystyk|naukowcy|gwarant|100\s?% skuteczn|"
                    r"\bPKO\b|mBank|\bING\b|Santander|Pekao|Millennium|Alior|Revolut|Allegro|OLX|Biedronk|Lidl|Kaufland|Auchan|Żabk", re.I)


def _examples():
    ex = {e["id"]: {k: e.get(k) for k in ("id", "title", "audience", "contents", "rules", "hashtags", "tips", "pin_title", "pin_description")}
          for e in books() if e["id"] in ("budzet", "rozmowa")}
    return json.dumps(list(ex.values()), ensure_ascii=False, indent=1)


def ask_model(prod, price, taken_ids, taken_slugs, source=None):
    import content
    src = ""
    if source:
        plan = source.get("plan") or {}
        chapters = "\n".join(f"- {c.get('title', '')}: {c.get('goal', '')}" for c in plan.get("chapters", []))
        src = (f"\nPEŁNA TREŚĆ PORADNIKA JEST DOSTĘPNA. Spis rozdziałów:\n{chapters}\n\nFragment treści (opieraj się na nim przy "
               f"wskazówkach i checkliście):\n{(source.get('text') or '')[:9000]}\n")
    prompt = f"""Jesteś redaktorem marki Złote Studio (praktyczne poradniki PDF po polsku: pieniądze, praca, nauka, spokojna głowa, ruch).
Do sklepu doszedł nowy poradnik. Przygotuj dane, dzięki którym automat marki będzie go promował (posty, piny, blog, darmowa checklista).

PORADNIK
Tytuł: {prod['title']}
Cena: {fmt_price(price) if price else 'nieznana'}
Opis ze sklepu: {prod['desc']}
Tekst ze strony sklepu: {prod['body'][:3500]}
{src}
ZASADY (bardzo ważne)
- Pisz WYŁĄCZNIE o tym, co wynika z opisu{' i treści' if source else ''} poradnika. Niczego nie dopisuj: żadnych liczb rozdziałów, stron,
  przepisów czy szablonów, których nie ma w opisie. Bez statystyk, procentów, badań, gwarancji, nazw banków, sklepów i marek.
- Polszczyzna naturalna, krótkie zdania, zwracaj się do czytelnika na „Ty”. Formy neutralne lub żeńskie jak w przykładach.
- Finanse tylko edukacyjnie (bez porad prawnych i podatkowych), zdrowie bez obietnic (przy ruchu i jedzeniu: „skonsultuj się z lekarzem”).

POLA
- id: krótki identyfikator, jedno słowo małymi literami bez polskich znaków (np. „swieta”, „podwyzka”), inny niż: {', '.join(sorted(taken_ids))}.
- audience: dla kogo (1 zdanie, jak w przykładach). contents: co jest w środku (przecinki, jak w przykładach – tylko z opisu).
- rules: zasady treści dla tego tematu (czego nie obiecywać, czego unikać). hashtags: 8 polskich hashtagów, ostatnie dwa „#poradnik”, „#ebook”.
- tips: 5 krótkich porad do postów (hook do 45 znaków, 3 punkty do 50 znaków, insight 1 zdanie) – praktyczne, zgodne z poradnikiem.
- pin_title (do 90 znaków) i pin_description (do 400 znaków) – pin startowy na Pinterest z frazą, którą ludzie wpisują w wyszukiwarkę.
- keywords: 10–16 fraz, które Polacy naprawdę wpisują w Google w tym temacie (małe litery, bez cudzysłowów).
- emoji: jedno emoji. category: kategoria na stronie. seed: najważniejsza fraza z Google (2–5 słów).
- core_tags: 2–3 hashtagi kierunku konta (np. „#pieniądze”, „#praca”, „#kariera”, „#oszczędzanie”).
- angle: jedno zdanie – jak pokazać temat w kontekście pracy i pieniędzy (dla poradników spoza głównego kierunku).
- hooks: 2 pary [pytanie-haczyk do 45 znaków, krótki podtytuł-obietnica do 50 znaków BEZ słowa „checklista”] – jak w parach
  [„Pieniądze znikają przed końcem miesiąca?”, „Zacznij od tego pierwszego tygodnia”] (post sam dopisuje, że to darmowa checklista).
- places: 1–2 scenki do realistycznej grafiki [krótka nazwa-bez-spacji, miejsce PO ANGIELSKU, przedmiot na stole PO ANGIELSKU] pasujące do tematu.
- topic: strona tematu na blogu: slug (małe litery, myślniki, bez polskich znaków, inny niż: {', '.join(sorted(taken_slugs))}), name (2–3 słowa),
  h1, desc (do 160 znaków), intro: 2 akapity po 1–2 zdania.
- druk_topics: 3 krótkie frazy tematu dla darmowych materiałów do druku; druk_seeds: 3 pomysły „… do druku” z formatem; druk_fmt: domyślny format.
- extra_rules: dodatkowe zasady dla materiałów do druku (1 zdanie). health: jeśli temat dotyczy zdrowia, ruchu lub jedzenia – zdanie
  „skonsultuj się z lekarzem…”, w przeciwnym razie pusty tekst.
- wyd_seeds: 3–4 tematy POKREWNYCH, kolejnych poradników (frazy z Google), które mogłyby go uzupełnić.
- checklist: DARMOWA checklista PDF (magnes na zapis do newslettera): title (do 50 znaków), sub (1 zdanie), 2–3 grupy po 3–6 punktów do
  odhaczenia, każdy punkt to konkretna czynność w 1. osobie („Wypisuję…”, „Sprawdzam…”). To skrót – pełny plan zostaje w poradniku.

PRZYKŁADY OBECNYCH PORADNIKÓW (styl i długość pól):
{_examples()}
"""

    def ok(d):
        txt = json.dumps(d, ensure_ascii=False)
        if BANNED.search(txt):
            print("Katalogowy: odrzucam – zakazane sformułowanie:", BANNED.search(txt).group(0))
            return False
        return bool(re.fullmatch(r"[a-z]{3,16}", d.get("id", ""))) and bool(re.fullmatch(r"[a-z0-9-]{3,60}", d["topic"].get("slug", "")))
    return content.from_gemini(prompt, schema=SCHEMA, check=ok, temperature=0.5)


# ------------------------------------------------------------------ 6. okładki

def save_cover(img_bytes, name):
    """Okładka ze sklepu → assets/covers/<name>.png (pion 873×1240 jak pozostałe) + docs/img/<name>.jpg (600 px)."""
    from PIL import Image
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    w, h = im.size
    if w < 200 or h < 200:
        raise ValueError(f"okładka za mała ({w}×{h})")
    target = 873 / 1240
    if abs(w / h - target) > 0.08:  # nie pionowa okładka – wpasowujemy na tło w kolorze marki, bez ucinania
        W, H = (w, round(w / target)) if w / h > target else (round(h * target), h)
        bg = Image.new("RGB", (W, H), (17, 61, 52))
        bg.paste(im, ((W - w) // 2, (H - h) // 2))
        im = bg
    big = im.resize((873, 1240), Image.LANCZOS)
    os.makedirs(os.path.join(ROOT, "assets", "covers"), exist_ok=True)
    big.save(os.path.join(ROOT, "assets", "covers", name + ".png"))
    os.makedirs(os.path.join(DOCS, "img"), exist_ok=True)
    big.resize((600, 852), Image.LANCZOS).save(os.path.join(DOCS, "img", name + ".jpg"), quality=86, optimize=True)
    return f"assets/covers/{name}.png"


# ------------------------------------------------------------------ 7. całość

def parse_issue(body):
    """Pola z formularza zgłoszenia (### Nagłówek\\n\\nwartość)."""
    out = {}
    for m in re.finditer(r"^###\s*(.+?)\s*\n+(.*?)(?=^###|\Z)", body or "", re.S | re.M):
        v = m.group(2).strip()
        out[m.group(1).strip().lower()] = "" if v in ("_No response_", "None") else v
    link = next((v for k, v in out.items() if "link" in k), "") or (re.search(r"https?://\S+", body or "") or [""])[0]
    return {"link": link.strip(), "price": next((v for k, v in out.items() if "cena" in k), ""),
            "core": next((v for k, v in out.items() if "kierunek" in k or "główn" in k), ""),
            "note": next((v for k, v in out.items() if "uwag" in k), "")}


def valid_link(url):
    m = re.fullmatch(rf"https://{re.escape(SHOP)}/p/([a-z0-9-]+)/?(\?.*)?", (url or "").strip())
    return m.group(1) if m else None


def add(url, price_hint="", core_hint="", page=None, today=None, dry=False):
    """Dodaje poradnik. Zwraca (ok, raport w markdown)."""
    today = today or dt.date.today()
    url = (url or "").strip().split("?")[0].rstrip("/")
    if not valid_link(url):
        return False, (f"To nie wygląda na link do produktu w sklepie: `{url or '(pusty)'}`.\n"
                       f"Wklej link w postaci `https://{SHOP}/p/nazwa-poradnika`.")
    brand = load(EBOOKS, None)
    if any(e["url"].rstrip("/") == url for e in brand["ebooks"]):
        e = next(e for e in brand["ebooks"] if e["url"].rstrip("/") == url)
        return False, f"Ten poradnik już jest w automacie: **{e['title']}** (`{e['id']}`). Nic nie zmieniam."
    try:
        prod = product(url, page)
    except Exception as ex:
        return False, f"Nie udało się otworzyć strony sklepu ({ex}). Sprawdź, czy produkt jest opublikowany, i spróbuj ponownie."
    if not prod["title"]:
        return False, "Nie znalazłem tytułu na stronie produktu. Sprawdź, czy strona się otwiera."
    price = parse_price(price_hint + " zł") if price_hint and parse_price(price_hint + " zł") else prod["price"]
    if not price:
        return False, ("Nie znalazłem ceny na stronie produktu. Dodaj zgłoszenie jeszcze raz i wpisz cenę w polu „Cena”.")
    if any(_norm(e["title"]) == _norm(prod["title"]) for e in brand["ebooks"]):
        return False, f"Poradnik o tytule „{prod['title']}” już jest w automacie (inny link?). Nic nie zmieniam."
    prop = find_proposal(prod["title"])
    source = proposal_text(prop["slug"]) if prop else None
    import seo
    taken_ids = {e["id"] for e in brand["ebooks"]}
    taken_slugs = {t["slug"] for t in seo.TOPICS.values()} | {d for d in os.listdir(DOCS) if os.path.isdir(os.path.join(DOCS, d))}
    d = ask_model(prod, price, taken_ids, taken_slugs, source)
    if not d:
        return False, "Model nie przygotował poprawnych danych (albo brak klucza GEMINI_API_KEY). Spróbuj ponownie za jakiś czas."
    eid = d["id"] if d["id"] not in taken_ids else new_id(prod["title"], taken_ids)
    if d["topic"]["slug"] in taken_slugs:
        d["topic"]["slug"] = ascii_slug(d["topic"]["name"]) + "-poradniki"
    img_name = ascii_slug(prod["title"])[:50].strip("-") or eid
    core_on = d["category"] in CORE_CATS
    if core_hint.strip().lower().startswith(("tak", "nie")):  # „Sam zdecyduj” zostawia wybór według kategorii
        core_on = core_hint.strip().lower().startswith("tak")
    import learn
    if core_on and len(core(learn.CORE)) >= CORE_MAX:
        core_on = False
    if dry:
        return True, json.dumps({"id": eid, "title": prod["title"], "price": price, "core": core_on, "data": d}, ensure_ascii=False, indent=1)[:3000]
    # okładka
    try:
        cover = save_cover(fetch(prod["image"]), img_name) if prod["image"] else None
    except Exception as ex:
        cover = None
        print("Katalogowy: okładka:", ex)
    if not cover:
        return False, ("Nie udało się pobrać okładki ze strony produktu. Dodaj zdjęcie okładki w EcomFly (jako główne zdjęcie produktu) "
                       "i dodaj zgłoszenie jeszcze raz.")
    e = {"id": eid, "title": prod["title"], "price": fmt_price(price), "url": url, "cover": cover,
         "audience": d["audience"].strip().rstrip("."), "contents": d["contents"].strip(), "rules": d["rules"].strip(),
         "hashtags": [h if h.startswith("#") else "#" + h for h in (x.strip().replace(" ", "") for x in d["hashtags"])],
         "tips": d["tips"], "added": today.isoformat(), "pin_title": d["pin_title"][:100], "pin_description": d["pin_description"][:480],
         "auto": {"emoji": d["emoji"][:4], "category": d["category"], "color": CATS[d["category"]], "core": core_on, "img": img_name,
                  "seed": d["seed"].lower(), "core_tags": d["core_tags"], "angle": d["angle"], "hooks": d["hooks"],
                  "places": d["places"], "topic": d["topic"], "druk_topics": [x.lower() for x in d["druk_topics"]],
                  "druk_seeds": [[x["phrase"].lower(), x["fmt"]] for x in d["druk_seeds"]], "druk_fmt": d["druk_fmt"],
                  "extra_rules": d["extra_rules"], "health": d["health"], "wyd_cat": WYD_CAT[d["category"]],
                  "wyd_seeds": [x.lower() for x in d["wyd_seeds"]], "checklist_name": d["checklist"]["title"],
                  "source": "wydawca:" + prop["slug"] if source else "opis ze sklepu"}}
    brand["ebooks"].append(e)
    json.dump(brand, open(EBOOKS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    kw = load(os.path.join(DATA, "keywords.json"), {})
    kw[eid] = sorted({k.strip().lower() for k in d["keywords"] if k.strip()})
    json.dump(kw, open(os.path.join(DATA, "keywords.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    cl_path = os.path.join(ROOT, "tools", "checklists.json")
    cl = load(cl_path, {})
    cl[eid] = {"title": d["checklist"]["title"], "sub": d["checklist"]["sub"], "groups": [[g["name"], g["items"]] for g in d["checklist"]["groups"]]}
    json.dump(cl, open(cl_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if source and source.get("text"):
        seal_book(source["text"], eid)
    pdf_ok = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_checklists.py"), eid]).returncode == 0
    st = load(STORE, {"added": []})
    st["added"].append({"date": today.isoformat(), "id": eid, "title": e["title"], "price": e["price"], "url": url,
                        "category": d["category"], "core": core_on, "source": e["auto"]["source"]})
    json.dump(st, open(STORE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rep = [f"✅ Dodałem poradnik **{e['title']}** ({e['price']}) do automatu jako `{eid}`.", "",
           f"- Kategoria na stronie: **{d['category']}** {d['emoji']} · " +
           ("kierunek główny (1 post tygodniowo)" if core_on else "poradnik poboczny (posty na zmianę z innymi pobocznymi)"),
           f"- Dla kogo: {e['audience']}",
           f"- Strona tematu na blogu: `/{d['topic']['slug']}/` – „{d['topic']['name']}”",
           f"- Darmowa checklista: **{d['checklist']['title']}**" + ("" if pdf_ok else " ⚠️ PDF nie powstał – zrobi go kolejny przebieg"),
           f"- Hasła do Google ({len(kw[eid])}): " + ", ".join(kw[eid][:6]) + "…",
           ("- Treść poradnika: podpięta z propozycji Wydawcy („" + prop["title"] + "”) – posty i blog mogą cytować fragmenty."
            if source else "- Treść poradnika: tylko opis ze sklepu (płatnego PDF nie ma w automacie – posty i blog opierają się na opisie i wskazówkach)."),
           "", "Od jutra poradnik dostaje posty, piny, artykuły na blogu i materiały do druku jak pozostałe. "
           "Strona główna, strona tematu i kanały pinów odświeżą się za chwilę (w tym samym przebiegu).",
           "", "<details><summary>Wskazówki do postów, które przygotował bot</summary>\n\n" +
           "\n".join(f"- **{t['hook']}** – " + "; ".join(t["points"]) for t in e["tips"]) + "\n</details>"]
    return True, "\n".join(rep)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    issue = parse_issue(os.environ.get("ISSUE_BODY", ""))
    link = (sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].startswith("http") else "") or os.environ.get("LINK", "") or issue["link"]
    ok, rep = add(link, price_hint=os.environ.get("PRICE", "") or issue["price"], core_hint=issue["core"],
                  dry=bool(os.environ.get("DRY")))
    print(rep)
    if os.environ.get("REPORT"):
        with open(os.environ["REPORT"], "w", encoding="utf-8") as f:
            f.write(rep)
    sys.exit(0 if ok else 3)
