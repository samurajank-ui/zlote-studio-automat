"""Pakiet „Domowe finanse” (3 poradniki w jednym PDF + plan „Zacznij tutaj”) – strona, ramki i piny. Dane: wpis z "bundle": true w data/arkusze.json.

Wszystko pojawia się dopiero, gdy pakiet ma link do EcomFly (zgłoszenie „📦 Podłącz pakiet” → pole „since”).
- page(): /pakiet-domowe-finanse/ (strona z zawartością pakietu i przyciskiem zakupu), zwraca adresy do sitemap.xml
- box(where): ramka na stronach poradników z pakietu („Zajrzyj do środka”) i na stronie głównej
- pins(base, today): 2 piny do rss.xml (grafiki: docs/pakiet-domowe-finanse/pin-1.jpg, pin-2.jpg – robi je tools/pakiet_grafiki.js)
"""
import datetime as dt
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
SLUG = "pakiet-domowe-finanse"


def _data():
    try:
        return json.load(open(os.path.join(ROOT, "data", "arkusze.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {"arkusze": []}


def bundle(only_live=True):
    d = _data()
    b = next((a for a in d["arkusze"] if a.get("bundle")), None)
    if not b or (only_live and not b.get("url", "").startswith("https://")):
        return None
    books = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "data", "ebooks.json"), encoding="utf-8"))["ebooks"]}
    sheets = {a["id"]: a for a in d["arkusze"] if not a.get("bundle")}
    b = dict(b, books=[books[i] for i in b["ebooks"] if i in books], sheet_items=[sheets[i] for i in b["sheets"] if i in sheets])
    num = lambda p: int(re.sub(r"\D", "", p) or 0)
    b["old"] = sum(num(x["price"]) for x in b["books"]) + sum(num(x["price"]) for x in b["sheet_items"])
    b["save"] = b["old"] - num(b["price"])
    b["pct"] = round(100 * b["save"] / b["old"]) if b["old"] else 0
    return b


def _buy(b, src):
    return f"{b['url']}{'&' if '?' in b['url'] else '?'}utm_source={src}&utm_medium=www&utm_campaign=pakiet"


def box(where="poradnik", ebook_id=None):
    b = bundle()
    if not b or (ebook_id and ebook_id not in b["ebooks"]):
        return ""
    covers = "".join(f'<img src="{SITE}/blog/covers/{e["id"]}.png" alt="" width="64" style="width:64px;border-radius:5px;margin-left:{-18 if i else 0}px;'
                     f'box-shadow:0 4px 12px #0003;transform:rotate({(i - 1) * 6}deg);display:block;flex:none;height:auto">' for i, e in enumerate(b["books"]))
    return (f'<div style="display:flex;gap:18px;align-items:center;flex-wrap:wrap;background:#113d34;color:#f7f1e2;border-radius:16px;padding:18px 20px;margin:24px 0;font-family:system-ui,sans-serif">'
            f'<div style="flex:none;padding-left:6px;display:flex;align-items:center">{covers}</div><div style="flex:1;min-width:220px"><div style="font-size:12px;letter-spacing:2px;color:#e6c36a;font-weight:700">TANIEJ W PAKIECIE</div>'
            f'<strong style="font-size:20px">{html.escape(b["name"])}</strong><div style="margin:4px 0 2px;display:flex;align-items:baseline;gap:10px;flex-wrap:wrap">'
            f'<s style="opacity:.7;white-space:nowrap;font-size:17px">{b["old"]} zł</s><b style="font-size:28px;color:#e6c36a;white-space:nowrap">{html.escape(b["price"])}</b>'
            f'<span style="background:#c4532d;color:#fff;border-radius:999px;padding:3px 10px;font-size:13px;font-weight:700;white-space:nowrap">−{b["pct"]}% · oszczędzasz {b["save"]} zł</span></div>'
            f'<div style="font-size:12px;opacity:.75">{b["old"]} zł to cena 3 poradników kupowanych osobno</div>'
            f'<p style="margin:4px 0 10px;font-size:15px;line-height:1.45">{html.escape(b["text"])}</p>'
            f'<a href="{SITE}/{SLUG}/" style="color:#113d34;background:#e6c36a;padding:10px 18px;border-radius:999px;font-weight:700;text-decoration:none;display:inline-block">Zobacz pakiet →</a></div></div>')


