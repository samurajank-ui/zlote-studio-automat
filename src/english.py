"""Test 3 – angielskie darmowe printables (bez sklepu): mierzymy zainteresowanie z Pinteresta.

Pliki PDF i grafiki robi raz: node tools/en_printables.js (docs/en/<slug>/ + info.json).
build() przy każdym przebudowaniu strony: strony /en/ i /en/<slug>/, kanał docs/rss-en.xml (piny wychodzą stopniowo,
po 1 co data/en.json:co_ile_dni). Pinterest: osobna tablica po angielsku podłączona do https://zlotestudio.pl/rss-en.xml.
Gdy w data/en.json jest ml_form (formularz MailerLite po angielsku), strony pokazują zapis na maila.
"""
import datetime as dt
import html
import json
import os
from email.utils import format_datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
ML_ACCOUNT = "2851093"
TAGS = {"monthly-budget-planner": ["budgetplanner", "budgeting", "freeprintable", "moneytips", "personalfinance"],
        "savings-challenge-tracker": ["savingschallenge", "52weeksavingschallenge", "savemoney", "freeprintable", "moneysavingtips"],
        "weekly-meal-planner": ["mealplanning", "mealplanner", "grocerylist", "freeprintable", "budgetmeals"]}
CSS = """*{box-sizing:border-box}body{margin:0;font-family:Inter,system-ui,sans-serif;color:#222;background:#fbf7ee;line-height:1.6}
header{background:#113d34;color:#fff;padding:14px 20px}header a{color:#fff;text-decoration:none;font-weight:700}header span{color:#c9a24a}
main{max-width:860px;margin:0 auto;padding:26px 20px 50px}h1{font-family:Georgia,serif;color:#113d34;font-size:36px;line-height:1.15;margin:8px 0 12px}
.lead{font-size:19px;color:#444}.btn{display:inline-block;background:#113d34;color:#fff;padding:15px 28px;border-radius:40px;font-weight:700;font-size:18px;text-decoration:none;margin:12px 0}
.btn:hover{background:#0b2b25}.prev{width:100%;max-width:420px;border-radius:6px;box-shadow:0 14px 40px rgba(0,0,0,.18);display:block;margin:16px 0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:18px;margin-top:20px}
.cards a{background:#fff;border:1px solid #e6dcc3;border-radius:14px;padding:14px;text-decoration:none;color:#222}.cards img{width:100%;border-radius:6px}
.cards b{display:block;color:#113d34;font-size:18px;margin-top:8px}.ml{background:#fff;border:2px solid #c9a24a;border-radius:16px;padding:16px;margin:20px 0}
footer{text-align:center;color:#888;font-size:13px;padding:20px}footer a{color:#888}"""


def _cfg():
    return json.load(open(os.path.join(ROOT, "data", "en.json"), encoding="utf-8"))


def items():
    base = os.path.join(DOCS, "en")
    out = []
    for slug in ["monthly-budget-planner", "savings-challenge-tracker", "weekly-meal-planner"]:
        f = os.path.join(base, slug, "info.json")
        if os.path.exists(f):
            out.append(json.load(open(f, encoding="utf-8")))
    return out


def _ml(cfg):
    if not cfg.get("ml_form"):
        return "", ""
    head = ("<script>(function(w,d,e,u,f,l,n){w[f]=w[f]||function(){(w[f].q=w[f].q||[]).push(arguments);},l=d.createElement(e),l.async=1,l.src=u,"
            "n=d.getElementsByTagName(e)[0],n.parentNode.insertBefore(l,n);})(window,document,'script','https://assets.mailerlite.com/js/universal.js','ml');"
            f"ml('account','{ML_ACCOUNT}');</script>")
    box = (f'<div class="ml"><b>Want new free printables by email?</b> One short email when a new one is ready. Unsubscribe any time.'
           f'<div class="ml-embedded" data-form="{html.escape(cfg["ml_form"])}"></div></div>')
    return head, box


