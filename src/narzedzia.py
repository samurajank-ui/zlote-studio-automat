"""Darmowe narzędzia na stronie (magnes na ruch z Google i Pinteresta):

/narzedzia/                       – lista narzędzi
/narzedzia/plan-oszczedzania/     – generator planu oszczędzania na cel + wyzwanie 52 tygodni (tabela do druku)
/narzedzia/poduszka-finansowa/    – kalkulator poduszki finansowej z planem dojścia

Logika i interfejs: docs/narzedzia/narzedzia.js (+ narzedzia.css), testy: node tools/test_narzedzia.js
build(base) – strony, grafiki pinów (gdy ich brak), sekcja na stronie głównej; zwraca adresy do sitemap.xml
pins(base, today) – piny narzędzi do kanałów RSS (pages.feeds), wychodzą stopniowo co kilka dni
box(ebook_id) – ramka z linkiem do narzędzia (artykuły i strony tematyczne)
"""
import datetime as dt
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
VERSION = "2"  # zmiana wymusza odświeżenie JS/CSS w przeglądarkach
UPDATED = "2026-12-09"  # data ostatniej zmiany treści (dla Google i wyszukiwarek AI)


def _year():
    t = dt.date.today()
    return t.year + 1 if t.month == 12 else t.year


def _brand():
    return json.load(open(os.path.join(ROOT, "data/ebooks.json"), encoding="utf-8"))


def _buy(ebook, tool):
    return f"{ebook['url']}?utm_source=narzedzia&utm_medium=www&utm_campaign={ebook['id']}&utm_content={tool}"


TOOLS = {
    "plan-oszczedzania": {
        "ebook": "oszczedzanie",
        "name": "Generator planu oszczędzania",
        "card": "Wpisz cel i termin – dostaniesz tabelę wpłat do wydruku. Także wyzwanie 52 tygodni na Twoją kwotę.",
        "title": "Wyzwanie 52 tygodni i plan oszczędzania na cel – generator tabeli do druku",
        "desc": "Darmowy generator: wpisz, ile chcesz uzbierać i do kiedy, a dostaniesz plan wpłat z datami i tabelę do odhaczania. "
                "Wyzwanie 52 tygodni na dowolną kwotę: rosnąco, malejąco, równo albo w losowej kolejności.",
        "h1": "Plan oszczędzania na cel – generator tabeli do druku",
    },
    "poduszka-finansowa": {
        "ebook": "oszczedzanie",
        "name": "Kalkulator poduszki finansowej",
        "card": "Policz, ile powinna wynosić Twoja poduszka, ile miesięcy wystarczy Ci obecny zapas i kiedy dojdziesz do celu.",
        "title": "Kalkulator poduszki finansowej {year} – ile odłożyć i kiedy zdążysz",
        "desc": "Darmowy kalkulator poduszki finansowej: policz kwotę dopasowaną do Twojej umowy i sytuacji, sprawdź, na ile miesięcy "
                "wystarczą Ci oszczędności, i zobacz plan dojścia do celu z kamieniami milowymi.",
        "h1": "Kalkulator poduszki finansowej",
    },
}
# narzędzie polecane przy artykułach i stronach tematycznych danego poradnika
TOOL_FOR = {"oszczedzanie": "plan-oszczedzania", "budzet": "poduszka-finansowa"}


# ---------------- formularze ----------------

def _money(name, label, placeholder="", hint="", attrs=""):
    return (f'<div><label class="zs-l" for="f-{name}">{label}</label><div class="zs-money"><input type="text" inputmode="decimal" autocomplete="off" '
            f'id="f-{name}" name="{name}" placeholder="{placeholder}" {attrs}></div>' + (f'<p class="zs-hint">{hint}</p>' if hint else "") + "</div>")


def _seg(name, options, checked, attr_for=None):
    out = []
    for v, label in options:
        extra = f' {attr_for[v]}' if attr_for and v in attr_for else ""
        out.append(f'<label{extra}><input type="radio" name="{name}" value="{v}"{" checked" if v == checked else ""}><span>{label}</span></label>')
    return f'<div class="zs-seg" role="radiogroup">{"".join(out)}</div>'


