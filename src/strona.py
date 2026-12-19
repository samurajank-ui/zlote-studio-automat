"""Strona główna zlotestudio.pl – składana codziennie z data/ebooks.json, blog.json i narzędzi.

Zachowuje znaczniki, które uzupełniają inne moduły:
  <!--ORG--> i <!--MLHEAD--> (social.apply), <!--LEAD--> i <!--SOCIAL--> (formularz i przyciski),
  karty <div class="card"><a class="cardlink" href=".../p/…"> (oceny z reviews.landing), <!--NARZEDZIA-->, <!--HUBS-->.
"""
import datetime as dt
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
ORDER = ["oszczedzanie", "budzet", "gotowanie", "cv", "rozmowa", "stewardessa", "przemysliwanie", "nauka", "bieganie"]
IMG = {"oszczedzanie": "rok-oszczedzania-2027", "budzet": "budzet-domowy", "cv": "cv-ktore-dostaje-odpowiedz", "stewardessa": "stewardessa",
       "przemysliwanie": "przestan-przemysliwac", "nauka": "ucz-sie-skuteczniej", "bieganie": "zacznij-biegac",
       "rozmowa": "rozmowa-kwalifikacyjna", "gotowanie": "tanie-gotowanie"}
CAT = {"oszczedzanie": ("Pieniądze", "#1b7a52"), "budzet": ("Pieniądze", "#1b7a52"), "cv": ("Praca", "#2f5fb8"),
       "stewardessa": ("Praca", "#2f5fb8"), "przemysliwanie": ("Spokojna głowa", "#6b4bc4"), "nauka": ("Nauka", "#b5651d"),
       "bieganie": ("Ruch", "#c2416b"), "rozmowa": ("Praca", "#2f5fb8"), "gotowanie": ("Pieniądze", "#1b7a52")}
import katalog  # noqa: E402 – poradniki dodane przez Katalogowego
ORDER = katalog.order(ORDER)
for _k, _v in katalog.extra("img").items():
    IMG.setdefault(_k, _v)
for _k, _v in katalog.extra("category").items():
    CAT.setdefault(_k, (_v, katalog.CATS.get(_v, "#113d34")))
TAGLINE = {"oszczedzanie": "Plan na cały rok: poduszka finansowa, wyzwania i nowe konta OKI od 2027"}

