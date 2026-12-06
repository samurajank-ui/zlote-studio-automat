"""Sekcja „Obserwuj Złote Studio” i oznaczenie profili dla Google (schema.org Organization + sameAs).

Każda wygenerowana strona ma znaczniki <!--SOCIAL-->…<!--/SOCIAL--> (przyciski) i <!--ORG-->…<!--/ORG--> (dane dla Google);
refresh() podmienia ich zawartość na wszystkich stronach, więc nowy profil pojawia się wszędzie przy następnym uruchomieniu.
"""
import glob
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
SOCIALS = os.path.join(ROOT, "data", "socials.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
LABELS = [("instagram", "Instagram", "#E1306C", "codzienne porady i Reelsy"),
          ("facebook", "Facebook", "#1877F2", "porady i nowe artykuły"),
          ("pinterest", "Pinterest", "#E60023", "checklisty do zapisania")]


def links():
    return json.load(open(SOCIALS, encoding="utf-8")) if os.path.exists(SOCIALS) else {}


def block():
    soc = links()
    btns = "".join(
        f'<a href="{html.escape(soc[k])}" target="_blank" rel="noopener me" style="display:inline-block;margin:6px;padding:12px 18px;'
        f'border-radius:12px;background:{c};color:#fff;text-decoration:none;font:600 16px system-ui,sans-serif">{n}'
        f'<small style="display:block;font-weight:400;font-size:12px;opacity:.9">{d}</small></a>'
        for k, n, c, d in LABELS if soc.get(k))
    if not btns:
        return "<!--SOCIAL--><!--/SOCIAL-->"
    return ('<!--SOCIAL--><section style="text-align:center;margin:36px 0;padding:22px;background:#fff;border-radius:16px;font-family:system-ui,sans-serif">'
            '<h2 style="margin:0 0 6px;font-size:22px">Obserwuj Złote Studio</h2>'
            '<p style="margin:0 0 10px;color:#555;font-size:16px">Nowa praktyczna porada codziennie – za darmo.</p>'
            f'{btns}</section><!--/SOCIAL-->')


def org():
    data = {"@context": "https://schema.org", "@type": "Organization", "name": "Złote Studio", "url": f"{SITE}/",
            "logo": f"{SITE}/img/logo.png", "description": "Praktyczne poradniki PDF po polsku: CV i praca, budżet domowy, nauka, bieganie, rekrutacja do linii lotniczych.",
            "sameAs": [v for k, *_ in LABELS if (v := links().get(k))] + ["https://zlote-studio-2.ecomfly.store/"]}
    return f'<!--ORG--><script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script><!--/ORG-->'


ML_ACCOUNT = "2851093"
ML_FORM = "Mmog62"
ML_SCRIPT = ("<!--MLHEAD--><script>(function(w,d,e,u,f,l,n){w[f]=w[f]||function(){(w[f].q=w[f].q||[]).push(arguments);},"
             "l=d.createElement(e),l.async=1,l.src=u,n=d.getElementsByTagName(e)[0],n.parentNode.insertBefore(l,n);})"
             "(window,document,'script','https://assets.mailerlite.com/js/universal.js','ml');"
             f"ml('account','{ML_ACCOUNT}');</script><!--/MLHEAD-->")
CHECKLISTS = [("cv", "Dopasuj CV do ogłoszenia w 20 minut"), ("budzet", "Pierwszy tydzień z budżetem"),
              ("nauka", "Sesja nauki, która działa"), ("bieganie", "Przed pierwszym treningiem"),
              ("stewardessa", "Angielski na rekrutację do linii lotniczych")]


def lead():
    items = "".join(f"<li>✅ {t}</li>" for _, t in CHECKLISTS)
    return ('<!--LEAD--><section id="checklisty" style="margin:36px 0;padding:22px;background:#113d34;color:#f7f1e2;border-radius:16px;font-family:system-ui,sans-serif">'
            '<h2 style="margin:0 0 6px;font-size:24px;color:#e6c36a">🎁 5 darmowych checklist PDF</h2>'
            '<p style="margin:0 0 8px;font-size:16px">Krótkie, praktyczne listy do odhaczania – wyślemy je na Twój e-mail:</p>'
            f'<ul style="list-style:none;padding:0;margin:0 0 12px;font-size:15px;line-height:1.7">{items}</ul>'
            f'<div class="ml-embedded" data-form="{ML_FORM}"></div></section><!--/LEAD-->')


def apply(page):
    """Wstawia lub odświeża sekcję przycisków (przed </main> albo </body>) i dane organizacji (w <head>)."""
    b, o = block(), org()
    if "<!--LEAD-->" in page:
        page = re.sub(r"<!--LEAD-->.*?<!--/LEAD-->", lambda _: lead(), page, flags=re.S)
    elif 'data-noform' not in page:
        page = page.replace("</main>", lead() + "</main>", 1) if "</main>" in page else page.replace("</body>", lead() + "</body>", 1)
    if "<!--MLHEAD-->" in page:
        page = re.sub(r"<!--MLHEAD-->.*?<!--/MLHEAD-->", lambda _: ML_SCRIPT, page, flags=re.S)
    else:
        page = page.replace("</head>", ML_SCRIPT + "</head>", 1)
    if "<!--SOCIAL-->" in page:
        page = re.sub(r"<!--SOCIAL-->.*?<!--/SOCIAL-->", lambda _: b, page, flags=re.S)
    else:
        page = page.replace("</main>", b + "</main>", 1) if "</main>" in page else page.replace("</body>", b + "</body>", 1)
    if "<!--ORG-->" in page:
        page = re.sub(r"<!--ORG-->.*?<!--/ORG-->", lambda _: o, page, flags=re.S)
    else:
        page = page.replace("</head>", o + "</head>", 1)
    return page


def landing(base):
    """Osobna strona „Darmowe checklisty” – cel linków z postów, bio i Pinteresta."""
    folder = os.path.join(DOCS, "checklisty")
    os.makedirs(folder, exist_ok=True)
    page = f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>5 darmowych checklist PDF – Złote Studio</title>
<meta name="description" content="Pobierz za darmo 5 praktycznych checklist PDF: CV, budżet domowy, skuteczna nauka, bieganie od zera i angielski na rekrutację do linii lotniczych.">
<link rel="canonical" href="{base}/checklisty/"><meta property="og:title" content="5 darmowych checklist PDF – Złote Studio">
<meta property="og:image" content="{base}/free/preview.png"><style>body{{margin:0;font-family:system-ui,sans-serif;background:#f6f3ec;color:#1d1d1d}}
main{{max-width:640px;margin:auto;padding:28px 18px}}h1{{font-size:32px;line-height:1.2}}p{{font-size:18px;line-height:1.6}}
img.prev{{width:100%;border-radius:14px;box-shadow:0 6px 24px #0002}}</style></head><body><main>
<h1>Pobierz 5 darmowych checklist</h1>
<p>Praktyczne listy do odhaczania, przygotowane na podstawie poradników Złote Studio. Wpisz e-mail, potwierdź zapis – i gotowe.</p>
<img class="prev" src="{base}/free/preview.png" alt="Przykładowa checklista Złote Studio">
</main></body></html>"""
    page = apply(page)
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def refresh():
    """Blog, artykuły i strony pinów."""
    landing(SITE)
    files = glob.glob(os.path.join(DOCS, "blog", "**", "index.html"), recursive=True) + glob.glob(os.path.join(DOCS, "p", "*", "index.html")) + [os.path.join(DOCS, "index.html")]
    for f in files:
        page = open(f, encoding="utf-8").read()
        new = apply(page)
        if new != page:
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(new)
    return len(files)