def plan_form():
    return f"""<div class="zs-tool" data-narzedzie="plan"><form novalidate>
<fieldset><legend>Co planujesz?</legend>{_seg("tryb", [("52", "Wyzwanie 52 tygodni"), ("cel", "Cel na konkretną datę")], "52")}</fieldset>
<div class="zs-row">
<div><label class="zs-l" for="f-nazwa">Na co oszczędzasz? <small style="font-weight:400">(opcjonalnie)</small></label>
<input type="text" id="f-nazwa" name="nazwa" maxlength="40" placeholder="np. Wakacje, Poduszka, Prezenty"></div>
<div>{_money("cel", "Ile chcesz uzbierać?", "np. 5000", attrs='value="1378"')[5:-6]}
<div class="zs-chips"><button type="button" data-cel="1378">1378 zł (klasyka)</button><button type="button" data-cel="3000">3000 zł</button>
<button type="button" data-cel="5000">5000 zł</button><button type="button" data-cel="10000">10 000 zł</button></div></div>
</div>
<div class="zs-row" style="margin-top:14px">
<div><label class="zs-l" for="f-start">Pierwsza wpłata</label><input type="date" id="f-start" name="start"></div>
<div data-tylko="cel" hidden><label class="zs-l" for="f-koniec">Do kiedy?</label><input type="date" id="f-koniec" name="koniec"></div>
<div data-tylko="cel" hidden><label class="zs-l" for="f-czest">Jak często odkładasz?</label><select id="f-czest" name="czest">
<option value="t">co tydzień</option><option value="2t">co 2 tygodnie</option><option value="m" selected>co miesiąc (np. po wypłacie)</option></select></div>
{_money("odlozone", "Masz już coś odłożone?", "0", "Wpisz, jeśli zaczynasz od jakiejś kwoty – plan policzy tylko brakującą część.")}
</div>
<fieldset style="margin-top:14px"><legend>Jak rozłożyć wpłaty?</legend>
{_seg("wariant", [("rosnaco", "rosnąco – od małych kwot"), ("rowno", "równe kwoty"), ("malejaco", "malejąco – najwięcej na start"), ("losowo", "losowa kolejność")], "rosnaco",
      {"malejaco": "data-wariant-52", "losowo": "data-wariant-52"})}
<p class="zs-hint">„Malejąco” jest łatwiejsze pod koniec roku, gdy rosną wydatki (np. święta). W „losowej kolejności” co tydzień skreślasz pole, na które Cię stać.</p></fieldset>
<details style="margin:6px 0 14px"><summary style="cursor:pointer;font-weight:700;font-size:16px">Więcej opcji</summary>
<div class="zs-row" style="margin-top:10px">
<div><label class="zs-l" for="f-krok">Zaokrąglaj kwoty do</label><select id="f-krok" name="krok"><option value="1">1 zł</option><option value="5">5 zł</option>
<option value="10">10 zł</option><option value="50">50 zł</option><option value="100">100 zł</option></select></div>
{_money("max", "Ile najwięcej możesz odłożyć na raz?", "np. 200", "Pokażemy, czy plan mieści się w Twoich możliwościach.")}
</div><input type="hidden" name="seed"><p data-wariant-52 hidden><button type="button" class="zs-btn zs-ghost" data-losuj style="margin-top:10px">🔀 Wymieszaj pola</button></p></details>
<button type="submit" class="zs-btn">Pokaż mój plan</button>
</form><div id="wynik" aria-live="polite"></div><div id="arkusz" hidden></div></div>"""


EXPENSES = [("mieszkanie", "Mieszkanie", "czynsz, najem albo rata kredytu"), ("rachunki", "Rachunki", "prąd, gaz, woda, internet, telefon"),
            ("jedzenie", "Jedzenie i chemia", ""), ("transport", "Transport", "bilet, paliwo, ubezpieczenie auta"),
            ("zdrowie", "Zdrowie i leki", ""), ("raty", "Raty i inne zobowiązania", "kredyty, pożyczki, alimenty"),
            ("dzieci", "Dzieci", "przedszkole, szkoła, opieka"), ("inne", "Inne niezbędne", "np. ubezpieczenia, abonamenty, których nie da się wyłączyć")]


def cushion_form():
    exp = "".join(f'<div><label class="zs-l" for="f-{k}">{label}</label><div class="zs-money"><input type="text" inputmode="decimal" autocomplete="off" '
                  f'id="f-{k}" name="{k}" placeholder="0" data-wydatek></div>' + (f'<p class="zs-hint">{h}</p>' if h else "") + "</div>"
                  for k, label, h in EXPENSES)
    checks = "".join(f'<label class="zs-check"><input type="checkbox" name="{k}"><span>{t}</span></label>' for k, t in [
        ("jedyny", "W domu jest tylko jeden dochód (mój)"), ("utrzymanie", "Mam kogoś na utrzymaniu, np. dzieci"),
        ("niepewna", "Moja praca lub branża jest niepewna – znalezienie nowej mogłoby potrwać"),
        ("kredyt", "Mam kredyt lub duże stałe raty")])
    return f"""<div class="zs-tool" data-narzedzie="poduszka"><form novalidate>
<h3 style="margin-top:0">1. Ile wydajesz na rzeczy niezbędne w miesiącu?</h3>
<p class="zs-hint" style="margin-top:0">Tylko to, co musisz zapłacić nawet w trudnym miesiącu. Bez wyjść, zakupów „dla przyjemności” i oszczędzania. Wystarczą przybliżone kwoty.</p>
<div class="zs-row">{exp}</div>
<div class="zs-total"><span>Niezbędne wydatki miesięcznie</span><b id="suma-wydatkow">0 zł</b></div>
<h3>2. Twoja sytuacja</h3>
<fieldset><legend>Skąd głównie masz dochód?</legend>{_seg("dochod", [("etat", "umowa o pracę na stałe"), ("okreslony", "umowa na czas określony"), ("zlecenie", "zlecenia / praca dorywcza"), ("dg", "własna działalność")], "etat")}</fieldset>
<fieldset>{checks}</fieldset>
<label class="zs-l" for="f-miesiace">Na ile miesięcy ma wystarczyć poduszka? <span id="ile-miesiecy" style="color:#113d34"></span></label>
<input type="range" id="f-miesiace" name="miesiace" min="1" max="12" step="1" value="3" style="width:100%;accent-color:#113d34">
<p class="zs-hint"><span id="rekomendacja"></span> · <button type="button" id="przywroc" style="font:inherit;background:none;border:0;color:#a07d2c;text-decoration:underline;cursor:pointer;padding:0">przywróć propozycję</button></p>
<h3>3. Gdzie jesteś teraz?</h3>
<div class="zs-row">{_money("odlozone", "Ile masz już odłożone na czarną godzinę?", "0")}{_money("miesiecznie", "Ile możesz odkładać miesięcznie?", "np. 500")}</div>
<p style="margin-top:16px"><button type="submit" class="zs-btn">Policz moją poduszkę</button></p>
</form><div id="wynik" aria-live="polite"></div></div>"""