CSS = """
:root{--g:#113d34;--g2:#0b2b24;--gold:#e6c36a;--gold2:#c9a24a;--cream:#f7f3ea;--ink:#1c2824;--mut:#5d6b65;--line:#e7e0d0}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font-family:Inter,system-ui,-apple-system,'Segoe UI',sans-serif;background:var(--cream);color:var(--ink);font-size:17px;line-height:1.55;-webkit-font-smoothing:antialiased}
a{color:inherit}img{max-width:100%;display:block}
.wrap{max-width:1160px;margin:0 auto;padding:0 24px}
h1,h2,h3,.serif{font-family:Fraunces,Georgia,'Times New Roman',serif;letter-spacing:-.01em}
.top{position:sticky;top:0;z-index:20;background:rgba(247,243,234,.86);backdrop-filter:saturate(1.4) blur(12px);-webkit-backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
.top .wrap{display:flex;align-items:center;gap:22px;height:66px}
.logo{display:flex;align-items:center;gap:10px;text-decoration:none;font:700 20px Fraunces,Georgia,serif;color:var(--g)}
.logo i{width:34px;height:34px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#f6dc8f,#c9a24a 60%,#9c7a2c);box-shadow:inset 0 -2px 4px #0003;display:grid;place-items:center;font:800 13px Inter,sans-serif;color:var(--g);font-style:normal}
.nav{display:flex;align-items:center;gap:22px;margin-left:auto;font-size:15px;font-weight:600}.nav a{text-decoration:none;color:var(--mut)}.nav a:hover{color:var(--g)}
.btn{display:inline-flex;align-items:center;gap:8px;padding:13px 22px;border-radius:999px;font-weight:700;font-size:16px;text-decoration:none;transition:transform .15s,box-shadow .15s}
.btn:hover{transform:translateY(-1px)}.btn.gold{background:var(--gold);color:var(--g2);box-shadow:0 8px 24px #e6c36a55}
.btn.ghost{border:1.5px solid #ffffff55;color:#fff}.btn.dark{background:var(--g);color:#fff}.btn.sm{padding:9px 16px;font-size:14px}
.hero{background:radial-gradient(900px 500px at 85% 10%,#2c6b5a 0%,transparent 60%),radial-gradient(700px 400px at 0% 100%,#0a2620 0%,transparent 70%),var(--g);color:#f3efe4;overflow:hidden}
.hero .wrap{display:grid;grid-template-columns:1.1fr .9fr;gap:40px;align-items:center;padding-top:72px;padding-bottom:80px}
.eyebrow{display:inline-block;font-size:13px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--gold);background:#ffffff12;border:1px solid #ffffff22;padding:6px 12px;border-radius:999px}
.hero h1{font-size:clamp(38px,5vw,62px);line-height:1.04;margin:18px 0 16px;font-weight:600;color:#fff}.hero h1 em{font-style:italic;color:var(--gold)}
.hero p.lead{font-size:19px;color:#d6e2dc;max-width:560px;margin:0 0 28px}
.ctas{display:flex;gap:12px;flex-wrap:wrap}
.trust{display:flex;gap:18px;flex-wrap:wrap;margin-top:28px;font-size:14px;color:#c4d4cd}.trust b{color:#fff}
.fan{position:relative;height:440px}
.fan img{position:absolute;width:230px;border-radius:10px;box-shadow:0 30px 60px #0007,0 6px 14px #0004;top:50%;left:50%;transition:transform .4s}
.fan .f1{transform:translate(-118%,-48%) rotate(-11deg)}.fan .f2{transform:translate(-50%,-56%);z-index:2;width:250px}
.fan .f3{transform:translate(18%,-48%) rotate(10deg)}
.fan:hover .f1{transform:translate(-128%,-50%) rotate(-14deg)}.fan:hover .f3{transform:translate(28%,-50%) rotate(13deg)}
.topics{padding:26px 0 6px}.topics .wrap{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.topics span{font-size:14px;font-weight:700;color:var(--mut);margin-right:4px}
.topics a{font-size:14px;font-weight:600;text-decoration:none;background:#fff;border:1px solid var(--line);padding:8px 14px;border-radius:999px;color:var(--g)}
.topics a:hover{border-color:var(--gold2)}
section.block{padding:56px 0}
.head{display:flex;align-items:end;justify-content:space-between;gap:20px;margin-bottom:26px}
.head h2{font-size:clamp(28px,3.4vw,40px);margin:0;font-weight:600;color:var(--g)}.head p{margin:6px 0 0;color:var(--mut)}
.head a{font-weight:700;color:var(--gold2);text-decoration:none;white-space:nowrap}
main#poradniki{padding-top:46px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:22px}
.card{background:#fff;border-radius:20px;overflow:hidden;border:1px solid var(--line);box-shadow:0 1px 2px #0000000a;display:flex;flex-direction:column;transition:transform .2s,box-shadow .2s}
.card:hover{transform:translateY(-4px);box-shadow:0 20px 40px #113d3418}
.cardlink{display:flex;flex-direction:column;flex:1;text-decoration:none;color:inherit}
.cover{background:linear-gradient(160deg,#f3ecdc,#e9dfc8);padding:26px 0 0;display:flex;justify-content:center;height:250px;overflow:hidden}
.cover img{width:150px;border-radius:6px 6px 0 0;box-shadow:0 18px 30px #0003;transition:transform .3s}.card:hover .cover img{transform:translateY(-6px) rotate(-1.5deg)}
.body{padding:18px 20px 6px;flex:1;display:flex;flex-direction:column}
.cat{align-self:flex-start;font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;padding:4px 10px;border-radius:999px;margin-bottom:10px}
.card h2{font-size:21px;line-height:1.2;margin:0 0 8px;color:var(--ink);font-weight:600}
.card .tag{font-size:14.5px;color:var(--mut);margin:0 0 12px}
.card ul{list-style:none;padding:0;margin:0 0 14px;font-size:14px;color:#33403b}.card li{padding-left:22px;position:relative;margin:3px 0}
.card li:before{content:"✓";position:absolute;left:0;color:var(--gold2);font-weight:800}
.buy{display:flex;align-items:center;justify-content:space-between;margin-top:auto;padding:14px 0 4px;border-top:1px dashed var(--line)}
.price{font:600 26px Fraunces,Georgia,serif;color:var(--g)}.price small{font:600 12px Inter,sans-serif;color:var(--mut);display:block;letter-spacing:.04em}
.buy .btn{padding:10px 18px;font-size:15px}
.peek{display:block;text-align:center;padding:12px;font-size:14px;font-weight:700;color:var(--gold2);text-decoration:none;border-top:1px solid var(--line);background:#fcfaf4}
.peek:hover{background:#f6efdc}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}
.step{background:#fff;border:1px solid var(--line);border-radius:20px;padding:26px}
.step b{display:grid;place-items:center;width:44px;height:44px;border-radius:50%;background:var(--g);color:var(--gold);font:700 20px Fraunces,serif;margin-bottom:14px}
.step h3{margin:0 0 6px;font-size:21px;font-weight:600}.step p{margin:0;color:var(--mut);font-size:15.5px}
.tools{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:18px}
.tool{background:var(--g);color:#e9f0ec;border-radius:20px;padding:22px;text-decoration:none;position:relative;overflow:hidden;transition:transform .2s}
.tool:hover{transform:translateY(-3px)}.tool:after{content:"";position:absolute;right:-40px;top:-40px;width:130px;height:130px;border-radius:50%;background:#ffffff0d}
.tool i{font-style:normal;font-size:26px}.tool h3{color:#fff;font-size:20px;margin:10px 0 6px;font-weight:600}.tool p{margin:0 0 12px;font-size:14.5px;color:#c4d4cd}
.tool span{font-weight:700;color:var(--gold);font-size:14px}
.posts{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:20px}
.post{background:#fff;border:1px solid var(--line);border-radius:20px;padding:22px;text-decoration:none;display:flex;flex-direction:column;transition:border-color .2s}
.post:hover{border-color:var(--gold2)}.post small{color:var(--gold2);font-weight:700;font-size:13px;letter-spacing:.04em;text-transform:uppercase}
.post h3{font-size:20px;line-height:1.25;margin:8px 0;font-weight:600;color:var(--ink)}.post p{margin:0 0 12px;color:var(--mut);font-size:15px}
.post span{margin-top:auto;font-weight:700;color:var(--g);font-size:14px}
.druk{padding:0;overflow:hidden}.druk img{width:100%;height:190px;object-fit:cover;object-position:top;background:#f3efe6;border-bottom:1px solid var(--line);display:block}.druk div{padding:18px 20px 20px;display:flex;flex-direction:column;flex:1}
.leadwrap{padding:20px 0 10px}
.leadwrap #checklisty{background:radial-gradient(600px 300px at 100% 0%,#2c6b5a,transparent 70%),var(--g)!important;border-radius:28px!important;padding:40px!important;margin:0!important;font-family:Inter,system-ui,sans-serif!important}
.leadwrap #checklisty h2{font:600 clamp(26px,3vw,36px) Fraunces,Georgia,serif!important;margin-bottom:10px!important}
.leadwrap #checklisty ul{columns:2;column-gap:28px}
.socialwrap section{border:1px solid var(--line);border-radius:24px!important;font-family:Inter,system-ui,sans-serif!important}
.faq{max-width:820px}.faq details{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 20px;margin-bottom:10px}
.faq summary{font-weight:700;cursor:pointer;list-style:none;display:flex;justify-content:space-between}.faq summary:after{content:"+";color:var(--gold2);font-size:22px;line-height:1}
.faq details[open] summary:after{content:"–"}.faq p{margin:10px 0 0;color:var(--mut)}
.rating{font-size:14px!important;margin:-2px 0 8px!important}
footer{background:var(--g2);color:#a9bcb4;margin-top:40px;padding:44px 0 30px;font-size:15px}
footer .wrap{display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:30px}footer h4{color:#fff;margin:0 0 10px;font-size:15px}
footer a{display:block;text-decoration:none;color:#cfdcd6;margin:5px 0}footer a:hover{color:var(--gold)}
footer .copy{grid-column:1/-1;border-top:1px solid #ffffff1a;padding-top:18px;font-size:13px}
@media(max-width:900px){.hero .wrap{grid-template-columns:1fr;padding-top:44px;padding-bottom:40px}.fan{height:230px}
 .fan img{width:120px}.fan .f2{width:135px}.steps{grid-template-columns:1fr}.nav a:not(.btn){display:none}
 footer .wrap{grid-template-columns:1fr}.leadwrap #checklisty ul{columns:1}}
@media(max-width:560px){.wrap{padding:0 16px}.grid{grid-template-columns:1fr 1fr;gap:12px}.cover{height:170px;padding-top:16px}.cover img{width:104px}
 .body{padding:12px 12px 4px}.card h2{font-size:16px}.card .tag,.card ul{display:none}.cat{font-size:10px;margin-bottom:6px}
 .buy{flex-direction:column;align-items:stretch;gap:8px}.price{font-size:20px}.buy .btn{justify-content:center;padding:9px 10px;font-size:14px}
 .peek{font-size:13px;padding:10px 6px}section.block{padding:40px 0}.leadwrap #checklisty{padding:24px!important}.head{flex-direction:column;align-items:start}
 .hero h1{font-size:36px}.topics .wrap{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;padding-bottom:6px}.topics a{white-space:nowrap}.hero p.lead{font-size:17px}.trust{gap:10px}}
"""


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _e(x):
    return html.escape(str(x))


