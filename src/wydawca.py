"""Wydawca – co 2 tygodnie propozycja nowego poradnika PDF: research tematu, cena, opisy i GOTOWY plik do pobrania.

Etapy:
1. Zwiadowca tematów – pula tematów (lista startowa + pomysły modelu + hasła z Search Console, których nie pokrywa
   żaden poradnik), popyt z podpowiedzi wyszukiwarki i sygnały „chcę gotowego planu” (pdf, plan, lista, wzór…).
2. Analityk – model ocenia najlepsze tematy: czy ktoś za to zapłaci, dopasowanie do marki, ponadczasowość, ryzyko.
   Wynik łączy popyt, ocenę i to, jak u nas radzi sobie dana kategoria poradników. Odrzuca tematy medyczne, prawne,
   inwestycyjne i dublujące obecne poradniki.
3. Redaktor naczelny – plan poradnika (rozdziały, ramki, szablony) i cena wg cennika marki.
4. Autor + korektor – każdy rozdział pisany osobno, sprawdzany (zmyślone statystyki, nazwy firm, porady zdrowotne/prawne,
   ogólniki) i w razie potrzeby pisany jeszcze raz.
5. Skład – okładka i PDF A5 (src/sklad.py), karta propozycji z researchem, opisy do sklepu.
6. Dostawa – pliki PDF zabezpieczone hasłem z sekretu EBOOK_HASLO (repozytorium jest publiczne!), paczka do pobrania
   w GitHub Actions i zgłoszenie (Issue) z podsumowaniem – GitHub wysyła o nim powiadomienie.
   Treść poradnika trafia do repozytorium tylko zaszyfrowana kluczem publicznym (data/books/propozycje/).

Uruchamia .github/workflows/wydawca.yml (poniedziałki; działa, gdy od ostatniej propozycji minęło 14 dni, albo FORCE_WYDAWCA=1).
"""
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
STORE = os.path.join(DATA, "wydawca.json")
OUT = os.path.join(ROOT, "out", "wydawca")
EVERY_DAYS = 14
REPEAT_DAYS = 365          # ten sam temat najwcześniej po roku
JUDGE_TOP = 12             # tyle najpopularniejszych tematów ocenia analityk
MIN_WORDS = 380            # rozdział krótszy – pisany jeszcze raz
GOOD = 8                   # ocena korektora, od której rozdział uznajemy za gotowy
PRICES = [29, 35, 39, 45]
CHAPTERS_PER_RUN = int(os.environ.get("WYDAWCA_ROZDZIALY", "4"))  # darmowy dzienny limit modelu dzielimy z resztą automatu
DRAFT = "_szkic"           # niedokończony poradnik: data/books/propozycje/_szkic.enc/.key (zaszyfrowany), dokańczany w kolejne dni

# Lista startowa – każdy temat to „rodzeństwo” obecnego poradnika (uzupełnia go, nie dubluje), żeby sklep był spójny
# i żeby nowy poradnik można było polecać razem z obecnym. (hasło, kategoria, poradnik-rodzic)
SEEDS = [
    ("budżet na święta", "pieniądze", "budzet"), ("jak spłacić długi", "pieniądze", "budzet"), ("budżet studenta", "pieniądze", "budzet"),
    ("finanse w związku", "pieniądze", "budzet"), ("jak przestać kupować impulsywnie", "pieniądze", "budzet"),
    ("pierwsze mieszkanie wynajem koszty", "pieniądze", "budzet"), ("wyprawka szkolna tanio", "pieniądze", "budzet"),
    ("budżet na wesele", "pieniądze", "budzet"), ("kieszonkowe dla dziecka", "pieniądze", "oszczedzanie"),
    ("jak oszczędzać na rachunkach", "pieniądze", "oszczedzanie"), ("tanie wakacje planowanie", "pieniądze", "oszczedzanie"),
    ("sprzedaż rzeczy używanych", "pieniądze", "oszczedzanie"), ("wyzwanie bez wydawania", "pieniądze", "oszczedzanie"),
    ("lunchbox do pracy", "pieniądze", "gotowanie"), ("meal prep na tydzień", "pieniądze", "gotowanie"),
    ("tanie zakupy spożywcze lista", "pieniądze", "gotowanie"), ("gotowanie dla jednej osoby", "pieniądze", "gotowanie"),
    ("obiady z jednego garnka", "pieniądze", "gotowanie"),
    ("list motywacyjny", "praca", "cv"), ("profil linkedin", "praca", "cv"), ("pierwsza praca bez doświadczenia", "praca", "cv"),
    ("zmiana branży", "praca", "cv"), ("jak negocjować podwyżkę", "praca", "rozmowa"), ("pierwsze 90 dni w nowej pracy", "praca", "rozmowa"),
    ("rozmowa kwalifikacyjna po angielsku", "praca", "rozmowa"), ("rozmowa rekrutacyjna online", "praca", "rozmowa"),
    ("praca za granicą przygotowanie", "praca", "stewardessa"), ("praca w obsłudze klienta", "praca", "stewardessa"),
    ("praca w hotelu bez doświadczenia", "praca", "stewardessa"),
    ("nauka angielskiego samemu", "rozwój", "nauka"), ("jak zdać egzamin", "rozwój", "nauka"), ("nauka do sesji plan", "rozwój", "nauka"),
    ("jak czytać więcej książek", "rozwój", "nauka"), ("jak zorganizować dzień", "rozwój", "nauka"),
    ("prokrastynacja jak przestać", "rozwój", "przemysliwanie"), ("jak wyrobić nawyk", "rozwój", "przemysliwanie"),
    ("poranna rutyna", "rozwój", "przemysliwanie"), ("planowanie celów na rok", "rozwój", "przemysliwanie"),
    ("pewność siebie w rozmowie", "rozwój", "przemysliwanie"),
]
NEAR_MIN = 6               # temat musi być blisko obecnych poradników (ocena 1–10)
CATEGORIES = {"pieniądze": 39, "praca": 39, "dom": 35, "rozwój": 35}
EBOOK_CAT = {"budzet": "pieniądze", "oszczedzanie": "pieniądze", "gotowanie": "pieniądze", "cv": "praca", "rozmowa": "praca",
             "stewardessa": "praca", "nauka": "rozwój", "przemysliwanie": "rozwój", "bieganie": "rozwój"}
import katalog  # noqa: E402 – poradniki dodane przez Katalogowego
for _k, _v in katalog.extra("wyd_cat").items():
    EBOOK_CAT.setdefault(_k, _v)
SEEDS += [(p, EBOOK_CAT[_k], _k) for _k, _v in katalog.extra("wyd_seeds").items() for p in _v]
INTENT = re.compile(r"\b(pdf|plan|lista|wzór|wzory|szablon|checklist|krok po kroku|poradnik|do druku|planer|przykład|jak)\b")
RISKY = re.compile(r"zdrow|lecz|diet|odchudz|ciąż|\blek|terapi|depres|chorob|inwest|giełd|krypto|bitcoin|forex|podat|prawn|rozwód|"
                   r"spadek|alimen|kredyt|pożyczk|chwilówk|kasyn|zakład|seks|broń|polityk|lokat|obligac|emerytur|akcj[ei]\b|fundusz inwest|ubezpiecz")
BANNED = re.compile(r"\d+([,.]\d+)?\s?%|\bproc(ent|\.)|badani[aue]|statystyk|naukowc|według danych|gwarant|100\s?% skuteczn|"
                    r"\bPKO\b|mBank|\bING\b|Santander|Pekao|Millennium|Alior|Revolut|Allegro|OLX|Biedronk|Lidl|Kaufland|Auchan|Żabk|"
                    r"Rossmann|Excel|Canva|ChatGPT|suplement|lekarstw|kalori|odchudz", re.I)


def load(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def slugify(t):
    t = unicodedata.normalize("NFKD", t.replace("ł", "l").replace("Ł", "L")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60]


def words(t):
    return set(w for w in re.findall(r"[a-ząćęłńóśźż]{4,}", t.lower()))


def similar(a, b):
    a, b = words(a), words(b)
    return len(a & b) / max(1, min(len(a), len(b))) if a and b else 0.0


# ------------------------------------------------------------------ model językowy

API = "https://generativelanguage.googleapis.com/v1beta"


def _models(key):
    """Najpierw mocniejsze modele „pro” (jeśli limit pozwala), potem te same co reszta automatu."""
    import content
    pro = []
    try:
        req = urllib.request.Request(f"{API}/models?pageSize=200", headers={"x-goog-api-key": key})
        with urllib.request.urlopen(req, timeout=30) as r:
            pro = sorted([m["name"].split("/")[-1] for m in json.load(r).get("models", [])
                          if "generateContent" in m.get("supportedGenerationMethods", []) and "pro" in m["name"]
                          and not any(x in m["name"] for x in ("preview", "exp", "vision", "tts", "image"))], reverse=True)
    except Exception as e:
        print("Wydawca: lista modeli niedostępna:", e)
    out = []
    for n in pro + content._models(key):
        if n not in out:
            out.append(n)
    return out


_MODELS = None


def ask(prompt, schema, temperature=0.7):
    """Jedno zapytanie JSON. Przy limicie/zajętości próbuje kolejnych modeli; None, gdy brak klucza albo wszystko zawiodło."""
    global _MODELS
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    if _MODELS is None:
        _MODELS = _models(key)
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema, "temperature": temperature}}
    for rnd in range(3):
        for model in list(_MODELS):
            req = urllib.request.Request(f"{API}/models/{model}:generateContent", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key})
            try:
                with urllib.request.urlopen(req, timeout=240) as r:
                    data = json.load(r)
                out = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
                time.sleep(4)  # spokojne tempo – darmowy limit zapytań na minutę
                return out
            except urllib.error.HTTPError as e:
                print(f"Wydawca: {model} → HTTP {e.code}")
                if e.code in (400, 403, 404) and model in _MODELS and len(_MODELS) > 1:
                    _MODELS.remove(model)  # model niedostępny dla tego klucza – nie próbujemy go więcej
            except Exception as e:
                print(f"Wydawca: {model} → {e}")
        time.sleep(30 * (rnd + 1))
    return None


