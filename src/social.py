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
SITE = "https://samurajank-ui.github.io"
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


def apply(page):
    """Wstawia lub odświeża sekcję przycisków (przed </main> albo </body>) i dane organizacji (w <head>)."""
    b, o = block(), org()
    if "<!--SOCIAL-->" in page:
        page = re.sub(r"<!--SOCIAL-->.*?<!--/SOCIAL-->", lambda _: b, page, flags=re.S)
    else:
        page = page.replace("</main>", b + "</main>", 1) if "</main>" in page else page.replace("</body>", b + "</body>", 1)
    if "<!--ORG-->" in page:
        page = re.sub(r"<!--ORG-->.*?<!--/ORG-->", lambda _: o, page, flags=re.S)
    else:
        page = page.replace("</head>", o + "</head>", 1)
    return page


def refresh():
    """Blog, artykuły i strony pinów."""
    files = glob.glob(os.path.join(DOCS, "blog", "**", "index.html"), recursive=True) + glob.glob(os.path.join(DOCS, "p", "*", "index.html"))
    for f in files:
        page = open(f, encoding="utf-8").read()
        new = apply(page)
        if new != page:
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(new)
    return len(files)
