"""Strony „Zajrzyj do środka” – prawdziwy spis treści i fragment wstępu każdego ebooka.

python src/inside.py extract <katalog z tekstami ebooków>  -> data/inside.json (spis treści + fragment)
pages(brand)                                             -> docs/poradnik/<slug>/index.html
"""
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
DATA = os.path.join(ROOT, "data", "inside.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
SHOW = 4  # ile pozycji spisu treści pokazać


def parse(text):
    lines = [l.strip() for l in text.splitlines()]
    i = lines.index("Spis treści") + 1
    toc = []
    while i < len(lines):
        m = re.match(r"^(\d{1,2}\s+)?(.+?)\s+(\d{1,3})$", lines[i])
        if not m:
            break
        title = m.group(2).strip()
        if title != "Spis treści":
            toc.append({"title": title, "page": int(m.group(3))})
        i += 1
    start = next(j for j in range(i, len(lines)) if lines[j] == "Wstęp") + 1
    words = []
    prev = "."
    for line in lines[start:]:
        if not line or line.startswith("ROZDZIAŁ"):
            continue
        if words and re.search(r"[.!?:]$", prev) and not re.search(r"[.!?:,;]$", line) and len(line) < 45:
            break  # nagłówek kolejnej części wstępu
        prev = line
        words += line.split()
        if len(words) >= 110 and re.search(r"[.!?]$", line):
            break
    frag = " ".join(words)
    frag = re.sub(r"(\w)- (\w)", r"\1\2", frag)
    cut = max(frag.rfind(". ", 0, 900), frag.rfind("? ", 0, 900))
    frag = frag[:cut + 1] if len(frag) > 900 and cut > 0 else frag
    return {"toc": toc, "intro": frag, "pages": max(t["page"] for t in toc)}


def plural(n, one, few, many):
    if n == 1:
        return one
    return few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many


def slug(ebook):
    return ebook["url"].rstrip("/").split("/")[-1]


def url(ebook):
    return f"{SITE}/poradnik/{slug(ebook)}/"


def page(ebook, info):
    import blog
    import pakiet
    import reviews
    import seo
    buy = f"{ebook['url']}?utm_source=strona&utm_medium=podglad&utm_campaign={ebook['id']}"
    cover = f"{SITE}/blog/covers/{ebook['id']}.png"
    chapters = [t for t in info["toc"] if re.match(r"^\D", t["title"]) and t["title"] not in ("Wstęp",)]
    n_ch = sum(1 for t in chapters if t["title"] not in ("Najczęstsze pytania", "Na koniec", "Na koniec: co dalej", "Szablony do przepisania", "Szablony do wydruku"))
    shown, rest = info["toc"][:SHOW], len(info["toc"]) - SHOW
    toc = "".join(f'<li><span>{html.escape(t["title"])}</span><i></i><b>{t["page"]}</b></li>' for t in shown)
    # pozostałych tytułów celowo nie ma w kodzie strony – tylko wygaszone linie
    toc += "".join(f'<li class="hid" aria-hidden="true"><span style="width:{w}%"></span><i></i><b></b></li>' for w in (46, 38, 52)[:max(0, rest)])
    if rest > 0:
        toc += f'<li class="rest">+ jeszcze {rest} {plural(rest, "część", "części", "części")} w pełnym poradniku</li>'
    paras = info["intro"]
    topic = seo.TOPICS.get(ebook["id"], {})
    facts = [f"ponad {info['pages']} {plural(info['pages'], 'strona', 'strony', 'stron')}", f"{n_ch} {plural(n_ch, 'rozdział', 'rozdziały', 'rozdziałów')}", "PDF od razu po zakupie"]
    tpl = any("Szablony" in t["title"] for t in info["toc"])
    if tpl:
        facts.insert(2, "szablony do wydruku")
    body = f"""<style>
.ins-hero{{display:grid;grid-template-columns:200px minmax(0,1fr);gap:28px;align-items:center;margin:8px 0 28px}}
.ins-hero img{{width:200px;border-radius:10px;box-shadow:0 18px 40px rgba(0,0,0,.22)}}
.chips{{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 16px;padding:0;list-style:none}}
.chips li{{font:600 14px system-ui,sans-serif;background:#fff;border:1px solid #e4dccb;border-radius:999px;padding:6px 12px}}
.paper{{background:#fff;border-radius:6px;box-shadow:0 1px 0 #e4dccb,0 14px 34px rgba(17,61,52,.10);padding:34px clamp(20px,5vw,48px);margin:22px 0;position:relative}}
.paper .lbl{{font:700 12px system-ui,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:#a07d2c;margin:0 0 10px}}
.toc2{{list-style:none;padding:0;margin:0;font-family:system-ui,sans-serif}}
.toc2 li{{display:flex;align-items:baseline;gap:8px;font-size:17px;line-height:1.5;padding:5px 0}}
.toc2 i{{flex:1;border-bottom:1px dotted #c9bfa8;transform:translateY(-4px)}}
.toc2 b{{font-weight:600;color:#6b6b63;min-width:2ch;text-align:right}}
.toc2 .hid span{{display:block;height:12px;border-radius:6px;background:#ece5d5;flex:none}}.toc2 .hid i{{border-color:#ece5d5}}.toc2 .hid{{opacity:.8}}
.toc2 .hid:nth-of-type(n+7){{opacity:.45}}.toc2 .rest{{display:block;font:600 15px system-ui,sans-serif;color:#a07d2c;padding-top:10px}}
.frag{{max-height:330px;overflow:hidden;-webkit-mask-image:linear-gradient(#000 60%,transparent);mask-image:linear-gradient(#000 60%,transparent)}}
.frag p{{font-size:19px;line-height:1.75;margin:0}}
.more{{font:600 15px system-ui,sans-serif;color:#113d34;margin:-6px 0 0}}
@media(max-width:560px){{.ins-hero{{grid-template-columns:1fr;text-align:center}}.ins-hero img{{margin:auto;width:170px}}.chips{{justify-content:center}}}}
</style>
<div class="ins-hero"><img src="{cover}" alt="Okładka: {html.escape(ebook['title'])}" width="200" height="290">
<div><p class="meta" style="margin:0">Poradnik PDF · Złote Studio</p><h1 style="margin:6px 0 4px">Zajrzyj do środka: {html.escape(ebook['title'])}</h1>
{reviews.badge(ebook['id'], link='#opinie')}
<p style="font-size:18px;margin:0">Dla: {html.escape(ebook['audience'])}.</p>
<ul class="chips">{''.join(f'<li>{html.escape(f)}</li>' for f in facts)}</ul>
<a class="btn" href="{buy}" style="display:inline-block;background:#113d34;color:#f7f1e2;padding:13px 20px;border-radius:10px;text-decoration:none;font:700 17px system-ui,sans-serif">Kup poradnik – {html.escape(ebook['price'])}</a></div></div>
<div class="paper"><p class="lbl">Spis treści</p><ol class="toc2">{toc}</ol></div>
<div class="paper"><p class="lbl">Fragment wstępu</p><div class="frag"><p>{html.escape(paras)}</p></div></div>
<p class="more">To tylko początek – cały plan krok po kroku znajdziesz w poradniku.</p>
{pakiet.box(ebook_id=ebook['id'])}
{reviews.section(ebook['id'])}
<div class="cta"><img src="{cover}" alt=""><div><strong>{html.escape(ebook['title'])}</strong>
<p style="font-size:16px;margin:6px 0">Ponad {info['pages']} {plural(info['pages'], 'strona', 'strony', 'stron')} konkretów{', szablony do wydruku' if tpl else ''}. PDF dostajesz od razu po zakupie.</p>
<a class="btn" href="{buy}">Kup poradnik – {html.escape(ebook['price'])}</a></div></div>
{f'<p class="meta">Więcej darmowych porad z tego tematu: <a href="{SITE}/{topic["slug"]}/" style="color:#113d34">{html.escape(topic["name"])}</a></p>' if topic else ''}"""
    desc = f"Spis treści i fragment poradnika PDF „{ebook['title']}”. Zobacz, co jest w środku, zanim kupisz."
    ld = {"@context": "https://schema.org", "@type": "Book", "name": ebook["title"], "bookFormat": "https://schema.org/EBook",
          "inLanguage": "pl", "numberOfPages": info["pages"], "image": cover, "url": url(ebook),
          "publisher": {"@type": "Organization", "name": "Złote Studio"},
          "offers": {"@type": "Offer", "price": re.sub(r"[^\d,.]", "", ebook["price"]).replace(",", "."), "priceCurrency": "PLN", "url": ebook["url"],
                     "availability": "https://schema.org/InStock"}}
    if reviews.json_ld(ebook["id"]):
        ld["aggregateRating"] = reviews.json_ld(ebook["id"])
    head = f'<meta property="og:image" content="{cover}"><script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    return blog._page(f"{ebook['title']} – spis treści i fragment | Złote Studio", desc, url(ebook), body, head)


def pages(brand):
    data = json.load(open(DATA, encoding="utf-8")) if os.path.exists(DATA) else {}
    made = []
    for e in brand["ebooks"]:
        if e["id"] not in data:
            continue
        folder = os.path.join(DOCS, "poradnik", slug(e))
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
            f.write(page(e, data[e["id"]]))
        made.append((url(e), None))
    return made


if __name__ == "__main__" and sys.argv[1:2] == ["extract"]:
    src = sys.argv[2]
    out = {}
    for name in os.listdir(src):
        eid = os.path.splitext(name)[0]
        out[eid] = parse(open(os.path.join(src, name), encoding="utf-8").read())
        print(eid, len(out[eid]["toc"]), "pozycji,", out[eid]["pages"], "stron")
    json.dump(out, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