S_STR = {"type": "STRING"}
S_INT = {"type": "INTEGER"}
S_LIST = {"type": "ARRAY", "items": S_STR}


# ------------------------------------------------------------------ 0. co mówią inne boty

def _ebook_of_link(link, brand):
    try:
        import google_boty
        return google_boty._ebook_for("", brand, link)
    except Exception:
        return None


def signals(brand):
    """Zbiera wnioski innych botów: które poradniki „ciągną” (posty, Google, Pinterest, druki, biuro haseł)
    i jakie hasła krążą wokół nich, ale żaden poradnik ich nie pokrywa. Wynik: siła poradników-rodziców i podpowiedzi tematów."""
    ids = [e["id"] for e in brand["ebooks"]]
    raw = {i: {} for i in ids}
    # Planista / Statystyki: zaangażowanie postów z danego poradnika (1,0 = przeciętnie)
    for eid, st in load(os.path.join(DATA, "plan.json"), {}).get("stats", {}).get("ebook", {}).items():
        if eid in raw and st.get("n"):
            raw[eid]["posty"] = st.get("mean", 1.0)
    # Google (Search Console): wyświetlenia stron danego poradnika
    try:
        import google_boty
        for r in load(os.path.join(DATA, "gsc.json"), {}).get("last", {}).get("top", []):
            eid = google_boty._ebook_for(r.get("query", ""), brand, r.get("page", ""))
            if eid in raw:
                raw[eid]["google"] = raw[eid].get("google", 0) + r.get("impressions", 0) + 5 * r.get("clicks", 0)
    except Exception as e:
        print("Wydawca: sygnały Google:", e)
    # Pinterest: wejścia i zapisania najlepszych pinów
    pin = load(os.path.join(DATA, "pinterest.json"), {})
    for t in pin.get("top", []) if not pin.get("errors") else []:
        eid = _ebook_of_link(t.get("link", ""), brand)
        m = t.get("metrics", {})
        if eid in raw:
            raw[eid]["pinterest"] = raw[eid].get("pinterest", 0) + m.get("OUTBOUND_CLICK", 0) + m.get("SAVE", 0)
    # Warsztat: jak radzą sobie darmowe druki z danego poradnika (nauka bandyty: a/(a+b))
    for eid, st in load(os.path.join(DATA, "warsztat.json"), {}).get("book", {}).items():
        if eid in raw and st.get("n"):
            raw[eid]["druki"] = st["a"] / (st["a"] + st["b"]) * 2
    # Biuro słów kluczowych: popyt na hasła wokół poradnika + hasła, które pasują tylko częściowo (luka obok poradnika)
    biuro = load(os.path.join(DATA, "biuro.json"), {})
    hints = []
    for ph, v in biuro.get("phrases", {}).items():
        eid = v.get("ebook")
        if eid in raw:
            raw[eid].setdefault("_biuro", []).append(v.get("score", 0))
            if v.get("rel", 1) < 0.85 and v.get("demand", 0) > 0 and not RISKY.search(ph):
                hints.append((v.get("score", 0), ph, eid, "biuro"))
    for a in biuro.get("assigned", []):
        if a.get("reward") is not None and a.get("ebook") in raw:
            raw[a["ebook"]].setdefault("wyniki", []).append(a["reward"])
    # Warsztat: hasła „do druku” z Google wokół poradników (popyt na narzędzia)
    for ph, v in load(os.path.join(DATA, "warsztat.json"), {}).get("ideas", {}).items():
        if v.get("src") == "google" and v.get("ebook") in raw and not RISKY.search(ph):
            hints.append((0.3 + 0.1 * v.get("seen", 0), ph, v["ebook"], "druki"))
    for i in ids:  # średnia 5 najlepszych haseł – sama liczba zebranych haseł nie może zawyżać wyniku
        b = sorted(raw[i].pop("_biuro", []), reverse=True)[:5]
        if b:
            raw[i]["biuro"] = round(sum(b) / len(b), 3)
    # składanie w jedną siłę 0,85–1,2: każdy sygnał względem średniej z poradników, które go mają
    comp = {}
    for key in ("posty", "google", "pinterest", "druki", "biuro"):
        vals = [raw[i][key] for i in ids if key in raw[i]]
        if len(vals) >= 2 and sum(vals) > 0:
            avg = sum(vals) / len(vals)
            for i in ids:
                if key in raw[i]:
                    comp.setdefault(i, []).append(raw[i][key] / avg)
    for i in ids:
        w = raw[i].get("wyniki")
        if w:
            comp.setdefault(i, []).append(0.5 + sum(w) / len(w))
    strength = {i: round(max(0.85, min(1.2, 0.5 + 0.5 * sum(v) / len(v))), 3) for i, v in comp.items()}
    hints.sort(reverse=True)
    seen, uniq = set(), []
    for sc, ph, eid, src in hints:
        if ph not in seen:
            seen.add(ph)
            uniq.append({"phrase": ph, "ebook": eid, "src": src})
    names = {e["id"]: e["title"] for e in brand["ebooks"]}
    notes = [f"{names.get(i, i)}: " + ", ".join(f"{k} {round(v, 2) if isinstance(v, float) else v}" for k, v in raw[i].items() if k != "wyniki")
             + f" → siła {strength[i]}" for i in sorted(strength, key=lambda x: -strength[x])]
    return {"strength": strength, "hints": uniq[:20], "notes": notes, "raw": raw}


# ------------------------------------------------------------------ 1. zwiadowca tematów

def existing(brand):
    """Tematy, których nie wolno dublować: tytuły, zawartość i słowa kluczowe obecnych poradników."""
    kw = load(os.path.join(DATA, "keywords.json"), {})
    return [e["title"] + " " + e.get("audience", "") + " " + " ".join(kw.get(e["id"], [])) for e in brand["ebooks"]]


def gsc_gaps(brand):
    """Hasła z Google Search Console, do których nie pasuje żaden obecny poradnik – sygnał nowego tematu."""
    out = []
    try:
        import google_boty
        last = load(os.path.join(DATA, "gsc.json"), {}).get("last", {})
        for r in last.get("queries") or last.get("top") or []:
            q = r.get("query", "").lower()
            if len(q.split()) >= 2 and not RISKY.search(q) and not google_boty._ebook_for(q, brand, r.get("page", "")):
                out.append((q, "gsc"))
    except Exception as e:
        print("Wydawca: Search Console:", e)
    return out[:10]


def _shelf(brand):
    return "\n".join(f"- {e['id']}: „{e['title']}” ({e.get('price', '')} zł) – {e.get('audience', '')}" for e in brand["ebooks"])


def brainstorm(brand, store, sig):
    old = "; ".join(p["title"] for p in store.get("proposals", []))
    strong = ", ".join(f"{i} ({v})" for i, v in sorted(sig["strength"].items(), key=lambda x: -x[1])[:4]) or "brak danych"
    hints = "; ".join(f"„{h['phrase']}” (obok: {h['ebook']})" for h in sig["hints"][:12]) or "brak"
    r = ask(f"""Jesteś wydawcą polskiej marki „Złote Studio” (praktyczne poradniki PDF 29–45 zł: pieniądze, praca, codzienność).
Obecne poradniki (id: tytuł – dla kogo):
{_shelf(brand)}
Wcześniejsze propozycje: {old or "brak"}.
Co mówią nasze boty – poradniki, które najlepiej ciągną ruch: {strong}.
Hasła, których ludzie szukają obok naszych poradników, a żaden ich nie pokrywa: {hints}.

Podaj 12 NOWYCH tematów, które są „rodzeństwem” obecnych poradników: ten sam czytelnik, ten sam styl (konkretny plan, listy,
szablony), naturalne polecenie „kupiłaś X – przyda Ci się też Y”. NIE wychodź poza ten świat (żadnych nowych dziedzin).
Wybieraj tematy z popytem (hasła wyżej) i takie, za które ktoś zapłaci zamiast czytać darmowy artykuł.
Każdy: "phrase" – hasło wpisywane w Google (2–5 słów, małe litery), "category" (pieniądze, praca, dom, rozwój),
"parent" – id poradnika, który uzupełnia. Bez tematów medycznych, dietetycznych, psychoterapii, prawnych, podatkowych,
inwestycyjnych i kredytowych. Bez dublowania obecnych.""",
            {"type": "OBJECT", "properties": {"ideas": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "phrase": S_STR, "category": S_STR, "parent": S_STR}, "required": ["phrase", "category"]}}}, "required": ["ideas"]}, temperature=0.9)
    ids = {e["id"] for e in brand["ebooks"]}
    return [(i["phrase"].lower().strip(), i["category"].strip().lower(), i.get("parent", "") if i.get("parent") in ids else "")
            for i in (r or {}).get("ideas", [])]