# ---------------- treści pod Google ----------------

PLAN_TEXT = """<div class="zs-skrot"><strong>W skrócie</strong><ul><li>Wyzwanie 52 tygodni: w tygodniu 1 odkładasz 1 zł, w tygodniu 2 – 2 zł, … w tygodniu 52 – 52 zł. Razem 1378 zł po roku.</li><li>Na własny cel (np. 5000 zł) wpłaty przelicza się proporcjonalnie: średnio cel ÷ 52 na tydzień, czyli ok. 96 zł przy 5000 zł.</li><li>Generator robi to automatycznie, z datami i tabelą A4 do wydruku – za darmo, bez logowania.</li></ul></div>
<h2>Jak działa generator planu oszczędzania?</h2>
<p>Wpisujesz, ile chcesz uzbierać, a generator rozkłada tę kwotę na konkretne wpłaty z datami. Wynik możesz od razu wydrukować albo zapisać jako PDF i odhaczać kolejne pola – na kartce przyklejonej do lodówki albo tutaj, w przeglądarce. Nic nie wysyłasz i nigdzie się nie logujesz: wszystko liczy się na Twoim urządzeniu.</p>
<p>Masz dwa tryby. <strong>Wyzwanie 52 tygodni</strong> to plan na rok z cotygodniową wpłatą. <strong>Cel na konkretną datę</strong> przydaje się, gdy wiesz, na kiedy potrzebujesz pieniędzy – na wakacje, prezenty, wkład własny albo poduszkę finansową – i chcesz odkładać co tydzień, co dwa tygodnie albo raz w miesiącu po wypłacie.</p>
<h2>Wyzwanie 52 tygodni – na czym polega?</h2>
<p>W klasycznej wersji w pierwszym tygodniu odkładasz 1 zł, w drugim 2 zł, w trzecim 3 zł – i tak aż do 52 zł w ostatnim tygodniu. Po roku masz 1378 zł. Siła wyzwania nie tkwi w kwocie, tylko w nawyku: co tydzień robisz mały, konkretny krok i widzisz postęp.</p>
<p>Klasyczna kwota dla wielu osób jest za mała, więc w generatorze wpisujesz własny cel – 3000, 5000 albo 10 000 zł – a wpłaty przeliczą się proporcjonalnie, z dokładną sumą co do złotówki. Możesz też wybrać, jak mają rosnąć:</p>
<ul><li><strong>Rosnąco</strong> – start od małych kwot, najwięcej na końcu. Łatwo zacząć, ale grudzień bywa wymagający.</li>
<li><strong>Malejąco</strong> – najwięcej na początku, gdy masz najwięcej motywacji. Pod koniec roku, kiedy rosną wydatki, wpłaty są małe.</li>
<li><strong>Równe kwoty</strong> – tyle samo co tydzień. Najprościej zaplanować w budżecie.</li>
<li><strong>Losowa kolejność</strong> – tabela z wymieszanymi kwotami. Co tydzień skreślasz dowolne pole, na które w danym tygodniu Cię stać.</li></ul>
<h2>Jak zwiększyć szansę, że dotrwasz do końca?</h2>
<ul><li><strong>Odkładaj w dniu wypłaty</strong>, a nie „z tego, co zostanie”. Najlepiej ustaw w banku stałe zlecenie na osobne konto oszczędnościowe.</li>
<li><strong>Trzymaj tabelę na widoku.</strong> Odhaczanie pól to prosty, ale skuteczny motywator.</li>
<li><strong>Sprawdź limit.</strong> W „Więcej opcji” wpisz, ile najwięcej możesz odłożyć na raz – generator pokaże, czy plan jest realny, i podpowie inny termin.</li>
<li><strong>Nie poddawaj się po jednym gorszym tygodniu.</strong> Jeśli pominiesz wpłatę, nadrób ją w kolejnych tygodniach albo przesuń datę celu.</li></ul>"""

PLAN_FAQ = [
    ("Ile uzbieram w wyzwaniu 52 tygodni?", "W klasycznej wersji (1 zł, 2 zł, … 52 zł) – 1378 zł. W generatorze możesz wpisać dowolny cel, np. 5000 zł, a kwoty tygodniowe przeliczą się tak, żeby suma zgadzała się co do złotówki."),
    ("Czy mogę zacząć wyzwanie w środku roku?", "Tak. Wybierz datę pierwszej wpłaty – plan zawsze ma 52 tygodnie od tego dnia, więc możesz zacząć w dowolnym momencie."),
    ("Jak wydrukować tabelę albo zapisać ją jako PDF?", "Kliknij „Drukuj / zapisz PDF”. Na komputerze wybierz drukarkę albo opcję „Zapisz jako PDF”. Na telefonie z Androidem wybierz „Zapisz jako PDF” w oknie drukowania, a na iPhonie użyj przycisku udostępniania w podglądzie wydruku."),
    ("Czy moje dane są gdzieś zapisywane?", "Nie wysyłamy ich na żaden serwer. Ustawienia i odhaczone pola zapamiętuje tylko Twoja przeglądarka. Przycisk „Link do planu” zapisuje ustawienia w adresie strony, żebyś mógł/mogła wrócić do planu na innym urządzeniu."),
    ("Co, jeśli kwoty na końcu są dla mnie za wysokie?", "Wybierz wariant „malejąco” albo „równe kwoty”, obniż cel lub przesuń termin. W „Więcej opcji” wpisz swój limit na jedną wpłatę – generator pokaże, kiedy realnie dojdziesz do celu."),
]

