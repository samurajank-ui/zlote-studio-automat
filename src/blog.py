"""Agent artykułów pod Google: pon., śr., pt. pisze poradnik na frazę wyszukiwania na podstawie fragmentu ebooka.

docs/blog/<slug>/index.html  – artykuł (indeksowany przez Google), na końcu propozycja ebooka
docs/blog/<slug>/pin.jpg     – grafika pina (artykuł trafia też do kanałów RSS Pinteresta)
docs/blog/index.html         – lista artykułów
docs/sitemap.xml             – mapa strony dla Google
data/blog.json               – historia artykułów
"""
import datetime as dt
import html
import json
import os
import re
import time
import urllib.parse
import urllib.request

import content
import render

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
STORE = os.path.join(ROOT, "data", "blog.json")
KEYWORDS = os.path.join(ROOT, "data", "keywords.json")
BLOG_DAYS = (0, 2, 4)  # pon., śr., pt.
REJECTED = os.path.join(ROOT, "data", "blog_odrzucone.json")
# kierunek „pieniądze i praca”: artykuły głównie o tych poradnikach, co 4. o pozostałych
CORE = ["oszczedzanie", "budzet", "gotowanie", "cv", "rozmowa", "stewardessa"]
import katalog  # noqa: E402
CORE = katalog.core(CORE)  # + poradniki z kierunku głównego dodane przez Katalogowego
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "meta_description": {"type": "STRING"},
        "intro": {"type": "STRING"},
        "sections": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "heading": {"type": "STRING"}, "body": {"type": "STRING"}}, "required": ["heading", "body"]}},
        "faq": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "question": {"type": "STRING"}, "answer": {"type": "STRING"}}, "required": ["question", "answer"]}},
        "key_points": {"type": "ARRAY", "items": {"type": "STRING"}},
        "cta": {"type": "STRING"},
        "pin_title": {"type": "STRING"},
        "pin_description": {"type": "STRING"},
    },
    "required": ["title", "meta_description", "intro", "key_points", "sections", "faq", "cta", "pin_title", "pin_description"],
}


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def slugify(text):
    tr = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")
    s = re.sub(r"[^a-z0-9]+", "-", text.translate(tr).lower()).strip("-")
    return s[:70].rstrip("-")


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-ząćęłńóśźż]{4,}", text.lower())}


