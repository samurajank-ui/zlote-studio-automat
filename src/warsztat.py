"""Warsztat – dział biura, który zamienia research w darmowe rzeczy do druku.

Ludzie, którzy wpisują „plan biegowy dla początkujących”, „tabela wydatków do druku” albo
„lista pytań na rozmowę kwalifikacyjną”, chcą GOTOWEJ RZECZY, a nie kolejnego artykułu.
Warsztat:
  1. ZWIADOWCA INTENCJI (codziennie): pyta podpowiedzi wyszukiwarki o tematy poradników z dopiskami
     „do druku”, „pdf”, „tabela”, „plan”…, bierze hasła „narzędziowe” z Biura słów kluczowych
     i z Google Search Console. Zbiera pomysły z oceną popytu.
  2. MAJSTER (pon. i czw., 1 rzecz): wybiera najlepszy pomysł – popyt × intencja × dopasowanie do poradnika ×
     luka (poradniki bez darmowych rzeczy mają pierwszeństwo) × to, czego nauczył się Księgowy – i robi:
     PDF do druku (plan, tabela, lista, tracker albo karta pracy), stronę /do-druku/…, podgląd i pin.
     Treść pisze AI na podstawie fragmentu poradnika (bez kopiowania rozdziałów).
  3. KONTROLER: drugie AI sprawdza fakty ze źródłem, zakazane tematy (banki, leki, krypto…), sens
     i użyteczność; słabe poprawia raz, złe odrzuca.
  4. KSIĘGOWY: po 28 dniach ocenia wyniki stron w Google (i pinów, gdy działa API) i uczy, które
     formaty i poradniki dają ruch (próbkowanie Thompsona).
Gotowe rzeczy same trafiają dalej: piny w RSS (dwa warianty), Magnes, Linkownik (linki w artykułach),
mapa strony, strona główna i newsletter.
"""
import datetime as dt
import hashlib
import html
import json
import os
import random
import re
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
DATA = os.path.join(ROOT, "data")
STORE = os.path.join(DATA, "warsztat.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
OUT = "do-druku"
MAKE_DAYS = (0, 3)       # poniedziałek i czwartek
EVAL_DAYS = 28
SCOUT_BOOKS = 2          # tyle poradników dziennie przepytuje zwiadowca
ALT_PIN_AFTER = 10       # drugi wariant pina po tylu dniach
MIN_SCORE = 7

FORMATS = {
    "plan": "plan do druku (etapy / tygodnie z zadaniami do odhaczania)",
    "tabela": "tabela do wypełniania",
    "lista": "lista kontrolna do odhaczania",
    "tracker": "tracker na cały miesiąc (kratki do odhaczania dzień po dniu)",
    "karta": "karta pracy (pytania i miejsce na własne odpowiedzi)",
}
FORMAT_PL = {"plan": "plan", "tabela": "tabela", "lista": "lista", "tracker": "tracker", "karta": "karta pracy"}
FORMAT_RX = [
    ("tracker", r"tracker|dziennik|kalendarz|nawyk|wyzwani|miesięczn|codzienn"),
    ("tabela", r"tabel|arkusz|zestawieni|rejestr|excel|wydatk\w* do druku"),
    ("plan", r"\bplan|harmonogram|rozpisk|grafik|tydzie|tygodni|krok po kroku"),
    ("lista", r"list[ay]|checklist|pytani|co zabrać|dokument|spakow"),
    ("karta", r"szablon|wzór|wzor|karta|ćwiczeni|notes|arkusz pracy|pytań do"),
]
MARKERS = re.compile(r"do druku|wydruk|pdf|tabel|plan|lista|checklist|szablon|wzór|wzor|tracker|dziennik|planer|harmonogram|"
                     r"rozpisk|kalendarz|arkusz|karta|notes|grafik|pytani")
EXPLICIT = re.compile(r"do druku|do wydruku|pdf|do pobrania")
BAD = re.compile(r"\b(19|20)\d\d\b|chomik|allegro|olx|forum|wikipedia|youtube|tiktok|"
                 r"pko|mbank|\bing\b|santander|pekao|millennium|alior|revolut|credit agricole|velo|nest bank|"
                 r"krypto|bitcoin|forex|kasyno|bukmach|zakłady|chwilówk|lek[iu]?\b|tabletk|suplement|depresj|terapi|"
                 r"diet|odchudz|kalori|ciąż|złote studio|zlote studio|zlotestudio|excel|word|canva|xls")
TOPICS = {
    "budzet": ["budżet domowy", "wydatki", "plan finansowy"],
    "oszczedzanie": ["oszczędzanie", "cele oszczędnościowe", "wyzwanie oszczędzania"],
    "cv": ["cv", "list motywacyjny", "szukanie pracy"],
    "nauka": ["plan nauki", "powtórki", "nauka do egzaminu"],
    "bieganie": ["plan biegowy", "bieganie dla początkujących", "dziennik treningowy"],
    "stewardessa": ["rekrutacja stewardessa", "stewardessa", "assessment day"],
    "przemysliwanie": ["notes zmartwień", "dziennik myśli", "nadmierne myślenie"],
    "rozmowa": ["rozmowa kwalifikacyjna", "pytania rekrutacyjne", "metoda star"],
    "gotowanie": ["plan obiadów", "lista zakupów", "tanie obiady"],
}
MODS = ["do druku", "pdf", "tabela", "plan", "lista", "szablon", "dziennik", "planer"]
# Pomysły startowe – Warsztat działa od pierwszego dnia, zanim zwiadowca zbierze dane
SEED_IDEAS = [
    ("budzet", "tabela wydatków do druku", "tabela"), ("budzet", "plan budżetu na pierwsze 30 dni", "plan"),
    ("budzet", "lista wydatków nieregularnych", "lista"),
    ("oszczedzanie", "tracker oszczędzania do druku", "tracker"), ("oszczedzanie", "tabela celów oszczędnościowych", "tabela"),
    ("rozmowa", "lista pytań na rozmowę kwalifikacyjną", "lista"), ("cv", "tabela aplikacji o pracę do druku", "tabela"),
    ("cv", "szablon podsumowania zawodowego w cv", "karta"),
    ("nauka", "plan nauki do egzaminu do druku", "plan"), ("nauka", "tabela powtórek do druku", "tabela"),
    ("nauka", "tracker nauki na miesiąc", "tracker"),
    ("bieganie", "plan biegowy dla początkujących do druku", "plan"), ("bieganie", "dziennik treningowy do druku", "tracker"),
    ("stewardessa", "plan przygotowań do rekrutacji na stewardessę", "plan"),
    ("stewardessa", "lista rzeczy na assessment day", "lista"), ("rozmowa", "pytania na rozmowę metoda star", "karta"),
    ("przemysliwanie", "notes zmartwień do druku", "karta"), ("przemysliwanie", "tracker spokojnego wieczoru", "tracker"),
    ("rozmowa", "ściąga na rozmowę kwalifikacyjną do druku", "karta"), ("rozmowa", "dziennik rekrutacji do druku", "tabela"),
    ("gotowanie", "plan obiadów na tydzień do druku", "plan"), ("gotowanie", "lista zakupów na tydzień do druku", "lista"),
    ("gotowanie", "spis zamrażarki do druku", "tabela"),
]
HEALTH = {"bieganie": "Jeśli masz problemy zdrowotne albo długo nie ćwiczyłaś/eś, przed startem skonsultuj się z lekarzem."}
import katalog  # noqa: E402 – poradniki dodane przez Katalogowego
for _k, _v in katalog.extra("druk_topics").items():
    TOPICS.setdefault(_k, _v)
SEED_IDEAS += [(_k, p, f) for _k, _v in katalog.extra("druk_seeds").items() for p, f in _v]
for _k, _v in katalog.extra("health").items():
    HEALTH.setdefault(_k, _v)
EXTRA_RULES = katalog.extra("extra_rules")
FIN = {"budzet", "oszczedzanie"}

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"}, "subtitle": {"type": "STRING"}, "intro": {"type": "STRING"},
        "how_to": {"type": "ARRAY", "items": {"type": "STRING"}},
        "sections": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "heading": {"type": "STRING"}, "items": {"type": "ARRAY", "items": {"type": "STRING"}}}, "required": ["heading", "items"]}},
        "columns": {"type": "ARRAY", "items": {"type": "STRING"}},
        "rows": {"type": "ARRAY", "items": {"type": "STRING"}},
        "tips": {"type": "ARRAY", "items": {"type": "STRING"}},
        "faq": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "question": {"type": "STRING"}, "answer": {"type": "STRING"}}, "required": ["question", "answer"]}},
        "meta_description": {"type": "STRING"}, "pin_title": {"type": "STRING"}, "pin_description": {"type": "STRING"},
        "pin_title_alt": {"type": "STRING"}, "anchor": {"type": "STRING"},
    },
    "required": ["title", "subtitle", "intro", "how_to", "sections", "columns", "rows", "tips", "faq",
                 "meta_description", "pin_title", "pin_description", "pin_title_alt", "anchor"],
}
REVIEW = {"type": "OBJECT", "properties": {"score": {"type": "INTEGER"}, "useful": {"type": "INTEGER"},
                                            "problems": {"type": "ARRAY", "items": {"type": "STRING"}}},
          "required": ["score", "useful", "problems"]}


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def empty():
    return {"ideas": {}, "items": [], "rejected": [], "fmt": {}, "book": {}, "log": []}