def demand(seed, suggest):
    """Popyt z podpowiedzi wyszukiwarki: ile różnych podpowiedzi i ile z nich to „chcę gotowego planu”."""
    got = set()
    for q in (seed, seed + " "):
        s = suggest(q)
        if s is None:
            return None
        got.update(s)
        time.sleep(0.4)
    return {"n": len(got), "intent": sum(1 for s in got if INTENT.search(s)), "examples": sorted(got)[:8]}


def research(brand, store, today, suggest=None, sig=None):
    import biuro
    suggest = suggest or biuro.suggest_raw
    sig = sig or signals(brand)
    taken = existing(brand)
    recent = [p["seed"] for p in store.get("proposals", []) if (today - dt.date.fromisoformat(p["date"])).days < REPEAT_DAYS]
    cat_of = {e: c for e, c in EBOOK_CAT.items()}
    pool = ([(s, c, "lista", par) for s, c, par in SEEDS] + [(s, c, "model", par) for s, c, par in brainstorm(brand, store, sig)]
            + [(h["phrase"], cat_of.get(h["ebook"], ""), h["src"], h["ebook"]) for h in sig["hints"][:8]]
            + [(q, "", src, "") for q, src in gsc_gaps(brand)])
    seen, cands, offline = set(), [], 0
    for seed, cat, src, par in pool:
        if seed in seen or RISKY.search(seed) or any(similar(seed, r) >= 0.6 for r in recent):
            continue
        seen.add(seed)
        if max((similar(seed, t) for t in taken), default=0) >= 0.67:
            continue  # ten temat mamy już w sklepie
        d = demand(seed, suggest)
        if d is None:
            offline += 1
            d = {"n": 0, "intent": 0, "examples": []}
        cands.append({"seed": seed, "category": cat if cat in CATEGORIES else "", "src": src, "parent": par, **d})
    if offline:
        print(f"Wydawca: brak podpowiedzi dla {offline} tematów (sieć) – popyt liczony jako 0")
    # popyt z wyszukiwarki, lekko wzmocniony siłą poradnika-rodzica (co już u nas działa) i hasłami od innych botów
    for c in cands:
        c["pre"] = (c["n"] + 1.5 * c["intent"]) * sig["strength"].get(c["parent"], 1.0) + (2 if c["src"] in ("biuro", "druki", "gsc") else 0)
    cands.sort(key=lambda c: c["pre"], reverse=True)
    return cands


# ------------------------------------------------------------------ 2. analityk

def category_strength():
    """Jak u nas radzą sobie posty z poradników danej kategorii (1,0 = przeciętnie) – lekka korekta wyniku."""
    st = load(os.path.join(DATA, "plan.json"), {}).get("stats", {}).get("ebook", {})
    by = {}
    for eid, s in st.items():
        if s.get("n"):
            by.setdefault(EBOOK_CAT.get(eid, ""), []).append(s.get("mean", 1.0))
    return {c: max(0.85, min(1.15, sum(v) / len(v))) for c, v in by.items() if c}


def judge(cands, brand, sig=None):
    sig = sig or {"strength": {}, "notes": []}
    top = cands[:JUDGE_TOP]
    if not top:
        return []
    lines = "\n".join(f'{i}. „{c["seed"]}” – podpowiedzi Google: {", ".join(c["examples"][:6]) or "brak danych"}'
                      + (f' (źródło: {c["src"]}, obok poradnika {c["parent"]})' if c.get("parent") else "") for i, c in enumerate(top))
    r = ask(f"""Oceniasz tematy na płatny poradnik PDF (29–45 zł) dla polskiej marki „Złote Studio” (pieniądze, praca, codzienność).
Obecne poradniki (id: tytuł – dla kogo):
{_shelf(brand)}
Tematy:
{lines}

Dla KAŻDEGO tematu (po numerze) oceń w skali 1–10:
- "pay": czy ludzie zapłacą za gotowy plan, zamiast poszukać darmowego artykułu,
- "fit": dopasowanie do marki i obecnych poradników (bez dublowania),
- "evergreen": czy temat będzie aktualny za 2 lata,
- "saturation": jak dobrze darmowe treści już ten problem rozwiązują (10 = bardzo dobrze, czyli gorzej dla nas),
- "near": jak blisko obecnych poradników (10 = ten sam czytelnik i naturalne polecenie razem z obecnym; 1 = zupełnie inny świat),
"parent": id obecnego poradnika, który ten temat najlepiej uzupełnia,
oraz "risk": true, jeśli temat wymaga porad medycznych, prawnych, podatkowych, inwestycyjnych albo jest drażliwy;
"category": pieniądze, praca, dom albo rozwój; "title": chwytliwy tytuł poradnika (do 45 znaków, obietnica efektu);
"why": jedno zdanie uzasadnienia.""",
            {"type": "OBJECT", "properties": {"items": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "i": S_INT, "pay": S_INT, "fit": S_INT, "evergreen": S_INT, "saturation": S_INT, "near": S_INT, "parent": S_STR,
                "risk": {"type": "BOOLEAN"}, "category": S_STR, "title": S_STR, "why": S_STR},
                "required": ["i", "pay", "fit", "evergreen", "saturation", "risk", "category", "title", "why"]}}}, "required": ["items"]},
            temperature=0.3)
    strength = category_strength()
    ids = {e["id"] for e in brand["ebooks"]}
    maxn = max(c["n"] + 1.5 * c["intent"] for c in top) or 1
    out = []
    for it in (r or {}).get("items", []):
        if not 0 <= it["i"] < len(top) or it["risk"]:
            continue
        c = dict(top[it["i"]])
        near = it.get("near", 7)
        if near < NEAR_MIN:
            print(f"Wydawca: „{c['seed']}” za daleko od obecnych poradników ({near}/10) – odrzucony")
            continue
        par = it.get("parent") if it.get("parent") in ids else c.get("parent", "")
        cat = it["category"].strip().lower()
        c.update(category=cat if cat in CATEGORIES else (c["category"] or "rozwój"), title=it["title"].strip(), why=it["why"].strip(),
                 pay=it["pay"], fit=it["fit"], evergreen=it["evergreen"], saturation=it["saturation"], near=near, parent=par)
        dem = (c["n"] + 1.5 * c["intent"]) / maxn
        c["score"] = round((0.3 * dem + 0.2 * c["pay"] / 10 + 0.15 * c["fit"] / 10 + 0.15 * near / 10 + 0.1 * c["evergreen"] / 10
                            + 0.1 * (11 - c["saturation"]) / 10) * strength.get(c["category"], 1.0)
                           * sig["strength"].get(par, 1.0), 3)
        out.append(c)
    out.sort(key=lambda c: c["score"], reverse=True)
    return out


def price_for(c, pages):
    """Cennik marki: pieniądze/praca 39 zł, dom/rozwój 35 zł; +1 stopień za wysoką gotowość do zapłaty i dużo stron,
    −1 stopień, gdy darmowe treści dobrze rozwiązują problem."""
    base = CATEGORIES.get(c["category"], 35)
    i = PRICES.index(base)
    why = [f"kategoria „{c['category']}” – w naszym cenniku {base} zł"]
    if c.get("pay", 0) >= 8 and pages >= 55:
        i += 1
        why.append("wysoka gotowość do zapłaty i obszerny poradnik")
    if c.get("saturation", 0) >= 8:
        i -= 1
        why.append("dużo darmowych treści na ten temat – niższa cena ułatwi decyzję")
    i = max(0, min(len(PRICES) - 1, i))
    return PRICES[i], "; ".join(why)


# ------------------------------------------------------------------ 3. redaktor naczelny i 4. autor + korektor

STYLE = """STYL MARKI: po polsku, prosto i ciepło, w drugiej osobie („Ty”), formy żeńskie i męskie („zrobiłaś / zrobiłeś”) albo bezosobowo.
Konkret zamiast ogólników: kroki, przykłady z życia (różne zawody i sytuacje), checklisty, tabele, ćwiczenia. Krótkie akapity.
ZAKAZY: żadnych statystyk, procentów, „badania pokazują”, cytatów ekspertów ani liczb, których nie da się sprawdzić; żadnych nazw
firm, sklepów, banków, marek i aplikacji; kwoty w złotówkach tylko jako wyraźnie oznaczony rachunek („Liczby przykładowe – sposób liczenia: …”) i zawsze z miejscem „wpisz swoje”;
żadnych porad medycznych, dietetycznych, prawnych, podatkowych i inwestycyjnych; żadnych obietnic efektów („gwarantuję”).
Przykładowe liczby tylko jako wyraźnie oznaczona ilustracja rachunku."""

MARKUP = """ZNACZNIKI (lekki znacznik, każdy element w osobnej linii, pusta linia między akapitami):
## Podtytuł      ### Mniejszy podtytuł
- punkt listy     1. punkt numerowany     [ ] punkt do odhaczenia
> Przykład: tekst ramki   (rodzaje ramek: Przykład, Wskazówka, Uwaga, Ważne, Zadanie; kolejne linie tej samej ramki też zaczynają się od „> ”, np. „> - punkt”)
| Kolumna | Kolumna |   – tabela, pierwszy wiersz to nagłówek, kolejne wiersze to dane; komórka z samą kropką „.” = puste pole do wpisania
___ 4            – 4 linie do pisania odręcznego
P: pytanie?      – pytanie FAQ; w NASTĘPNEJ linii odpowiedź (bez pustej linii pomiędzy)
::: nowa-strona  – nowa strona (tylko w rozdziale z szablonami)
**pogrubienie**  *kursywa*
NIE używaj nagłówka „# ” (tytuł rozdziału dodaje skład), HTML, emoji ani bloków kodu."""


