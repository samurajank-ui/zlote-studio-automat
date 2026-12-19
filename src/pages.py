"""Stałe strony postów (cel pinów) i kanały RSS dla automatycznego publikowania na Pintereście.

docs/p/<data>/index.html  – strona posta z grafiką, treścią i przyciskiem do sklepu (zostaje na zawsze)
docs/p/<data>/pin.jpg     – grafika pina
docs/rss.xml              – wszystkie piny
docs/rss-<ebook>.xml      – osobny kanał na każdy ebook (każdy można podpiąć pod inną tablicę)
"""
import datetime as dt
import html
import json
import os
import re
import shutil
from email.utils import format_datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
FEED_ITEMS = 40


def _esc(s):
    return html.escape(s or "", quote=True)


def _tags(meta, ebook, n=5):
    """Hashtagi do pina: tematyczne z posta (lub ebooka) + marka; Pinterest zaleca kilka, nie kilkanaście."""
    found = re.findall(r"#[\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ]+", meta.get("caption", "")) or list(meta.get("hashtags") or [])
    found = found or list(ebook.get("hashtags", []))
    brand = "#złotestudio"
    topic = [t for t in dict.fromkeys(found) if t.lower() != brand]
    return topic[:n - 1] + [brand]


def post_page(meta, base, ebook):
    import blog
    day = meta["date"]
    folder = os.path.join(DOCS, "p", day)
    os.makedirs(folder, exist_ok=True)
    shutil.copyfile(os.path.join(DOCS, meta["files"]["pin"]), os.path.join(folder, "pin.jpg"))
    url = f"{base}/p/{day}/"
    img = f"{base}/p/{day}/pin.jpg"
    buy = meta.get("shop_link") or meta["pin_link"]  # na naszej stronie przycisk prowadzi prosto do sklepu
    body = _esc(meta["caption"].split("\n#")[0].strip()).replace("\n", "<br>")
    page = f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(blog.seo_title(meta['pin_title'] + ' | Złote Studio'))}</title>
<meta name="description" content="{_esc(blog.clip(meta['pin_description']))}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:title" content="{_esc(meta['pin_title'])}">
<meta property="og:description" content="{_esc(meta['pin_description'])}"><meta property="og:image" content="{img}">
<meta property="og:url" content="{url}"><meta property="og:site_name" content="Złote Studio"><meta property="og:locale" content="pl_PL">
<meta property="article:published_time" content="{day}T11:00:00+01:00"><meta property="article:author" content="Złote Studio">
<meta name="keywords" content="{_esc(', '.join(t.lstrip('#') for t in _tags(meta, ebook)))}">
<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": meta["pin_title"],
 "description": meta["pin_description"], "image": img, "datePublished": day, "inLanguage": "pl",
 "author": {"@type": "Organization", "name": "Złote Studio"}, "publisher": {"@type": "Organization", "name": "Złote Studio"},
 "mainEntityOfPage": url}, ensure_ascii=False)}</script>