def save(state):
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-ząćęłńóśźż0-9]{3,}", (text or "").lower())}


GENERIC = {"druku", "wydru", "pdf", "tabel", "plan", "lista", "listy", "check", "szabl", "wzór", "wzor", "track", "dzien", "plane",
           "harmo", "kalen", "arkus", "karta", "notes", "grafi", "pytan", "pobra", "darmo", "dla", "jak", "się", "nie", "the"}


def _core(text):
    """Znaczące rdzenie (bez „plan”, „do druku”, „tabela”…) – po nich łączymy hasło z poradnikiem."""
    return _stems(text) - GENERIC


def _jacc(a, b):
    a, b = _stems(a), _stems(b)
    return len(a & b) / len(a | b) if a and b else 0.0


def fmt_of(phrase, default="lista"):
    for f, rx in FORMAT_RX:
        if re.search(rx, phrase):
            return f
    return default


DEFAULT_FMT = {"budzet": "tabela", "oszczedzanie": "tracker", "cv": "lista", "nauka": "plan", "bieganie": "plan",
               "stewardessa": "lista", "przemysliwanie": "karta",
               "rozmowa": "karta", "gotowanie": "plan"}
for _k, _v in katalog.extra("druk_fmt").items():
    DEFAULT_FMT.setdefault(_k, _v)


# ------------------------------------------------------------------ 1. zwiadowca intencji

def _idea(state, phrase, ebook, src, today, **kw):
    phrase = re.sub(r"\s+", " ", phrase.strip().lower())
    if not (2 <= len(phrase.split()) <= 9) or BAD.search(phrase):
        return
    it = state["ideas"].setdefault(phrase, {"ebook": ebook, "src": src, "first": today.isoformat(), "seen": 0})
    if it["ebook"] != ebook and src != "seed":
        return
    if {"seed": 0, "google": 1, "biuro": 2, "gsc": 3}.get(src, 0) > {"seed": 0, "google": 1, "biuro": 2, "gsc": 3}.get(it["src"], 0):
        it["src"] = src
    it["last"] = today.isoformat()
    it["seen"] = it.get("seen", 0) + (0 if src == "seed" else 1)
    for k, v in kw.items():
        if k == "rank":
            it[k] = min(it.get(k, 99), v)
        elif k == "impressions":
            it[k] = max(it.get(k, 0), v)
        else:
            it[k] = v


def scout(state, brand, today, suggest=None):
    books = [e["id"] for e in brand["ebooks"] if e["id"] in TOPICS]
    for eid, ph, f in SEED_IDEAS:
        if eid in books:
            _idea(state, ph, eid, "seed", today, fmt=f)
    # podpowiedzi wyszukiwarki z dopiskami „do druku”, „tabela”… – codziennie 2 poradniki
    if suggest is None:
        import biuro
        suggest = biuro.suggest_raw
    start = today.toordinal() % len(books)
    asked = 0
    for eid in (books[(start + i) % len(books)] for i in range(SCOUT_BOOKS)):
        topics = TOPICS[eid]
        mods = [MODS[(today.toordinal() + j) % len(MODS)] for j in range(4)]
        for t in topics[:2]:
            for m in mods:
                got = suggest(f"{t} {m}")
                asked += 1
                if got is None:  # brak internetu – nie męczymy dalej
                    return asked
                for rank, s in enumerate(got[:10]):
                    if MARKERS.search(s) and _core(t) & _core(s):
                        _idea(state, s, eid, "google", today, rank=rank)
    return asked


def from_biuro(state, today):
    b = load(os.path.join(DATA, "biuro.json"), {})
    n = 0
    for ph, p in b.get("phrases", {}).items():
        if p.get("ebook") and p.get("rel", 0) >= 0.6 and MARKERS.search(ph):
            _idea(state, ph, p["ebook"], "biuro", today, demand=p.get("score", 0))
            n += 1
    return n


def from_gsc(state, today):
    g = load(os.path.join(DATA, "gsc.json"), {}).get("last", {})
    by_url = {f"{SITE}/blog/{p['slug']}/": p["ebook"] for p in load(os.path.join(DATA, "blog.json"), [])}
    by_url.update({f"{SITE}/{OUT}/{i['slug']}/": i["ebook"] for i in state["items"]})
    n = 0
    for q in g.get("queries", []):
        eid = by_url.get(q.get("page", "").split("?")[0])
        if eid and MARKERS.search(q["query"]):
            _idea(state, q["query"], eid, "gsc", today, impressions=q.get("impressions", 0))
            n += 1
    return n


# ------------------------------------------------------------------ 2. wybór pomysłu

def _beta(rng, a, b):
    return rng.betavariate(max(a, 0.01), max(b, 0.01))