def outline(c, brand):
    r = ask(f"""Jesteś redaktorem naczelnym marki „Złote Studio”. Zaplanuj płatny poradnik PDF (format A5, ok. 60–70 stron, ok. 11 000 słów)
na temat: „{c['seed']}” (roboczy tytuł: „{c['title']}”, kategoria: {c['category']}).
Co ludzie wpisują w Google: {", ".join(c.get("examples", [])) or "brak danych"}.
Obecne poradniki marki (nie dubluj ich treści): {"; ".join(e["title"] for e in brand["ebooks"])}.
{f'Ten poradnik uzupełnia obecny „{next((e["title"] for e in brand["ebooks"] if e["id"] == c.get("parent")), "")}” – ten sam czytelnik i styl; ma być naturalnym „następnym krokiem” po nim, bez powtarzania jego treści.' if c.get("parent") else ""}
{STYLE}

Zwróć:
- "title": ostateczny tytuł (do 45 znaków), "subtitle": podtytuł na okładkę (do 120 znaków, konkret: co dostaje czytelnik),
- "cover_footer": 3 krótkie słowa na pasek okładki (np. PLANY, LISTY, SZABLONY),
- "audience": dla kogo (jedno zdanie), "promise": główna obietnica (jedno zdanie, bez gwarancji),
- "chapters": 13–16 rozdziałów. Pierwszy to „Wstęp: …”, przedostatni „Pytania i odpowiedzi”, ostatni „Szablony do wypełnienia”.
  Każdy: "title" (do 50 znaków), "goal" (co czytelnik umie po rozdziale), "points" (4–7 konkretnych zagadnień),
  "elements" (np. tabela, checklista, ramka Przykład, zadanie, linie do pisania),
  "examples" (2–3 konkretne sytuacje z życia do pokazania: kto, w jakiej sytuacji, co robi – różne osoby i zawody),
  "tool" (jedno narzędzie, które czytelnik dostaje w tym rozdziale: np. tabela do wypełnienia, checklista, plan tygodnia).
Plan ma prowadzić od zrozumienia problemu, przez przygotowanie i konkretne działania, do utrzymania efektów. Żadne dwa rozdziały
nie mogą omawiać tego samego.""",
            {"type": "OBJECT", "properties": {
                "title": S_STR, "subtitle": S_STR, "cover_footer": S_LIST, "audience": S_STR, "promise": S_STR,
                "chapters": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                    "title": S_STR, "goal": S_STR, "points": S_LIST, "elements": S_LIST, "examples": S_LIST, "tool": S_STR},
                    "required": ["title", "goal", "points", "elements"]}}},
                "required": ["title", "subtitle", "cover_footer", "audience", "promise", "chapters"]}, temperature=0.6)
    if not r or not 10 <= len(r.get("chapters", [])) <= 18:
        return None
    return outline_review(r, c) or r



def _plan_ok(p):
    ch = (p or {}).get("chapters") or []
    return (10 <= len(ch) <= 18 and ch[0]["title"].lower().startswith("wstęp") and ch[-1]["title"].lower().startswith("szablony")
            and all(x.get("title") and x.get("points") for x in ch))


def outline_review(plan, c):
    """Druga redakcja planu: dziury, powtórzenia, kolejność, wartość za te pieniądze."""
    r = ask(f"""Jesteś wydawcą, który decyduje, czy ten plan płatnego poradnika („{c['seed']}”) jest wart ceny 35–45 zł.
Plan (JSON): {json.dumps(plan, ensure_ascii=False)[:12000]}

Sprawdź: czy czegoś ważnego dla czytelnika brakuje; czy rozdziały się nie powtarzają; czy kolejność jest logiczna (od problemu do
działania i utrzymania efektów); czy każdy rozdział daje konkretne narzędzie i sytuacje z życia; czy tytuły są konkretne i zachęcające.
{STYLE}
Zwróć poprawiony plan w tym samym formacie (pierwszy rozdział „Wstęp: …”, przedostatni „Pytania i odpowiedzi”, ostatni
„Szablony do wypełnienia”) oraz "changes" – krótka lista wprowadzonych zmian.""",
            {"type": "OBJECT", "properties": {
                "title": S_STR, "subtitle": S_STR, "cover_footer": S_LIST, "audience": S_STR, "promise": S_STR, "changes": S_LIST,
                "chapters": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                    "title": S_STR, "goal": S_STR, "points": S_LIST, "elements": S_LIST, "examples": S_LIST, "tool": S_STR},
                    "required": ["title", "goal", "points", "elements"]}}},
                "required": ["title", "subtitle", "cover_footer", "audience", "promise", "chapters"]}, temperature=0.4)
    if not _plan_ok(r):
        return None
    print(f"Wydawca: redakcja planu – {'; '.join(r.get('changes', []))[:300]}")
    return r


_WZOR = None


def wzor():
    """Fragmenty ręcznie dopracowanych poradników jako wzorzec poziomu (odszyfrowane w pamięci, sekret BOOKS_KEY)."""
    global _WZOR
    if _WZOR is None:
        best = []
        try:
            import content
            for eid in ("rozmowa", "gotowanie"):
                for ch in content.book_chunks(eid):
                    rich = sum(ch.count(x) for x in ("\n> ", "\n|", "\n- ", "\n[ ]", "\n1. ", "\n## "))
                    best.append((rich, eid, ch))
        except Exception as e:
            print("Wydawca: wzorzec niedostępny:", e)
        picked, seen = [], set()
        for rich, eid, ch in sorted(best, key=lambda x: -x[0]):
            if eid not in seen:
                picked.append(ch)
                seen.add(eid)
        _WZOR = "\n\n[…]\n\n".join(x[:4500] for x in picked)
        print(f"Wydawca: wzorzec jakości – {len(picked)} fragmenty")
    return _WZOR


def clean(text):
    t = re.sub(r"^```\w*|```$", "", text.strip(), flags=re.M)
    t = re.sub(r"^#\s+.*$", "", t, flags=re.M)             # tytuł rozdziału dodaje skład
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def scrub(text):
    """Ostatnia deska ratunku: usuwa zdania z zakazanymi sformułowaniami (gdy poprawki modelu nie pomogły)."""
    out = []
    for ln in text.split("\n"):
        if BANNED.search(ln):
            parts = [x for x in re.split(r"(?<=[.!?])\s+", ln) if not BANNED.search(x)]
            ln = " ".join(parts)
            if not ln.strip() or ln.strip() in (">", "-", "1."):
                continue
        out.append(ln)
    return "\n".join(out)


def check(text, final=False):
    """Twarde zasady (bez modelu): długość, zakazane sformułowania, poprawne tabele."""
    probs = []
    n = len(re.findall(r"\w+", text))
    if n < (MIN_WORDS if not final else 120):
        probs.append(f"za krótki ({n} słów)")
    for m in BANNED.finditer(text):
        probs.append(f"zakazane: „{m.group(0)}”")
    rows = [ln for ln in text.split("\n") if ln.strip().startswith("|")]
    if rows and any(ln.strip().count("|") < 3 for ln in rows):
        probs.append("tabela z jedną kolumną")
    return sorted(set(probs))[:8]


def write_chapter(plan, k, c, prev_titles, fix=None, prev=None, done=None):
    ch = plan["chapters"][k]
    sample = wzor()
    model = (f"\nWZORZEC POZIOMU – fragmenty innych poradników marki (NIE kopiuj treści ani tematu; naśladuj gęstość konkretu, "
             f"długość akapitów, ramki, tabele i ton):\n<<<\n{sample}\n>>>\n") if sample else ""
    ctx = ("\nCo już jest w poprzednich rozdziałach (nie powtarzaj, możesz odesłać: „wróć do rozdziału N”):\n" + "\n".join(done[-14:])) if done else ""
    special = ""
    if k == 0:
        special = "To wstęp: pokaż problem czytelnika, co znajdzie w środku (lista), jak korzystać z poradnika. Bez obietnic efektów."
    elif ch["title"].lower().startswith("pytania i odpowiedzi"):
        special = "To FAQ: 8–10 pytań w formacie „P: pytanie?” i odpowiedź w następnej linii (2–4 zdania)."
    elif ch["title"].lower().startswith("szablony"):
        special = ("To szablony do wydruku: 4–5 szablonów („## Szablon 1: nazwa”), każdy jako tabela z pustymi polami „.” (5–8 wierszy) "
                   "lub linie „___ N”; między szablonami „::: nowa-strona”. Na końcu „## Na koniec” – 1 akapit podsumowania.")
    fixing = (f"\nPOPRZEDNIA WERSJA miała problemy – popraw je i napisz rozdział od nowa:\n- " + "\n- ".join(fix)
              + f"\nPoprzednia wersja (do poprawy):\n{prev[:6000]}") if fix else ""
    r = ask(f"""Piszesz rozdział {k + 1} z {len(plan['chapters'])} płatnego poradnika PDF „{plan['title']}” (marka Złote Studio).
Dla kogo: {plan['audience']}. Obietnica poradnika: {plan['promise']}.
Spis treści: {" | ".join(f"{i + 1}. {x['title']}" for i, x in enumerate(plan['chapters']))}.
Wcześniejsze rozdziały już omówiły: {", ".join(prev_titles) or "nic – to początek"} (nie powtarzaj ich treści).

ROZDZIAŁ: „{ch['title']}”. Cel: {ch['goal']}.
Zagadnienia: {"; ".join(ch['points'])}. Elementy do użycia: {", ".join(ch['elements'])}.
Sytuacje z życia do pokazania: {"; ".join(ch.get('examples') or []) or "wymyśl 2 różne, konkretne"}.
Narzędzie dla czytelnika w tym rozdziale: {ch.get('tool') or "tabela lub checklista do wypełnienia"}.{ctx}
{special}
JAK PISAĆ, ŻEBY BYŁO WARTE ZAPŁATY: każdy podrozdział kończy się czymś do zrobienia (krok, lista, tabela, zadanie); zamiast „warto
zaplanować” pokaż JAK – krok po kroku, z przykładem osoby; podawaj gotowe zdania, wzory i przykładowe wpisy; tłumacz „dlaczego”
jednym zdaniem; porady praktyczne muszą być bezpieczne i prawdziwe (np. przechowywanie jedzenia, terminy, BHP – w razie wątpliwości
ostrożniej); nie lej wody, nie powtarzaj wstępu w każdym rozdziale, nie kończ morałem.{model}
Długość: 700–1000 słów (rozdział z szablonami może być krótszy). Pisz pełnymi zdaniami, z konkretnymi przykładami.
{STYLE}
{MARKUP}
Zwróć JSON z polem "text" – treść rozdziału w znacznikach (bez tytułu rozdziału).{fixing}""",
            {"type": "OBJECT", "properties": {"text": S_STR}, "required": ["text"]}, temperature=0.75)
    return clean(r["text"]) if r and r.get("text") else None


