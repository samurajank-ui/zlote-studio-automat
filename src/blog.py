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

import content
import render

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
STORE = os.path.join(ROOT, "data", "blog.json")
KEYWORDS = os.path.join(ROOT, "data", "keywords.json")
BLOG_DAYS = (0, 2, 4)  # pon., śr., pt.
SITE = "https://samurajank-ui.github.io"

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
        "cta": {"type": "STRING"},
        "pin_title": {"type": "STRING"},
        "pin_description": {"type": "STRING"},
    },
    "required": ["title", "meta_description", "intro", "sections", "faq", "cta", "pin_title", "pin_description"],
}


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def slugify(text):
    tr = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")
    s = re.sub(r"[^a-z0-9]+", "-", text.translate(tr).lower()).strip("-")
    return s[:70].rstrip("-")


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-ząćęłńóśźż]{4,}", text.lower())}


def choose(brand, posts):
    """Ebook z najmniejszą liczbą artykułów, nieużyta fraza i fragment ebooka najlepiej do niej pasujący."""
    kw = load(KEYWORDS, {})
    count = {e["id"]: sum(p["ebook"] == e["id"] for p in posts) for e in brand["ebooks"]}
    last = {p["ebook"]: p["date"] for p in posts}
    ebook = min(brand["ebooks"], key=lambda e: (count[e["id"]], last.get(e["id"], ""), e["id"]))
    used = [p["keyword"] for p in posts if p["ebook"] == ebook["id"]]
    # najważniejsze frazy są na początku listy – wybieramy spośród 4 pierwszych nieużytych
    options = ([k for k in kw.get(ebook["id"], []) if k not in used] or kw.get(ebook["id"], []))[:4]
    chunks = content.book_chunks(ebook["id"])
    best = (options[0] if options else ebook["title"], None, -1)
    for k in options:
        ks = _stems(k)
        for ch in chunks:
            sc = len(ks & _stems(ch))
            if sc > best[2]:
                best = (k, ch, sc)
    keyword, chunk, _ = best
    return ebook, keyword, chunk, [p["title"] for p in posts if p["ebook"] == ebook["id"]]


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
- intro: 2-3 zdania, fraza w pierwszym zdaniu,
- sections: 4-6 sekcji; heading to pytanie lub konkretna wskazówka; body 120-220 słów, akapity oddzielone \\n\\n, listy jako linie zaczynające się od "- ",
- łącznie 800-1200 słów; wpleć naturalnie 3-5 pokrewnych fraz wyszukiwania,
- fakty, liczby i metody bierz z fragmentu; ogólnie znane, bezpieczne wskazówki są dozwolone, ale BEZ wymyślonych statystyk, badań, cytatów, nazw firm, kwot i obietnic efektów,
- nie przepisuj fragmentu dosłownie i nie zdradzaj całej metody – daj realną wartość, a pełny plan zostaw w ebooku,
- faq: 3 pytania, które ludzie wpisują w Google, odpowiedzi 2-3 zdania,
- cta: 1-2 zdania zachęcające do poradnika "{ebook['title']}", bez ceny i linku,
- pin_title: max 90 znaków, zaczyna się od frazy wyszukiwania, bez emoji,
- pin_description: 250-450 znaków, fraza w pierwszym zdaniu, pokrewne frazy, zachęta "Zapisz na później", bez hashtagów.
Tytuł musi być wyraźnie inny niż wcześniejsze artykuły:
{avoid_txt}
"""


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
@media(max-width:560px){.cta{flex-direction:column;text-align:center}h1{font-size:28px}}"""


