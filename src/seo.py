"""Widoczność w Google, Bing i na Pintereście.

hubs()        – strony tematyczne (np. /budzet-domowy/) zbierające wszystkie artykuły z tematu
relink()      – menu tematów, okruszki i „Przeczytaj też” w każdym artykule (także starszym)
extra_pins()  – 4 dodatkowe piny do artykułu (pytania z FAQ), wypuszczane stopniowo przez RSS
indexnow()    – natychmiastowe zgłaszanie nowych/zmienionych stron do Binga (i innych wyszukiwarek IndexNow)
"""
import datetime as dt
import glob
import html
import json
import os
import re
import secrets
import urllib.request

import blog
import render

ROOT = blog.ROOT
DOCS = blog.DOCS
SITE = blog.SITE
PIN_DAYS = (3, 8, 14, 21)  # po ilu dniach od artykułu wychodzą kolejne piny
INDEXNOW = os.path.join(ROOT, "data", "indexnow.json")

TOPICS = {
    "cv": {"slug": "praca-i-cv", "name": "Praca i CV",
           "h1": "CV i szukanie pracy – poradniki krok po kroku",
           "desc": "Jak napisać CV, które dostaje odpowiedź, dopasować je do ogłoszenia i przygotować się do rozmowy. Praktyczne poradniki z przykładami.",
           "intro": ["Szukanie pracy to w dużej mierze rzemiosło: dobrze dopasowane CV, przemyślane podsumowanie zawodowe i konkretne osiągnięcia zamiast listy obowiązków.",
                     "Tutaj zbieramy wszystkie nasze poradniki o CV, liście motywacyjnym i rekrutacji – od pierwszej pracy, przez zmianę branży, po powrót po przerwie."]},
    "budzet": {"slug": "budzet-domowy", "name": "Budżet domowy",
               "h1": "Budżet domowy i oszczędzanie – praktyczne poradniki",
               "desc": "Jak zrobić budżet domowy, kontrolować wydatki, zbudować poduszkę finansową i spłacać długi. Proste metody krok po kroku.",
               "intro": ["Budżet domowy nie polega na odmawianiu sobie wszystkiego, tylko na tym, żeby z góry zdecydować, na co idą pieniądze – zanim same się rozejdą.",
                         "Tu znajdziesz wszystkie nasze poradniki o planowaniu wydatków, oszczędzaniu, wydatkach nieregularnych i poduszce finansowej."]},
    "nauka": {"slug": "skuteczna-nauka", "name": "Skuteczna nauka",
              "h1": "Jak skutecznie się uczyć – sprawdzone metody",
              "desc": "Aktywne przypominanie, powtórki rozłożone w czasie, notatki i plan nauki do egzaminu. Poradniki dla uczniów, studentów i dorosłych.",
              "intro": ["Skuteczna nauka to mniej godzin nad książką, a więcej sprawdzania samego siebie i mądrze zaplanowanych powtórek.",
                        "Zebraliśmy tu wszystkie nasze poradniki o metodach nauki, koncentracji, planowaniu przed egzaminem i pomaganiu dziecku w nauce."]},
    "bieganie": {"slug": "bieganie-od-zera", "name": "Bieganie od zera",
                 "h1": "Bieganie od zera – poradniki dla początkujących",
                 "desc": "Jak zacząć biegać, marszobieg, plan treningowy dla początkujących i pierwsze 30 minut biegu bez przerwy. Spokojnie i bez kontuzji.",
                 "intro": ["Pierwsze tygodnie biegania decydują o tym, czy zostanie ono z Tobą na dłużej. Najczęstszy błąd to zbyt szybkie tempo i zbyt duży plan na start.",
                           "Tu znajdziesz wszystkie nasze poradniki dla początkujących: marszobieg, technikę, rozgrzewkę, sprzęt i motywację."]},
    "stewardessa": {"slug": "praca-stewardessy", "name": "Praca stewardessy",
                    "h1": "Jak zostać stewardessą lub stewardem – rekrutacja krok po kroku",
                    "desc": "Wymagania, CV, assessment day, rozmowa kwalifikacyjna i test z angielskiego. Poradniki dla kandydatów do pracy na pokładzie.",
                    "intro": ["Rekrutacja do linii lotniczych ma swoje zasady: zadania grupowe, rozmowę metodą STAR, test z angielskiego i wymagania dotyczące wyglądu.",
                              "Zebraliśmy tu wszystkie nasze poradniki dla kandydatów – także bez doświadczenia w lotnictwie."]},
    "oszczedzanie": {"slug": "oszczedzanie-i-oki", "name": "Oszczędzanie i OKI",
                     "h1": "Jak zacząć oszczędzać – poduszka finansowa, wyzwania i konto OKI",
                     "desc": "Jak odkładać co miesiąc, zbudować poduszkę finansową, wybrać konto oszczędnościowe, lokatę lub obligacje i zrozumieć OKI od 2027 r. Treści edukacyjne.",
                     "intro": ["Oszczędzanie zaczyna się od planu, a nie od zaciskania pasa: stały przelew w dniu wypłaty, osobne konto na cele i poduszka finansowa przed inwestowaniem.",
                               "Tu zbieramy nasze poradniki o regularnym odkładaniu, wyzwaniach oszczędnościowych i nowych Osobistych Kontach Inwestycyjnych. To treści edukacyjne, a nie porada finansowa."]},
    "przemysliwanie": {"slug": "spokojna-glowa", "name": "Spokojna głowa",
                       "h1": "Jak przestać przemyśliwać – techniki na gonitwę myśli",
                       "desc": "Jak zatrzymać krążące myśli, przestać zamartwiać się na zapas, spokojniej podejmować decyzje i wyciszyć głowę przed snem. Praktyczne techniki.",
                       "intro": ["Myśli, które krążą w kółko, zabierają sen i energię, ale rzadko prowadzą do rozwiązania. Dobra wiadomość: z tym nawykiem można pracować.",
                                 "Tu zbieramy nasze poradniki z prostymi technikami na co dzień. Nie zastępują one pomocy specjalisty – jeśli trudności trwają długo, porozmawiaj z psychologiem lub lekarzem."]},
    "rozmowa": {"slug": "rozmowa-kwalifikacyjna", "name": "Rozmowa o pracę",
                "h1": "Rozmowa kwalifikacyjna – pytania, odpowiedzi i przygotowanie",
                "desc": "Najczęstsze pytania na rozmowie kwalifikacyjnej z przykładowymi odpowiedziami, „opowiedz o sobie”, metoda STAR, pytanie o pieniądze i plan przygotowania.",
                "intro": ["Na rozmowie kwalifikacyjnej wygrywa nie ten, kto jest najlepszy, tylko ten, kto najlepiej pokaże, że pasuje do konkretnej pracy. Tego da się nauczyć.",
                          "Tu zbieramy nasze poradniki o przygotowaniu do rozmowy: pytania rekrutacyjne, trudne odpowiedzi, rozmowy online i to, co zrobić po rozmowie."]},
    "gotowanie": {"slug": "tanie-gotowanie", "name": "Tanie gotowanie",
                  "h1": "Tanie gotowanie – plan obiadów, zakupy i przepisy na cały tydzień",
                  "desc": "Jak gotować taniej: plan obiadów na tydzień, lista zakupów, gotowanie na zapas, resztki i proste przepisy, które nie marnują jedzenia ani pieniędzy.",
                  "intro": ["Tanie gotowanie to nie wyrzeczenia, tylko system: plan tygodnia, jedne zakupy z listą, gotowanie na zapas i dzień resztek.",
                            "Tu zbieramy nasze poradniki o planowaniu posiłków, mądrych zakupach i prostych obiadach. Bez diet i liczenia kalorii – chodzi o portfel i brak marnowania."]},
}
import katalog  # noqa: E402 – strony tematów poradników dodanych przez Katalogowego
for _k, _v in katalog.extra("topic").items():
    TOPICS.setdefault(_k, _v)


