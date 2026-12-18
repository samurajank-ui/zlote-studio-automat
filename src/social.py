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


MAIL = "zlotestudio52@gmail.com"
SHOP = "https://zlote-studio-2.ecomfly.store/"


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
            f'{btns}<p style="margin:12px 0 0;font-size:13px;color:#666">Pytania? <a href="{SITE}/kontakt/" style="color:#113d34">Kontakt i o nas</a> · '
            f'<a href="mailto:{MAIL}" style="color:#113d34">{MAIL}</a></p></section><!--/SOCIAL-->')


def org():
    data = {"@context": "https://schema.org", "@type": "Organization", "name": "Złote Studio", "url": f"{SITE}/",
            "logo": f"{SITE}/img/logo.png", "description": "Praktyczne poradniki PDF po polsku: CV i praca, budżet domowy, oszczędzanie, nauka, bieganie, spokojna głowa, rekrutacja do linii lotniczych.",
            "email": MAIL, "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "email": MAIL, "availableLanguage": "Polish"},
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
              ("stewardessa", "Angielski na rekrutację do linii lotniczych"), ("oszczedzanie", "Start oszczędzania w 7 dni"),
              ("przemysliwanie", "Wieczór bez gonitwy myśli"), ("rozmowa", "Rozmowa kwalifikacyjna: plan na 48 godzin"),
              ("gotowanie", "Tydzień taniego gotowania")]
import katalog  # noqa: E402 – checklisty poradników dodanych przez Katalogowego
CHECKLISTS += [(k, v) for k, v in katalog.extra("checklist_name").items() if k not in dict(CHECKLISTS)]