def review(plan, k, text):
    r = ask(f"""Jesteś surowym korektorem płatnego poradnika PDF „{plan['title']}”. Oceń rozdział „{plan['chapters'][k]['title']}”.
Sprawdź jak wydawca przed drukiem:
1. Prawdziwość i bezpieczeństwo: czy porada praktyczna może komuś zaszkodzić albo jest nieprawdziwa (np. jak długo trzymać jedzenie,
   co wolno w pracy, terminy, pieniądze)? Zmyślone fakty, statystyki, liczby, cytaty?
2. Zakazy marki: nazwy firm i marek; porady medyczne, prawne, podatkowe, inwestycyjne; obietnice efektów.
3. Wartość: czy każdy podrozdział daje coś do zrobienia (krok, lista, tabela, gotowe zdania)? Czy przykłady są konkretne (osoba, sytuacja)?
   Ogólniki typu „warto zadbać” bez pokazania jak = problem.
4. Spójność: odwołania do innych rozdziałów zgodne ze spisem treści; brak powtórzeń z poprzednimi rozdziałami.
5. Język: poprawna polszczyzna, formy żeńskie i męskie, krótkie akapity, bez lania wody.
6. Znaczniki: ramki „> Przykład:”, tabele z „|” (co najmniej 2 kolumny), FAQ „P:”.
Spis treści: {" | ".join(f"{i + 1}. {x['title']}" for i, x in enumerate(plan['chapters']))}.
Rozdział:
{text[:14000]}

Zwróć "score" (1–10; 8 = gotowe do sprzedaży) i "problems" – lista konkretnych problemów do poprawy (z cytatem fragmentu),
pusta, jeśli rozdział jest dobry.""",
            {"type": "OBJECT", "properties": {"score": S_INT, "problems": S_LIST}, "required": ["score", "problems"]}, temperature=0.2)
    return r or {"score": 7, "problems": []}


def write_book(plan, c, state=None, limit=None):
    """Pisze rozdziały od miejsca zapisanego w state. Zwraca (tekst albo None, raport, state) – None, gdy poradnik jeszcze
    niedokończony (limit modelu albo dzienny przydział rozdziałów); state pozwala dokończyć go w kolejnym przebiegu."""
    state = state or {"chapters": [], "report": [], "done": []}
    chapters, report, done = state["chapters"], state["report"], state["done"]
    written = 0
    for k, ch in enumerate(plan["chapters"]):
        if k < len(chapters):
            continue
        if limit is not None and written >= limit:
            return None, report, state
        final = ch["title"].lower().startswith(("szablony", "pytania i odpowiedzi"))
        text = write_chapter(plan, k, c, [x["title"] for x in plan["chapters"][:k]], done=done)
        tries = 0
        while True:
            if not text:
                return None, report, state
            hard = check(text, final)
            rv = review(plan, k, text)
            problems = hard + rv.get("problems", [])[:6]
            if (rv.get("score", 0) >= GOOD and not hard) or tries >= 2:
                break
            tries += 1
            print(f"Wydawca: rozdział {k + 1} – poprawka {tries} ({rv.get('score')}/10): {'; '.join(problems)[:200]}")
            text = write_chapter(plan, k, c, [x["title"] for x in plan["chapters"][:k]], fix=problems, prev=text, done=done) or text
        text = scrub(text)
        report.append({"chapter": ch["title"], "score": rv.get("score"), "fixes": tries, "left": problems if tries >= 2 else []})
        chapters.append(f"# {ch['title']}\n\n{text}\n")
        heads = [h[3:].strip() for h in text.split("\n") if h.startswith("## ")]
        done.append(f"{k + 1}. {ch['title']}: " + ("; ".join(heads)[:220] or ch.get("goal", "")))
        written += 1
        print(f"Wydawca: rozdział {k + 1}/{len(plan['chapters'])} gotowy ({rv.get('score')}/10, poprawki: {tries})")
    body = redakcja(plan, "\n".join(chapters), report)
    note = {"pieniądze": "Poradnik ma charakter edukacyjny i nie stanowi porady finansowej, prawnej ani podatkowej.",
            "praca": "Poradnik ma charakter edukacyjny i nie stanowi porady prawnej.",
            }.get(c["category"], "Poradnik ma charakter edukacyjny.")
    return body + f"\n*Złote Studio*\n\n{note} Przykłady są ilustracjami – dostosuj je do swojej sytuacji.\n", report, state


EDITS = {"type": "OBJECT", "properties": {"edits": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "find": S_STR, "replace": S_STR, "why": S_STR}, "required": ["find", "replace"]}}}, "required": ["edits"]}


def redakcja(plan, text, report):
    """Redakcja całej książki naraz (jak ostatnie czytanie przed drukiem): bezpieczeństwo porad, spójność, powtórzenia."""
    passes = [
        ("bezpieczeństwo i prawdziwość", "porady, które mogą zaszkodzić albo są nieprawdziwe (jedzenie, zdrowie, praca, pieniądze, terminy), "
         "sprzeczności między rozdziałami (np. inna liczba dni, inna kolejność kroków), zmyślone fakty, nazwy firm i marek"),
        ("spójność i język", "błędne odwołania do numerów rozdziałów (sprawdź ze spisem treści), te same akapity lub rady powtórzone "
         "w kilku rozdziałach, błędy językowe i literówki, brak form żeńskich lub męskich, zdania-ogólniki bez treści"),
    ]
    toc = " | ".join(f"{i + 1}. {x['title']}" for i, x in enumerate(plan["chapters"]))
    applied = 0
    for name, what in passes:
        r = ask(f"""Jesteś redaktorem prowadzącym płatnego poradnika „{plan['title']}”. To ostatnie czytanie całości przed sprzedażą.
Szukaj: {what}.
Spis treści: {toc}.
Zwróć "edits": lista poprawek (maks. 25). "find" = DOKŁADNY fragment z tekstu (skopiowany znak w znak, 1–3 zdania, unikalny),
"replace" = poprawiony fragment w tych samych znacznikach (może być pusty, gdy fragment trzeba usunąć), "why" = krótko dlaczego.
Nie poprawiaj stylu dla samej zmiany – tylko realne problemy.
{STYLE}
TEKST:
{text[:400000]}""", EDITS, temperature=0.2)
        n = 0
        for e in (r or {}).get("edits", [])[:25]:
            f, rp = e.get("find", ""), e.get("replace", "")
            if len(f) >= 15 and text.count(f) == 1 and not f.lstrip().startswith("# ") and not BANNED.search(rp) and "\n# " not in rp:
                text = text.replace(f, rp)
                n += 1
        applied += n
        print(f"Wydawca: redakcja całości ({name}) – {n} poprawek")
    report.append({"chapter": "Redakcja całości", "score": None, "fixes": applied, "left": []})
    return text


def descriptions(plan, c, price):
    return ask(f"""Przygotuj materiały sprzedażowe dla poradnika PDF „{plan['title']}” ({price} zł) marki Złote Studio.
Dla kogo: {plan['audience']}. Obietnica: {plan['promise']}. Spis treści: {" | ".join(x['title'] for x in plan['chapters'])}.
{STYLE}
Zwróć: "short" – krótki opis do sklepu (2 zdania), "long" – długi opis (akapit o problemie, potem „W środku znajdziesz:” i 8–12 punktów
zaczynających się od „- ”, potem „Dla kogo:” i jedno zdanie), "hashtags" – 8 hashtagów (z #, małe litery, polskie słowa),
"keywords" – 14 haseł, które ludzie wpisują w Google, "pin_title" (do 90 znaków), "pin_description" (do 450 znaków),
"tips" – 5 krótkich porad z poradnika do postów: "hook" (do 45 znaków), "points" (dokładnie 3, do 45 znaków), "insight" (1 zdanie),
"checklist" – darmowa checklista: "title" (do 45 znaków), "items" (10 punktów do odhaczenia).""",
               {"type": "OBJECT", "properties": {
                   "short": S_STR, "long": S_STR, "hashtags": S_LIST, "keywords": S_LIST, "pin_title": S_STR, "pin_description": S_STR,
                   "tips": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {"hook": S_STR, "points": S_LIST, "insight": S_STR},
                                                       "required": ["hook", "points", "insight"]}},
                   "checklist": {"type": "OBJECT", "properties": {"title": S_STR, "items": S_LIST}, "required": ["title", "items"]}},
                   "required": ["short", "long", "hashtags", "keywords", "pin_title", "pin_description", "tips", "checklist"]}, temperature=0.6)