def _page(title, desc, url, body, img, head=""):
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><meta name="description" content="{html.escape(desc)}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{img}"><meta property="og:locale" content="en_US"><meta name="twitter:card" content="summary_large_image">{head}<style>{CSS}</style></head><body>
<header><a href="{SITE}/en/">Złote Studio <span>· Free Printables</span></a></header><main>{body}</main>
<footer>Free printables for personal use · made by Złote Studio, Poland · <a href="{SITE}/polityka-prywatnosci/">privacy</a> · zlotestudio52@gmail.com</footer></body></html>"""


def _write(rel, page):
    d = os.path.join(DOCS, rel)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def pages():
    cfg = _cfg()
    head, box = _ml(cfg)
    its = items()
    urls = []
    for it in its:
        s = it["slug"]
        url = f"{SITE}/en/{s}/"
        others = "".join(f'<a href="{SITE}/en/{o["slug"]}/"><img src="{SITE}/en/{o["slug"]}/preview.jpg" alt="{html.escape(o["name"])}" loading="lazy"><b>{html.escape(o["name"])}</b>Free PDF →</a>'
                         for o in its if o["slug"] != s)
        body = (f'<h1>Free {html.escape(it["name"])} (Printable PDF)</h1><p class="lead">{html.escape(it["desc"])}</p>'
                f'<a class="btn" href="{SITE}/en/{s}/{s}.pdf" download>⬇ Download the free PDF</a>'
                f'<img class="prev" src="{SITE}/en/{s}/preview.jpg" alt="Preview of the {html.escape(it["name"])}" width="816" height="1056">'
                f'<p>{it["pages"]} pages · US Letter (prints fine on A4) · no sign-up needed · for personal use.</p>' + box
                + f'<a class="btn" href="{SITE}/en/{s}/{s}.pdf" download>⬇ Download the free PDF</a><h2>More free printables</h2><div class="cards">{others}</div>')
        _write(f"en/{s}", _page(f"Free {it['name']} – Printable PDF", it["desc"], url, body, f"{SITE}/en/{s}/pin-1.jpg", head))
        urls.append((url, None))
    cards = "".join(f'<a href="{SITE}/en/{o["slug"]}/"><img src="{SITE}/en/{o["slug"]}/preview.jpg" alt="{html.escape(o["name"])}" loading="lazy"><b>{html.escape(o["name"])}</b>{html.escape(o["desc"][:110])}…</a>'
                    for o in its)
    body = (f'<h1>Free printables for budgeting, saving and meal planning</h1><p class="lead">Simple, clean PDF planners you can print today. '
            f'No sign-up needed.</p>{box}<div class="cards">{cards}</div>')
    _write("en", _page("Free Budget, Savings & Meal Planner Printables (PDF)", "Free printable PDFs: monthly budget planner, 52-week savings challenge tracker "
                       "and weekly meal planner with grocery list.", f"{SITE}/en/", body, f"{SITE}/en/monthly-budget-planner/pin-1.jpg", head))
    urls.append((f"{SITE}/en/", None))
    return urls


def schedule(today=None):
    """Kolejka pinów: pin-1 każdego printable, potem pin-2, potem pin-3 – po 1 co kilka dni od startu."""
    cfg = _cfg()
    start = dt.date.fromisoformat(cfg["start"])
    step = int(cfg.get("co_ile_dni", 2))
    its = items()
    out = []
    for v in range(3):
        for it in its:
            d = start + dt.timedelta(days=step * len(out))
            out.append({"date": d.isoformat(), "slug": it["slug"], "v": v + 1, "title": it["pins"][v][0] + ("" if it["pins"][v][0].startswith("Free") else " – Free Printable PDF"),
                        "desc": it["pins"][v][1] + ". " + it["desc"]})
    today = today or dt.date.today()
    return [p for p in out if p["date"] <= today.isoformat()], out


def feed(today=None):
    due, _ = schedule(today)
    rows = []
    for p in sorted(due, key=lambda x: x["date"], reverse=True):
        link = f"{SITE}/en/{p['slug']}/?utm_source=pinterest&utm_medium=pin&utm_campaign=en-test&utm_content=pin{p['v']}"
        img = f"{SITE}/en/{p['slug']}/pin-{p['v']}.jpg"
        d = dt.datetime.fromisoformat(p["date"]).replace(hour=15, tzinfo=ZoneInfo("Europe/Warsaw"))
        tags = TAGS.get(p["slug"], [])
        rows.append(f"""<item><title>{html.escape(p['title'])}</title><link>{html.escape(link)}</link><guid isPermaLink="true">{html.escape(link)}</guid>
<description>{html.escape(p['desc'] + ' ' + ' '.join('#' + t for t in tags))}</description>{''.join(f'<category>{t}</category>' for t in tags)}<pubDate>{format_datetime(d)}</pubDate>
<enclosure url="{img}" type="image/jpeg" length="0"/><media:content url="{img}" medium="image" type="image/jpeg"/></item>""")
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>
<title>Złote Studio – Free Printables</title><link>{SITE}/en/</link><description>Free printable planners: budget, savings, meal planning</description><language>en</language>
{''.join(rows)}
</channel></rss>"""
    with open(os.path.join(DOCS, "rss-en.xml"), "w", encoding="utf-8") as f:
        f.write(xml)
    return len(rows)


def build():
    if not items():
        return []
    urls = pages()
    n = feed()
    print(f"Test EN: {len(urls)} stron, pinów w rss-en.xml: {n}")
    return urls


if __name__ == "__main__":
    build()