def page():
    """Strona pakietu (tylko gdy ma link). Zwraca [(url, None)]."""
    b = bundle()
    path = os.path.join(DOCS, SLUG, "index.html")
    if not b:
        if os.path.exists(path):
            os.remove(path)
        return []
    import blog
    buy = _buy(b, "strona")
    fan = "".join(f'<img src="{SITE}/blog/covers/{e["id"]}.png" alt="Okładka: {html.escape(e["title"])}" width="170" style="width:31%;max-width:170px;border-radius:8px;'
                  f'box-shadow:0 10px 26px #0003;transform:rotate({(i - 1) * 4}deg)">' for i, e in enumerate(b["books"]))
    rows = "".join(f'<tr><td>📘 <a href="{SITE}/poradnik/{e["url"].rstrip("/").split("/")[-1]}/" style="color:#113d34">{html.escape(e["title"])}</a> (PDF)</td><td style="text-align:right;white-space:nowrap">{html.escape(e["price"])}</td></tr>' for e in b["books"])
    rows += "".join(f'<tr><td>📊 {html.escape(a["name"])}</td><td style="text-align:right;white-space:nowrap">{html.escape(a["price"])}</td></tr>' for a in b["sheet_items"])
    rows += '<tr><td>🗓 Zacznij tutaj: plan na pierwsze 4 tygodnie</td><td style="text-align:right">gratis</td></tr>'
    body = (f'<p class="meta"><a href="{SITE}/" style="color:#777">Złote Studio</a> › Pakiet</p><h1>{html.escape(b["name"])}: budżet, oszczędzanie i tanie gotowanie w jednym</h1>'
            f'<p class="lead">Trzy poradniki w jednym pliku PDF, które razem układają domowe pieniądze: wiesz, ile wydajesz, płacisz mniej za jedzenie '
            f'i odkładasz co miesiąc. Do tego plan na pierwsze 4 tygodnie. Po polsku, plik dostajesz od razu po zakupie i czytasz na telefonie, komputerze albo drukujesz.</p>'
            f'<div style="display:flex;justify-content:center;gap:8px;margin:26px 0">{fan}</div>'
            f'<div style="text-align:center;margin:0 0 20px;font-family:system-ui,sans-serif"><s style="font-size:22px;color:#888">{b["old"]} zł</s> '
            f'<b style="font-size:40px;color:#113d34;margin:0 8px">{html.escape(b["price"])}</b> '
            f'<span style="background:#c4532d;color:#fff;border-radius:999px;padding:5px 12px;font-size:15px;font-weight:700;vertical-align:middle;white-space:nowrap">−{b["pct"]}% · oszczędzasz {b["save"]} zł</span>'
            f'<div style="font-size:13px;color:#777;margin-top:6px">{b["old"]} zł to suma cen 3 poradników kupowanych osobno.</div></div>'
            f'<table style="width:100%;border-collapse:collapse;font-size:17px"><tbody>{rows}'
            f'<tr><td style="border-top:2px solid #c9a24a;padding-top:8px">Kupione osobno</td><td style="text-align:right;border-top:2px solid #c9a24a"><s>{b["old"]} zł</s></td></tr>'
            f'<tr><td><strong>W pakiecie</strong> <span style="color:#c4532d;font-weight:700;white-space:nowrap">(−{b["pct"]}%)</span></td><td style="text-align:right;font-size:24px;white-space:nowrap"><strong>{html.escape(b["price"])}</strong></td></tr></tbody></table>'
            f'<p style="text-align:center;margin:26px 0"><a class="btn" href="{buy}" style="display:inline-block;background:#113d34;color:#f7f1e2;padding:15px 28px;border-radius:12px;'
            f'text-decoration:none;font:700 19px system-ui,sans-serif">Kup pakiet – {html.escape(b["price"])}</a></p>'
            f'<h2>Jak to działa razem</h2><ol><li><strong>Tydzień 1 – budżet:</strong> zapisujesz wydatki i widzisz, gdzie uciekają pieniądze.</li>'
            f'<li><strong>Tydzień 2 – jedzenie:</strong> planujesz obiady na tydzień i robisz zakupy z jednej listy – taniej i bez nudy.</li>'
            f'<li><strong>Tydzień 3 – cel:</strong> zaoszczędzone pieniądze dostają cel, kwotę i termin; liczysz swoją poduszkę finansową.</li>'
            f'<li><strong>Tydzień 4 – nawyk:</strong> układasz budżet na kolejny miesiąc i ustawiasz stały przelew na oszczędności.</li></ol>'
            f'<p>Najpierw chcesz zobaczyć środek? Zajrzyj do każdego poradnika: '
            + ", ".join(f'<a href="{SITE}/poradnik/{e["url"].rstrip("/").split("/")[-1]}/" style="color:#113d34">{html.escape(e["title"])}</a>' for e in b["books"])
            + '.</p><p class="meta">Materiał edukacyjny – nie jest poradą finansową, prawną ani podatkową. Jeden plik PDF, ok. 170 stron, z zakładkami do każdego poradnika.</p>')
    head = f'<meta property="og:image" content="{SITE}/{SLUG}/pin-1.jpg"><meta name="twitter:card" content="summary_large_image">\n'
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out = blog._page(f"{b['name']} – 3 poradniki PDF w jednym pliku | Złote Studio",
                     f"Pakiet PDF: Budżet domowy, który działa + Rok oszczędzania 2027 + Tanie gotowanie na cały tydzień i plan na 4 tygodnie. {b['price']} zamiast {b['old']} zł.",
                     f"{SITE}/{SLUG}/", body, head)
    import social
    with open(path, "w", encoding="utf-8") as f:
        f.write(social.apply(out))
    return [(f"{SITE}/{SLUG}/", None)]