def nav():
    """Menu tematów w nagłówku każdej strony bloga."""
    links = "".join(f' · <a href="{SITE}/{t["slug"]}/">{html.escape(t["name"])}</a>' for t in TOPICS.values())
    return (f'<!--NAV--><header><a href="{SITE}/">Złote Studio</a> · <a href="{SITE}/blog/">Poradniki</a> · <a href="{SITE}/narzedzia/">Narzędzia</a>'
            f'<span style="font-weight:400;opacity:.9">{links}</span></header><!--/NAV-->')


def crumbs(ebook_id, title):
    t = TOPICS.get(ebook_id)
    if not t:
        return ""
    return (f'<!--CRUMB--><p class="meta" style="margin:0 0 4px"><a href="{SITE}/blog/" style="color:#113d34">Poradniki</a> › '
            f'<a href="{SITE}/{t["slug"]}/" style="color:#113d34">{html.escape(t["name"])}</a></p><!--/CRUMB-->')


def crumbs_ld(ebook_id, title, url):
    t = TOPICS.get(ebook_id)
    if not t:
        return ""
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Poradniki", "item": f"{SITE}/blog/"},
        {"@type": "ListItem", "position": 2, "name": t["name"], "item": f"{SITE}/{t['slug']}/"},
        {"@type": "ListItem", "position": 3, "name": title, "item": url}]}
    return f'<!--CRUMBLD--><script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script><!--/CRUMBLD-->'


