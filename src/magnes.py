"""Magnes ruchu – codziennie świeże piny, które prowadzą ludzi na górę lejka (darmowe checklisty, kalkulatory, artykuły).

Jak działa (raz dziennie, `python src/main.py magnes`):
1. Katalog celów: darmowe checklisty, darmowe kalkulatory, artykuły z bloga, strony „zajrzyj do środka”.
2. Wybór celów na dziś (PER_DAY): pierwszeństwo mają darmowe rzeczy (zapis na maila), poradniki główne,
   cele dawno nie pinowane i te, z których Pinterest już dał wejścia na stronę. Ten sam cel – najwyżej raz na GAP dni.
3. Hasło: prawdziwe podpowiedzi wyszukiwarki dla tematu celu (to, co ludzie wpisują); każdy nowy pin celuje w inne hasło,
   więc ta sama strona pojawia się w wielu wyszukiwaniach. Hasło musi pasować do treści strony.
4. Tekst pina pisze AI tylko na podstawie treści strony (bez wymyślonych liczb i obietnic); bez AI – gotowy szablon.
5. Grafika: nowy wygląd, którego ten poradnik jeszcze nie miał (Pinterest premiuje „świeże” piny, nie kopie).
6. Pin trafia do kanałów RSS (Pinterest pobiera je sam), link ma oznaczenie utm_campaign=magnes do pomiaru.
7. Na stronach artykułów i kalkulatorów wstawia dopasowaną ramkę „pobierz darmową checklistę”, żeby ruch z pinów
   od razu trafiał do zapisu na maila.
Bez auto-obserwowania, komentowania i wysyłania wiadomości – tylko własne piny, zgodnie z zasadami Pinteresta.
"""
import datetime as dt
import glob
import hashlib
import html
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
STORE = os.path.join(ROOT, "data", "magnes.json")
PINS_DATA = os.path.join(ROOT, "data", "pinterest.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
PER_DAY = 3          # nowe piny dziennie (razem z pozostałymi to ok. 5 dziennie – rytm, który Pinterest lubi)
GAP = 5              # ten sam cel najwcześniej po tylu dniach (zawsze z nową grafiką i tekstem)
BLOG_FRESH = 25      # nowy artykuł ma przez pierwsze tygodnie własne piny – magnes bierze go później
KEEP_DAYS = 60       # grafiki starszych pinów usuwamy (Pinterest ma już swoją kopię)
CORE = ["oszczedzanie", "budzet", "gotowanie", "cv", "rozmowa", "stewardessa"]
import katalog  # noqa: E402
CORE = katalog.core(CORE)  # + poradniki z kierunku głównego dodane przez Katalogowego
KIND_W = {"lista": 1.4, "druk": 1.4, "narzedzie": 1.3, "artykul": 1.0, "poradnik": 0.6}
FOOTER = {"lista": "Darmowa checklista PDF · zlotestudio.pl", "druk": "Darmowe PDF do druku · zlotestudio.pl", "narzedzie": "Darmowy kalkulator · zlotestudio.pl",
          "artykul": "Poradnik na blogu · zlotestudio.pl", "poradnik": "Zajrzyj do środka · zlotestudio.pl"}
SEEDS = {"cv": "jak napisać cv", "budzet": "budżet domowy", "nauka": "jak się uczyć", "bieganie": "bieganie dla początkujących",
         "stewardessa": "rekrutacja na stewardessę", "oszczedzanie": "jak oszczędzać pieniądze", "przemysliwanie": "jak przestać myśleć",
         "rozmowa": "rozmowa kwalifikacyjna", "gotowanie": "tanie obiady",
         "plan-oszczedzania": "wyzwanie 52 tygodnie", "poduszka-finansowa": "poduszka finansowa",
         "plan-splaty-dlugow": "spłata długów", "ile-godzin-pracy": "ile godzin pracy",
         "obiady-na-tydzien": "obiady na cały tydzień", "pytania-na-rozmowie-kwalifikacyjnej": "pytania na rozmowie kwalifikacyjnej"}

for _k, _v in katalog.extra("seed").items():
    SEEDS.setdefault(_k, _v)

PIN_SCHEMA = {"type": "OBJECT", "properties": {"title": {"type": "STRING"}, "description": {"type": "STRING"},
                                                "hook": {"type": "STRING"}},
              "required": ["title", "description", "hook"]}


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def save(data):
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-ząćęłńóśźż]{4,}", (text or "").lower())}