# ------------------------------------------------------------------ 5. skład: okładka, PDF, karta propozycji

PALETTES = {  # tło, tytuł, akcent, podtytuł
    "pieniądze": ("#f3ead6", "#113d34", "#c9a24a", "#3e4f48"),
    "praca": ("#eef1f6", "#16324f", "#e2622d", "#3d4a5c"),
    "dom": ("#f6ecd9", "#5a2d1a", "#d1492b", "#5b4a40"),
    "rozwój": ("#f1eef8", "#2f2357", "#6a55b5", "#4a4560"),
}
ART = {
    "pieniądze": """<rect x="0" y="300" width="560" height="40" fill="#0001"/>
<g transform="translate(110,120)"><rect x="0" y="40" width="230" height="140" rx="16" fill="{ink}"/><rect x="0" y="60" width="230" height="22" fill="{acc}" opacity=".85"/>
<circle cx="190" cy="140" r="16" fill="#fff" opacity=".85"/></g>
<g transform="translate(360,150)" fill="{acc}"><ellipse cx="50" cy="150" rx="50" ry="14"/><rect x="0" y="120" width="100" height="30"/><ellipse cx="50" cy="120" rx="50" ry="14" fill="#e8c977"/>
<rect x="0" y="80" width="100" height="40" fill="{acc}"/><ellipse cx="50" cy="80" rx="50" ry="14" fill="#e8c977"/></g>
<g transform="translate(60,40)"><rect width="110" height="80" rx="10" fill="#fff" stroke="#0002" stroke-width="3"/><path d="M18 62 L42 40 L62 52 L92 22" stroke="{acc}" stroke-width="7" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g>""",
    "praca": """<rect x="0" y="300" width="560" height="40" fill="#0001"/>
<g transform="translate(140,120)"><rect x="70" y="0" width="100" height="40" rx="14" fill="none" stroke="{ink}" stroke-width="14"/>
<rect x="0" y="30" width="240" height="150" rx="20" fill="{ink}"/><rect x="0" y="90" width="240" height="14" fill="{acc}"/><rect x="104" y="82" width="32" height="30" rx="6" fill="#fff"/></g>
<g transform="translate(400,50)"><rect width="120" height="76" rx="18" fill="{acc}"/><path d="M28 76 L20 104 L58 76 Z" fill="{acc}"/>
<path d="M34 40 l18 18 l36 -36" stroke="#fff" stroke-width="11" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g>""",
    "dom": """<rect x="0" y="300" width="560" height="40" fill="#0001"/>
<g transform="translate(150,90)"><path d="M0 100 L130 0 L260 100 Z" fill="{acc}"/><rect x="25" y="95" width="210" height="140" fill="{ink}"/>
<rect x="105" y="160" width="50" height="75" rx="6" fill="#fff" opacity=".9"/><rect x="50" y="125" width="40" height="34" rx="4" fill="#fff" opacity=".7"/><rect x="170" y="125" width="40" height="34" rx="4" fill="#fff" opacity=".7"/></g>
<g transform="translate(430,140) rotate(8)"><rect width="100" height="136" rx="8" fill="#fffaf0" stroke="#0002" stroke-width="3"/>
<g fill="none" stroke="{ink}" stroke-width="3"><rect x="14" y="24" width="11" height="11" rx="2"/><rect x="14" y="54" width="11" height="11" rx="2"/><rect x="14" y="84" width="11" height="11" rx="2"/></g>
<path d="M16 29 l4 4 l8 -9 M16 59 l4 4 l8 -9" stroke="{acc}" stroke-width="3.5" fill="none" stroke-linecap="round"/>
<g fill="#0002"><rect x="34" y="26" width="50" height="7" rx="3.5"/><rect x="34" y="56" width="44" height="7" rx="3.5"/><rect x="34" y="86" width="52" height="7" rx="3.5"/></g></g>""",
    "rozwój": """<rect x="0" y="300" width="560" height="40" fill="#0001"/>
<g transform="translate(120,110)"><path d="M0 20 Q80 0 160 20 L160 200 Q80 180 0 200 Z" fill="{ink}"/><path d="M160 20 Q240 0 320 20 L320 200 Q240 180 160 200 Z" fill="{acc}"/>
<g stroke="#fff" stroke-width="6" opacity=".6" stroke-linecap="round"><path d="M30 60 H130 M30 90 H130 M30 120 H110 M190 60 H290 M190 90 H290 M190 120 H270"/></g></g>
<g transform="translate(430,40)"><circle cx="40" cy="40" r="38" fill="#f0b84a"/><path d="M40 16 v24 l16 10" stroke="{ink}" stroke-width="7" fill="none" stroke-linecap="round"/></g>""",
}


def _node_shot(html_path, png, w=559, h=794, scale=2.2):
    js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();"
          f"const p=await b.newPage({{viewport:{{width:{w},height:{h}}},deviceScaleFactor:{scale}}});"
          f"await p.goto('file://{html_path}');await p.evaluate(()=>document.fonts.ready);await p.screenshot({{path:'{png}'}});await b.close()}})();")
    subprocess.run(["node", "-e", js], check=True, cwd=ROOT)


def cover_html(plan, category):
    import base64
    bg, ink, acc, sub = PALETTES.get(category, PALETTES["rozwój"])
    f = lambda n: base64.b64encode(open(os.path.join(ROOT, "assets", "fonts", n), "rb").read()).decode()
    ff = (f"@font-face{{font-family:F;src:url(data:font/woff2;base64,{f('fraunces-latin-900-normal.woff2')})}}"
          f"@font-face{{font-family:F;src:url(data:font/woff2;base64,{f('fraunces-latin-ext-900-normal.woff2')});unicode-range:U+0100-024F}}"
          f"@font-face{{font-family:I;font-weight:700;src:url(data:font/woff2;base64,{f('inter-latin-700-normal.woff2')})}}"
          f"@font-face{{font-family:I;font-weight:700;src:url(data:font/woff2;base64,{f('inter-latin-ext-700-normal.woff2')});unicode-range:U+0100-024F}}"
          f"@font-face{{font-family:S;src:url(data:font/woff2;base64,{f('source-serif-4-latin-400-normal.woff2')})}}"
          f"@font-face{{font-family:S;src:url(data:font/woff2;base64,{f('source-serif-4-latin-ext-400-normal.woff2')});unicode-range:U+0100-024F}}")
    title = html.escape(plan["title"])
    size = 35 if len(title) <= 34 else 30
    foot = "<i></i>".join(html.escape(x.upper()) for x in plan.get("cover_footer", [])[:3])
    art = ART.get(category, ART["rozwój"]).format(ink=ink, acc=acc)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{ff}