def _img(eid):
    name = IMG.get(eid)
    if name and os.path.exists(os.path.join(DOCS, "img", name + ".jpg")):
        return f"img/{name}.jpg"
    return f"blog/covers/{eid}.png"


def _inside(e):
    import blog
    slug = e["url"].rstrip("/").split("/")[-1]
    if not os.path.isdir(os.path.join(DOCS, "poradnik", slug)):
        slug = blog.slugify(e["title"])
    return f"/poradnik/{slug}/" if os.path.isdir(os.path.join(DOCS, "poradnik", slug)) else None


def _card(e):
    cat, col = CAT.get(e["id"], ("Poradnik", "#113d34"))
    items = [x.strip() for x in e["contents"].split(",") if x.strip()][:3]
    lis = "".join(f"<li>{_e(x[0].upper() + x[1:])}</li>" for x in items)
    href = f'{e["url"]}?utm_source=strona&utm_medium=www&utm_campaign={e["id"]}'
    tag = TAGLINE.get(e["id"]) or (e["audience"][0].upper() + e["audience"][1:])
    peek = _inside(e)
    num = e["price"].replace(" zł", "")
    return (f'<div class="card"><a class="cardlink" href="{href}"><div class="cover"><img src="{_img(e["id"])}" alt="{_e(e["title"])}" loading="lazy"></div>'
            f'<div class="body"><span class="cat" style="color:{col};background:{col}14">{_e(cat)}</span><h2>{_e(e["title"])}</h2>'
            f'<p class="tag">{_e(tag)}</p><ul>{lis}</ul>'
            f'<div class="buy"><div class="price">{_e(num)} zł<small>PDF · OD RAZU</small></div><span class="btn dark">Kup PDF</span></div></div></a>'
            + (f'<a class="peek" href="{peek}">Zajrzyj do środka →</a>' if peek else "") + "</div>")