def related(post, posts, n=3):
    same = [p for p in sorted(posts, key=lambda p: p["date"], reverse=True) if p["ebook"] == post["ebook"] and p["slug"] != post["slug"]]
    other = [p for p in sorted(posts, key=lambda p: p["date"], reverse=True) if p["ebook"] != post["ebook"]]
    return (same + other)[:n]


def related_block(post, posts):
    t = TOPICS.get(post["ebook"])
    rel = related(post, posts)
    items = "".join(f'<li><a href="{SITE}/blog/{r["slug"]}/">{html.escape(r["title"])}</a></li>' for r in rel)
    hub = (f'<li><a href="{SITE}/{t["slug"]}/"><strong>Wszystkie poradniki: {html.escape(t["name"])} →</strong></a></li>' if t else "")
    return f'<section class="related"><h2>Przeczytaj też</h2><ul>{items}{hub}</ul></section>'


def _sub(page, pattern, new, before=None):
    """Zamienia blok pasujący do wzorca albo wstawia go przed znacznikiem `before`."""
    if re.search(pattern, page, flags=re.S):
        return re.sub(pattern, lambda _: new, page, count=1, flags=re.S)
    if before and before in page:
        return page.replace(before, new + before, 1)
    return page


def peek(ebook):
    """Link do strony „Zajrzyj do środka” (spis treści i fragment)."""
    import inside
    return (f'<!--PEEK--><p style="margin:10px 0 0;font-size:15px"><a href="{inside.url(ebook)}" style="color:#a07d2c;font-weight:600">'
            f'Zajrzyj do środka – spis treści i fragment →</a></p><!--/PEEK-->')