def _fit(phrase, eid, brand):
    core = " ".join(w for w in phrase.split() if w[:5] not in GENERIC) or phrase
    nums = re.findall(r"(\d+)\s*([a-ząćęłńóśźż]*)", phrase.lower())  # liczba razem z jednostką: „10 km” ≠ „10 tygodni”
    phrase = core
    try:
        import biuro
        texts = [t.lower() for t in biuro.corpus(eid, brand)]
        if nums and not all(any(re.search(rf"\b{n}\s*{re.escape(u[:2])}" if u else rf"\b{n}\b", t) for t in texts) for n, u in nums):
            return 0.0  # „10 km”, „5 kg”… – liczby, których nie ma w poradniku, to inna obietnica
    except Exception:
        pass
    try:
        import biuro
        return max(biuro._cover(phrase, c) for c in biuro.corpus(eid, brand))
    except Exception:
        e = next((x for x in brand["ebooks"] if x["id"] == eid), {})
        text = " ".join([e.get("title", ""), e.get("contents", ""), json.dumps(e.get("tips", []), ensure_ascii=False)])
        s = _stems(phrase)
        return len(s & _stems(text)) / len(s) if s else 0


def _taken(state):
    """Rzeczy, których nie robimy drugi raz: nasze druki, kalkulatory i darmowe checklisty."""
    out = [i["phrase"] for i in state["items"]] + [i["title"] for i in state["items"]]
    try:
        import narzedzia
        out += [x["name"] for x in narzedzia.TOOLS.values()]
    except Exception:
        pass
    try:
        import magnes
        out += [c["title"] for c in magnes.checklists().values()]
    except Exception:
        pass
    return out


def rank(state, brand, today, rng=None):
    rng = rng or random.Random(today.toordinal())
    books = {e["id"] for e in brand["ebooks"]}
    have = {}
    for i in state["items"]:
        have[i["ebook"]] = have.get(i["ebook"], 0) + 1
    try:
        import narzedzia
        tools = {b for _, _, _, b, _ in narzedzia.PINS}
    except Exception:
        tools = set()
    taken = _taken(state)
    rej = {r["phrase"] for r in state["rejected"][-40:]}
    out = []
    for ph, it in state["ideas"].items():
        eid = it["ebook"]
        if eid not in books or ph in rej or it.get("done"):
            continue
        if any(_jacc(ph, t) >= 0.5 for t in taken):
            continue
        fit = 1.0 if it["src"] == "seed" else _fit(ph, eid, brand)
        if fit < 0.5:
            continue
        base = {"gsc": 0.6, "biuro": 0.5, "google": 0.45, "seed": 0.35}[it["src"]]
        demand = (min(0.4, it.get("impressions", 0) / 50) + (0.2 * (1 - it["rank"] / 10) if "rank" in it else 0)
                  + min(0.15, 0.03 * it.get("seen", 0)) + min(0.2, it.get("demand", 0) / 5))
        explicit = 0.15 if EXPLICIT.search(ph) else 0
        f = it.get("fmt") or fmt_of(ph, DEFAULT_FMT.get(eid, "lista"))
        gap = (1.3 if eid not in tools else 1.0) / (1 + 0.5 * have.get(eid, 0))
        fs, bs = state["fmt"].get(f, {"a": 1, "b": 1}), state["book"].get(eid, {"a": 1, "b": 1})
        learn = (0.7 + 0.6 * _beta(rng, fs["a"], fs["b"])) * (0.7 + 0.6 * _beta(rng, bs["a"], bs["b"]))
        score = (base + demand + explicit) * (0.6 + 0.4 * fit) * gap * learn
        out.append({"phrase": ph, "ebook": eid, "fmt": f, "src": it["src"], "score": round(score, 3), "fit": round(fit, 2)})
    return sorted(out, key=lambda x: -x["score"])


# ------------------------------------------------------------------ 3. majster: treść

def _source(eid, phrase, brand):
    """Najlepiej pasujące fragmenty poradnika (dla AI) – albo opis i porady, gdy nie ma klucza."""
    import content
    e = next(x for x in brand["ebooks"] if x["id"] == eid)
    extra = f"{e['title']}. Dla: {e['audience']}. W poradniku: {e['contents']}. Porady: " + "; ".join(
        (t["hook"] + ": " + ", ".join(t.get("points", []))) if isinstance(t, dict) else str(t) for t in e.get("tips", [])[:8])
    try:
        chunks = content.book_chunks(eid) or []
    except Exception:
        chunks = []
    if not chunks:
        return extra
    s = _stems(phrase)
    best = sorted(chunks, key=lambda c: -len(s & _stems(c)))[:2]
    return "\n---\n".join(best)[:7000] + "\n---\n" + extra


FMT_RULES = {
    "plan": '"sections": 4–10 kolejnych etapów albo tygodni (heading np. „Tydzień 1 – start”), w każdym 2–4 konkretne zadania (items, do 90 znaków). "columns" i "rows" puste.',
    "tabela": '"columns": 3–6 nagłówków kolumn tabeli do wypełniania (krótkie, do 18 znaków). "rows": 0–14 etykiet pierwszej kolumny (np. kategorie), albo pusta lista, gdy wiersze wypełnia się samemu. "sections": 1 sekcja „Jak wypełniać” z 2–4 krótkimi wskazówkami.',
    "lista": '"sections": 3–6 grup, w każdej 3–7 punktów do odhaczenia (items, do 90 znaków). "columns" i "rows" puste.',
    "tracker": '"rows": 4–9 rzeczy do odhaczania codziennie przez miesiąc (do 28 znaków każda). "sections": 1 sekcja „Jak używać” z 2–4 wskazówkami. "columns" puste.',
    "karta": '"sections": 3–6 pytań lub zadań do samodzielnego wypełnienia (heading = pytanie, items = 1–3 krótkie podpowiedzi). "columns" i "rows" puste.',
}