def _page(title, desc, url, body, extra_head=""):
    return f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><meta name="description" content="{html.escape(desc)}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{url}"><meta property="og:site_name" content="Złote Studio"><meta property="og:locale" content="pl_PL">
{extra_head}<style>{CSS}</style></head><body>
<header><a href="{SITE}/">Złote Studio</a> · <a href="{SITE}/zlote-studio-automat/blog/">Poradniki</a></header>
<main>{body}</main>
<footer>© Złote Studio · praktyczne poradniki PDF po polsku · <a href="{SITE}/">sklep</a></footer></body></html>"""


def write_article(base, entry, a, ebook, related):
    url = f"{base}/blog/{entry['slug']}/"
    img = f"{url}pin.jpg"
    buy = f"{ebook['url']}?utm_source=blog&utm_medium=article&utm_campaign={ebook['id']}"
    cover = f"{base}/blog/covers/{ebook['id']}.png"
    mid = len(a["sections"]) // 2
    secs_parts = [f"<h2>{html.escape(s['heading'])}</h2>{_md(s['body'])}" for s in a["sections"]]
    cta = (f'<div class="cta"><img src="{cover}" alt="{html.escape(ebook["title"])}"><div><strong>{html.escape(ebook["title"])}</strong>'
           f'<p style="font-size:16px;margin:6px 0">{html.escape(a["cta"])}</p><a class="btn" href="{buy}">Zobacz poradnik – {html.escape(ebook["price"])}</a></div></div>')
    secs = "".join(secs_parts[:mid]) + cta + "".join(secs_parts[mid:])
    faq = "".join(f"<h3>{html.escape(f['question'])}</h3><p>{html.escape(f['answer'])}</p>" for f in a["faq"])
    rel = "".join(f'<li><a href="{base}/blog/{r["slug"]}/">{html.escape(r["title"])}</a></li>' for r in related)
    body = (f'<p class="meta">{entry["date"]} · Złote Studio</p><h1>{html.escape(a["title"])}</h1>'
            f'<p class="lead">{html.escape(a["intro"])}</p>{secs}<section class="faq"><h2>Najczęstsze pytania</h2>{faq}</section>{cta}'
            + (f'<section class="related"><h2>Przeczytaj też</h2><ul>{rel}</ul></section>' if rel else ""))
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": a["title"], "description": a["meta_description"],
           "image": img, "datePublished": entry["date"], "inLanguage": "pl", "mainEntityOfPage": url,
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
    body = f'<h1>Poradniki Złote Studio</h1><p class="lead">Praktyczne porady o pracy i CV, pieniądzach, nauce, bieganiu i pracy w lotnictwie.</p><div class="list">{items}</div>'
    with open(os.path.join(DOCS, "blog", "index.html"), "w", encoding="utf-8") as f:
        f.write(_page("Poradniki – Złote Studio", "Praktyczne porady: CV i praca, budżet domowy, skuteczna nauka, bieganie od zera i rekrutacja na stewardessę.",
                      f"{base}/blog/", body))


def sitemap(base, posts):
    urls = [(f"{SITE}/", None), (f"{base}/blog/", None)]
    urls += [(f"{base}/blog/{p['slug']}/", p["date"]) for p in posts]
    pdir = os.path.join(DOCS, "p")
    urls += [(f"{base}/p/{d}/", d) for d in sorted(os.listdir(pdir))] if os.path.isdir(pdir) else []
    xml = "".join(f"<url><loc>{u}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>" for u, d in urls)
    with open(os.path.join(DOCS, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{xml}</urlset>\n')


def run(day, brand, base, force=False):
    posts = load(STORE, [])
    os.makedirs(os.path.join(DOCS, "blog", "covers"), exist_ok=True)
    for e in brand["ebooks"]:
        dst = os.path.join(DOCS, "blog", "covers", e["id"] + ".png")
        if not os.path.exists(dst):
            from PIL import Image
            im = Image.open(os.path.join(ROOT, e["cover"])).convert("RGB")
            im.thumbnail((360, 520))
            im.save(dst)
    if (day.weekday() in BLOG_DAYS or force) and not any(p["date"] == day.isoformat() for p in posts):
        ebook, keyword, chunk, avoid = choose(brand, posts)
        a = content.from_gemini(prompt(brand, ebook, keyword, chunk, avoid), schema=SCHEMA, check=_ok, temperature=0.7)
        if not a:
            print("Artykuł pominięty (Gemini niedostępne)")
        else:
            slug = slugify(a["title"])
            if any(p["slug"] == slug for p in posts):
                slug = f"{slug}-{day.isoformat()}"
            entry = {"date": day.isoformat(), "ebook": ebook["id"], "keyword": keyword, "slug": slug, "title": a["title"],
                     "description": a["meta_description"], "pin_title": a["pin_title"], "pin_description": a["pin_description"],
                     "hashtags": [t if t.startswith("#") else "#" + t for t in ebook.get("hashtags", [])][:4] + [brand["brand_tag"]]}
            related = [p for p in reversed(posts) if p["ebook"] == ebook["id"]][:3]
            write_article(base, entry, a, ebook, related)
            st = render.pick_style(day.toordinal() * 3 + len(posts), [])
            render.cover_card(ebook, a["pin_title"], "Poradnik na blogu · Złote Studio", (1000, 1500),
                              os.path.join(DOCS, "blog", slug, "pin.jpg"), dict(st, layout="bottom"))
            posts.append(entry)
            with open(STORE, "w", encoding="utf-8") as f:
                json.dump(posts, f, ensure_ascii=False, indent=2)
            print(f"Artykuł: „{a['title']}” (fraza: {keyword})")
    os.makedirs(os.path.join(DOCS, "blog"), exist_ok=True)
    write_index(base, posts, brand)
    sitemap(base, posts)
    return posts