def lead():
    items = "".join(f"<li>✅ {t}</li>" for _, t in CHECKLISTS)
    return ('<!--LEAD--><section id="checklisty" style="margin:36px 0;padding:22px;background:#113d34;color:#f7f1e2;border-radius:16px;font-family:system-ui,sans-serif">'
            '<h2 style="margin:0 0 6px;font-size:24px;color:#e6c36a">🎁 ' + str(len(CHECKLISTS)) + ' darmowych checklist PDF</h2>'
            '<p style="margin:0 0 8px;font-size:16px">Krótkie, praktyczne listy do odhaczania – wyślemy je na Twój e-mail:</p>'
            f'<ul style="list-style:none;padding:0;margin:0 0 12px;font-size:15px;line-height:1.7">{items}</ul>'
            f'<div class="ml-embedded" data-form="{ML_FORM}"></div>'
            f'<p style="margin:10px 0 0;font-size:12px;opacity:.85">Zapis jest dobrowolny, z każdego maila możesz się wypisać jednym kliknięciem. '
            f'Szczegóły: <a href="{SITE}/polityka-prywatnosci/" style="color:#e6c36a">polityka prywatności</a>.</p></section><!--/LEAD-->')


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
<title>{len(CHECKLISTS)} darmowych checklist PDF – Złote Studio</title>
<meta name="description" content="Pobierz za darmo {len(CHECKLISTS)} praktycznych checklist PDF: CV, rozmowa kwalifikacyjna, budżet domowy, oszczędzanie, tanie gotowanie, skuteczna nauka, bieganie od zera, spokojny wieczór i angielski na rekrutację.">
<link rel="canonical" href="{base}/checklisty/"><meta property="og:title" content="{len(CHECKLISTS)} darmowych checklist PDF – Złote Studio">
<meta property="og:image" content="{base}/free/preview.png"><style>body{{margin:0;font-family:system-ui,sans-serif;background:#f6f3ec;color:#1d1d1d}}
main{{max-width:640px;margin:auto;padding:28px 18px}}h1{{font-size:32px;line-height:1.2}}p{{font-size:18px;line-height:1.6}}
img.prev{{width:100%;border-radius:14px;box-shadow:0 6px 24px #0002}}</style></head><body><main>
<h1>Pobierz {len(CHECKLISTS)} darmowych checklist</h1>
<p>Praktyczne listy do odhaczania, przygotowane na podstawie poradników Złote Studio. Wpisz e-mail, potwierdź zapis – i gotowe.</p>
<img class="prev" src="{base}/free/preview.png" alt="Przykładowa checklista Złote Studio">
</main></body></html>"""
    page = apply(page)
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def privacy():
    """Strona polityki prywatności (RODO) – bez formularza."""
    folder = os.path.join(DOCS, "polityka-prywatnosci")
    os.makedirs(folder, exist_ok=True)
    mail = "zlotestudio52@gmail.com"
    body = f"""<h1>Polityka prywatności</h1>
<p><small>Ostatnia aktualizacja: 6 grudnia 2026</small></p>
<h2>1. Kto przetwarza Twoje dane</h2>
<p>Administratorem danych osobowych zbieranych na stronie {SITE.replace("https://", "")} jest Złote Studio. Kontakt w sprawach danych osobowych: <a href="mailto:{mail}">{mail}</a>.</p>
<h2>2. Jakie dane i po co</h2>
<p><b>Zapis na darmowe checklisty i newsletter.</b> Gdy zapisujesz się przez formularz, przetwarzamy Twój adres e-mail (i imię, jeśli je podasz), aby wysłać Ci checklisty PDF oraz kolejne wiadomości z poradami i informacjami o poradnikach Złote Studio. Podstawą jest Twoja zgoda (art. 6 ust. 1 lit. a RODO), potwierdzana kliknięciem w link w mailu (double opt-in).</p>
<p>Zgodę możesz wycofać w każdej chwili – klikając „wypisz się” w stopce każdego maila albo pisząc na adres powyżej. Wycofanie zgody nie wpływa na zgodność z prawem wysyłek sprzed jej wycofania.</p>
<p><b>Kontakt mailowy.</b> Jeśli do nas napiszesz, przetwarzamy dane z wiadomości, aby odpowiedzieć (art. 6 ust. 1 lit. f RODO – prawnie uzasadniony interes).</p>
<h2>3. Komu przekazujemy dane</h2>
<ul><li><b>MailerLite</b> (UAB MailerLite, Litwa) – system do wysyłki maili i obsługi formularza zapisu.</li>
<li><b>GitHub</b> (GitHub Inc., USA) – hosting tej strony; serwer może technicznie rejestrować adres IP odwiedzających. Przekazanie odbywa się na podstawie mechanizmów przewidzianych w RODO (m.in. EU-US Data Privacy Framework / standardowe klauzule umowne).</li></ul>
<p>Nie sprzedajemy i nie udostępniamy Twoich danych innym podmiotom w celach marketingowych.</p>
<h2>4. Jak długo</h2>
<p>Adres e-mail przechowujemy do czasu wypisania się z listy lub wycofania zgody. Korespondencję – przez czas potrzebny do jej obsługi.</p>
<h2>5. Twoje prawa</h2>
<p>Masz prawo do dostępu do danych, ich sprostowania, usunięcia, ograniczenia przetwarzania, przeniesienia danych, wniesienia sprzeciwu oraz wycofania zgody. Masz też prawo złożyć skargę do Prezesa Urzędu Ochrony Danych Osobowych (uodo.gov.pl).</p>
<h2>6. Pliki cookies</h2>
<p>Strona nie używa własnych cookies reklamowych ani analitycznych. Formularz zapisu jest dostarczany przez MailerLite, który może zapisywać w przeglądarce pliki niezbędne do działania formularza. Możesz zarządzać cookies w ustawieniach swojej przeglądarki.</p>
<h2>7. Zakupy</h2>
<p>Zakupy poradników odbywają się w sklepie <a href="https://zlote-studio-2.ecomfly.store/">zlote-studio-2.ecomfly.store</a>, który ma własny regulamin i politykę prywatności.</p>"""
    page = f"""<!DOCTYPE html><html lang="pl" data-noform><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Polityka prywatności – Złote Studio</title><meta name="robots" content="noindex"><link rel="canonical" href="{SITE}/polityka-prywatnosci/">
<style>body{{margin:0;font-family:system-ui,sans-serif;background:#f6f3ec;color:#1d1d1d;line-height:1.6}}main{{max-width:760px;margin:auto;padding:24px 18px 60px}}
h1{{font-size:30px}}h2{{font-size:19px;margin-top:28px}}a{{color:#113d34}}header{{background:#113d34;padding:14px 18px}}header a{{color:#f7f1e2;font-weight:700;text-decoration:none}}</style></head>
<body><header><a href="{SITE}/">Złote Studio</a></header><main>{body}</main></body></html>"""
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def contact():
    """Strona „O nas i kontakt” – zaufanie kupujących i sygnał dla Google (kto prowadzi stronę, jak się skontaktować)."""
    folder = os.path.join(DOCS, "kontakt")
    os.makedirs(folder, exist_ok=True)
    soc = links()
    social_links = " · ".join(f'<a href="{html.escape(soc[k])}" target="_blank" rel="noopener me">{n}</a>' for k, n, *_ in LABELS if soc.get(k))
    body = f"""<h1>O nas i kontakt</h1>
<p class="lead">Działamy pod marką <strong>Złote Studio</strong> – tworzymy praktyczne poradniki PDF po polsku – takie, które da się od razu zastosować: z planami, checklistami i szablonami do wydruku zamiast ogólników.</p>
<h2>Czym się zajmujemy</h2>
<p>Piszemy o sprawach, z którymi wiele osób zmaga się na co dzień: domowy budżet i oszczędzanie, szukanie pracy i CV, skuteczna nauka, pierwsze kroki w bieganiu, rekrutacja do linii lotniczych i spokojniejsza głowa przy natłoku myśli. Na blogu i w mediach społecznościowych codziennie dzielimy się darmowymi poradami, a na stronie udostępniamy <a href="{SITE}/narzedzia/">darmowe narzędzia</a> do planowania oszczędności.</p>
<h2>Jak powstają nasze treści</h2>
<ul><li>Stawiamy na konkret: kroki, przykłady i szablony, które można od razu wykorzystać.</li>
<li>Treści o pieniądzach mają charakter edukacyjny. Nie polecamy konkretnych banków, funduszy ani produktów finansowych i nie obiecujemy zysków.</li>
<li>Treści o samopoczuciu nie zastępują porady specjalisty.</li>
<li>Część zdjęć w naszych postach jest generowana przez AI – zawsze zaznaczamy to w opisie. Strony poradników widoczne na ekranach są prawdziwe.</li></ul>
<h2>Kontakt</h2>
<p>Masz pytanie o poradnik, darmowe checklisty albo współpracę? Napisz: <a href="mailto:{MAIL}"><strong>{MAIL}</strong></a>. Odpowiadamy zwykle w ciągu 1–2 dni roboczych.</p>
<p>Znajdziesz nas też tutaj: {social_links}.</p>
<p class="fine">Poradniki są sprzedawane przez sklep <a href="{SHOP}">zlote-studio-2.ecomfly.store</a>; zamówienia realizowane są zgodnie z regulaminem sklepu. Dane osobowe: <a href="{SITE}/polityka-prywatnosci/">polityka prywatności</a>.</p>"""
    ld = {"@context": "https://schema.org", "@type": "AboutPage", "name": "O nas i kontakt – Złote Studio", "url": f"{SITE}/kontakt/",
          "about": {"@type": "Organization", "name": "Złote Studio", "url": f"{SITE}/", "email": MAIL}}
    page = f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>O nas i kontakt – Złote Studio</title><meta name="description" content="Kim jesteśmy, jak powstają poradniki Złote Studio i jak się z nami skontaktować: {MAIL}.">
<link rel="canonical" href="{SITE}/kontakt/"><meta property="og:title" content="O nas i kontakt – Złote Studio">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>body{{margin:0;font-family:system-ui,sans-serif;background:#f6f3ec;color:#1d1d1d;line-height:1.6}}main{{max-width:760px;margin:auto;padding:24px 18px 60px}}
h1{{font-size:30px}}h2{{font-size:19px;margin-top:28px}}a{{color:#113d34}}.lead{{font-size:18px}}.fine{{font-size:12px;color:#888;margin-top:40px}}.fine a{{color:#888}}
header{{background:#113d34;padding:14px 18px}}header a{{color:#f7f1e2;font-weight:700;text-decoration:none}}</style></head>
<body><header><a href="{SITE}/">Złote Studio</a></header><main>{body}</main></body></html>"""
    page = apply(page)
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def refresh():
    """Blog, artykuły i strony pinów."""
    landing(SITE)
    privacy()
    contact()
    files = glob.glob(os.path.join(DOCS, "blog", "**", "index.html"), recursive=True) + glob.glob(os.path.join(DOCS, "p", "*", "index.html")) + glob.glob(os.path.join(DOCS, "poradnik", "*", "index.html")) + glob.glob(os.path.join(DOCS, "do-druku", "*", "index.html")) + [os.path.join(DOCS, "index.html")] + [f for f in glob.glob(os.path.join(DOCS, "*", "index.html")) if os.path.basename(os.path.dirname(f)) not in ("podglad", "raport", "media")]
    for f in files:
        page = open(f, encoding="utf-8").read()
        new = apply(page)
        if new != page:
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(new)
    return len(files)