CUSHION_TEXT = """<div class="zs-skrot"><strong>W skrócie</strong><ul><li>Poduszka finansowa = niezbędne wydatki miesięczne × liczba miesięcy.</li><li>Najczęstsza reguła to 3–6 miesięcy wydatków; więcej przy nieregularnym dochodzie, jednej pensji w domu lub osobach na utrzymaniu.</li><li>Przykład: 4000 zł niezbędnych wydatków × 6 miesięcy = 24 000 zł. Pierwszy cel pośredni to jeden miesiąc wydatków.</li></ul></div>
<h2>Co to jest poduszka finansowa?</h2>
<p>Poduszka finansowa (fundusz awaryjny, „pieniądze na czarną godzinę”) to oszczędności, które pokrywają Twoje niezbędne wydatki, gdy nagle zniknie dochód albo pojawi się duży, niespodziewany koszt: utrata pracy, choroba, awaria auta czy pralki. Dzięki niej trudny moment nie zamienia się w zadłużenie na karcie albo szybką pożyczkę.</p>
<h2>Jak kalkulator liczy wysokość poduszki?</h2>
<p>Wzór jest prosty: <strong>niezbędne wydatki miesięczne × liczba miesięcy</strong>. Ważne, żeby wliczać tylko to, co musisz zapłacić nawet w kryzysie – mieszkanie, rachunki, jedzenie, transport, leki, raty. Wyjścia, zakupy „dla przyjemności” i odkładanie w trudnym miesiącu da się ograniczyć, więc ich nie liczymy.</p>
<p>Liczbę miesięcy kalkulator proponuje na podstawie Twojej sytuacji. Najczęściej spotykana reguła mówi o 3–6 miesiącach wydatków. Dłuższy zapas ma sens, gdy dochód jest nieregularny (zlecenia, własna działalność), gdy dom utrzymuje się z jednej pensji, gdy masz kogoś na utrzymaniu albo gdy w Twojej branży szukanie nowej pracy trwa długo. To punkt wyjścia, a nie sztywna zasada – suwakiem ustawisz własną liczbę miesięcy.</p>
<h2>Nie musisz mieć całej kwoty od razu</h2>
<p>Pełna poduszka to często kilkanaście albo kilkadziesiąt tysięcy złotych – i to może zniechęcać. Dlatego kalkulator dzieli drogę na <strong>kamienie milowe</strong>: najpierw jeden miesiąc wydatków (to już chroni przed większością drobnych kryzysów), potem trzy miesiące, a na końcu cała kwota. Przy każdym progu widzisz, kiedy go osiągniesz przy Twoim tempie odkładania.</p>
<p>Gdy znasz kwotę i tempo, kliknij „Zrób z tego plan do wydruku” – otworzy się nasz generator planu oszczędzania z gotową tabelą wpłat do odhaczania.</p>
<h2>Gdzie trzymać poduszkę finansową?</h2>
<p>Poduszka ma być <strong>bezpieczna i dostępna od ręki</strong>, a dopiero na końcu – zarabiać. Dobrze, żeby leżała na osobnym rachunku niż pieniądze na codzienne wydatki, bo wtedy trudniej ją „przypadkiem” wydać. Unikaj rozwiązań, w których wypłata trwa długo albo wartość może mocno spaść akurat wtedy, gdy będziesz jej potrzebować. Przed wyborem konkretnego miejsca porównaj warunki kilku ofert i przeczytaj, jak szybko i bez kosztów wypłacisz pieniądze.</p>
<p class="zs-hint">Kalkulator ma charakter edukacyjny i nie jest poradą finansową ani inwestycyjną. Wynik zależy od wpisanych danych.</p>"""

CUSHION_FAQ = [
    ("Ile powinna wynosić poduszka finansowa?", "Najczęściej mówi się o 3–6 miesiącach niezbędnych wydatków. Przy nieregularnym dochodzie, jednej pensji w domu albo niepewnej pracy warto celować wyżej – nawet 9–12 miesięcy. Kalkulator proponuje liczbę miesięcy na podstawie Twoich odpowiedzi."),
    ("Czy poduszkę liczy się od zarobków czy od wydatków?", "Od wydatków – i to tylko niezbędnych. Poduszka ma pokryć to, co musisz płacić, gdy zniknie dochód, a nie utrzymać dotychczasowy poziom wszystkich wydatków."),
    ("Ile miesięcy wytrzymam bez pensji?", "Podziel to, co masz odłożone, przez swoje niezbędne wydatki miesięczne. Kalkulator robi to automatycznie i pokazuje wynik w miesiącach albo dniach."),
    ("Od czego zacząć, jeśli nie mam żadnych oszczędności?", "Od pierwszego progu: jednego miesiąca niezbędnych wydatków. Ustal stałą kwotę, którą odkładasz w dniu wypłaty, nawet małą. Kalkulator pokaże, ile miesięcy zajmie dojście do każdego progu."),
    ("Czy poduszka finansowa to to samo co oszczędzanie na cel?", "Nie. Poduszka czeka na nieprzewidziane sytuacje i nie wydajesz jej na zaplanowane rzeczy. Na wakacje czy prezenty lepiej odkładać osobno – pomoże w tym nasz generator planu oszczędzania."),
]