def relink(posts, brand=None):
    """Odświeża menu, okruszki i „Przeczytaj też” we wszystkich stronach bloga (także w starszych artykułach)."""
    files = glob.glob(os.path.join(DOCS, "blog", "**", "index.html"), recursive=True)
    files += [os.path.join(DOCS, t["slug"], "index.html") for t in TOPICS.values()]
    by_slug = {p["slug"]: p for p in posts}
    n = 0
    for f in files:
        if not os.path.exists(f):
            continue
        page = open(f, encoding="utf-8").read()
        new = _sub(page, r"(<!--NAV-->)?<header>.*?</header>(<!--/NAV-->)?", nav())
        slug = os.path.basename(os.path.dirname(f))
        p = by_slug.get(slug) if os.path.dirname(os.path.dirname(f)).endswith("blog") else None
        if p:
            url = f"{SITE}/blog/{slug}/"
            new = _sub(new, r"<!--CRUMB-->.*?<!--/CRUMB-->", crumbs(p["ebook"], p["title"]), before='<p class="meta">')
            new = _sub(new, r"<!--CRUMBLD-->.*?<!--/CRUMBLD-->", crumbs_ld(p["ebook"], p["title"], url), before="</head>")
            if brand:
                e = next((b for b in brand["ebooks"] if b["id"] == p["ebook"]), None)
                if e:
                    new = re.sub(r"<!--PEEK-->.*?<!--/PEEK-->", "", new, flags=re.S)
                    new = re.sub(r'(<div class="cta">.*?<a class="btn"[^>]*>.*?</a>)', lambda m: m.group(1) + peek(e), new, flags=re.S)
            import narzedzia
            tool = narzedzia.box(p["ebook"])
            if tool:
                if "<!--TOOL-->" in new:
                    new = re.sub(r"<!--TOOL-->.*?<!--/TOOL-->", lambda _: tool, new, count=1, flags=re.S)
                elif '<nav class="toc">' in new:
                    new = new.replace('<nav class="toc">', tool + '<nav class="toc">', 1)
            block = related_block(p, posts)
            if '<section class="related">' in new:
                new = re.sub(r'<section class="related">.*?</section>', lambda _: block, new, count=1, flags=re.S)
            else:
                anchor = "<!--LEAD-->" if "<!--LEAD-->" in new else "</main>"
                new = new.replace(anchor, block + anchor, 1)
        if new != page:
            open(f, "w", encoding="utf-8").write(new)
            n += 1
    return n