def prompt(idea, e, source):
    f = idea["fmt"]
    extra = ""
    if e["id"] in FIN:
        extra = "Finanse wyłącznie edukacyjnie: bez nazw banków, produktów, kursów, oprocentowań i porad podatkowych czy prawnych. "
    if e["id"] == "rozmowa":
        extra = "Bez porad prawnych i podatkowych, bez konkretnych kwot wynagrodzeń i nazw firm; nie obiecuj otrzymania pracy. "
    if e["id"] == "gotowanie":
        extra = ("Bez cen i kwot, bez nazw sklepów i marek; bez kalorii, diet i obietnic zdrowotnych. Przechowywanie jedzenia tylko ogólnie "
                 "(„kieruj się informacjami na opakowaniu”). ")
    if e["id"] in EXTRA_RULES:
        extra = EXTRA_RULES[e["id"]].strip() + " "
    if e["id"] == "bieganie":
        extra = ("Plan treningowy tylko w kształcie z poradnika (marszobieg → bieg, 3 treningi w tygodniu, stopniowo); "
                 "bez obietnic zdrowotnych, diet i odchudzania. ")
    return f"""Jesteś redaktorem polskiej marki z praktycznymi poradnikami PDF (Złote Studio). Zrób DARMOWY materiał do druku:
{FORMATS[f]} dla osób, które wpisują w wyszukiwarkę: „{idea['phrase']}”.
Opieraj się WYŁĄCZNIE na źródle (fragmenty płatnego poradnika „{e['title']}”). Nie kopiuj całych akapitów – przerób na krótkie,
praktyczne punkty. To ma być pełnowartościowa, samodzielna pomoc, a pełny poradnik zostaje miejscem na szczegóły.
{extra}Nie wymyślaj statystyk, badań, cen, nazw firm ani przepisów. Bez obietnic efektów. Pisz po polsku, prosto, w drugiej osobie.

Zwróć JSON:
- "title": tytuł materiału (do 60 znaków), naturalnie zawierający sedno hasła, np. „Tabela wydatków do druku”.
- "subtitle": jedno zdanie, co to daje (do 90 znaków).
- "intro": 2–3 zdania na stronę internetową: dla kogo i jak pomaga.
- "how_to": 3–5 kroków, jak korzystać z wydruku.
- {FMT_RULES[f]}
- "tips": 2–4 krótkie wskazówki ze źródła.
- "faq": 2–3 pytania, które ludzie wpisują w Google o tym temacie, z odpowiedziami 2–3 zdania.
- "meta_description": do 155 znaków. "pin_title": do 90 znaków, chwytliwy. "pin_title_alt": inny wariant tytułu pina.
- "pin_description": 2 zdania do Pinteresta z naturalnym hasłem. "anchor": 2–4 słowa do linku w tekście (np. „tabela wydatków”).

ŹRÓDŁO:
<<<
{source}
>>>"""


def _clean(a, f):
    trim = lambda s, n: re.sub(r"\s+", " ", str(s)).strip()[:n]
    a["title"] = trim(a["title"], 70)
    a["subtitle"] = trim(a["subtitle"], 120)
    a["sections"] = [{"heading": trim(s.get("heading", ""), 80), "items": [trim(i, 140) for i in s.get("items", []) if str(i).strip()][:8]}
                     for s in a.get("sections", []) if s.get("heading")][:10]
    a["columns"] = [trim(c, 22) for c in a.get("columns", []) if str(c).strip()][:6]
    a["rows"] = [trim(r, 34) for r in a.get("rows", []) if str(r).strip()][:14]
    a["tips"] = [trim(t, 160) for t in a.get("tips", []) if str(t).strip()][:4]
    a["how_to"] = [trim(t, 160) for t in a.get("how_to", []) if str(t).strip()][:5]
    a["faq"] = [f_ for f_ in a.get("faq", []) if f_.get("question") and f_.get("answer")][:3]
    if f == "tracker" and not a["rows"]:
        a["rows"] = [i for s in a["sections"] for i in s["items"]][:8]
    if f == "tabela" and len(a["columns"]) < 2:
        a["columns"] = ["Data", "Opis", "Kwota", "Uwagi"]
    return a


def _ok(a, f):
    if not a or not a.get("title") or not a.get("intro"):
        return False
    if f in ("plan", "lista", "karta") and sum(len(s["items"]) for s in a["sections"]) < (4 if f == "karta" else 8):
        return False
    if f == "tracker" and len(a["rows"]) < 3:
        return False
    if f == "tabela" and len(a["columns"]) < 3:
        return False
    text = json.dumps(a, ensure_ascii=False).lower()
    return not re.search(r"pko|mbank|santander|pekao|revolut|krypto|bitcoin|suplement|tabletk|odchudz|gwarantuj|\d+\s?%", text)


def review(a, idea, source):
    import content
    return content.from_gemini(f"""Jesteś wymagającym kontrolerem jakości darmowych materiałów do druku polskiej marki z poradnikami.
Materiał (JSON): {json.dumps(a, ensure_ascii=False)[:6000]}
Hasło, na które ma odpowiadać: „{idea['phrase']}” · format: {FORMATS[idea['fmt']]}
Źródło faktów:
<<<
{source[:5000]}
>>>
Oceń 1–10: "score" – czy wypuścić; "useful" – czy ktoś, kto wpisał to hasło, wydrukuje to i użyje.
"problems": konkretne poprawki (max 6): fakt/liczba/obietnica spoza źródła (zawsze zgłoś), porady medyczne, finansowe na konkretny
produkt lub prawne, ogólniki zamiast konkretów, punkty za długie do druku, braki względem hasła, błędy językowe. Jeśli dobrze: [].""",
                               schema=REVIEW, temperature=0.2, check=lambda r: isinstance(r.get("score"), int))


def write(idea, e, brand, gen=None, rev=None):
    """Treść materiału: AI pisze, kontroler sprawdza, słabe poprawiamy raz. Zwraca (treść, ocena) albo (None, powód)."""
    import content
    gen = gen or (lambda p: content.from_gemini(p, schema=SCHEMA, temperature=0.6, check=lambda x: bool(x.get("title"))))
    source = _source(e["id"], idea["phrase"], brand)
    p = prompt(idea, e, source)
    a = gen(p)
    if not a:
        return None, "AI nie odpowiedziało"
    a = _clean(a, idea["fmt"])
    rev = rev or (lambda x: review(x, idea, source))
    r = rev(a) or {"score": 0, "useful": 0, "problems": ["brak oceny"]}
    if r["score"] < MIN_SCORE or r["useful"] < MIN_SCORE or not _ok(a, idea["fmt"]):
        fixes = "\n".join(f"- {x}" for x in r.get("problems", [])) or "- więcej konkretu, krótsze punkty, wszystko zgodne ze źródłem"
        b = gen(p + f"\nPoprzednia wersja: {json.dumps(a, ensure_ascii=False)[:5000]}\nKontroler ocenił {r['score']}/10 i zgłosił – popraw:\n{fixes}")
        if b:
            b = _clean(b, idea["fmt"])
            r2 = rev(b) or {"score": 0, "useful": 0, "problems": []}
            if r2["score"] >= r["score"] and _ok(b, idea["fmt"]):
                a, r = b, r2
    if r["score"] < MIN_SCORE or r["useful"] < MIN_SCORE - 1 or not _ok(a, idea["fmt"]):
        return None, f"kontroler: {r['score']}/10 – " + "; ".join(r.get("problems", [])[:3])
    return a, r


# ------------------------------------------------------------------ 3b. majster: PDF, podgląd, pin

GREEN, GOLD, CREAM, INK, MUT = (0.067, 0.239, 0.204), (0.788, 0.635, 0.290), (0.969, 0.953, 0.918), (0.11, 0.16, 0.14), (0.42, 0.47, 0.45)


def _fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import render
    if "DJ" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DJ", render.REG))
        pdfmetrics.registerFont(TTFont("DJB", render.BOLD))