def pins(base, today):
    b = bundle()
    if not b or not b.get("since"):
        return []
    start = dt.date.fromisoformat(b["since"])
    out = []
    for n, (title, desc) in enumerate([
            ("Pakiet: budżet, oszczędzanie i tanie gotowanie", "3 poradniki PDF w jednym pliku + plan na pierwsze 4 tygodnie. Jeden plan na domowe pieniądze."),
            ("Domowe finanse w 4 tygodnie – pakiet PDF", "Budżet, tanie obiady na cały tydzień i plan oszczędzania w jednym pliku. Zapisz pina na później.")], 1):
        d = (start + dt.timedelta(days=7 * (n - 1))).isoformat()
        if d <= today and os.path.exists(os.path.join(DOCS, SLUG, f"pin-{n}.jpg")):
            out.append({"date": d, "ebook": "budzet", "pin_title": title, "pin_description": desc,
                        "hashtags": ["#budżetdomowy", "#oszczędzanie", "#tanieobiady", "#finanseosobiste"],
                        "link": f"{base}/{SLUG}/?utm_source=pinterest&utm_medium=pin&utm_campaign=pakiet&utm_content=pin{n}",
                        "img": f"{base}/{SLUG}/pin-{n}.jpg"})
    return out


# ---------------- pozostałe kanały: blog, posty IG/FB, maile, llms.txt ----------------

MARK = re.compile(r"<!--pakiet-->.*?<!--/pakiet-->", re.S)


def inject_articles():
    """Ramka pakietu pod przyciskiem poradnika w artykułach z tematów pakietu (także starszych). Zwraca liczbę artykułów."""
    b = bundle()
    try:
        posts = json.load(open(os.path.join(ROOT, "data", "blog.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    n = 0
    for p in posts:
        path = os.path.join(DOCS, "blog", p.get("slug", ""), "index.html")
        if not p.get("slug") or not os.path.exists(path):
            continue
        page = open(path, encoding="utf-8").read()
        new = MARK.sub("", page)
        if b and p.get("ebook") in b["ebooks"]:
            i = new.find('<div class="cta">')
            j = new.find("</div></div>", i) if i >= 0 else -1
            if j >= 0:
                j += len("</div></div>")
                new = new[:j] + "<!--pakiet-->" + box("blog", p["ebook"]) + "<!--/pakiet-->" + new[j:]
                n += 1
        if new != page:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)
    return n


def caption_line(ebook_id, day, fmt):
    """Zdanie o pakiecie w podpisie posta IG/FB: zawsze w poście „oferta”, w pozostałych co 4. dzień."""
    b = bundle()
    if not b or ebook_id not in b["ebooks"] or (fmt != "offer" and day.toordinal() % 4):
        return ""
    return (f"\n\n📦 Ten poradnik jest też w pakiecie „Domowe finanse”: budżet + oszczędzanie + tanie gotowanie w jednym PDF "
            f"za {b['price']} (osobno {b['old']} zł). Link w bio.")


def post_link(ebook_id, day, fmt):
    """Co drugi tydzień post „oferta” z tematu pakietu prowadzi (Facebook, Pinterest) na stronę pakietu."""
    b = bundle()
    if b and fmt == "offer" and ebook_id in b["ebooks"] and day.isocalendar()[1] % 2:
        return f"{SITE}/{SLUG}/"
    return None


def mail_html(camp, utm):
    """Akapit z przyciskiem do maili (newsletter i seria powitalna)."""
    b = bundle()
    if not b:
        return "", ""
    u = utm(f"{SITE}/{SLUG}/", camp)
    titles = ", ".join(f"„{e['title']}”" for e in b["books"])
    h = (f'<div style="background:#113d34;color:#f7f1e2;border-radius:14px;padding:16px 18px;margin:20px 0">'
         f'<p style="margin:0 0 6px;color:#e6c36a;font-size:12px;letter-spacing:2px;font-weight:700">TANIEJ W PAKIECIE</p>'
         f'<p style="margin:0 0 8px;font-size:17px"><strong>{html.escape(b["name"])}</strong> – <s style="opacity:.7">{b["old"]} zł</s> '
         f'<strong style="color:#e6c36a">{html.escape(b["price"])}</strong> (−{b["pct"]}%)</p>'
         f'<p style="margin:0 0 12px;font-size:15px">{html.escape(titles)} w jednym pliku PDF + plan na pierwsze 4 tygodnie. '
         f'{b["old"]} zł to cena poradników kupowanych osobno.</p>'
         f'<a href="{u}" style="display:inline-block;background:#e6c36a;color:#113d34;padding:10px 18px;border-radius:999px;font-weight:700;text-decoration:none">Zobacz pakiet</a></div>')
    t = f"\nPakiet „Domowe finanse” – {b['price']} (osobno {b['old']} zł): {u}"
    return h, t


def llms_lines():
    b = bundle()
    if not b:
        return []
    return ["", "## Pakiet", "",
            f"- [{b['name']}]({SITE}/{SLUG}/) ({b['price']}, osobno {b['old']} zł): "
            + ", ".join(e["title"] for e in b["books"]) + " w jednym pliku PDF + plan na pierwsze 4 tygodnie."]