def tools_block():
    import narzedzia
    icons = {"plan-oszczedzania": "🐷", "poduszka-finansowa": "🛟", "plan-splaty-dlugow": "⛓️", "ile-godzin-pracy": "⏱️", "obiady-na-tydzien": "🍲",
             "pytania-na-rozmowie-kwalifikacyjnej": "🎤"}
    items = "".join(f'<a class="tool" href="/narzedzia/{s}/"><i>{icons.get(s, "🧮")}</i><h3>{_e(x["name"])}</h3><p>{_e(x["card"])}</p>'
                    f'<span>Otwórz za darmo →</span></a>' for s, x in narzedzia.TOOLS.items())
    return (f'<!--NARZEDZIA--><section class="block" id="narzedzia"><div class="wrap"><div class="head"><div><h2>Darmowe narzędzia</h2>'
            f'<p>Policz to w 2 minuty – bez logowania, nic nie wysyłasz.</p></div><a href="/narzedzia/">Wszystkie narzędzia →</a></div>'
            f'<div class="tools">{items}</div></div></section><!--/NARZEDZIA-->')


def druk_block():
    """Najnowsze darmowe materiały do druku z Warsztatu (sekcja pojawia się, gdy jest pierwszy)."""
    import warsztat
    its = [i for i in reversed(warsztat.items()) if os.path.exists(os.path.join(DOCS, warsztat.OUT, i["slug"], "index.html"))][:3]
    if not its:
        return ""
    cards = "".join(
        f'<a class="post druk" href="/{warsztat.OUT}/{i["slug"]}/">'
        + (f'<img src="/{warsztat.OUT}/{i["slug"]}/podglad.jpg" alt="Podgląd: {_e(i["title"])}" loading="lazy">' if i.get("preview") else "")
        + f'<div><small>{_e(warsztat.FORMAT_PL.get(i["format"], "PDF"))} · PDF</small><h3>{_e(i["title"])}</h3>'
          f'<p>{_e(i.get("description", ""))}</p><span>Pobierz za darmo →</span></div></a>' for i in its)
    return (f'<section class="block" id="do-druku" style="padding-top:10px"><div class="wrap"><div class="head"><div><h2>Darmowe do druku</h2>'
            f'<p>Gotowe plany, tabele i trackery PDF – pobierasz od razu, bez zapisu.</p></div><a href="/{warsztat.OUT}/">Wszystkie →</a></div>'
            f'<div class="posts">{cards}</div></div></section>')