def pdf(a, f, e, path):
    """Rysuje materiał do druku (A4; tracker w poziomie)."""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.utils import simpleSplit
    from reportlab.pdfgen import canvas
    _fonts()
    size = landscape(A4) if f == "tracker" else A4
    W, H = size
    M = 40
    c = canvas.Canvas(path, pagesize=size)
    c.setTitle(a["title"])
    c.setAuthor("Złote Studio")
    state = {"y": 0, "page": 0}

    def footer():
        c.setFont("DJ", 7.5)
        c.setFillColorRGB(*MUT)
        note = HEALTH.get(e["id"], "")
        c.drawString(M, 22, f"Złote Studio · zlotestudio.pl · darmowy materiał do druku · więcej w poradniku „{e['title']}”"[:150])
        if note:
            c.drawString(M, 32, note[:160])

    def header(first):
        c.setFillColorRGB(*GREEN)
        h = 92 if first else 34
        c.rect(0, H - h, W, h, stroke=0, fill=1)
        c.setFillColorRGB(*GOLD)
        c.rect(0, H - h - 4, W, 4, stroke=0, fill=1)
        if first:
            c.setFont("DJB", 9)
            c.drawString(M, H - 26, "ZŁOTE STUDIO · DO DRUKU")
            c.setFillColorRGB(*CREAM)
            c.setFont("DJB", 21)
            c.drawString(M, H - 52, a["title"][:58])
            c.setFont("DJ", 10.5)
            c.setFillColorRGB(0.85, 0.9, 0.87)
            c.drawString(M, H - 72, a["subtitle"][:110])
            state["y"] = H - h - 26
        else:
            c.setFont("DJB", 10)
            c.setFillColorRGB(*CREAM)
            c.drawString(M, H - 22, a["title"][:70])
            state["y"] = H - h - 22

    def new_page():
        footer()
        c.showPage()
        state["page"] += 1
        header(False)

    def need(h):
        if state["y"] - h < 48:
            new_page()

    def para(text, font="DJ", size_=10, color=INK, indent=0, lead=None):
        lead = lead or size_ * 1.35
        lines = simpleSplit(text, font, size_, W - 2 * M - indent)
        need(lead * len(lines))
        c.setFont(font, size_)
        c.setFillColorRGB(*color)
        for ln in lines:
            c.drawString(M + indent, state["y"], ln)
            state["y"] -= lead

    def box(x, y, s=9):
        c.setStrokeColorRGB(*GREEN)
        c.setLineWidth(1)
        c.roundRect(x, y - 1, s, s, 1.5, stroke=1, fill=0)

    def check_items(items, size_=10):
        for it in items:
            lines = simpleSplit(it, "DJ", size_, W - 2 * M - 20)
            need(size_ * 1.4 * len(lines) + 4)
            box(M, state["y"])
            c.setFont("DJ", size_)
            c.setFillColorRGB(*INK)
            for ln in lines:
                c.drawString(M + 18, state["y"], ln)
                state["y"] -= size_ * 1.4
            state["y"] -= 3

    def heading(t, size_=12.5):
        need(34)
        state["y"] -= 6
        c.setFont("DJB", size_)
        c.setFillColorRGB(*GREEN)
        c.drawString(M, state["y"], t[:90])
        state["y"] -= size_ * 1.5

    def lines_to_write(n):
        for _ in range(n):
            need(22)
            c.setStrokeColorRGB(0.8, 0.78, 0.72)
            c.setDash(1, 2)
            c.line(M, state["y"], W - M, state["y"])
            c.setDash()
            state["y"] -= 22

    def grid(cols, rows, n_empty, first_w=None):
        cols = cols or ["", ""]
        fw = first_w or (W - 2 * M) / len(cols)
        rest = (W - 2 * M - fw) / max(1, len(cols) - 1)
        widths = [fw] + [rest] * (len(cols) - 1)
        rh = 22
        labels = rows or [""] * n_empty

        def head_row():
            need(rh * 2)
            x = M
            c.setFillColorRGB(*GREEN)
            c.rect(M, state["y"] - 6, W - 2 * M, rh, stroke=0, fill=1)
            c.setFillColorRGB(*CREAM)
            c.setFont("DJB", 9 if len(cols) < 10 else 7)
            for w, t in zip(widths, cols):
                c.drawString(x + 4, state["y"] + 2, str(t)[:int(w / 5.2)])
                x += w
            state["y"] -= rh
        head_row()
        for i, lab in enumerate(labels):
            if state["y"] - rh < 48:
                new_page()
                head_row()
            if i % 2:
                c.setFillColorRGB(0.975, 0.965, 0.94)
                c.rect(M, state["y"] - 6, W - 2 * M, rh, stroke=0, fill=1)
            c.setStrokeColorRGB(0.85, 0.83, 0.78)
            c.setLineWidth(0.5)
            c.rect(M, state["y"] - 6, W - 2 * M, rh, stroke=1, fill=0)
            x = M
            for w in widths[:-1]:
                x += w
                c.line(x, state["y"] - 6, x, state["y"] - 6 + rh)
            c.setFont("DJ", 8.5)
            c.setFillColorRGB(*INK)
            c.drawString(M + 4, state["y"] + 1, lab[:int(widths[0] / 4.8)])
            state["y"] -= rh

    header(True)
    if f == "lista":
        for s in a["sections"]:
            heading(s["heading"])
            check_items(s["items"])
    elif f == "plan":
        for n, s in enumerate(a["sections"], 1):
            need(30 + 16 * len(s["items"]))
            c.setFillColorRGB(*GOLD)
            c.circle(M + 9, state["y"] - 3, 9, stroke=0, fill=1)
            c.setFillColorRGB(*GREEN)
            c.setFont("DJB", 9)
            c.drawCentredString(M + 9, state["y"] - 6, str(n))
            c.setFont("DJB", 12)
            c.drawString(M + 26, state["y"] - 7, s["heading"][:80])
            state["y"] -= 26
            for it in s["items"]:
                lines = simpleSplit(it, "DJ", 10, W - 2 * M - 46)
                need(14 * len(lines) + 4)
                box(M + 26, state["y"])
                c.setFont("DJ", 10)
                c.setFillColorRGB(*INK)
                for ln in lines:
                    c.drawString(M + 44, state["y"], ln)
                    state["y"] -= 14
                state["y"] -= 2
            state["y"] -= 6
    elif f == "tabela":
        for s in a["sections"][:1]:
            for it in s["items"][:4]:
                para("• " + it, size_=9, color=MUT)
            state["y"] -= 6
        grid(a["columns"], a["rows"], 0 if a["rows"] else 22)
        if a["rows"]:
            state["y"] -= 8
            para("Razem / wnioski:", font="DJB", size_=10)
            lines_to_write(3)
    elif f == "tracker":
        para("Miesiąc: ____________________        Cel: ________________________________________", font="DJB", size_=10)
        state["y"] -= 6
        cols = [""] + [str(d) for d in range(1, 32)]
        grid(cols, a["rows"], 0, first_w=150)
        state["y"] -= 8
        for s in a["sections"][:1]:
            for it in s["items"][:4]:
                para("• " + it, size_=9, color=MUT)
    elif f == "karta":
        for s in a["sections"]:
            heading(s["heading"], 11.5)
            for it in s["items"][:3]:
                para(it, size_=9, color=MUT)
            state["y"] -= 4
            lines_to_write(4)
    if a.get("tips") and state["y"] > 140:
        state["y"] -= 6
        heading("Wskazówki", 11)
        for t in a["tips"]:
            para("• " + t, size_=9.5, color=INK)
    footer()
    c.save()
    return path