@page{{size:148mm 210mm;margin:0}}html,body{{margin:0;width:148mm;height:210mm;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.c{{position:relative;width:148mm;height:210mm;background:{bg};overflow:hidden}}
.k{{position:absolute;left:12mm;top:12mm;font-family:I;font-weight:700;font-size:7.6pt;letter-spacing:2.2pt;color:{acc}}}
.bar{{position:absolute;left:12mm;top:19mm;width:13mm;height:1.6mm;border-radius:1mm;background:{acc}}}
.t{{position:absolute;left:12mm;right:12mm;top:25mm}}h1{{margin:0;font-family:F;font-weight:900;font-size:{size}pt;line-height:1.02;color:{ink};letter-spacing:-.3pt}}
.s{{margin-top:6mm;margin-right:4mm;font-family:S;font-size:12.5pt;line-height:1.35;color:{sub}}}
.art{{position:absolute;left:0;right:0;bottom:16mm;height:86mm}}
.f{{position:absolute;left:0;right:0;bottom:0;height:16mm;background:{ink};display:flex;align-items:center;padding-left:12mm;font-family:I;font-weight:700;font-size:7pt;letter-spacing:1.8pt;color:#fff}}
.f i{{display:inline-block;width:1.4mm;height:1.4mm;border-radius:50%;background:{acc};margin:0 4mm}}
</style></head><body><div class="c"><div class="k">PORADNIK PRAKTYCZNY</div><div class="bar"></div>
<div class="t"><h1>{title}</h1><div class="s">{html.escape(plan["subtitle"])}</div></div>
<svg class="art" viewBox="0 0 560 333" preserveAspectRatio="xMidYMax meet">{art}</svg><div class="f">{foot}</div></div></body></html>""", acc, ink


def card_html(p):
    """Karta propozycji (A4): dlaczego ten temat, liczby z researchu, cena, opisy i co sprawdzić przed publikacją."""
    e = html.escape
    alt = "".join(f"<tr><td>{e(a['title'] or a['seed'])}</td><td>{e(a['seed'])}</td><td>{a['n']}/{a['intent']}</td><td>{a.get('pay', '–')}</td>"
                  f"<td>{a.get('score', '–')}</td></tr>" for a in p["alternatives"][:6])
    ch = "".join(f"<li>{e(x['chapter'])} <small>({str(x['score']) + '/10, poprawki' if x['score'] is not None else 'poprawek w tekście'}: {x['fixes']}{'; do sprawdzenia: ' + e('; '.join(x['left'])[:160]) if x['left'] else ''})</small></li>"
                 for x in p["quality"])
    tips = "".join(f"<li><b>{e(t['hook'])}</b>: {e(' · '.join(t['points']))}</li>" for t in p["desc"].get("tips", []))
    return f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><style>
@page{{size:A4;margin:16mm}}body{{font-family:Arial,sans-serif;font-size:10.5pt;color:#1d1d1d;line-height:1.45}}
h1{{color:#113d34;margin:0 0 4px}}h2{{color:#113d34;border-bottom:2px solid #e6c36a;padding-bottom:3px;margin-top:20px}}
table{{border-collapse:collapse;width:100%;font-size:9pt}}td,th{{border-bottom:1px solid #ddd;padding:4px;text-align:left}}th{{background:#113d34;color:#fff}}
.box{{background:#f6f3ec;border-radius:8px;padding:10px 14px}}small{{color:#666}}pre{{white-space:pre-wrap;font-family:Arial;font-size:10pt}}</style></head><body>
<p style="color:#c9a24a;font-weight:bold;letter-spacing:2px;font-size:9pt">ZŁOTE STUDIO · WYDAWCA · PROPOZYCJA {e(p['date'])}</p>
<h1>{e(p['title'])}</h1><p>{e(p['subtitle'])}</p>
<div class="box"><b>Proponowana cena: {p['price']} zł</b> – {e(p['price_why'])}<br><b>Kategoria:</b> {e(p['category'])} · <b>Stron:</b> {p['pages']}
· <b>Dla kogo:</b> {e(p['audience'])}</div>
<h2>Dlaczego ten temat</h2><p>{e(p['why'])}</p>
<p>Hasło: „{e(p['seed'])}” · podpowiedzi wyszukiwarki: {p['n']} (w tym „chcę gotowego planu”: {p['intent']}) · ocena analityka: zapłacą {p['pay']}/10,
pasuje do marki {p['fit']}/10, ponadczasowość {p['evergreen']}/10, nasycenie darmowymi treściami {p['saturation']}/10 · wynik {p['score']}</p>
<p><small>Przykładowe podpowiedzi: {e(', '.join(p['examples']))}</small></p>
{f"<p><b>Uzupełnia poradnik:</b> „{e(p['parent_title'])}” · bliskość do obecnych poradników {p.get('near')}/10 · źródło tematu: {e(p.get('src', ''))}</p>" if p.get('parent_title') else ""}
<h2>Co mówią inne boty</h2><p><small>Siła poradników w naszych danych (posty, Google, Pinterest, druki, biuro haseł; 1,0 = przeciętnie) – nowy temat dostaje premię, gdy uzupełnia poradnik, który już ciągnie ruch.</small></p>
<ul>{"".join(f"<li><small>{e(n)}</small></li>" for n in p.get("signals", [])) or "<li><small>Jeszcze za mało danych – decydował popyt z wyszukiwarki i ocena analityka.</small></li>"}</ul>
<h2>Inne mocne tematy (na następne razy)</h2><table><tr><th>Tytuł</th><th>Hasło</th><th>Podpowiedzi / intencja</th><th>Zapłacą</th><th>Wynik</th></tr>{alt}</table>
<h2>Krótki opis do sklepu</h2><p>{e(p['desc'].get('short', ''))}</p>
<h2>Długi opis do sklepu</h2><pre>{e(p['desc'].get('long', ''))}</pre>
<p><b>Hashtagi:</b> {e(' '.join(p['desc'].get('hashtags', [])))}</p>
<p><b>Słowa kluczowe:</b> {e(', '.join(p['desc'].get('keywords', [])))}</p>
<h2>Porady do postów</h2><ul>{tips}</ul>
<h2>Jakość rozdziałów (ocena korektora)</h2><ul>{ch}</ul>
<h2>Zanim wystawisz w sklepie</h2><ol><li>Przeczytaj cały poradnik – tekst napisał model językowy i sprawdził drugi model, ale ostatnie słowo należy do Ciebie.</li>
<li>Sprawdź fakty, przykłady i rozdziały oznaczone „do sprawdzenia”. Popraw lub usuń wszystko, czego nie jesteś pewna.</li>
<li>Wystaw w sklepie z ceną i opisem, a link podeślij Claude'owi – podłączy poradnik do całego automatu (jak „Tanie gotowanie”).</li></ol>
</body></html>"""


def _pdf(html_path, out):
    js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage();"
          f"await p.goto('file://{html_path}');await p.pdf({{path:'{out}',format:'A4',printBackground:true}});await b.close()}})();")
    subprocess.run(["node", "-e", js], check=True, cwd=ROOT)


def protect(src, dst, password):
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter(clone_from=PdfReader(src))
    w.encrypt(user_password=password, owner_password=None, algorithm="AES-256")
    with open(dst, "wb") as f:
        w.write(f)


def seal_source(text, slug):
    """Tekst poradnika do repozytorium tylko zaszyfrowany kluczem publicznym (odczyta go automat z BOOKS_KEY)."""
    folder = os.path.join(DATA, "books", "propozycje")
    os.makedirs(folder, exist_ok=True)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        src, key = os.path.join(tmp, "t"), os.path.join(tmp, "k")
        open(src, "w", encoding="utf-8").write(text)
        subprocess.run(["openssl", "rand", "-hex", "-out", key, "32"], check=True)
        subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-in", src, "-out", os.path.join(folder, slug + ".enc"),
                        "-pass", "file:" + key], check=True)
        subprocess.run(["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", os.path.join(DATA, "books", "public.pem"), "-in", key,
                        "-out", os.path.join(folder, slug + ".key"), "-pkeyopt", "rsa_padding_mode:oaep"], check=True)


# ------------------------------------------------------------------ całość

def _draft_paths():
    folder = os.path.join(DATA, "books", "propozycje")
    return os.path.join(folder, DRAFT + ".enc"), os.path.join(folder, DRAFT + ".key")


def load_draft():
    """Odszyfrowany szkic (plan, temat i gotowe rozdziały) – potrzebny sekret BOOKS_KEY."""
    enc, key = _draft_paths()
    if not (os.environ.get("BOOKS_KEY") and os.path.exists(enc) and os.path.exists(key)):
        return None
    import content
    try:
        return json.loads(content._open_wrapped(enc, key))
    except Exception as e:
        print("Wydawca: nie udało się odczytać szkicu:", e)
        return None


def drop_draft(store):
    for p in _draft_paths():
        if os.path.exists(p):
            os.remove(p)
    store.pop("draft", None)


def due(store, today):
    if store.get("draft"):
        return True  # niedokończony poradnik – piszemy dalej codziennie
    last = store.get("last")
    return not last or (today - dt.date.fromisoformat(last)).days >= EVERY_DAYS


def run(brand, today, force=False, suggest=None):
    store = load(STORE, {"proposals": [], "log": []})
    if not (force or due(store, today)):
        print(f"Wydawca: następna propozycja {dt.date.fromisoformat(store['last']) + dt.timedelta(days=EVERY_DAYS)}")
        return None
    if not os.environ.get("GEMINI_API_KEY"):
        print("Wydawca: brak GEMINI_API_KEY – pomijam")
        return None

    def log(msg):
        print("Wydawca:", msg)
        store["log"] = (store.get("log", []) + [{"date": today.isoformat(), "msg": msg}])[-30:]

    draft = load_draft() if store.get("draft") else None
    if store.get("draft") and not draft:
        log("szkic niedostępny (brak BOOKS_KEY albo uszkodzony) – zaczynam nowy temat")
        drop_draft(store)
    if draft:
        sig, ranked, best, plan, state = draft["sig"], draft["ranked"], draft["best"], draft["plan"], draft["state"]
        print(f"Wydawca: dokańczam „{plan['title']}” – gotowe {len(state['chapters'])}/{len(plan['chapters'])} rozdziałów")
    else:
        sig = signals(brand)
        for n in sig["notes"]:
            print("Wydawca: sygnał –", n)
        cands = research(brand, store, today, suggest, sig)
        ranked = judge(cands, brand, sig)
        if not ranked:
            log("analityk nie wybrał tematu (brak odpowiedzi modelu) – spróbuję jutro")
            save(STORE, store)
            return None
        best, plan = None, None
        for c in ranked[:3]:  # gdy plan się nie uda, bierzemy kolejny temat
            plan = outline(c, brand)
            if plan:
                best = c
                break
        if not plan:
            log("nie udało się ułożyć planu poradnika – spróbuję jutro")
            save(STORE, store)
            return None
        state = None
        print(f"Wydawca: temat „{best['seed']}” → „{plan['title']}” ({len(plan['chapters'])} rozdziałów)")
    limit = CHAPTERS_PER_RUN
    try:  # Mechanik zwalnia Wydawcę, gdy codziennym botom brakuje limitu AI
        import mechanik
        if mechanik.flag("wydawca_rozdzialy"):
            limit = min(limit, int(mechanik.flag("wydawca_rozdzialy")))
            print(f"Wydawca: Mechanik ogranicza dziś pisanie do {limit} rozdziałów (limit AI dla codziennych botów)")
    except Exception as e:
        print("Wydawca: flaga Mechanika:", e)
    text, quality, state = write_book(plan, best, state, limit=limit)
    if not text:
        n, total = len(state["chapters"]), len(plan["chapters"])
        seal_source(json.dumps({"sig": sig, "ranked": ranked[:7], "best": best, "plan": plan, "state": state}, ensure_ascii=False), DRAFT)
        started = (store.get("draft") or {}).get("started", today.isoformat())
        store["draft"] = {"title": plan["title"], "started": started, "done": n, "total": total, "updated": today.isoformat()}
        log(f"„{plan['title']}”: gotowe {n}/{total} rozdziałów – dokończę w kolejnych dniach (darmowy limit modelu)")
        save(STORE, store)
        return None

    slug = slugify(plan["title"]) or "poradnik"
    os.makedirs(OUT, exist_ok=True)
    work = os.path.join(OUT, "_sklad")
    os.makedirs(work, exist_ok=True)
    cov, acc, ink = cover_html(plan, best["category"])
    open(os.path.join(work, slug + "_cover.html"), "w", encoding="utf-8").write(cov)
    _node_shot(os.path.join(work, slug + "_cover.html"), os.path.join(OUT, "okladka.png"))
    src = os.path.join(work, slug + ".txt")
    open(src, "w", encoding="utf-8").write(text)
    cfg = os.path.join(work, slug + ".json")
    json.dump({"id": slug, "title": plan["title"], "accent": acc, "ink": ink}, open(cfg, "w", encoding="utf-8"))
    import sklad
    raw_pdf = os.path.join(work, slug + ".pdf")
    sklad.build(src, cfg, raw_pdf)
    from pypdf import PdfReader
    pages = len(PdfReader(raw_pdf).pages)
    price, price_why = price_for(best, pages)
    desc = descriptions(plan, best, price) or {}

    p = {"date": today.isoformat(), "seed": best["seed"], "slug": slug, "title": plan["title"], "subtitle": plan["subtitle"],
         "audience": plan["audience"], "category": best["category"], "price": price, "price_why": price_why, "pages": pages,
         "why": best["why"], "score": best["score"], "n": best["n"], "intent": best["intent"], "examples": best["examples"],
         "pay": best["pay"], "fit": best["fit"], "evergreen": best["evergreen"], "saturation": best["saturation"],
         "chapters": [x["title"] for x in plan["chapters"]], "quality": quality, "desc": desc,
         "alternatives": [{k: a.get(k) for k in ("seed", "title", "n", "intent", "pay", "score")} for a in ranked[1:7]],
         "near": best.get("near"), "parent": best.get("parent", ""), "src": best.get("src", ""),
         "parent_title": next((e["title"] for e in brand["ebooks"] if e["id"] == best.get("parent")), ""),
         "signals": sig["notes"][:9]}
    card = os.path.join(work, "karta.html")
    open(card, "w", encoding="utf-8").write(card_html(p))
    _pdf(card, os.path.join(work, "karta.pdf"))

    pw = os.environ.get("EBOOK_HASLO", "")
    files = {}
    if pw:
        protect(raw_pdf, os.path.join(OUT, f"{slug}.pdf"), pw)
        protect(os.path.join(work, "karta.pdf"), os.path.join(OUT, "karta-propozycji.pdf"), pw)
        files = {"ebook": f"{slug}.pdf", "karta": "karta-propozycji.pdf", "okladka": "okladka.png"}
    else:
        log("brak sekretu EBOOK_HASLO – PDF-y nie zostały dołączone (repozytorium jest publiczne, plik bez hasła mógłby pobrać każdy)")
    with open(os.path.join(OUT, "opis-do-sklepu.txt"), "w", encoding="utf-8") as f:
        f.write(f"{plan['title']}\n{plan['subtitle']}\n\nCena: {price} zł ({price_why})\n\nKRÓTKI OPIS:\n{desc.get('short', '')}\n\n"
                f"DŁUGI OPIS:\n{desc.get('long', '')}\n\nHASHTAGI: {' '.join(desc.get('hashtags', []))}\n")
    import shutil
    shutil.rmtree(work, ignore_errors=True)
    seal_source(json.dumps({"plan": plan, "text": text, "desc": desc, "proposal": {k: v for k, v in p.items() if k != "desc"}},
                           ensure_ascii=False), f"{today.isoformat()}-{slug}")
    pub = {k: p.get(k) for k in ("date", "seed", "slug", "title", "category", "price", "pages", "score", "n", "intent", "pay", "parent")}
    pub.update(status="propozycja", files=bool(files), run=os.environ.get("RUN_URL", ""))
    store["proposals"] = store.get("proposals", []) + [pub]
    store["last"] = today.isoformat()
    drop_draft(store)
    log(f"propozycja „{plan['title']}” – {price} zł, {pages} stron")
    save(STORE, store)
    issue(p, files)
    return p


def issue(p, files):
    """Treść zgłoszenia na GitHubie (publiczna – bez treści poradnika)."""
    run_url = os.environ.get("RUN_URL", "")
    d = p["desc"]
    dl = (f"**Pliki do pobrania:** wejdź w [to uruchomienie automatu]({run_url}), przewiń na dół do sekcji **Artifacts** i kliknij "
          f"**propozycja-ebooka**. W paczce: poradnik PDF, karta propozycji (research, opisy, jakość rozdziałów), okładka PNG i opis do sklepu. "
          f"PDF-y otwierasz hasłem z sekretu `EBOOK_HASLO`. Paczka jest dostępna przez 90 dni."
          if files else "**Pliki PDF nie zostały dołączone** – dodaj w GitHubie sekret `EBOOK_HASLO` (Settings → Secrets and variables → Actions), "
          "a następna propozycja przyjdzie z plikami.")
    sc = [q["score"] for q in p.get("quality", []) if q.get("score") is not None]
    weak = [q["chapter"] for q in p.get("quality", []) if q.get("left")]
    avg = round(sum(sc) / len(sc), 1) if sc else None
    verdict = (f"**Ocena korektora:** średnio {avg}/10. " + ("Wszystkie rozdziały przeszły kontrolę – przeczytaj całość przed sprzedażą."
               if not weak else f"Do sprawdzenia w pierwszej kolejności: {', '.join(weak[:6])} (szczegóły w karcie propozycji).")) if avg else ""
    body = (f"## 📚 {p['title']}\n{p['subtitle']}\n\n{verdict}\n\n"
            f"**Cena:** {p['price']} zł – {p['price_why']}\n**Kategoria:** {p['category']} · **Stron:** {p['pages']} · **Dla kogo:** {p['audience']}\n\n"
            f"### Dlaczego ten temat\n{p['why']}\n\n"
            + (f"**Uzupełnia poradnik:** „{p['parent_title']}” (bliskość {p.get('near')}/10) – możesz go polecać razem z nim.\n\n" if p.get("parent_title") else "")
            + f"Hasło „{p['seed']}”: {p['n']} podpowiedzi w wyszukiwarce (w tym {p['intent']} typu „plan / lista / pdf”). "
            f"Ocena: zapłacą {p['pay']}/10, pasuje do marki {p['fit']}/10, ponadczasowość {p['evergreen']}/10.\n\n"
            f"### Spis treści\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(p["chapters"], 1)) +
            f"\n\n### Krótki opis do sklepu\n{d.get('short', '')}\n\n### Długi opis do sklepu\n{d.get('long', '')}\n\n"
            f"**Hashtagi:** {' '.join(d.get('hashtags', []))}\n\n{dl}\n\n"
            "### Co dalej\n1. Przeczytaj poradnik i popraw to, czego nie jesteś pewna (tekst napisał model językowy).\n"
            "2. Wystaw go w sklepie i podeślij link – Claude podłączy go do automatu.\n3. Jeśli temat Ci nie pasuje, po prostu zamknij to zgłoszenie.\n")
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "issue.md"), "w", encoding="utf-8") as f:
        f.write(body)
    with open(os.path.join(OUT, "issue_title.txt"), "w", encoding="utf-8") as f:
        f.write(f"Propozycja poradnika: {p['title']} ({p['price']} zł)")