<style>body{{margin:0;font-family:system-ui,sans-serif;background:#f6f3ec;color:#1d1d1d}}
main{{max-width:680px;margin:auto;padding:20px}}img{{width:100%;border-radius:14px}}
h1{{font-size:26px;line-height:1.25}}p{{font-size:17px;line-height:1.6}}
.buy{{display:block;text-align:center;background:#113d34;color:#f7f1e2;padding:18px;border-radius:12px;font-size:19px;font-weight:700;text-decoration:none;margin:24px 0}}
small{{color:#777}}</style></head><body><main>
<img src="pin.jpg" alt="{_esc(meta['pin_title'])}">
<h1>{_esc(meta['pin_title'])}</h1>
<p>{body}</p>
<a class="buy" href="{_esc(buy)}">Kup poradnik „{_esc(ebook['title'])}” – {_esc(ebook['price'])}</a>
<small>Złote Studio · praktyczne poradniki PDF po polsku</small>
</main></body></html>"""
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    return url


def _starter(base, e):
    """Pin startowy z okładką – żeby kanał nowego poradnika nie był pusty, zanim wyjdzie pierwszy post."""
    import inside
    img = os.path.basename(e["cover"]).rsplit(".", 1)[0] + ".jpg"
    return {"date": e.get("added", dt.date.today().isoformat()), "ebook": e["id"],
            "pin_title": e.get("pin_title", e["title"] + " – poradnik PDF"),
            "pin_description": e.get("pin_description", f"Poradnik PDF dla: {e['audience']}. Zajrzyj do środka: spis treści i fragment. Zapisz pina na później."),
            "hashtags": _tags({}, e), "link": f"{inside.url(e)}?utm_source=pinterest&utm_medium=pin&utm_campaign={e['id']}",
            "img": f"{base}/img/{img}"}


def feeds(base, brand):
    books = {e["id"]: e for e in brand["ebooks"]}
    posts = []
    pdir = os.path.join(DOCS, "p")
    for day in sorted(os.listdir(pdir), reverse=True) if os.path.isdir(pdir) else []:
        m_path = os.path.join(DOCS, "media", day, "meta.json")
        cache = os.path.join(pdir, day, "pin.json")
        if os.path.exists(m_path):
            m = json.load(open(m_path, encoding="utf-8"))
            keep = {k: m[k] for k in ("date", "ebook", "pin_title", "pin_description")}
            keep["hashtags"] = _tags(m, books.get(m["ebook"], {}))
            json.dump(keep, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
        elif os.path.exists(cache):
            keep = json.load(open(cache, encoding="utf-8"))
        else:
            continue
        keep.setdefault("hashtags", _tags({}, books.get(keep["ebook"], {})))
        posts.append(keep)

    blog = os.path.join(ROOT, "data", "blog.json")
    for b in json.load(open(blog, encoding="utf-8")) if os.path.exists(blog) else []:
        posts.append(dict(b, link=f"{base}/blog/{b['slug']}/", img=f"{base}/blog/{b['slug']}/pin.jpg"))
        for i, pin in enumerate(b.get("pins", []), 1):  # dodatkowe piny wychodzą stopniowo, w swoim dniu
            if pin["date"] <= dt.date.today().isoformat():
                posts.append(dict(b, date=pin["date"], pin_title=pin["title"], pin_description=pin["description"],
                                  link=f"{base}/blog/{b['slug']}/?utm_source=pinterest&utm_content=pin{i}",
                                  img=f"{base}/blog/{b['slug']}/{pin['img']}"))
    import leadpost  # piny z darmowymi checklistami (zapis na maila)
    posts += leadpost.pins(base, dt.date.today().isoformat())
    import narzedzia  # piny darmowych narzędzi (kalkulator poduszki, plan oszczędzania)
    posts += narzedzia.pins(base, dt.date.today().isoformat())
    import magnes  # świeże piny do darmowych checklist, kalkulatorów i artykułów
    posts += magnes.pins(base, dt.date.today().isoformat())
    import warsztat  # piny darmowych materiałów do druku (plany, tabele, trackery)
    posts += warsztat.pins(base, dt.date.today().isoformat())
    try:
        import pakiet  # piny pakietu (gdy ma link do sklepu)
        posts += pakiet.pins(base, dt.date.today().isoformat())
    except Exception as e:
        print("Pakiet – piny: błąd", e)
    posts.sort(key=lambda m: (m["date"], "link" in m), reverse=True)

    def write(name, items, title):
        out = []
        for m in items[:FEED_ITEMS]:
            d = dt.datetime.fromisoformat(m["date"]).replace(hour=11, tzinfo=ZoneInfo("Europe/Warsaw"))
            link = _esc(m.get("link") or f"{base}/p/{m['date']}/")
            img = _esc(m.get("img") or f"{base}/p/{m['date']}/pin.jpg")
            out.append(f"""<item><title>{_esc(m['pin_title'])}</title><link>{link}</link><guid isPermaLink="true">{link}</guid>
<description>{_esc(m['pin_description'].strip() + ' ' + ' '.join(m['hashtags']))}</description>{''.join(f'<category>{_esc(t.lstrip("#"))}</category>' for t in m['hashtags'])}<pubDate>{format_datetime(d)}</pubDate>
<enclosure url="{img}" type="image/jpeg" length="0"/><media:content url="{img}" medium="image" type="image/jpeg"/></item>""")
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>
<title>{_esc(title)}</title><link>{base}/</link><description>Praktyczne poradniki PDF po polsku – Złote Studio</description><language>pl</language>
{''.join(out)}
</channel></rss>"""
        with open(os.path.join(DOCS, name), "w", encoding="utf-8") as f:
            f.write(xml)

    write("rss.xml", posts, "Złote Studio – poradniki")
    for e in brand["ebooks"]:
        items = [p for p in posts if p["ebook"] == e["id"]] or [_starter(base, e)]
        write(f"rss-{e['id']}.xml", items, f"Złote Studio – {e['title']}")