def _faq_html(faq):
    return "".join(f"<h3>{html.escape(q)}</h3><p>{html.escape(a)}</p>" for q, a in faq)


def _ld(slug, t, faq, year):
    url = f"{SITE}/narzedzia/{slug}/"
    return [
        {"@context": "https://schema.org", "@type": "WebApplication", "name": t["name"], "url": url, "description": t["desc"],
         "applicationCategory": "FinanceApplication", "operatingSystem": "Każda przeglądarka", "inLanguage": "pl", "isAccessibleForFree": True,
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "PLN"}, "publisher": {"@type": "Organization", "name": "Złote Studio", "url": f"{SITE}/"},
         "image": f"{url}pin-1.jpg", "dateModified": UPDATED},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Złote Studio", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Narzędzia", "item": f"{SITE}/narzedzia/"},
            {"@type": "ListItem", "position": 3, "name": t["name"], "item": url}]},
    ]


def _cta(ebook, tool, text):
    cover = f"{SITE}/blog/covers/{ebook['id']}.png"
    return (f'<div class="zs-cta"><img src="{cover}" alt="{html.escape(ebook["title"])}" width="96" loading="lazy"><div><strong>{html.escape(ebook["title"])}</strong>'
            f'<p>{html.escape(text)}</p><a class="zs-btn" href="{_buy(ebook, tool)}">Zobacz poradnik – {html.escape(ebook["price"])}</a></div></div>')


def _head(slug, ld):
    img = f"{SITE}/narzedzia/{slug}/pin-1.jpg" if slug else f"{SITE}/narzedzia/plan-oszczedzania/pin-1.jpg"
    return (f'<link rel="stylesheet" href="/narzedzia/narzedzia.css?v={VERSION}"><meta property="og:type" content="website">'
            f'<meta property="og:image" content="{img}"><meta name="twitter:card" content="summary_large_image">'
            + "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld) + "\n")


def _write(rel, page):
    import social
    page = social.apply(page)
    folder = os.path.join(DOCS, rel)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def pages():
    """Zapisuje strony narzędzi. Zwraca [(url, data)] do sitemap.xml."""
    import blog
    brand = _brand()
    books = {e["id"]: e for e in brand["ebooks"]}
    year = _year()
    crumbs = lambda name: (f'<p class="meta"><a href="{SITE}/" style="color:#777">Złote Studio</a> › <a href="{SITE}/narzedzia/" style="color:#777">Narzędzia</a>'
                           f' › {html.escape(name)}</p>')
    script = f'<script src="/narzedzia/narzedzia.js?v={VERSION}" defer></script>'
    out = []

    # generator planu
    slug, t = "plan-oszczedzania", TOOLS["plan-oszczedzania"]
    e = books["oszczedzanie"]
    body = (crumbs(t["name"]) + f'<h1>{t["h1"]}</h1><p class="lead">Wpisz, ile chcesz uzbierać i do kiedy. Dostaniesz plan wpłat z datami i tabelę do wydruku – '
            f'także w wersji „wyzwanie 52 tygodni” na Twoją własną kwotę. Za darmo, bez logowania.</p>'
            + plan_form() + _cta(e, slug, "Cały rok oszczędzania krok po kroku: poduszka finansowa, wyzwania i 7 szablonów do wydruku.")
            + PLAN_TEXT + f'<p>Nie wiesz, jak duży powinien być Twój zapas na czarną godzinę? Sprawdź <a href="{SITE}/narzedzia/poduszka-finansowa/" style="color:#113d34;font-weight:700">kalkulator poduszki finansowej</a>.</p>'
            + f'<section class="faq"><h2>Najczęstsze pytania</h2>{_faq_html(PLAN_FAQ)}</section>' + script)
    _write(f"narzedzia/{slug}", blog._page(t["title"] + " | Złote Studio", t["desc"], f"{SITE}/narzedzia/{slug}/", body, _head(slug, _ld(slug, t, PLAN_FAQ, year))))
    out.append((f"{SITE}/narzedzia/{slug}/", None))

    # kalkulator poduszki
    slug, t = "poduszka-finansowa", TOOLS["poduszka-finansowa"]
    title = t["title"].format(year=year)
    body = (crumbs(t["name"]) + f'<h1>{t["h1"]}</h1><p class="lead">Policz, ile powinna wynosić Twoja poduszka finansowa, na ile miesięcy wystarczy Ci to, co już masz, '
            f'i kiedy dojdziesz do celu. Wynik dopasowany do Twojej umowy i sytuacji – w 2 minuty, bez logowania.</p>'
            + cushion_form() + _cta(e, slug, "Poduszka finansowa krok po kroku, plan na 12 miesięcy i szablony do wydruku – w jednym poradniku PDF.")
            + CUSHION_TEXT + f'<section class="faq"><h2>Najczęstsze pytania</h2>{_faq_html(CUSHION_FAQ)}</section>'
            + _cta(books["budzet"], slug, "Nie wiesz, ile naprawdę wydajesz? Budżet w 4 krokach i miesiąc śledzenia wydatków pomogą policzyć to dokładnie.") + script)
    _write(f"narzedzia/{slug}", blog._page(title + " | Złote Studio", t["desc"], f"{SITE}/narzedzia/{slug}/", body, _head(slug, _ld(slug, dict(t, title=title), CUSHION_FAQ, year))))
    out.append((f"{SITE}/narzedzia/{slug}/", None))

    # lista narzędzi
    cards = "".join(f'<a href="{SITE}/narzedzia/{s}/"><span>🧮 Darmowe narzędzie</span><b>{html.escape(x["name"])}</b><span>{html.escape(x["card"])}</span><br><em>Otwórz →</em></a>'
                    for s, x in TOOLS.items())
    body = (f'<h1>Darmowe narzędzia do oszczędzania</h1><p class="lead">Proste kalkulatory i generatory, które od razu dają konkretny plan – z tabelą do wydruku. '
            f'Bez logowania i bez wysyłania danych: wszystko liczy się w Twojej przeglądarce.</p><div class="zs-cards">{cards}</div>')
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": "Darmowe narzędzia do oszczędzania", "url": f"{SITE}/narzedzia/", "inLanguage": "pl",
           "mainEntity": {"@type": "ItemList", "itemListElement": [
               {"@type": "ListItem", "position": i, "url": f"{SITE}/narzedzia/{s}/", "name": x["name"]} for i, (s, x) in enumerate(TOOLS.items(), 1)]}}]
    _write("narzedzia", blog._page("Darmowe narzędzia do oszczędzania – Złote Studio", "Darmowy generator planu oszczędzania (wyzwanie 52 tygodni) "
                                   "i kalkulator poduszki finansowej. Konkretny plan z tabelą do wydruku, bez logowania.", f"{SITE}/narzedzia/", body, _head("", ld)))
    out.append((f"{SITE}/narzedzia/", None))
    return out