def _files_link(p):
    return f'<a href="{html.escape(p["run"])}">pliki</a>' if p.get("run") and p.get("files") else "—"


def section(today):
    st = load(STORE, {})
    nxt = (dt.date.fromisoformat(st["last"]) + dt.timedelta(days=EVERY_DAYS)).isoformat() if st.get("last") else "jutro rano"
    rows = "".join(f'<tr><td>{p["date"][8:]}.{p["date"][5:7]}</td><td>{html.escape(p["title"])}</td><td>{p["price"]} zł</td><td>{p["pages"]}</td>'
                   f'<td>„{html.escape(p["seed"])}” · {p["n"]} podp.</td><td>{_files_link(p)}</td></tr>'
                   for p in reversed(st.get("proposals", [])[-8:]))
    last_log = st.get("log", [])[-1:]
    dr = st.get("draft")
    if dr:
        nxt = f"w trakcie pisania – „{html.escape(dr['title'])}”, gotowe {dr['done']}/{dr['total']} rozdziałów (kilka rozdziałów dziennie)"
    return (f'<section><h2>📚 Wydawca – propozycje nowych poradników</h2><p class="note">Co 2 tygodnie: research tematów (podpowiedzi wyszukiwarki, '
            f'Search Console, ocena analityka), cena wg cennika marki i gotowy poradnik PDF do przeczytania i poprawienia. Następna propozycja: {nxt}.</p>'
            + (f'<table><tr><th>Data</th><th>Poradnik</th><th>Cena</th><th>Stron</th><th>Hasło</th><th>Pliki</th></tr>{rows}</table>' if rows else "")
            + (f'<p class="note">Ostatnio: {html.escape(last_log[0]["msg"])}</p>' if last_log else "") + "</section>")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    b = load(os.path.join(DATA, "ebooks.json"), None)
    run(b, dt.date.today(), force=bool(os.environ.get("FORCE_WYDAWCA")))