def _cover(a, b):
    sa = _stems(a)
    return len(sa & _stems(b)) / len(sa) if sa else 0.0


def _text(path, limit=3000):
    if not os.path.exists(path):
        return ""
    page = open(path, encoding="utf-8").read()
    page = re.sub(r"<!--LEAD-->.*?<!--/LEAD-->|<!--LEADM-->.*?<!--/LEADM-->|<!--SOCIAL-->.*?<!--/SOCIAL-->", " ", page, flags=re.S)
    page = re.sub(r"<(script|style|head)[^>]*>.*?</\1>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()[:limit]


# ------------------------------------------------------------------ katalog celów

def checklists():
    return load(os.path.join(ROOT, "tools", "checklists.json"), {})


def catalog(brand, today):
    books = {e["id"]: e for e in brand["ebooks"]}
    out = []
    for cid, c in checklists().items():
        if cid not in books:
            continue
        items = " ".join(i for _, g in c.get("groups", []) for i in g)
        out.append({"id": f"lista:{cid}", "kind": "lista", "ebook": cid, "url": f"{SITE}/checklisty/",
                    "title": c["title"], "seed": SEEDS.get(cid, c["title"]),
                    "text": f"Darmowa checklista PDF „{c['title']}” – {c.get('sub', '')}. Na liście: {items}"[:3000]})
    import narzedzia
    seen = set()
    for slug, title, desc, board, _ in narzedzia.PINS:
        if slug in seen or board not in books:
            continue
        seen.add(slug)
        page = os.path.join(DOCS, "narzedzia", slug, "index.html")
        if not os.path.exists(page):
            continue
        out.append({"id": f"narzedzie:{slug}", "kind": "narzedzie", "ebook": board, "url": f"{SITE}/narzedzia/{slug}/",
                    "title": title, "seed": SEEDS.get(slug, title), "text": f"{desc} {_text(page)}"[:3000]})
    import warsztat  # materiały do druku – po swoich dwóch pinach (dzień 0 i 10) magnes daje im kolejne
    for i in warsztat.items():
        page = os.path.join(DOCS, warsztat.OUT, i["slug"], "index.html")
        if i["ebook"] not in books or not os.path.exists(page) or (today - dt.date.fromisoformat(i["date"])).days < BLOG_FRESH:
            continue
        out.append({"id": f"druk:{i['slug']}", "kind": "druk", "ebook": i["ebook"], "url": f"{SITE}/{warsztat.OUT}/{i['slug']}/",
                    "title": i["title"], "seed": i["phrase"], "text": f"Darmowy PDF do druku: {i['title']}. {_text(page)}"[:3000]})
    for b in load(os.path.join(ROOT, "data", "blog.json"), []):
        if b["ebook"] not in books or (today - dt.date.fromisoformat(b["date"])).days < BLOG_FRESH:
            continue
        page = os.path.join(DOCS, "blog", b["slug"], "index.html")
        if not os.path.exists(page):
            continue
        out.append({"id": f"artykul:{b['slug']}", "kind": "artykul", "ebook": b["ebook"], "url": f"{SITE}/blog/{b['slug']}/",
                    "title": b["title"], "seed": b.get("keyword") or b["title"], "text": _text(page)})
    import inside
    for e in brand["ebooks"]:
        page = os.path.join(DOCS, "poradnik", inside.slug(e), "index.html")
        if not os.path.exists(page):
            continue
        out.append({"id": f"poradnik:{e['id']}", "kind": "poradnik", "ebook": e["id"], "url": inside.url(e),
                    "title": e["title"], "seed": SEEDS.get(e["id"], e["title"]),
                    "text": f"{e['title']}. Dla: {e.get('audience', '')}. {_text(page)}"[:3000]})
    return out


# ------------------------------------------------------------------ wybór celów

def performance(dest_url):
    """Wejścia i zapisania z pinów prowadzących na ten adres (najlepsze piny z API Pinteresta, jeśli działa)."""
    top = load(PINS_DATA, {}).get("top", [])
    path = dest_url.replace(SITE, "")
    val = 0.0
    for p in top:
        link = p.get("link") or ""
        if path and path in link:
            m = p.get("metrics") or {}
            val += 3 * m.get("OUTBOUND_CLICK", 0) + m.get("SAVE", 0) + m.get("IMPRESSION", 0) / 100
    return 1 + min(1.0, val / 20)


def choose(cands, history, today, n=PER_DAY):
    last = {}
    for p in history:
        last[p["dest"]] = max(last.get(p["dest"], ""), p["date"])

    def score(d):
        since = (today - dt.date.fromisoformat(last[d["id"]])).days if d["id"] in last else 60
        if since < GAP:
            return None
        h = int(hashlib.md5(f"{today}{d['id']}".encode()).hexdigest()[:6], 16) / 0xFFFFFF
        return KIND_W[d["kind"]] * (1.3 if d["ebook"] in CORE else 1.0) * performance(d["url"]) * (1 + min(since, 60) / 30) * (0.85 + 0.3 * h)

    scored = sorted(((s, d) for d in cands if (s := score(d)) is not None), key=lambda x: -x[0])
    picked, ebooks = [], set()
    for s, d in scored:  # najpierw różne poradniki, potem reszta
        if d["ebook"] not in ebooks:
            picked.append(d)
            ebooks.add(d["ebook"])
        if len(picked) == n:
            return picked
    for s, d in scored:
        if d not in picked:
            picked.append(d)
        if len(picked) == n:
            break
    return picked


def phrase(dest, history, suggest=None):
    """Hasło z podpowiedzi wyszukiwarki, którego ten cel jeszcze nie używał i które pasuje do treści strony."""
    used = {p.get("phrase", "").lower() for p in history if p["dest"] == dest["id"]}
    try:  # najpierw hasło od Biura słów kluczowych (sprawdzone, z oceną popytu i strategią)
        import biuro
        got = biuro.for_magnes(dest, used | {p.get("phrase", "").lower() for p in history[-30:]})
        if got:
            return got[0], "biuro:" + got[1]
    except Exception as e:
        print("Magnes: biuro niedostępne:", e)
    if suggest is None:
        import blog
        suggest = blog.suggest
    try:
        options = suggest(dest["seed"]) or []
    except Exception as e:
        print("Magnes: podpowiedzi niedostępne:", e)
        options = []
    body = f"{dest['title']} {dest['text']}"
    seed, words = _stems(dest["seed"]), _stems(body)
    for o in options:
        o = o.strip().lower()
        extra = _stems(o) - seed  # każde słowo spoza tematu musi być na stronie (np. „kryptowaluty” odpada)
        if 2 <= len(o.split()) <= 7 and o not in used and _cover(o, body) >= 0.6 and extra <= words:
            return o, "google"
    for o in [dest["seed"].lower(), dest["title"].lower()]:
        if o not in used:
            return o, "temat"
    return dest["seed"].lower(), "temat"


# ------------------------------------------------------------------ tekst i grafika

def _clean(s, limit):
    s = re.sub(r"\s+", " ", (s or "").replace("#", "")).strip()
    return s if len(s) <= limit else s[:limit - 1].rsplit(" ", 1)[0].rstrip(",;:–-") + "…"


def write_text(dest, ph, ebook, gen=None):
    kind = {"lista": "darmowa checklista PDF do wydruku (zapis na e-mail)", "narzedzie": "darmowy kalkulator online bez logowania",
            "artykul": "darmowy artykuł poradnikowy na blogu", "poradnik": "strona z podglądem płatnego poradnika PDF",
            "druk": "darmowy PDF do wydruku do pobrania od razu, bez zapisu"}[dest["kind"]]
    prompt = f"""Napisz tekst pina na Pinterest po polsku. Pin prowadzi do: {kind} – „{dest['title']}”.
Hasło, które ludzie wpisują w wyszukiwarkę: „{ph}”.

Treść strony (używaj WYŁĄCZNIE faktów stąd, nic nie dopisuj):
{dest['text'][:2500]}

Zasady:
- title: max 95 znaków, zaczyna się od hasła (może być lekko odmienione), konkretna korzyść, bez emoji i hashtagów,
- description: 250-450 znaków, hasło w pierwszym zdaniu, 2-3 pokrewne frazy naturalnie w tekście, co konkretnie dostanie osoba po kliknięciu,
  na końcu „Zapisz pina na później.”, bez hashtagów,
- hook: max 55 znaków, krótkie zdanie na grafikę, inne niż title, budzi ciekawość, bez emoji,
- bez wymyślonych liczb, statystyk, opinii i obietnic zarobku; bez nazw banków i produktów finansowych; bez porad medycznych i prawnych,
- ton: życzliwy, konkretny, jak od koleżanki, która to ogarnęła."""

    def ok(out):
        return (out and 20 <= len(out.get("title", "")) <= 110 and 180 <= len(out.get("description", "")) <= 520
                and 8 <= len(out.get("hook", "")) <= 70 and _cover(ph, out["title"] + " " + out["description"][:160]) >= 0.5
                and "#" not in out["title"])

    out = None
    if gen is None:
        import content
        gen = lambda p: content.from_gemini(p, PIN_SCHEMA, check=ok, temperature=0.8)  # noqa: E731
    try:
        out = gen(prompt)
    except Exception as e:
        print("Magnes: AI niedostępne:", e)
    if out and ok(out):
        return {"title": _clean(out["title"], 100), "description": _clean(out["description"], 480), "hook": _clean(out["hook"], 60), "ai": True}
    head = ph[:1].upper() + ph[1:]
    tail = {"lista": "darmowa checklista PDF", "narzedzie": "darmowy kalkulator", "artykul": "poradnik krok po kroku",
            "poradnik": "zajrzyj do środka", "druk": "darmowe PDF do druku"}[dest["kind"]]
    desc = {"lista": f"{head}? Pobierz darmową checklistę „{dest['title']}” – krótka lista do wydruku i odhaczania, wyślemy ją na Twój e-mail.",
            "narzedzie": f"{head}? Policz to w darmowym kalkulatorze Złote Studio: {dest['title']}. Bez logowania, wynik od razu, z tabelą do wydruku.",
            "artykul": f"{head} – praktyczny poradnik krok po kroku: {dest['title']}. Konkretne kroki i przykłady, bez lania wody.",
            "poradnik": f"{head} – zajrzyj do środka poradnika PDF „{ebook['title']}”: spis treści i fragment, zanim zdecydujesz.",
            "druk": f"{head}? Pobierz za darmo „{dest['title']}” – gotowy PDF do wydrukowania i wypełnienia, bez zakładania konta."}[dest["kind"]]
    return {"title": _clean(f"{head} – {tail}", 100), "description": _clean(desc + " Zapisz pina na później.", 480),
            "hook": _clean(dest["title"], 60), "ai": False}


def _tags(dest, ebook):
    base = [t for t in ebook.get("hashtags", []) if t.lower() != "#złotestudio"][:3]
    extra = {"lista": ["#darmowepdf"], "druk": ["#doDruku"], "narzedzie": ["#kalkulator"]}.get(dest["kind"], [])
    return (extra + base)[:4] + ["#złotestudio"]


def image(dest, ebook, hook, day, n, history):
    import render
    used = [p["style"] for p in history if p.get("ebook") == ebook["id"] and p.get("style")][-40:]
    st = render.pick_style(int(hashlib.md5(f"{day}{dest['id']}{n}".encode()).hexdigest()[:8], 16), used)
    rel = f"magnes/{day}/{n}.jpg"
    path = os.path.join(DOCS, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    render.cover_card(ebook, hook, FOOTER[dest["kind"]], (1000, 1500), path, st)
    return rel, render.style_key(st)


def link(dest, day, n):
    sep = "&" if "?" in dest["url"] else "?"
    camp = f"&utm_term={dest['ebook']}" if dest["kind"] == "lista" else ""
    return f"{dest['url']}{sep}utm_source=pinterest&utm_medium=pin&utm_campaign=magnes&utm_content={day}-{n}{camp}"


# ------------------------------------------------------------------ dopasowana ramka zapisu na stronach

def _box(cid):
    c = checklists().get(cid)
    if not c:
        return ""
    return ('<!--LEADM--><aside style="margin:28px 0;padding:18px 20px;background:#fff8e6;border:2px solid #e6c36a;border-radius:14px;'
            'font-family:system-ui,sans-serif"><strong style="font-size:18px;color:#113d34">🎁 Darmowa checklista PDF: '
            f'„{html.escape(c["title"])}”</strong><p style="margin:6px 0 12px;font-size:15px;color:#444">{html.escape(c.get("sub", ""))} – '
            'do wydruku i odhaczania. Wyślemy ją na Twój e-mail razem z pozostałymi checklistami.</p>'
            '<a href="#checklisty" style="display:inline-block;background:#113d34;color:#f7f1e2;padding:12px 18px;border-radius:10px;'
            'font-weight:700;text-decoration:none">Pobierz za darmo ↓</a></aside><!--/LEADM-->')


def _insert(page, box, anchors):
    if "<!--LEADM-->" in page:
        return re.sub(r"<!--LEADM-->.*?<!--/LEADM-->", lambda _: box, page, flags=re.S)
    if 'id="checklisty"' not in page:  # ramka przewija do formularza na dole – bez niego nie wstawiamy
        return page
    for a in anchors:
        i = page.find(a) if isinstance(a, str) else a(page)
        if i is not None and i > 0:
            return page[:i] + box + page[i:]
    return page


def _second_h2(page):
    first = page.find("<h2>")
    return page.find("<h2>", first + 4) if first >= 0 else -1


def boxes():
    """Wstawia/odświeża ramkę z checklistą dopasowaną do tematu: artykuły (po pierwszej sekcji) i kalkulatory."""
    changed = 0
    targets = [(os.path.join(DOCS, "blog", b["slug"], "index.html"), b["ebook"], ['<h2 id="s2">', "<h2>Najczęstsze pytania"])
               for b in load(os.path.join(ROOT, "data", "blog.json"), [])]
    import narzedzia
    tool_book = {}
    for slug, _, _, board, _ in narzedzia.PINS:
        tool_book.setdefault(slug, board)
    targets += [(os.path.join(DOCS, "narzedzia", s, "index.html"), b, [_second_h2, "<h2>Najczęstsze pytania"]) for s, b in tool_book.items()]
    for path, cid, anchors in targets:
        if not os.path.exists(path):
            continue
        box = _box(cid)
        if not box:
            continue
        page = open(path, encoding="utf-8").read()
        new = _insert(page, box, anchors)
        if new != page:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)
            changed += 1
    return changed


# ------------------------------------------------------------------ przebieg dzienny

def cleanup(state, today):
    keep = KEEP_DAYS
    try:  # nadzorca skraca czas trzymania grafik, gdy strona rośnie
        import nadzorca
        keep = nadzorca.flags().get("magnes_keep", {}).get("days", KEEP_DAYS)
    except Exception:
        pass
    limit = (today - dt.timedelta(days=keep)).isoformat()
    for d in glob.glob(os.path.join(DOCS, "magnes", "*")):
        if os.path.basename(d) < limit:
            shutil.rmtree(d, ignore_errors=True)
    for p in state["pins"]:
        if p["date"] < limit:
            p["archived"] = True


def run(day, brand, suggest=None, gen=None):
    state = load(STORE, {"pins": []})
    books = {e["id"]: e for e in brand["ebooks"]}
    today = day.isoformat()
    cleanup(state, day)
    if any(p["date"] == today for p in state["pins"]):
        print("Magnes: dzisiejsze piny już są")
    else:
        dests = choose(catalog(brand, day), state["pins"], day)
        for n, dest in enumerate(dests, 1):
            ebook = books[dest["ebook"]]
            ph, src = phrase(dest, state["pins"], suggest)
            txt = write_text(dest, ph, ebook, gen)
            try:
                img, style = image(dest, ebook, txt["hook"], today, n, state["pins"])
            except Exception as e:
                print("Magnes: grafika się nie udała:", e)
                continue
            state["pins"].append({"date": today, "n": n, "dest": dest["id"], "kind": dest["kind"], "ebook": dest["ebook"],
                                  "phrase": ph, "phrase_source": src, "title": txt["title"], "description": txt["description"],
                                  "hook": txt["hook"], "ai": txt["ai"], "img": img, "style": style, "link": link(dest, today, n),
                                  "dest_title": dest["title"], "url": dest["url"], "hashtags": _tags(dest, ebook)})
            print(f"Magnes: pin {n} → {dest['kind']} „{dest['title']}” · hasło „{ph}” ({src}) · {'AI' if txt['ai'] else 'szablon'}")
        save(state)
    print("Magnes: ramki z checklistą na stronach:", boxes())
    return state


def pins(base, today):
    """Piny magnesu do kanałów RSS (tylko te, których grafika jeszcze jest)."""
    out = []
    for p in load(STORE, {"pins": []})["pins"]:
        if p["date"] > today or p.get("archived") or not os.path.exists(os.path.join(DOCS, p["img"])):
            continue
        out.append({"date": p["date"], "ebook": p["ebook"], "pin_title": p["title"], "pin_description": p["description"],
                    "link": p["link"], "img": f"{base}/{p['img']}", "hashtags": p["hashtags"]})
    return out


# ------------------------------------------------------------------ raport

KIND_PL = {"lista": "checklista", "druk": "do druku", "narzedzie": "kalkulator", "artykul": "artykuł", "poradnik": "poradnik"}


def section(today):
    pins_ = load(STORE, {"pins": []})["pins"]
    if not pins_:
        return ('<section><h2>🧲 Magnes ruchu</h2><p class="note">Bot rusza przy najbliższym przebiegu automatu: '
                f"codziennie {PER_DAY} świeże piny prowadzące do darmowych checklist, kalkulatorów i artykułów.</p></section>")
    week = (today - dt.timedelta(days=7)).isoformat()
    last7 = [p for p in pins_ if p["date"] > week]
    google = sum(1 for p in pins_ if p.get("phrase_source") == "google")
    top = load(PINS_DATA, {}).get("top", [])
    clicks = {}
    for t in top:
        if "utm_campaign=magnes" in (t.get("link") or ""):
            m = t.get("metrics") or {}
            k = next((p["kind"] for p in pins_ if p["link"] == t["link"]), "?")
            c = clicks.setdefault(k, [0, 0, 0])
            c[0] += m.get("IMPRESSION", 0)
            c[1] += m.get("SAVE", 0)
            c[2] += m.get("OUTBOUND_CLICK", 0)
    import zasiegi
    tiles = zasiegi._tiles([("Pinów od startu", len(pins_), ""), ("Nowe piny (7 dni)", len(last7), ""),
                            ("Różnych stron w lejku", len({p["dest"] for p in pins_}), ""),
                            ("Hasła z podpowiedzi Google", google, "")])
    rows = "".join(
        f'<tr><td>{p["date"][8:]}.{p["date"][5:7]}</td><td>{KIND_PL.get(p["kind"], p["kind"])}</td>'
        f'<td><a href="{html.escape(p["url"])}" target="_blank" rel="noopener">{html.escape(p["dest_title"][:50])}</a></td>'
        f'<td>{html.escape(p["phrase"])}</td><td><a href="../{html.escape(p["img"])}" target="_blank">{html.escape(p["title"][:60])}</a></td></tr>'
        for p in sorted(pins_, key=lambda p: (p["date"], p["n"]), reverse=True)[:12])
    eff = ""
    if clicks:
        eff = ("<h3>Co daje najwięcej wejść</h3><div class=\"wrap\"><table><tr><th>Rodzaj celu</th><th>Wyświetlenia</th><th>Zapisania</th>"
               "<th>Wejścia na stronę</th></tr>" + "".join(
                   f"<tr><td>{KIND_PL.get(k, k)}</td><td>{v[0]}</td><td>{v[1]}</td><td>{v[2]}</td></tr>"
                   for k, v in sorted(clicks.items(), key=lambda x: -x[1][2])) + "</table></div>")
    return ('<section><h2>🧲 Magnes ruchu</h2><p>Codziennie świeże piny do darmowych checklist, kalkulatorów i artykułów – '
            "każdy pod inne hasło, które ludzie wpisują w wyszukiwarkę. Strony docelowe mają ramkę z darmową checklistą, "
            f"więc wejście z Pinteresta od razu może stać się zapisem na maila.</p>{tiles}"
            '<div class="wrap"><table><tr><th>Dzień</th><th>Rodzaj</th><th>Strona</th><th>Hasło</th><th>Pin</th></tr>'
            f"{rows}</table></div>{eff}"
            "<p><small>Wejścia z tych pinów mają w linku utm_campaign=magnes. Liczby wyświetleń i wejść pojawią się, "
            "gdy działa token Pinterest; bot sam zacznie wtedy częściej wybierać strony, które dają najwięcej wejść.</small></p></section>")