# ---------------- ramki z linkiem (artykuły, strony tematyczne, strona główna) ----------------

def box(ebook_id):
    slug = TOOL_FOR.get(ebook_id)
    if not slug:
        return ""
    t = TOOLS[slug]
    return (f'<!--TOOL--><div class="box" style="border-left-color:#113d34"><strong>🧮 {html.escape(t["name"])} – za darmo</strong>'
            f'<p style="font-size:17px;margin:6px 0 0">{html.escape(t["card"])} <a href="{SITE}/narzedzia/{slug}/?utm_source=blog&utm_medium=box" '
            f'style="color:#113d34;font-weight:700">Otwórz narzędzie →</a></p></div><!--/TOOL-->')


def home():
    """Sekcja z narzędziami na stronie głównej (między nagłówkiem a listą poradników)."""
    path = os.path.join(DOCS, "index.html")
    if not os.path.exists(path):
        return
    page = open(path, encoding="utf-8").read()
    items = "".join(f'<a href="/narzedzia/{s}/" style="flex:1 1 260px;background:#fff;border-radius:14px;padding:16px 18px;text-decoration:none;color:#1d1d1d;box-shadow:0 2px 10px #0001">'
                    f'<b style="display:block;font-size:18px;color:#113d34;margin-bottom:4px">🧮 {html.escape(x["name"])}</b>'
                    f'<span style="font-size:14px;color:#555">{html.escape(x["card"])}</span></a>' for s, x in TOOLS.items())
    block = (f'<!--NARZEDZIA--><section style="max-width:1100px;margin:20px auto 0;padding:0 24px;font-family:system-ui,sans-serif">'
             f'<h2 style="font-size:20px;margin:0 0 10px">Darmowe narzędzia <a href="/narzedzia/" style="font-size:14px;color:#a07d2c">wszystkie →</a></h2>'
             f'<div style="display:flex;flex-wrap:wrap;gap:14px">{items}</div></section><!--/NARZEDZIA-->')
    if "<!--NARZEDZIA-->" in page:
        new = re.sub(r"<!--NARZEDZIA-->.*?<!--/NARZEDZIA-->", lambda _: block, page, flags=re.S)
    else:
        new = page.replace("<main>", block + "<main>", 1)
    if new != page:
        open(path, "w", encoding="utf-8").write(new)


# ---------------- piny ----------------