def build(brand):
    import seo
    import pakiet
    pakiet_box = pakiet.box("strona")
    import social
    books = {e["id"]: e for e in brand["ebooks"]}
    order = [books[i] for i in ORDER if i in books] + [e for e in brand["ebooks"] if e["id"] not in ORDER]
    prices = sorted(int(e["price"].split()[0]) for e in order if e["price"].split()[0].isdigit())
    old = ""
    path = os.path.join(DOCS, "index.html")
    if os.path.exists(path):
        old = open(path, encoding="utf-8").read()
    verify = "".join(x for x in ('<meta name="p:domain_verify" content="67b495bfdc2220247ab9db2c9ca0e9e2"/>',
                                 '<meta name="google-site-verification" content="AcdG6qXPadtsj-F0Yk39A9Ih3UrWSZG1MBvFByRJHik" />'))
    fan = "".join(f'<img class="f{n}" src="{_img(i)}" alt="" width="250">' for n, i in enumerate(("budzet", "oszczedzanie", "cv"), 1))
    hubs = "".join(f'<a href="/{t["slug"]}/">{_e(t["name"])}</a>' for t in seo.TOPICS.values())
    posts = sorted(load(os.path.join(ROOT, "data", "blog.json"), []), key=lambda p: p.get("updated", p["date"]), reverse=True)[:3]
    titles = {e["id"]: CAT.get(e["id"], ("Poradnik",))[0] for e in order}
    post_html = "".join(f'<a class="post" href="/blog/{p["slug"]}/"><small>{_e(titles.get(p["ebook"], "Poradnik"))}</small>'
                        f'<h3>{_e(p["title"])}</h3><p>{_e(p.get("description", ""))}</p><span>Czytaj →</span></a>' for p in posts)
    faq = [("Jak dostanę poradnik?", "Kupujesz w naszym sklepie, a plik PDF dostajesz od razu po zakupie. Możesz go czytać na telefonie, komputerze albo wydrukować."),
           ("Czy poradniki są po polsku?", "Tak – wszystkie są napisane po polsku, z przykładami, planami krok po kroku i checklistami do odhaczania."),
           ("Czy mogę najpierw zobaczyć, co jest w środku?", "Tak. Przy każdym poradniku jest „Zajrzyj do środka” – spis treści i przykładowe strony."),
           ("Mam pytanie – gdzie pisać?", "Napisz na zlotestudio52@gmail.com albo przez stronę kontaktu. Odpowiadamy po ludzku.")]
    faq_html = "".join(f"<details><summary>{_e(q)}</summary><p>{_e(a)}</p></details>" for q, a in faq)
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    import re as _re
    keep_social = _re.search(r"<!--SOCIAL-->.*?<!--/SOCIAL-->", old, _re.S)
    social_html = keep_social.group(0) if keep_social else social.block()
    year = dt.date.today().year
    druk_html = druk_block()
    druk_link = '<a href="/do-druku/">Darmowe do druku</a>' if druk_html else ""
    page = f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
{verify}
<title>Złote Studio – poradniki PDF o pieniądzach i pracy</title>
<meta name="description" content="Praktyczne poradniki PDF po polsku: oszczędzanie i OKI, budżet domowy, CV i szukanie pracy, nauka, bieganie. Darmowe kalkulatory, plany i checklisty do druku."><link rel="canonical" href="{SITE}/">
<meta property="og:title" content="Złote Studio – poradniki PDF o pieniądzach i pracy"><meta property="og:image" content="{SITE}/img/budzet-domowy.jpg">
<meta property="og:type" content="website"><meta property="og:url" content="{SITE}/"><meta name="theme-color" content="#113d34">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,600;1,9..144,600&family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(faq_ld, ensure_ascii=False)}</script>
{social.org()}{social.ML_SCRIPT}</head><body>
<header class="top"><div class="wrap"><a class="logo" href="/"><i>ZS</i>Złote Studio</a>
<nav class="nav"><a href="#poradniki">Poradniki</a><a href="#narzedzia">Kalkulatory</a><a href="/blog/">Blog</a><a href="/checklisty/">Checklisty</a>
<a class="btn gold sm" href="{brand.get('shop', '')}?utm_source=strona&utm_medium=www&utm_campaign=menu">Sklep</a></nav></div></header>
<section class="hero"><div class="wrap"><div>
<span class="eyebrow">Poradniki PDF po polsku</span>
<h1>Konkretne plany na <em>pieniądze</em>, pracę i&nbsp;codzienność</h1>
<p class="lead">Bez lania wody: kroki, przykłady i checklisty do odhaczania. Budżet, oszczędzanie, tanie gotowanie, CV, rozmowa o pracę, nauka, bieganie i spokojna głowa.</p>
<div class="ctas"><a class="btn gold" href="#poradniki">Zobacz poradniki</a><a class="btn ghost" href="#checklisty">🎁 Darmowe checklisty</a></div>
<div class="trust"><span>✓ <b>PDF od razu</b> po zakupie</span><span>✓ od <b>{prices[0] if prices else 29} zł</b></span><span>✓ <b>{len(order)} poradników</b> · podgląd przed zakupem</span></div>
</div><div class="fan" aria-hidden="true">{fan}</div></div></section>
<!--HUBS--><nav class="topics" aria-label="Tematy"><div class="wrap"><span>Tematy:</span>{hubs}</div></nav><!--/HUBS-->
<main id="poradniki"><div class="wrap"><div class="head"><div><h2>Poradniki</h2><p>Wybierz temat – każdy poradnik to gotowy plan działania.</p></div>
<a href="{brand.get('shop', '')}?utm_source=strona&utm_medium=www&utm_campaign=wszystkie">Wszystkie w sklepie →</a></div>
{pakiet_box}<div class="grid">{''.join(_card(e) for e in order)}</div></div></main>
<section class="block"><div class="wrap"><div class="head"><div><h2>Jak to działa</h2></div></div><div class="steps">
<div class="step"><b>1</b><h3>Wybierz temat</h3><p>Zajrzyj do środka i sprawdź spis treści oraz przykładowe strony.</p></div>
<div class="step"><b>2</b><h3>Kup w sklepie</h3><p>Płacisz raz – bez abonamentu. Linki prowadzą prosto do naszego sklepu.</p></div>
<div class="step"><b>3</b><h3>Działaj od dziś</h3><p>PDF od razu po zakupie: czytaj na telefonie albo wydrukuj i odhaczaj.</p></div></div></div></section>
{tools_block()}
{druk_html}
<section class="block" style="padding-top:10px"><div class="wrap"><div class="head"><div><h2>Najnowsze na blogu</h2><p>Darmowe porady – krótko i konkretnie.</p></div><a href="/blog/">Wszystkie artykuły →</a></div>
<div class="posts">{post_html}</div></div></section>
<div class="leadwrap"><div class="wrap">{social.lead()}</div></div>
<section class="block"><div class="wrap faq"><div class="head"><div><h2>Pytania</h2></div></div>{faq_html}</div></section>
<div class="socialwrap"><div class="wrap">{social_html}</div></div>
<footer><div class="wrap"><div><a class="logo" href="/" style="color:#fff"><i>ZS</i>Złote Studio</a><p style="margin:12px 0 0;max-width:340px">Praktyczne poradniki PDF po polsku – o pieniądzach, pracy i codziennych nawykach.</p></div>
<div><h4>Na skróty</h4><a href="{brand.get('shop', '')}">Sklep</a><a href="/blog/">Blog</a><a href="/narzedzia/">Darmowe kalkulatory</a><a href="/checklisty/">Darmowe checklisty</a>{druk_link}</div>
<div><h4>Kontakt</h4><a href="mailto:zlotestudio52@gmail.com">zlotestudio52@gmail.com</a><a href="/kontakt/">O nas i kontakt</a><a href="/polityka-prywatnosci/">Polityka prywatności</a></div>
<div class="copy">© {year} Złote Studio</div></div></footer>
</body></html>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return path


if __name__ == "__main__":
    print(build(load(os.path.join(ROOT, "data", "ebooks.json"), None)))