def hubs(brand, posts):
    """Strony tematyczne. Temat bez artykułów dostaje noindex (żeby Google nie widział pustej strony)."""
    import social
    books = {e["id"]: e for e in brand["ebooks"]}
    made = []
    for eid, t in TOPICS.items():
        e = books.get(eid)
        if not e:
            continue
        mine = [p for p in sorted(posts, key=lambda p: p["date"], reverse=True) if p["ebook"] == eid]
        url = f"{SITE}/{t['slug']}/"
        buy = f"{e['url']}?utm_source=blog&utm_medium=hub&utm_campaign={eid}"
        cover = f"{SITE}/blog/covers/{eid}.png"
        items = "".join(f'<a href="{SITE}/blog/{p["slug"]}/"><article><p class="meta">{p["date"]}</p><h2>{html.escape(p["title"])}</h2>'
                        f'<p style="font-size:17px;margin:0">{html.escape(p["description"])}</p></article></a>' for p in mine)
        if not items:
            items = '<p>Pierwsze artykuły z tego tematu pojawią się wkrótce.</p>'
        cta = (f'<div class="cta"><img src="{cover}" alt="{html.escape(e["title"])}"><div><strong>{html.escape(e["title"])}</strong>'
               f'<p style="font-size:16px;margin:6px 0">Cały temat w jednym poradniku PDF – dla: {html.escape(e["audience"])}.</p>'
               f'<a class="btn" href="{buy}">Zobacz poradnik – {html.escape(e["price"])}</a>{peek(e)}</div></div>')
        free = (f'<div class="box"><strong>🎁 Darmowa checklista PDF</strong><p style="font-size:17px;margin:6px 0 0">'
                f'Zacznij od krótkiej listy do odhaczania – <a href="{SITE}/checklisty/" style="color:#113d34">pobierz {len(social.CHECKLISTS)} darmowych checklist</a>.</p></div>')
        intro = "".join(f'<p class="lead">{html.escape(x)}</p>' if i == 0 else f"<p>{html.escape(x)}</p>" for i, x in enumerate(t["intro"]))
        import narzedzia
        body = f'<h1>{html.escape(t["h1"])}</h1>{intro}{free}{narzedzia.box(eid)}<h2>Wszystkie artykuły</h2><div class="list">{items}</div>{cta}'
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": t["h1"], "description": t["desc"], "url": url, "inLanguage": "pl",
              "mainEntity": {"@type": "ItemList", "itemListElement": [
                  {"@type": "ListItem", "position": i, "url": f"{SITE}/blog/{p['slug']}/", "name": p["title"]} for i, p in enumerate(mine, 1)]}}
        head = (('' if mine else '<meta name="robots" content="noindex">')
                + f'<meta property="og:image" content="{SITE}/blog/covers/{eid}.png">'
                + f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n')
        page = blog._page(f"{t['name']} – poradniki | Złote Studio", t["desc"], url, body, head)
        folder = os.path.join(DOCS, t["slug"])
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
        if mine:
            made.append((url, mine[0]["date"]))
    return made


def _faq_from_html(slug):
    path = os.path.join(DOCS, "blog", slug, "index.html")
    if not os.path.exists(path):
        return []
    sec = re.search(r'<section class="faq">(.*?)</section>', open(path, encoding="utf-8").read(), flags=re.S)
    pairs = re.findall(r"<h3>(.*?)</h3><p>(.*?)</p>", sec.group(1), flags=re.S) if sec else []
    return [{"question": html.unescape(q), "answer": html.unescape(a)} for q, a in pairs]


def _short(text, n=420):
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


def extra_pins(entry, ebook, faq=None):
    """Dodatkowe piny do artykułu: każde pytanie z FAQ to osobny pin z inną grafiką, wypuszczany kilka dni później."""
    if entry.get("pins"):
        return entry["pins"]
    faq = faq or _faq_from_html(entry["slug"])
    start = dt.date.fromisoformat(entry["date"])
    pins = []
    for i, (f, days) in enumerate(zip(faq, PIN_DAYS), 1):
        st = render.pick_style(start.toordinal() * 7 + i, [])
        st = dict(st, layout=["top", "split", "quote", "bottom"][i % 4])
        name = f"pin-{i}.jpg"
        render.cover_card(ebook, f["question"], "Odpowiedź na blogu · Złote Studio", (1000, 1500),
                          os.path.join(DOCS, "blog", entry["slug"], name), st)
        desc = _short(f"{f['answer']} Pełny poradnik krok po kroku: {entry['title']}.")
        pins.append({"date": (start + dt.timedelta(days=days)).isoformat(), "title": _short(f["question"], 100), "description": desc, "img": name})
    entry["pins"] = pins
    return pins


def backfill_pins(brand):
    """Dodatkowe piny dla artykułów, które powstały przed tą funkcją."""
    books = {e["id"]: e for e in brand["ebooks"]}
    posts = blog.load(blog.STORE, [])
    changed = False
    for p in posts:
        if "pins" not in p and p["ebook"] in books:
            extra_pins(p, books[p["ebook"]])
            changed = True
    if changed:
        with open(blog.STORE, "w", encoding="utf-8") as f:
            json.dump(posts, f, ensure_ascii=False, indent=2)
    return posts


def indexnow():
    """Zgłasza do IndexNow (Bing, Yandex, Seznam…) strony z sitemap.xml, które są nowe albo zmienione od ostatniego zgłoszenia."""
    state = blog.load(INDEXNOW, {})
    key = state.get("key") or secrets.token_hex(16)
    state["key"] = key
    key_file = os.path.join(DOCS, f"{key}.txt")
    if not os.path.exists(key_file):
        open(key_file, "w").write(key)
    sm = os.path.join(DOCS, "sitemap.xml")
    xml = open(sm, encoding="utf-8").read() if os.path.exists(sm) else ""
    urls = re.findall(r"<url><loc>(.*?)</loc>(?:<lastmod>(.*?)</lastmod>)?</url>", xml)
    sent = state.setdefault("sent", {})
    todo = [u for u, m in urls if sent.get(u) != (m or "-")]
    if todo:
        host = re.sub(r"^https?://", "", SITE).split("/")[0]
        body = json.dumps({"host": host, "key": key, "keyLocation": f"{SITE}/{key}.txt", "urlList": todo[:10000]}).encode()
        req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, method="POST",
                                     headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                code = r.status
        except urllib.error.HTTPError as e:
            code = e.code
        print(f"IndexNow: {len(todo)} adresów, odpowiedź {code}")
        if code in (200, 202):
            sent.update({u: (m or "-") for u, m in urls if u in todo})
    else:
        print("IndexNow: brak nowych stron")
    with open(INDEXNOW, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