def suggest(seed):
    """Podpowiedzi wyszukiwarki Google dla frazy (to, co ludzie naprawdę wpisują). Bez internetu: pusta lista."""
    out = []
    for suffix in ("", " dla", " bez", " czy", " ile", " jak"):
        q = urllib.parse.quote(seed + suffix)
        try:
            req = urllib.request.Request(f"https://suggestqueries.google.com/complete/search?client=firefox&hl=pl&gl=pl&q={q}",
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                out += json.loads(r.read().decode("utf-8", "replace"))[1]
        except Exception as e:
            print("Podpowiedzi Google niedostępne:", e)
            break
        time.sleep(0.5)
    return list(dict.fromkeys(o.strip() for o in out if o.strip()))


def _similar(a, b):
    sa, sb = _stems(a), _stems(b)
    return bool(sa and sb) and len(sa & sb) / len(sa | sb) >= 0.7


def _coverage(phrase, chunks):
    """Jaką część słów frazy zawiera najlepszy fragment poradnika: (pokrycie 0–1, fragment)."""
    ps = _stems(phrase)
    best_ch, best = None, -1.0
    for ch in chunks:
        c = len(ps & _stems(ch)) / max(1, len(ps))
        if c > best:
            best_ch, best = ch, c
    return best, best_ch


def choose(brand, posts, today=None):
    """Ebook z najmniejszą liczbą artykułów (głównie z kierunku „pieniądze i praca”); fraza z długiego ogona,
    którą treść ebooka naprawdę pokrywa; najlepszy fragment. Odrzucone niedawno frazy i poradniki są pomijane."""
    kw = load(KEYWORDS, {})
    today = today or dt.date.today()
    rej = [r for r in load(REJECTED, []) if (today - dt.date.fromisoformat(r["date"])).days <= 14]
    blocked = {e for e in {r["ebook"] for r in rej} if sum(r["ebook"] == e for r in rej) >= 2}
    count = {e["id"]: sum(p["ebook"] == e["id"] for p in posts) for e in brand["ebooks"]}
    last = {p["ebook"]: p["date"] for p in posts}
    side_turn = len(posts) >= 3 and not any(p["ebook"] not in CORE for p in posts[-3:])  # 3 × główne, potem 1 × pozostałe
    pool = [e for e in brand["ebooks"] if (e["id"] not in CORE) == side_turn and e["id"] not in blocked] \
        or [e for e in brand["ebooks"] if e["id"] not in blocked] or brand["ebooks"]
    ebook = min(pool, key=lambda e: (count[e["id"]], last.get(e["id"], ""), e["id"]))
    used = [p["keyword"] for p in posts] + [r["keyword"] for r in rej]
    import google_boty
    done_titles = used + [p.get("title", "") for p in posts]
    for _ in range(3):  # najwyżej 3 tematy z kolejki na próbę – za słabo pokryte odkładamy
        queued = google_boty.queue_next(today, done_titles)
        if not queued:
            break
        qe = next((e for e in brand["ebooks"] if e["id"] == queued["ebook"]), None)
        if not qe:
            google_boty.queue_skip(queued, "nieznany poradnik")
            continue
        qchunks = content.book_chunks(qe["id"])
        if qchunks:
            cover = lambda ph: _coverage(ph, qchunks)  # noqa: E731
        else:  # bez pełnej treści poradnika (brak klucza) nie odrzucamy tematu – sprawdzi go redaktor
            cover = lambda ph: (1.0, qe["contents"])  # noqa: E731
        pick = google_boty.refine(queued["keyword"], suggest, cover, avoid=used)
        if pick:
            phrase, chunk, validated = pick
            google_boty.queue_mark(queued, phrase, validated)
            print(f"Temat z kolejki ({queued['source']}): {queued['reason']}")
            if phrase != queued["keyword"]:
                print(f"  podpowiedzi Google: „{queued['keyword']}” → „{phrase}”")
            print("  " + ("potwierdzone w podpowiedziach Google" if validated else "brak w podpowiedziach Google – piszemy, ale ruch może być mały"))
            return qe, phrase, queued["keyword"], chunk, [p["title"] for p in posts if p["ebook"] == qe["id"]]
        google_boty.queue_skip(queued, "poradnik ma za mało treści na ten temat")
        print(f"Temat z kolejki pominięty (za mało treści w poradniku): „{queued['keyword']}”")
    used_seeds = [p.get("seed", p["keyword"]) for p in posts if p["ebook"] == ebook["id"]]
    seeds = ([k for k in kw.get(ebook["id"], []) if k not in used_seeds] or kw.get(ebook["id"], []))[:3]
    chunks = content.book_chunks(ebook["id"]) or [ebook["contents"]]

    def coverage(phrase):
        return _coverage(phrase, chunks)

    cands = []
    try:  # hasła z Biura słów kluczowych – sprawdzone w wyszukiwarce, z oceną popytu – mają pierwszeństwo
        import biuro
        for ph in biuro.signals().get(ebook["id"], {}).get("phrases", []):
            if 3 <= len(ph.split()) <= 8:
                cands.append((ph, ph, -2))
    except Exception as e:
        print("Biuro:", e)
    for si, seed in enumerate(seeds):
        cands.append((seed, seed, si * 3))
        for pi, phrase in enumerate(suggest(seed)[:30]):
            words = len(phrase.split())
            if words < 3 or words > 8 or re.search(r"\b(19|20)\d\d\b|pdf|chomikuj|allegro|olx", phrase.lower()):
                continue
            cands.append((phrase, seed, si * 3 + pi * 0.1))
    best = None
    rank_of = {p: r for p, _, r in cands}
    for phrase, seed, rank in cands:
        if any(_similar(phrase, u) for u in used):
            continue
        cov, ch = coverage(phrase)
        if cov < 0.6:  # ebook musi naprawdę mieć treść na ten temat
            continue
        longtail = 1.0 if 3 <= len(phrase.split()) <= 6 and (phrase != seed or rank == -2) else 0.0
        score = cov * 2 + longtail - rank * 0.05
        if not best or score > best[0]:
            best = (score, phrase, seed, ch)
    if not best:
        seed = seeds[0] if seeds else ebook["title"]
        best = (0, seed, seed, coverage(seed)[1])
    _, keyword, seed, chunk = best
    if seed == keyword and rank_of.get(keyword) == -2:
        import biuro
        biuro.record_use("blog", keyword, ebook["id"], today)
        print(f"Temat z Biura słów kluczowych: „{keyword}”")
    return ebook, keyword, seed, chunk, [p["title"] for p in posts if p["ebook"] == ebook["id"]]


def prompt(brand, ebook, keyword, chunk, avoid):
    source = f"""Fragment ebooka (główne źródło faktów):
<<<
{chunk}
>>>""" if chunk else f"Zawartość ebooka: {ebook['contents']}."
    avoid_txt = "\n".join(f"- {a}" for a in avoid[-30:]) or "- (brak)"
    return f"""Jesteś redaktorem bloga marki "{brand['brand']}", która sprzedaje praktyczne poradniki PDF po polsku.
Napisz artykuł poradnikowy pod wyszukiwanie w Google na frazę: "{keyword}".
Czytelnik: {ebook['audience']}. Artykuł promuje ebook "{ebook['title']}" ({ebook['price']}).
{source}

Zasady:
- naturalna polszczyzna, zwracasz się na "Ty", konkretnie, bez lania wody,
- title: max 65 znaków, zawiera frazę "{keyword}" (może być odmieniona), bez nazwy marki,
- meta_description: 130-155 znaków, zawiera frazę, zachęca do kliknięcia,
- intro: 2-3 zdania, fraza w pierwszym zdaniu; od razu daj czytelnikowi konkret, bez ogólników typu "w dzisiejszych czasach",
- key_points: 3-4 najważniejsze wnioski z artykułu, każdy max 110 znaków (ramka "W skrócie" na górze),
- odpowiedz na pytanie z frazy już w pierwszej sekcji, dalej rozwijaj; każda sekcja ma praktyczny krok, przykład lub checklistę,
- sections: 4-6 sekcji; heading to pytanie lub konkretna wskazówka (różne warianty frazy); body 120-220 słów, akapity oddzielone \\n\\n, listy jako linie zaczynające się od "- ",
- łącznie 800-1200 słów; wpleć naturalnie 3-5 pokrewnych fraz wyszukiwania,
- fakty, liczby i metody bierz z fragmentu; ogólnie znane, bezpieczne wskazówki są dozwolone, ale BEZ wymyślonych statystyk, badań, cytatów, nazw firm, kwot i obietnic efektów,
- nie przepisuj fragmentu dosłownie i nie zdradzaj całej metody – daj realną wartość, a pełny plan zostaw w ebooku,
- faq: 3 pytania, które ludzie wpisują w Google, odpowiedzi 2-3 zdania,
{('- WAŻNE: ' + ebook['rules'] + ',' + chr(10)) if ebook.get('rules') else ''}- cta: 1-2 zdania zachęcające do poradnika "{ebook['title']}", bez ceny i linku,
- pin_title: max 90 znaków, zaczyna się od frazy wyszukiwania, bez emoji,
- pin_description: 250-450 znaków, fraza w pierwszym zdaniu, pokrewne frazy, zachęta "Zapisz na później", bez hashtagów.
Tytuł musi być wyraźnie inny niż wcześniejsze artykuły:
{avoid_txt}
"""


REVIEW = {
    "type": "OBJECT",
    "properties": {"problems": {"type": "ARRAY", "items": {"type": "STRING"}}, "score": {"type": "INTEGER"}},
    "required": ["problems", "score"],
}


def review(a, keyword, chunk):
    """Drugi agent – redaktor: sprawdza fakty względem ebooka i jakość pod Google."""
    text = json.dumps({k: a[k] for k in ("title", "intro", "key_points", "sections", "faq")}, ensure_ascii=False)
    r = content.from_gemini(f"""Jesteś surowym redaktorem i weryfikatorem faktów. Oceń artykuł na frazę "{keyword}".
Źródło (fragment ebooka):
<<<
{chunk or "(brak – oceniaj tylko ogólną poprawność)"}
>>>
Artykuł (JSON):
{text}

Wypisz w "problems" każdy konkretny problem (max 8), np.:
- liczba, statystyka, badanie, nazwa firmy, kwota lub obietnica efektu, której nie ma w źródle,
- porada nieprawdziwa, ryzykowna lub sprzeczna ze źródłem,
- artykuł nie odpowiada wprost na pytanie z frazy,
- powtórzenia, lanie wody, błędy językowe, sztuczne upychanie frazy.
"score" 1-10: jak dobrze artykuł odpowiada na wyszukiwanie i czy można go opublikować. Jeśli wszystko w porządku: problems = [].""",
        schema=REVIEW, check=lambda r: isinstance(r.get("problems"), list), temperature=0.2)
    return r or {"problems": [], "score": 0}


def _ok(a):
    words = sum(len(s["body"].split()) for s in a["sections"]) + len(a["intro"].split())
    return 4 <= len(a["sections"]) <= 7 and words >= 550 and len(a["title"]) <= 80 and a["faq"]


def _md(text):
    """Bardzo mały markdown: akapity, listy z "- ", **pogrubienie**."""
    out = []
    for block in text.replace("\\n", "\n").split("\n\n"):
        lines = [l.strip() for l in block.strip().split("\n") if l.strip()]
        if not lines:
            continue
        items = [l[2:] for l in lines if l.startswith(("- ", "* ", "• "))]
        rest = [l for l in lines if not l.startswith(("- ", "* ", "• "))]
        if rest:
            out.append("<p>" + " ".join(html.escape(l) for l in rest) + "</p>")
        if items:
            out.append("<ul>" + "".join(f"<li>{html.escape(i)}</li>" for i in items) + "</ul>")
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", "\n".join(out))


CSS = """body{margin:0;font-family:Georgia,'Times New Roman',serif;background:#f6f3ec;color:#1d1d1d}
header,footer{font-family:system-ui,sans-serif;background:#113d34;color:#f7f1e2;padding:14px 20px}
header a,footer a{color:#f7f1e2;text-decoration:none;font-weight:700}main{max-width:720px;margin:auto;padding:24px 20px}
h1{font-size:34px;line-height:1.2}h2{font-size:24px;margin-top:36px;line-height:1.3}p,li{font-size:19px;line-height:1.7}
.lead{font-size:21px;color:#333}.meta{font-family:system-ui,sans-serif;color:#777;font-size:14px}
.cta{font-family:system-ui,sans-serif;background:#fff;border:2px solid #c9a24a;border-radius:16px;padding:20px;margin:36px 0;display:flex;gap:18px;align-items:center}
.cta img{width:120px;border-radius:8px}.cta a.btn{display:inline-block;background:#113d34;color:#f7f1e2;padding:12px 18px;border-radius:10px;text-decoration:none;font-weight:700;margin-top:8px}
.faq h3{font-size:19px;margin-bottom:4px}.related a{color:#113d34}.list a{color:#1d1d1d;text-decoration:none}
.list article{background:#fff;border-radius:14px;padding:16px 18px;margin:14px 0}.list h2{margin:0 0 6px;font-size:21px}
.hero{float:right;width:220px;height:auto;margin:6px 0 16px 22px;border-radius:12px}
h2{clear:both}@media(max-width:560px){.hero{float:none;display:block;width:60%;margin:10px auto}}
.box{background:#fff;border-left:5px solid #c9a24a;border-radius:10px;padding:14px 18px;margin:20px 0;font-family:system-ui,sans-serif}
.box li,.toc li{font-size:17px;line-height:1.5}.toc{font-family:system-ui,sans-serif;margin:20px 0}.toc a{color:#113d34}
@media(max-width:560px){.cta{flex-direction:column;text-align:center}h1{font-size:28px}}"""


def _nav():
    import seo
    return seo.nav()


def seo_title(title, limit=70):
    """Tytuł do wyników Google: za długi traci dopisek marki, a potem jest skracany na granicy słowa."""
    if len(title) > limit and title.endswith(" | Złote Studio"):
        title = title[: -len(" | Złote Studio")]
    return clip(title, limit)


def clip(text, limit=160):
    """Skraca opis (meta description) do `limit` znaków na granicy słowa."""
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:–-")
    return cut + "…"


def _page(title, desc, url, body, extra_head=""):
    title, desc = seo_title(title), clip(desc)
    return f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><meta name="description" content="{html.escape(desc)}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{url}"><meta property="og:site_name" content="Złote Studio"><meta property="og:locale" content="pl_PL">
{extra_head}<style>{CSS}</style></head><body>
{_nav()}
<main>{body}</main>
<footer>© Złote Studio · praktyczne poradniki PDF po polsku · <a href="{SITE}/">sklep</a> · <a href="{SITE}/kontakt/">kontakt</a> · <a href="{SITE}/polityka-prywatnosci/">polityka prywatności</a></footer></body></html>"""


def write_article(base, entry, a, ebook, related):
    url = f"{base}/blog/{entry['slug']}/"
    img = f"{url}pin.jpg"
    buy = f"{ebook['url']}?utm_source=blog&utm_medium=article&utm_campaign={ebook['id']}"
    cover = f"{base}/blog/covers/{ebook['id']}.png"
    mid = len(a["sections"]) // 2
    secs_parts = [f'<h2 id="s{i}">{html.escape(s["heading"])}</h2>{_md(s["body"])}' for i, s in enumerate(a["sections"], 1)]
    words = len(" ".join([a["intro"]] + [s["body"] for s in a["sections"]]).split())
    toc = "".join(f'<li><a href="#s{i}">{html.escape(s["heading"])}</a></li>' for i, s in enumerate(a["sections"], 1))
    box = "".join(f"<li>{html.escape(k)}</li>" for k in a.get("key_points", []))
    cta = (f'<div class="cta"><img src="{cover}" alt="{html.escape(ebook["title"])}"><div><strong>{html.escape(ebook["title"])}</strong>'
           f'<p style="font-size:16px;margin:6px 0">{html.escape(a["cta"])}</p><a class="btn" href="{buy}">Zobacz poradnik – {html.escape(ebook["price"])}</a></div></div>')
    secs = "".join(secs_parts[:mid]) + cta + "".join(secs_parts[mid:])
    faq = "".join(f"<h3>{html.escape(f['question'])}</h3><p>{html.escape(f['answer'])}</p>" for f in a["faq"])
    rel = "".join(f'<li><a href="{base}/blog/{r["slug"]}/">{html.escape(r["title"])}</a></li>' for r in related)
    body = (f'<p class="meta">{entry["date"]} · Złote Studio · {max(1, round(words / 200))} min czytania</p><h1>{html.escape(a["title"])}</h1>'
            f'<img class="hero" src="{img}" alt="{html.escape(a["pin_title"])}" width="1000" height="1500">'
            f'<p class="lead">{html.escape(a["intro"])}</p>'
            + (f'<div class="box"><strong>W skrócie</strong><ul>{box}</ul></div>' if box else "")
            + f'<nav class="toc"><strong>Spis treści</strong><ol>{toc}</ol></nav>{secs}<section class="faq"><h2>Najczęstsze pytania</h2>{faq}</section>{cta}'
            + (f'<section class="related"><h2>Przeczytaj też</h2><ul>{rel}</ul></section>' if rel else ""))
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": a["title"], "description": a["meta_description"],
           "image": img, "datePublished": entry["date"], "dateModified": entry["date"], "wordCount": words, "inLanguage": "pl", "mainEntityOfPage": url,
           "author": {"@type": "Organization", "name": "Złote Studio"}, "publisher": {"@type": "Organization", "name": "Złote Studio"}},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
              {"@type": "Question", "name": f["question"], "acceptedAnswer": {"@type": "Answer", "text": f["answer"]}} for f in a["faq"]]}]
    head = (f'<meta property="og:type" content="article"><meta property="og:image" content="{img}">'
            f'<meta property="article:published_time" content="{entry["date"]}T09:00:00+01:00">'
            f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n')
    folder = os.path.join(DOCS, "blog", entry["slug"])
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(_page(a["title"], a["meta_description"], url, body, head))


def write_index(base, posts, brand):
    titles = {e["id"]: e["title"] for e in brand["ebooks"]}
    items = "".join(f'<a href="{p["slug"]}/"><article><p class="meta">{p["date"]} · {html.escape(titles.get(p["ebook"], ""))}</p>'
                    f'<h2>{html.escape(p["title"])}</h2><p style="font-size:17px;margin:0">{html.escape(p["description"])}</p></article></a>'
                    for p in sorted(posts, key=lambda p: p["date"], reverse=True))
    import seo
    topics = " · ".join(f'<a href="{SITE}/{t["slug"]}/" style="color:#113d34;font-weight:700">{html.escape(t["name"])}</a>' for t in seo.TOPICS.values())
    body = (f'<h1>Poradniki Złote Studio</h1><p class="lead">Praktyczne porady o pracy i CV, pieniądzach i oszczędzaniu, nauce, bieganiu, spokojnej głowie i pracy w lotnictwie.</p>'
            f'<p class="meta" style="font-size:16px">Tematy: {topics}</p><div class="list">{items}</div>')
    with open(os.path.join(DOCS, "blog", "index.html"), "w", encoding="utf-8") as f:
        f.write(_page("Poradniki – Złote Studio", "Praktyczne porady: CV i praca, budżet domowy, oszczędzanie, skuteczna nauka, bieganie od zera, spokojna głowa i rekrutacja na stewardessę.",
                      f"{base}/blog/", body))


def sitemap(base, posts, extra=()):
    urls = [(f"{SITE}/", None), (f"{SITE}/checklisty/", None), (f"{SITE}/kontakt/", None), (f"{base}/blog/", None)] + list(extra)
    urls += [(f"{base}/blog/{p['slug']}/", p.get("updated", p["date"])) for p in posts]
    pdir = os.path.join(DOCS, "p")
    urls += [(f"{base}/p/{d}/", d) for d in sorted(os.listdir(pdir))] if os.path.isdir(pdir) else []
    xml = "".join(f"<url><loc>{u}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>" for u, d in urls)
    with open(os.path.join(DOCS, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{xml}</urlset>\n')


def missing_today(day):
    """Czy dziś powinien powstać artykuł, a go nie ma (np. rano Gemini było przeciążone)."""
    posts = load(STORE, [])
    if any(p["date"] == day.isoformat() for p in posts):
        return False
    last = max((dt.date.fromisoformat(p["date"]) for p in posts), default=dt.date.min)
    return day.weekday() in BLOG_DAYS or (day - last).days > 2


def run(day, brand, base, force=False, article=True):
    posts = load(STORE, [])
    os.makedirs(os.path.join(DOCS, "blog", "covers"), exist_ok=True)
    for e in brand["ebooks"]:
        dst = os.path.join(DOCS, "blog", "covers", e["id"] + ".png")
        if not os.path.exists(dst):
            from PIL import Image
            im = Image.open(os.path.join(ROOT, e["cover"])).convert("RGB")
            im.thumbnail((360, 520))
            im.save(dst)
    last = max((dt.date.fromisoformat(p["date"]) for p in posts), default=dt.date.min)
    due = day.weekday() in BLOG_DAYS or (day - last).days > 2  # nieudany dzień nadrabiamy następnego
    import google_boty
    try:
        google_boty.sezon(day)  # tematy sezonowe z wyprzedzeniem trafiają do kolejki
    except Exception as e:
        print("Sezon: błąd", e)
    try:  # nadzorca wymusza artykuł, gdy blog długo stoi
        import nadzorca
        if "force_blog" in nadzorca.flags():
            force = True
            print("Nadzorca wymusza dziś artykuł:", nadzorca.flags()["force_blog"].get("why", ""))
    except Exception as e:
        print("Nadzorca:", e)
    if article and (due or force) and not any(p["date"] == day.isoformat() for p in posts):
        ebook, keyword, seed, chunk, avoid = choose(brand, posts, day)
        print(f"Temat: {ebook['id']} · fraza: „{keyword}”")
        base_prompt = prompt(brand, ebook, keyword, chunk, avoid)
        a = content.from_gemini(base_prompt, schema=SCHEMA, check=_ok, temperature=0.7)
        if a:
            r = review(a, keyword, chunk)
            print(f"Redaktor: ocena {r['score']}/10, uwagi: {len(r['problems'])}")
            for x in r["problems"]:
                print("  –", x[:200])
            if r["problems"]:
                fixes = "\n".join(f"- {x}" for x in r["problems"])
                b = content.from_gemini(base_prompt + f"\nPoprzednia wersja artykułu:\n{json.dumps(a, ensure_ascii=False)}\n"
                                        f"Redaktor zgłosił problemy – popraw je wszystkie, resztę zachowaj:\n{fixes}",
                                        schema=SCHEMA, check=_ok, temperature=0.4)
                if b:
                    r2 = review(b, keyword, chunk)
                    print(f"Po poprawkach: ocena {r2['score']}/10, uwagi: {len(r2['problems'])}")
                    for x in r2["problems"]:
                        print("  –", x[:200])
                    if r2["score"] >= r["score"]:
                        a, r = b, r2
            if r["score"] and r["score"] < 6:
                print("Artykuł odrzucony przez redaktora – następnym razem inny temat")
                rj = load(REJECTED, [])[-50:]
                rj.append({"date": day.isoformat(), "ebook": ebook["id"], "keyword": keyword, "score": r["score"],
                           "problems": [x[:200] for x in r["problems"]]})
                with open(REJECTED, "w", encoding="utf-8") as f:
                    json.dump(rj, f, ensure_ascii=False, indent=2)
                a = None
        if not a:
            print("Artykuł pominięty")
        else:
            slug = slugify(a["title"])
            if any(p["slug"] == slug for p in posts):
                slug = f"{slug}-{day.isoformat()}"
            src = google_boty.queue_source(seed)
            entry = {"date": day.isoformat(), "ebook": ebook["id"], "keyword": keyword, "seed": seed, "slug": slug, "score": r["score"], "title": a["title"],
                     "source": src or "rotacja",
                     "description": a["meta_description"], "pin_title": a["pin_title"], "pin_description": a["pin_description"],
                     "hashtags": [t if t.startswith("#") else "#" + t for t in ebook.get("hashtags", [])][:4] + [brand["brand_tag"]]}
            related = [p for p in reversed(posts) if p["ebook"] == ebook["id"]][:3]
            write_article(base, entry, a, ebook, related)
            st = render.pick_style(day.toordinal() * 3 + len(posts), [])
            render.cover_card(ebook, a["pin_title"], "Poradnik na blogu · Złote Studio", (1000, 1500),
                              os.path.join(DOCS, "blog", slug, "pin.jpg"), dict(st, layout="bottom"))
            import seo
            seo.extra_pins(entry, ebook, a["faq"])
            posts.append(entry)
            with open(STORE, "w", encoding="utf-8") as f:
                json.dump(posts, f, ensure_ascii=False, indent=2)
            google_boty.queue_done(seed, day, slug)
            print(f"Artykuł: „{a['title']}” (fraza: {keyword})")
    os.makedirs(os.path.join(DOCS, "blog"), exist_ok=True)
    import seo
    posts = seo.backfill_pins(brand)
    write_index(base, posts, brand)
    import inside
    hubs = seo.hubs(brand, posts) + inside.pages(brand)
    print("Strony tematyczne i „Zajrzyj do środka”:", len(hubs), "· odświeżone linki:", seo.relink(posts, brand))
    import narzedzia
    try:
        hubs += narzedzia.build(base)
    except Exception as e:  # narzędzia nie mogą zatrzymać bloga
        print("Narzędzia: błąd", e)
    import warsztat
    hubs += warsztat.urls()  # darmowe materiały do druku
    try:
        import pakiet  # pakiet „Domowe finanse” (gdy ma link do sklepu)
        hubs += pakiet.page()
        print("Pakiet: ramka w artykułach:", pakiet.inject_articles())
    except Exception as e:
        print("Pakiet: błąd", e)
    try:
        import english  # test 3: angielskie printables (/en/, rss-en.xml)
        hubs += english.build()
    except Exception as e:  # test nie może zatrzymać bloga
        print("Test EN: błąd", e)
    sitemap(base, posts, hubs)
    try:
        import llms
        llms.build(brand, posts)
    except Exception as e:  # nie może zatrzymać bloga
        print("llms.txt: błąd", e)
    return posts