def preview(pdf_path, out_jpg):
    """Pierwsza strona PDF jako obrazek (pdftoppm). None, gdy narzędzia brak."""
    exe = shutil.which("pdftoppm")
    if not exe:
        return None
    base = out_jpg[:-4]
    try:
        subprocess.run([exe, "-png", "-r", "90", "-f", "1", "-l", "1", "-singlefile", pdf_path, base], check=True, capture_output=True, timeout=60)
    except Exception as e:
        print("Warsztat: podgląd się nie udał:", e)
        return None
    from PIL import Image
    im = Image.open(base + ".png").convert("RGB")
    im.thumbnail((900, 900))
    im.save(out_jpg, quality=86)
    os.remove(base + ".png")
    return out_jpg


def pin_image(title, label, prev, e, out, seed=0):
    """Pin 1000×1500: tytuł na zielonym tle i podgląd wydruku."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import render
    W, H = 1000, 1500
    bgs = [((17, 61, 52), (230, 195, 106)), ((28, 40, 36), (230, 195, 106)), ((120, 47, 74), (246, 220, 143)), ((32, 72, 120), (246, 220, 143))]
    bg, acc = bgs[seed % len(bgs)]
    im = Image.new("RGB", (W, H), (247, 243, 234))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 610], fill=bg)
    d.rectangle([0, 610, W, 622], fill=acc)
    fb = lambda s: ImageFont.truetype(render.BOLD, s)
    d.text((70, 70), label.upper(), font=fb(34), fill=acc)
    size = 82
    while size > 44:
        lines, cur = [], ""
        for w in title.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=fb(size)) <= W - 140:
                cur = t
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        if len(lines) <= 4:
            break
        size -= 6
    y = 140
    for ln in lines[:4]:
        d.text((70, y), ln, font=fb(size), fill=(255, 255, 255))
        y += int(size * 1.16)
    if prev and os.path.exists(prev):
        p = Image.open(prev).convert("RGB")
        p.thumbnail((720, 860))
        sh = Image.new("RGBA", (p.width + 80, p.height + 80), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle([40, 50, p.width + 40, p.height + 50], fill=(0, 0, 0, 110))
        sh = sh.filter(ImageFilter.GaussianBlur(18))
        rot = -3 if seed % 2 else 3
        x, yy = (W - p.width) // 2, 560
        im.paste(sh.rotate(rot, expand=True, resample=Image.BICUBIC), (x - 40, yy - 30), sh.rotate(rot, expand=True, resample=Image.BICUBIC))
        pr = p.convert("RGBA").rotate(rot, expand=True, resample=Image.BICUBIC)
        im.paste(pr, (x, yy), pr)
    d = ImageDraw.Draw(im)
    d.rectangle([0, H - 96, W, H], fill=bg)
    d.text((70, H - 70), "zlotestudio.pl · darmowe PDF do druku", font=fb(34), fill=(255, 255, 255))
    im.save(out, quality=88)
    return out


# ------------------------------------------------------------------ 3c. strona

def page_html(item, a, e, related):
    import blog
    url = f"{SITE}/{OUT}/{item['slug']}/"
    pdf_url = f"{url}{item['slug']}.pdf"
    img = f"{url}pin.jpg"
    prev = f"{url}podglad.jpg" if item.get("preview") else img
    buy = f"{e['url']}?utm_source=druk&utm_medium=strona&utm_campaign={e['id']}"
    cover = f"{SITE}/blog/covers/{e['id']}.png"
    steps = "".join(f"<li>{html.escape(s)}</li>" for s in a["how_to"])
    inside = "".join(f"<li>{html.escape(s['heading'])}</li>" for s in a["sections"]) if item["format"] in ("plan", "lista", "karta") else \
        "".join(f"<li>{html.escape(x)}</li>" for x in (a["rows"] or a["columns"]))
    tips = "".join(f"<li>{html.escape(t)}</li>" for t in a["tips"])
    faq = "".join(f"<h3>{html.escape(q['question'])}</h3><p>{html.escape(q['answer'])}</p>" for q in a["faq"])
    rel = "".join(f'<li><a href="{r["url"]}">{html.escape(r["title"])}</a></li>' for r in related)
    health = f'<p class="meta">{html.escape(HEALTH[e["id"]])}</p>' if e["id"] in HEALTH else ""
    body = (f'<p class="meta">Darmowe do druku · {FORMAT_PL[item["format"]]} · PDF</p><h1>{html.escape(a["title"])}</h1>'
            f'<p class="lead">{html.escape(a["intro"])}</p>'
            f'<div class="druk"><a href="{pdf_url}" class="prev"><img src="{prev}" alt="Podgląd: {html.escape(a["title"])}" width="600"></a>'
            f'<div><a class="btn" href="{pdf_url}" download>⬇ Pobierz PDF za darmo</a><p class="meta">Bez logowania i bez zapisu. '
            f'Wydrukuj w A4 – albo wypełniaj na tablecie.</p><strong>W środku:</strong><ul>{inside}</ul></div></div>'
            f'<h2>Jak korzystać</h2><ol>{steps}</ol>' + (f'<div class="box"><strong>Wskazówki</strong><ul>{tips}</ul></div>' if tips else "")
            + health +
            f'<div class="cta"><img src="{cover}" alt="{html.escape(e["title"])}"><div><strong>{html.escape(e["title"])}</strong>'
            f'<p style="font-size:16px;margin:6px 0">Ten wydruk to skrót. W poradniku masz cały plan z przykładami i wyjaśnieniami.</p>'
            f'<a class="btn" href="{buy}">Zobacz poradnik – {html.escape(e["price"])}</a></div></div>'
            + (f'<section class="faq"><h2>Najczęstsze pytania</h2>{faq}</section>' if faq else "")
            + (f'<section class="related"><h2>Zobacz też</h2><ul>{rel}</ul></section>' if rel else ""))
    css = ('<style>.druk{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px;align-items:start;margin:24px 0;font-family:system-ui,sans-serif}'
           '.druk .prev img{width:100%;border-radius:8px;box-shadow:0 14px 34px #0003}.druk .btn{display:inline-block;background:#113d34;color:#f7f1e2;'
           'padding:14px 20px;border-radius:12px;text-decoration:none;font-weight:800;font-size:18px}.druk ul{font-size:16px}'
           '@media(max-width:640px){.druk{grid-template-columns:1fr}}</style>')
    ld = [{"@context": "https://schema.org", "@type": "DigitalDocument", "name": a["title"], "description": a["meta_description"],
           "url": url, "image": img, "encodingFormat": "application/pdf", "isAccessibleForFree": True, "inLanguage": "pl",
           "datePublished": item["date"], "publisher": {"@type": "Organization", "name": "Złote Studio"}}]
    if a["faq"]:
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q["question"], "acceptedAnswer": {"@type": "Answer", "text": q["answer"]}} for q in a["faq"]]})
    head = (f'<meta property="og:type" content="article"><meta property="og:image" content="{img}">'
            f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>{css}\n')
    page = blog._page(a["title"] + " – PDF do druku", a["meta_description"], url, body, head)
    import social
    return social.apply(page)


def hub(state, brand):
    import blog
    books = {e["id"]: e for e in brand["ebooks"]}
    items = sorted(state["items"], key=lambda i: i["date"], reverse=True)
    cards = "".join(f'<a href="{i["slug"]}/" style="display:block;background:#fff;border-radius:14px;padding:14px;text-decoration:none;color:inherit;'
                    f'box-shadow:0 2px 10px #0001"><img src="{i["slug"]}/{"podglad" if i.get("preview") else "pin"}.jpg" alt="" loading="lazy" '
                    f'style="width:100%;border-radius:8px;aspect-ratio:3/4;object-fit:cover;object-position:top"><p class="meta" style="margin:10px 0 4px">'
                    f'{FORMAT_PL[i["format"]]} · {html.escape(books.get(i["ebook"], {}).get("title", ""))}</p>'
                    f'<strong style="font-family:system-ui,sans-serif">{html.escape(i["title"])}</strong></a>' for i in items)
    body = ('<h1>Darmowe materiały do druku</h1><p class="lead">Plany, tabele, listy i trackery do wydrukowania – za darmo, bez logowania. '
            'Każdy powstał na podstawie naszych poradników.</p>'
            f'<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:16px;margin:24px 0">{cards}</div>')
    os.makedirs(os.path.join(DOCS, OUT), exist_ok=True)
    page = blog._page("Darmowe PDF do druku – plany, tabele i listy | Złote Studio",
                      "Darmowe materiały do druku: plany, tabele, listy kontrolne i trackery – budżet, oszczędzanie, CV, nauka, bieganie.",
                      f"{SITE}/{OUT}/", body)
    import social
    with open(os.path.join(DOCS, OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(social.apply(page))


def related_for(item, state):
    out = [{"url": f"{SITE}/{OUT}/{i['slug']}/", "title": i["title"]} for i in state["items"]
           if i["slug"] != item["slug"] and i["ebook"] == item["ebook"]][:2]
    posts = [p for p in load(os.path.join(DATA, "blog.json"), []) if p["ebook"] == item["ebook"]]
    out += [{"url": f"{SITE}/blog/{p['slug']}/", "title": p["title"]} for p in posts[-2:]]
    out.append({"url": f"{SITE}/{OUT}/", "title": "Wszystkie darmowe materiały do druku →"})
    return out


def make(state, idea, brand, today, gen=None, rev=None):
    import blog
    e = next(x for x in brand["ebooks"] if x["id"] == idea["ebook"])
    a, r = write(idea, e, brand, gen, rev)
    if not a:
        state["rejected"].append({"date": today.isoformat(), "phrase": idea["phrase"], "ebook": idea["ebook"], "why": r})
        state["rejected"] = state["rejected"][-60:]
        print(f"Warsztat: odrzucone „{idea['phrase']}” – {r}")
        return None
    slug = blog.slugify(a["title"])[:70].strip("-") or hashlib.md5(idea["phrase"].encode()).hexdigest()[:10]
    if any(i["slug"] == slug for i in state["items"]):
        slug = f"{slug}-{today.isoformat()}"
    folder = os.path.join(DOCS, OUT, slug)
    os.makedirs(folder, exist_ok=True)
    pdf(a, idea["fmt"], e, os.path.join(folder, slug + ".pdf"))
    prev = preview(os.path.join(folder, slug + ".pdf"), os.path.join(folder, "podglad.jpg"))
    seed = int(hashlib.md5(slug.encode()).hexdigest()[:6], 16)
    pin_image(a["pin_title"], "Darmowe do druku · PDF", prev, e, os.path.join(folder, "pin.jpg"), seed)
    pin_image(a["pin_title_alt"] or a["title"], f"{FORMAT_PL[idea['fmt']]} do druku · za darmo", prev, e, os.path.join(folder, "pin2.jpg"), seed + 1)
    item = {"date": today.isoformat(), "slug": slug, "ebook": e["id"], "format": idea["fmt"], "phrase": idea["phrase"],
            "src": idea["src"], "score": idea["score"], "title": a["title"], "anchor": a.get("anchor", "")[:40],
            "pin_title": a["pin_title"][:100], "pin_title_alt": (a["pin_title_alt"] or a["title"])[:100],
            "pin_description": a["pin_description"][:480], "description": a["meta_description"][:160],
            "review": {"score": r["score"], "useful": r["useful"]}, "preview": bool(prev)}
    with open(os.path.join(folder, "tresc.json"), "w", encoding="utf-8") as f:  # do odświeżenia strony bez ponownego AI
        json.dump(a, f, ensure_ascii=False)
    state["items"].append(item)
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(page_html(item, a, e, related_for(item, state)))
    state["ideas"].get(idea["phrase"], {})["done"] = today.isoformat()
    if idea["src"] == "biuro":
        try:
            import biuro
            biuro.record_use("druk", idea["phrase"], e["id"], today, ref=slug)
        except Exception as ex:
            print("Warsztat → biuro:", ex)
    print(f"Warsztat: „{a['title']}” ({FORMAT_PL[idea['fmt']]}, {e['id']}) ← „{idea['phrase']}” [{idea['src']}] · kontroler {r['score']}/10")
    return item


# ------------------------------------------------------------------ 4. księgowy

def evaluate(state, today):
    g = load(os.path.join(DATA, "gsc.json"), {}).get("last", {})
    gdate = g.get("date")
    pages = g.get("pages", {})
    pin = load(os.path.join(DATA, "pinterest.json"), {})
    done = []
    for i in state["items"]:
        url = f"{SITE}/{OUT}/{i['slug']}/"
        st = pages.get(url, {"impressions": 0, "clicks": 0})
        i["google"] = {"impressions": st.get("impressions", 0), "clicks": st.get("clicks", 0)}
        if "reward" in i or not gdate or (dt.date.fromisoformat(gdate) - dt.date.fromisoformat(i["date"])).days < EVAL_DAYS:
            continue
        m = {}
        for t in pin.get("top", []) if not pin.get("errors") else []:
            if url in t.get("link", ""):
                for k, v in t.get("metrics", {}).items():
                    m[k] = m.get(k, 0) + v
        r = min(1.0, st.get("impressions", 0) / 40 + st.get("clicks", 0) / 3 + m.get("OUTBOUND_CLICK", 0) / 3 + m.get("SAVE", 0) / 6)
        i["reward"] = round(r, 2)
        for key, bucket in ((i["format"], "fmt"), (i["ebook"], "book")):
            s = state[bucket].setdefault(key, {"a": 1.0, "b": 1.0, "n": 0})
            s["a"] += r
            s["b"] += 1 - r
            s["n"] += 1
        done.append(i)
        print(f"Warsztat/księgowy: „{i['title']}” → {st.get('impressions', 0)} wyśw., {st.get('clicks', 0)} klik. → {r:.2f}")
    return done


# ------------------------------------------------------------------ przebieg dzienny

def run(day, brand, suggest=None, gen=None, rev=None, force=False):
    state = load(STORE, None) or empty()
    for k, v in empty().items():
        state.setdefault(k, v)
    asked = scout(state, brand, day, suggest)
    nb, ng = from_biuro(state, day), from_gsc(state, day)
    evaluate(state, day)
    ranked = rank(state, brand, day)
    state["queue"] = ranked[:12]
    made = None
    try:  # Nadzorca wymusza materiał, gdy od tygodnia nic nie powstało
        import nadzorca
        force = force or "force_druk" in nadzorca.flags()
    except Exception:
        pass
    due = day.weekday() in MAKE_DAYS or not state["items"] or force
    if due and not any(i["date"] == day.isoformat() for i in state["items"]):
        if not os.environ.get("GEMINI_API_KEY") and gen is None:
            print("Warsztat: brak GEMINI_API_KEY – tylko research")
        else:
            for idea in ranked[:3]:  # jeśli kontroler odrzuci, próbujemy następny pomysł
                made = make(state, idea, brand, day, gen, rev)
                if made:
                    break
    if state["items"]:
        hub(state, brand)
    state["log"] = (state["log"] + [{"date": day.isoformat(), "asked": asked, "ideas": len(state["ideas"]), "biuro": nb, "gsc": ng,
                                      "made": made["slug"] if made else None}])[-60:]
    for ph in [p for p, it in state["ideas"].items() if it["src"] != "seed" and not it.get("done")
               and (day - dt.date.fromisoformat(it.get("last", it["first"]))).days > 120]:
        del state["ideas"][ph]  # stare, niepotwierdzone pomysły wypadają
    save(state)
    print(f"Warsztat: {len(state['ideas'])} pomysłów (podpowiedzi: {asked} zapytań, biuro: {nb}, Google: {ng}), "
          f"gotowych rzeczy: {len(state['items'])}" + (f", dziś: {made['title']}" if made else ""))
    return state


# ------------------------------------------------------------------ dla reszty automatu

def urls():
    st = load(STORE, {})
    out = [(f"{SITE}/{OUT}/", None)] if st.get("items") else []
    return out + [(f"{SITE}/{OUT}/{i['slug']}/", i["date"]) for i in st.get("items", [])]


def pins(base, today):
    """Dwa piny na każdą rzecz: w dniu powstania i drugi wariant po ALT_PIN_AFTER dniach."""
    out = []
    brand = load(os.path.join(DATA, "ebooks.json"), {"ebooks": []})
    books = {e["id"]: e for e in brand["ebooks"]}
    for i in load(STORE, {}).get("items", []):
        bt = [t if t.startswith("#") else "#" + t for t in books.get(i["ebook"], {}).get("hashtags", [])][:3]
        tags = ["#doDruku", "#planer"] + bt + ([brand["brand_tag"]] if brand.get("brand_tag") else [])
        alt = (dt.date.fromisoformat(i["date"]) + dt.timedelta(days=ALT_PIN_AFTER)).isoformat()
        for d, title, img, n in ((i["date"], i["pin_title"], "pin.jpg", 1), (alt, i["pin_title_alt"], "pin2.jpg", 2)):
            if d <= today and os.path.exists(os.path.join(DOCS, OUT, i["slug"], img)):
                out.append({"date": d, "ebook": i["ebook"], "pin_title": title, "pin_description": i["pin_description"],
                            "link": f"{base}/{OUT}/{i['slug']}/?utm_source=pinterest&utm_medium=pin&utm_campaign=druk&utm_content=pin{n}",
                            "img": f"{base}/{OUT}/{i['slug']}/{img}", "hashtags": tags})
    return out


def items():
    return load(STORE, {}).get("items", [])


def section(today):
    st = load(STORE, {})
    if not st:
        return ('<section><h2>🛠️ Warsztat</h2><p class="note">Rusza przy najbliższym przebiegu: zbiera hasła „do druku” i w poniedziałki '
                'oraz czwartki robi darmowy materiał do druku (plan, tabela, lista, tracker, karta pracy).</p></section>')
    rows = "".join(f'<tr><td>{i["date"][8:]}.{i["date"][5:7]}</td><td><a href="{SITE}/{OUT}/{i["slug"]}/">{html.escape(i["title"])}</a></td>'
                   f'<td>{FORMAT_PL[i["format"]]}</td><td>{html.escape(i["phrase"])}<br><small>{i["src"]}</small></td>'
                   f'<td>{(i.get("google") or {}).get("impressions", "—")} / {(i.get("google") or {}).get("clicks", "—")}</td>'
                   f'<td>{i["reward"] if "reward" in i else "po 28 dniach"}</td></tr>' for i in reversed(st.get("items", [])))
    q = "".join(f'<li>„{html.escape(x["phrase"])}” – {FORMAT_PL[x["fmt"]]}, {x["ebook"]} <small>({x["src"]}, {x["score"]})</small></li>'
                for x in st.get("queue", [])[:6])
    rej = st.get("rejected", [])[-3:]
    return (f'<section><h2>🛠️ Warsztat – darmowe materiały do druku</h2>'
            f'<p class="note">Zbiera hasła, przy których ludzie chcą gotowej rzeczy („do druku”, „tabela”, „plan”…), i 2× w tygodniu robi PDF ze stroną i pinami. '
            f'Pomysłów w banku: {len(st.get("ideas", {}))}.</p>'
            + (f'<table><tr><th>Data</th><th>Materiał</th><th>Format</th><th>Hasło · źródło</th><th>Google wyśw./klik.</th><th>Ocena</th></tr>{rows}</table>' if rows else "")
            + (f'<p><b>Następne w kolejce:</b></p><ul>{q}</ul>' if q else "")
            + ("<p class=\"note\">Ostatnio odrzucone przez kontrolera: " + "; ".join(html.escape(f"„{r['phrase']}” ({r['why'][:60]})") for r in rej) + "</p>" if rej else "")
            + "</section>")


def health_item():
    st = load(STORE, {})
    if not st:
        return None
    its = st.get("items", [])
    last = max((i["date"] for i in its), default=None)
    txt = f"{len(its)} materiałów do druku, {len(st.get('ideas', {}))} pomysłów w banku"
    if last:
        txt += f"; ostatni: {last}"
    age = (dt.date.today() - dt.date.fromisoformat(last)).days if last else None
    status = "warn" if age is not None and age > 10 else ("ok" if its else "info")
    return (status, "Warsztat (do druku)", txt + ("; od 10+ dni nic nowego – sprawdź logi (AI/kontroler)" if status == "warn" else ""))


if __name__ == "__main__":
    import sys
    brand = load(os.path.join(DATA, "ebooks.json"), None)
    run(dt.date.today(), brand, force="--force" in sys.argv)