PINS = [  # (narzędzie, tytuł pina, opis, tablica = poradnik, wariant grafiki)
    ("plan-oszczedzania", "Wyzwanie 52 tygodni na Twoją kwotę – tabela do druku",
     "Darmowy generator: wpisz, ile chcesz uzbierać, wybierz rosnąco, malejąco albo równo i wydrukuj tabelę do odhaczania.", "oszczedzanie",
     {"tytul": "Wyzwanie 52 tygodni na Twoją kwotę", "cel": 5000, "wariant": "rosnaco"}),
    ("poduszka-finansowa", "Ile powinna wynosić Twoja poduszka finansowa? Policz w 2 minuty",
     "Darmowy kalkulator: kwota dopasowana do Twojej umowy i sytuacji, na ile miesięcy wystarczą oszczędności i kiedy dojdziesz do celu.", "budzet",
     {"tytul": "Ile powinna wynosić Twoja poduszka finansowa?", "wyd": 4200, "mies": 6, "ma": 5000, "co": 800}),
    ("plan-oszczedzania", "Jak uzbierać 10 000 zł w rok – plan do wydruku",
     "Rozpisz 10 000 zł na 52 tygodnie i odhaczaj wpłaty. Generator policzy kwoty co do złotówki – za darmo, bez logowania.", "oszczedzanie",
     {"tytul": "Jak uzbierać 10 000 zł w rok", "cel": 10000, "wariant": "rowno"}),
    ("poduszka-finansowa", "Poduszka finansowa: 3, 6 czy 12 miesięcy?",
     "Sprawdź, ile miesięcy wydatków potrzebujesz przy Twojej umowie, i rozpisz drogę do celu na kamienie milowe.", "oszczedzanie",
     {"tytul": "Poduszka finansowa: 3, 6 czy 12 miesięcy?", "wyd": 3500, "mies": 9, "ma": 2000, "co": 600}),
    ("plan-oszczedzania", "Wyzwanie 52 tygodni od tyłu – łatwiejsze w grudniu",
     "Wersja malejąca: najwięcej odkładasz na początku roku, a przed świętami wpłaty są małe. Wygeneruj tabelę na swoją kwotę.", "oszczedzanie",
     {"tytul": "Wyzwanie 52 tygodni od tyłu", "cel": 3000, "wariant": "malejaco"}),
    ("poduszka-finansowa", "Ile miesięcy wytrzymasz bez pensji? Darmowy kalkulator",
     "Wpisz niezbędne wydatki i oszczędności – zobaczysz, na jak długo starczy Ci zapas i jak go powiększyć.", "budzet",
     {"tytul": "Ile miesięcy wytrzymasz bez pensji?", "wyd": 5000, "mies": 6, "ma": 9000, "co": 1000}),
    ("plan-oszczedzania", "Oszczędzanie na wakacje: plan wpłat do lipca",
     "Wpisz kwotę i termin wyjazdu – generator rozpisze wpłaty po każdej wypłacie i przygotuje tabelę do wydruku.", "oszczedzanie",
     {"tytul": "Wakacje bez długów: plan wpłat", "cel": 4000, "wariant": "rowno", "mies": 7}),
    ("poduszka-finansowa", "Pierwszy próg bezpieczeństwa: 1 miesiąc wydatków",
     "Nie musisz mieć całej poduszki od razu. Kalkulator dzieli drogę na progi i pokazuje, kiedy osiągniesz każdy z nich.", "oszczedzanie",
     {"tytul": "Poduszka krok po kroku: progi bezpieczeństwa", "wyd": 3800, "mies": 6, "ma": 0, "co": 500}),
    ("plan-oszczedzania", "Wyzwanie oszczędzania w losowej kolejności – tabela do skreślania",
     "Co tydzień skreślasz dowolne pole, na które Cię stać. Wygeneruj tabelę na swoją kwotę i wydrukuj.", "oszczedzanie",
     {"tytul": "Skreślaj pola, na które Cię stać", "cel": 2000, "wariant": "losowo"}),
    ("plan-oszczedzania", "Prezenty na święta bez stresu – odkładaj od stycznia",
     "Rozpisz budżet na prezenty na cały rok i zapomnij o grudniowym zastrzyku wydatków. Darmowa tabela do druku.", "budzet",
     {"tytul": "Prezenty na święta bez stresu", "cel": 1500, "wariant": "rowno", "mies": 11}),
]
PIN_START = dt.date(2026, 12, 11)
PIN_EVERY = 3  # dni między pinami narzędzi


def _distribute(total, weights):
    units = round(total)
    s = sum(weights)
    raw = [units * w / s for w in weights]
    out = [int(r) for r in raw]
    left = units - sum(out)
    for i in sorted(range(len(raw)), key=lambda i: (-(raw[i] - int(raw[i])), i))[:left]:
        out[i] += 1
    return out


def _zl(n):
    return f"{round(n):,}".replace(",", " ") + " zł"


def _pin_html(slug, v):
    g, gold, cream = "#113d34", "#f0b84a", "#f6f1e4"
    if slug == "plan-oszczedzania":
        n = v.get("mies") or 52
        w = [1] * n if v["wariant"] in ("rowno",) else [i + 1 for i in range(n)]
        if v["wariant"] == "malejaco":
            w = w[::-1]
        amounts = _distribute(v["cel"], w)
        if v["wariant"] == "losowo":
            import random
            random.Random(7).shuffle(amounts)
        cols = 8 if n > 12 else 4
        cells = "".join(f'<div style="border:2px solid #cfc6b3;border-radius:10px;padding:{"14px 2px 6px" if n > 12 else "22px 4px 14px"};text-align:center;position:relative;'
                        f'background:{"#113d34;color:#f6f1e4;border-color:#113d34" if i < (n // 4) else "#fff"}">'
                        f'<span style="position:absolute;left:6px;top:3px;font:400 11px Inter;color:#999">{i + 1}</span>'
                        f'<b style="font:700 {"19px" if n > 12 else "30px"} Inter">{a}</b></div>' for i, a in enumerate(amounts))
        visual = (f'<div style="background:#fffdf8;border-radius:18px;padding:26px;box-shadow:0 20px 50px #0006;transform:rotate(-2deg)">'
                  f'<div style="font:900 34px Fraunces;color:{g}">Mój plan: {_zl(v["cel"])}</div>'
                  f'<div style="font:400 18px Inter;color:#666;margin:4px 0 16px">{"52 tygodnie" if n == 52 else f"{n} miesięcy"} · odhaczaj kolejne wpłaty</div>'
                  f'<div style="display:grid;grid-template-columns:repeat({cols},1fr);gap:7px">{cells}</div></div>')
    else:
        target = v["wyd"] * v["mies"]
        gap = max(0, target - v["ma"])
        mt = -(-gap // v["co"])
        marks = [(1, "1 miesiąc"), (3, "3 miesiące"), (v["mies"], f"{v['mies']} miesięcy")]
        rows = "".join(f'<div style="display:flex;justify-content:space-between;padding:12px 0;border-bottom:1px dashed #d9d2c3;font:400 22px Inter">'
                       f'<span>✓ {lbl}</span><b>{_zl(v["wyd"] * m)}</b></div>' for m, lbl in marks)
        visual = (f'<div style="background:#fffdf8;border-radius:18px;padding:30px 34px;box-shadow:0 20px 50px #0006;transform:rotate(-2deg)">'
                  f'<div style="font:700 18px Inter;letter-spacing:3px;color:#a07d2c">TWOJA PODUSZKA FINANSOWA</div>'
                  f'<div style="font:900 76px Fraunces;color:{g};margin:6px 0">{_zl(target)}</div>'
                  f'<div style="font:400 21px Inter;color:#555">{v["mies"]} × {_zl(v["wyd"])} niezbędnych wydatków</div>'
                  f'<div style="height:16px;background:#e6dfcf;border-radius:9px;margin:18px 0;overflow:hidden"><div style="height:100%;width:{max(4, round(100 * v["ma"] / target))}%;background:{g}"></div></div>'
                  f'<div style="font:400 21px Inter;color:#333;margin-bottom:8px">Przy {_zl(v["co"])} miesięcznie: gotowe za <b>{mt} mies.</b></div>{rows}</div>')
    return f"""<div style="width:1000px;height:1500px;background:{g};position:relative;overflow:hidden">
<div style="position:absolute;right:-160px;top:-160px;width:520px;height:520px;border-radius:50%;background:#1b5246"></div>
<div style="position:absolute;left:70px;right:70px;top:80px;color:{cream}">
<div style="font:700 24px Inter;letter-spacing:5px;color:{gold}">DARMOWE NARZĘDZIE</div>
<div style="font:900 76px/1.04 Fraunces;margin-top:18px">{html.escape(v["tytul"])}</div></div>
<div style="position:absolute;left:70px;right:70px;top:560px">{visual}</div>
<div style="position:absolute;left:70px;right:70px;bottom:70px;display:flex;justify-content:space-between;align-items:center;color:{cream}">
<div style="font:400 26px Inter;opacity:.9">Bez logowania · tabela do druku</div>
<div style="font:700 28px Inter;color:{gold}">zlotestudio.pl</div></div></div>"""


def pin_images(force=False):
    """Grafiki pinów (docs/narzedzia/<slug>/pin-N.jpg). Tworzone raz – potem tylko gdy ich brak."""
    import makieta
    count = {}
    made = 0
    for slug, _, _, _, v in PINS:
        count[slug] = count.get(slug, 0) + 1
        path = os.path.join(DOCS, "narzedzia", slug, f"pin-{count[slug]}.jpg")
        if os.path.exists(path) and not force:
            continue
        if not makieta.chrome():
            print("Narzędzia: brak przeglądarki do grafik pinów – pomijam")
            return made
        os.makedirs(os.path.dirname(path), exist_ok=True)
        makieta.shot(_pin_html(slug, v), 1000, 1500, path)
        made += 1
    return made


def pins(base, today):
    """Piny narzędzi do kanałów RSS: jeden co PIN_EVERY dni, po kolei z listy PINS."""
    out, count = [], {}
    for i, (slug, title, desc, board, _) in enumerate(PINS):
        count[slug] = count.get(slug, 0) + 1
        day = (PIN_START + dt.timedelta(days=i * PIN_EVERY)).isoformat()
        if day > today or not os.path.exists(os.path.join(DOCS, "narzedzia", slug, f"pin-{count[slug]}.jpg")):
            continue
        out.append({"date": day, "ebook": board, "pin_title": title, "pin_description": desc,
                    "link": f"{base}/narzedzia/{slug}/?utm_source=pinterest&utm_medium=pin&utm_content=narzedzie{count[slug]}",
                    "img": f"{base}/narzedzia/{slug}/pin-{count[slug]}.jpg",
                    "hashtags": ["#oszczędzanie", "#poduszkafinansowa", "#wyzwanie52tygodnie", "#finanseosobiste", "#złotestudio"]})
    return out


def caption_line(ebook_id, day):
    """Co drugi post o oszczędzaniu/budżecie dostaje zdanie o darmowym narzędziu (link w bio prowadzi na stronę główną z narzędziami)."""
    slug = TOOL_FOR.get(ebook_id)
    if not slug or day.toordinal() % 2:
        return ""
    return {"plan-oszczedzania": "\n\n🧮 Darmowy generator planu oszczędzania (też wyzwanie 52 tygodni na Twoją kwotę): link w bio → Narzędzia.",
            "poduszka-finansowa": "\n\n🧮 Policz swoją poduszkę finansową w darmowym kalkulatorze: link w bio → Narzędzia."}[slug]


def build(base=SITE):
    made = pin_images()
    urls = pages()
    home()
    print(f"Narzędzia: {len(urls)} stron, nowe grafiki pinów: {made}")
    return urls


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    if len(sys.argv) > 1 and sys.argv[1] == "piny":
        print("Nowe grafiki:", pin_images(force=True))
    build()
