"""Darmowe narzędzia na stronie (magnes na ruch z Google i Pinteresta):

/narzedzia/                       – lista narzędzi
/narzedzia/plan-oszczedzania/     – generator planu oszczędzania na cel + wyzwanie 52 tygodni (tabela do druku)
/narzedzia/poduszka-finansowa/    – kalkulator poduszki finansowej z planem dojścia
/narzedzia/plan-splaty-dlugow/    – plan spłaty długów (lawina / kula śnieżna) z tabelą do druku
/narzedzia/ile-godzin-pracy/      – ile godzin pracy kosztuje zakup (realna stawka godzinowa) + grafika do udostępnienia
/narzedzia/obiady-na-tydzien/     – planer tanich obiadów na tydzień z listą zakupów według działów sklepu (poradnik gotowanie)
/narzedzia/pytania-na-rozmowie-kwalifikacyjnej/ – pytania dopasowane do ogłoszenia, bank historii STAR, „opowiedz o sobie”, tryb ćwiczeń (poradnik rozmowa)

Logika i interfejs: docs/narzedzia/narzedzia.js (+ narzedzia.css), testy: node tools/test_narzedzia.js
Dwa planery (obiady, rozmowa): docs/narzedzia/planery.js, testy: node tools/test_planery.js (+ tools/test_planery_e2e.js w przeglądarce)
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
VERSION = "6"  # zmiana wymusza odświeżenie JS/CSS w przeglądarkach
UPDATED = "2026-12-18"  # data ostatniej zmiany treści (dla Google i wyszukiwarek AI)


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
        "title": "Wyzwanie 52 tygodni: generator planu oszczędzania",
        "desc": "Darmowy generator: wpisz, ile chcesz uzbierać i do kiedy, a dostaniesz plan wpłat z datami i tabelę do odhaczania. "
                "Wyzwanie 52 tygodni na dowolną kwotę: rosnąco, malejąco, równo albo w losowej kolejności.",
        "h1": "Plan oszczędzania na cel – generator tabeli do druku",
    },
    "poduszka-finansowa": {
        "ebook": "oszczedzanie",
        "name": "Kalkulator poduszki finansowej",
        "card": "Policz, ile powinna wynosić Twoja poduszka, ile miesięcy wystarczy Ci obecny zapas i kiedy dojdziesz do celu.",
        "title": "Kalkulator poduszki finansowej {year} – ile odłożyć?",
        "desc": "Darmowy kalkulator poduszki finansowej: policz kwotę dopasowaną do Twojej umowy i sytuacji, sprawdź, na ile miesięcy "
                "wystarczą Ci oszczędności, i zobacz plan dojścia do celu z kamieniami milowymi.",
        "h1": "Kalkulator poduszki finansowej",
    },
    "plan-splaty-dlugow": {
        "ebook": "budzet",
        "name": "Plan spłaty długów",
        "card": "Wpisz długi – zobaczysz kolejność spłaty, datę wolności od długów i ile zaoszczędzisz na odsetkach. Z tabelą do druku.",
        "title": "Plan spłaty długów – kalkulator: lawina czy kula śnieżna",
        "desc": "Darmowy kalkulator spłaty długów: wpisz kredyty, karty i pożyczki, porównaj metodę lawiny i kuli śnieżnej, "
                "zobacz datę wolności od długów i wydrukuj plan do odhaczania.",
        "h1": "Plan spłaty długów – kalkulator i tabela do druku",
    },
    "ile-godzin-pracy": {
        "ebook": "budzet",
        "name": "Ile godzin pracy to kosztuje?",
        "card": "Przelicz cenę na godziny swojej pracy – z dojazdami. Zanim klikniesz „kup”, zobacz, ile naprawdę Cię to kosztuje.",
        "title": "Ile godzin pracy kosztuje zakup? Kalkulator realnej stawki",
        "desc": "Darmowy kalkulator: przelicz cenę telefonu, butów czy wakacji na godziny swojej pracy. Policz realną stawkę godzinową "
                "z dojazdami i udostępnij wynik jako grafikę.",
        "h1": "Ile godzin pracy kosztuje ta rzecz?",
    },
    "obiady-na-tydzien": {
        "ebook": "gotowanie",
        "name": "Planer tanich obiadów na tydzień",
        "card": "Obiady na cały tydzień w minutę: gotujesz co drugi dzień, a lista zakupów jest już podzielona na działy sklepu.",
        "title": "Tanie obiady na cały tydzień – planer z listą zakupów",
        "desc": "Darmowy planer obiadów: wybierz liczbę osób i dni, zaznacz, czego nie jecie, a dostaniesz plan tanich obiadów (gotujesz raz, jesz dwa razy) "
                "i listę zakupów według działów sklepu. Z kosztem obiadu i wersją do druku.",
        "h1": "Tanie obiady na cały tydzień – planer z listą zakupów",
        "category": "LifestyleApplication",
    },
    "pytania-na-rozmowie-kwalifikacyjnej": {
        "ebook": "rozmowa",
        "name": "Przygotowanie do rozmowy kwalifikacyjnej",
        "card": "Pytania dopasowane do Twojego ogłoszenia, ściąga z metodą STAR, „opowiedz o sobie” na 60–90 sekund i tryb ćwiczeń z zegarem.",
        "title": "Pytania na rozmowie kwalifikacyjnej – przygotuj się z metodą STAR",
        "desc": "Darmowe narzędzie: wklej ogłoszenie, a dostaniesz pytania, które najpewniej usłyszysz, z podpowiedziami, co sprawdza rekruter. "
                "Ułóż odpowiedzi metodą STAR, „opowiedz o sobie” i przećwicz je z zegarem.",
        "h1": "Pytania na rozmowie kwalifikacyjnej – przygotowanie krok po kroku",
        "category": "EducationalApplication",
    },
}
# narzędzia polecane przy artykułach i stronach tematycznych danego poradnika (pierwsze – główne)
TOOL_FOR = {"oszczedzanie": ["plan-oszczedzania", "poduszka-finansowa"],
            "budzet": ["plan-splaty-dlugow", "ile-godzin-pracy", "poduszka-finansowa"],
            "gotowanie": ["obiady-na-tydzien"], "rozmowa": ["pytania-na-rozmowie-kwalifikacyjnej"]}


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


def debts_form():
    return f"""<div class="zs-tool" data-narzedzie="dlugi"><form novalidate>
<h3 style="margin-top:0">1. Twoje długi</h3>
<p class="zs-hint" style="margin-top:0">Kredyty, karty kredytowe, pożyczki, zakupy na raty. Kwotę do spłaty i ratę znajdziesz w harmonogramie albo na wyciągu, oprocentowanie roczne – w umowie (przy ratach 0% wpisz 0).</p>
<div id="dlugi"></div>
<button type="button" class="zs-add" id="dodaj">+ dodaj kolejny dług</button>
<h3>2. Ile możesz dopłacać?</h3>
<div class="zs-row">{_money("dodatkowo", "Dopłata ponad raty minimalne (miesięcznie)", "np. 200", "Nawet 50 zł robi różnicę – od razu zobaczysz, o ile szybciej spłacisz długi.")}
<div><label class="zs-l" for="f-start">Od kiedy?</label><input type="date" id="f-start" name="start"><p class="zs-hint">Miesiąc pierwszej wpłaty według planu.</p></div></div>
<fieldset style="margin-top:14px"><legend>Którą metodą spłacać?</legend>
{_seg("metoda", [("lawina", "🏔️ lawina – najpierw najdroższy"), ("sniezna", "❄️ kula śnieżna – najpierw najmniejszy")], "lawina")}
<p class="zs-hint">Nie wiesz, którą wybrać? Kalkulator pokaże wynik obu – kliknięciem przełączysz się na drugą.</p></fieldset>
<p style="margin-top:16px"><button type="submit" class="zs-btn">Pokaż mój plan spłaty</button></p>
</form><div id="wynik" aria-live="polite"></div><div id="arkusz" hidden></div></div>"""


def hours_form():
    hours = "".join(f'<option value="{h}"{" selected" if h == 8 else ""}>{h} godzin{"y" if h in (4,) else ""}</option>' for h in (4, 5, 6, 7, 8, 9, 10, 12))
    commute = "".join(f'<option value="{v}"{" selected" if v == "0" else ""}>{t}</option>' for v, t in
                      [("0", "pracuję zdalnie / brak"), ("0.25", "15 minut"), ("0.5", "30 minut"), ("1", "1 godzina"), ("1.5", "1,5 godziny"), ("2", "2 godziny"), ("3", "3 godziny")])
    chips = "".join(f'<button type="button" data-cena="{c}" data-co="{n}">{e} {n} {c} zł</button>' for e, n, c in
                    [("☕", "Kawa na mieście", 15), ("🍕", "Jedzenie z dowozem", 60), ("👟", "Buty", 450), ("📱", "Telefon", 3999), ("🏖️", "Wakacje", 5000)])
    return f"""<div class="zs-tool" data-narzedzie="godziny"><form novalidate>
<fieldset><legend>Jak zarabiasz?</legend>{_seg("okres", [("m", "miesięcznie"), ("h", "na godzinę")], "m")}</fieldset>
<div class="zs-row"><div><label class="zs-l" for="f-zarobki" id="zarobki-l">Ile zarabiasz na rękę miesięcznie?</label><div class="zs-money"><input type="text" inputmode="decimal" autocomplete="off" id="f-zarobki" name="zarobki" placeholder="np. 5000"></div>
<p class="zs-hint">Kwota „na rękę”, czyli to, co faktycznie wpływa na konto.</p></div>
<div><label class="zs-l" for="f-cena">Ile kosztuje rzecz?</label><div class="zs-money"><input type="text" inputmode="decimal" autocomplete="off" id="f-cena" name="cena" placeholder="np. 3999"></div>
<input type="hidden" name="co"></div></div>
<div class="zs-chips">{chips}</div>
<details style="margin:14px 0"><summary style="cursor:pointer;font-weight:700;font-size:16px">Uwzględnij dojazdy (realna stawka)</summary>
<div class="zs-row" style="margin-top:10px">
<div><label class="zs-l" for="f-godziny">Ile godzin dziennie pracujesz?</label><select id="f-godziny" name="godziny">{hours}</select></div>
<div><label class="zs-l" for="f-dojazd">Dojazd dziennie (w obie strony)</label><select id="f-dojazd" name="dojazd">{commute}</select></div>
{_money("koszty", "Koszty dojazdu miesięcznie", "np. 300", "Bilet, paliwo, parking.")}
</div></details>
<button type="submit" class="zs-btn">Policz</button>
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


DEBTS_TEXT = """<div class="zs-skrot"><strong>W skrócie</strong><ul><li><b>Metoda lawiny:</b> dopłacasz najpierw do długu z najwyższym oprocentowaniem – płacisz najmniej odsetek.</li><li><b>Metoda kuli śnieżnej:</b> dopłacasz najpierw do najmniejszego długu – szybciej widzisz efekty i łatwiej wytrwać.</li><li>W obu metodach pozostałe długi spłacasz ratami minimalnymi, a gdy jeden dług znika, jego rata przechodzi na kolejny.</li></ul></div>
<h2>Jak działa kalkulator spłaty długów?</h2>
<p>Wpisujesz swoje długi: ile zostało do spłaty, oprocentowanie i ratę minimalną, a do tego kwotę, którą możesz co miesiąc dopłacić. Kalkulator symuluje spłatę miesiąc po miesiącu: dolicza odsetki, płaci raty minimalne, a całą resztę przeznacza na dług, który jest pierwszy w kolejności. Gdy ten dług zniknie, jego rata „przechodzi” na następny – dlatego z każdym spłaconym długiem tempo rośnie.</p>
<p>Na końcu dostajesz datę wolności od długów, kolejność spłaty z datami, porównanie obu metod i tabelę do wydruku, w której odhaczasz kolejne miesiące. Wszystko liczy się w Twojej przeglądarce – nic nie wysyłasz i nigdzie się nie logujesz.</p>
<h2>Lawina czy kula śnieżna – którą metodę wybrać?</h2>
<p><strong>Lawina</strong> jest najtańsza: najpierw spłacasz najdroższy dług, więc płacisz najmniej odsetek. <strong>Kula śnieżna</strong> daje szybkie sukcesy: najmniejszy dług znika najszybciej, a każdy zamknięty dług dodaje motywacji. Różnica w kosztach bywa niewielka – kalkulator pokaże ją na Twoich liczbach. Najlepsza metoda to ta, przy której wytrwasz do końca.</p>
<h2>Skąd wziąć pieniądze na dopłatę?</h2>
<ul><li><strong>Zrób budżet</strong> i sprawdź, gdzie uciekają pieniądze – często to drobne, powtarzające się wydatki i subskrypcje.</li>
<li><strong>Dopłacaj w dniu wypłaty</strong>, a nie „z tego, co zostanie”.</li>
<li><strong>Przeznacz na długi nieregularne wpływy</strong>: premię, zwrot podatku, sprzedaż niepotrzebnych rzeczy.</li>
<li><strong>Nie zaciągaj nowych długów</strong> w trakcie spłaty. Zanim weźmiesz kredyt konsolidacyjny, policz jego całkowity koszt i porównaj z planem z kalkulatora.</li></ul>
<h2>Co, jeśli nie dajesz rady spłacać rat?</h2>
<p>Nie czekaj, aż pojawią się zaległości. Skontaktuj się z wierzycielem jak najwcześniej i zapytaj o możliwości, np. rozłożenie zadłużenia na raty albo zmianę harmonogramu. Możesz też skorzystać z bezpłatnego poradnictwa dla osób zadłużonych. Kalkulator pomaga zaplanować spłatę, ale nie zastąpi indywidualnej porady.</p>
<p class="zs-hint">Kalkulator ma charakter edukacyjny i pokazuje uproszczoną symulację: stałe oprocentowanie i raty, bez prowizji i opłat. Rzeczywiste kwoty mogą się różnić – sprawdzaj je w umowach i harmonogramach.</p>"""

DEBTS_FAQ = [
    ("Która metoda spłaty długów jest lepsza: lawina czy kula śnieżna?", "Lawina (najpierw najwyżej oprocentowany dług) daje najniższy koszt odsetek. Kula śnieżna (najpierw najmniejszy dług) szybciej daje poczucie postępu. Kalkulator pokazuje obie na Twoich liczbach – wybierz tę, przy której wytrwasz."),
    ("Jakie oprocentowanie wpisać?", "Roczne oprocentowanie z umowy albo z wyciągu karty. Przy zakupach na raty 0% wpisz 0. Jeśli znasz tylko RRSO, możesz je wpisać – wynik będzie przybliżony."),
    ("Czy kalkulator uwzględnia prowizje i opłaty?", "Nie. To uproszczona symulacja ze stałym oprocentowaniem i ratami. Prowizje, ubezpieczenia czy zmiany stóp procentowych mogą zmienić wynik, dlatego traktuj go jako plan, a dokładne kwoty sprawdzaj w umowach."),
    ("Co, jeśli rata minimalna jest niższa niż odsetki?", "Wtedy bez dopłat dług rośnie. Kalkulator ostrzeże Cię przed taką sytuacją. Zwiększ dopłatę na ten dług albo jak najszybciej porozmawiaj z wierzycielem."),
    ("Czy moje dane są gdzieś zapisywane?", "Nie wysyłamy ich na żaden serwer. Wpisane długi i odhaczone miesiące zapamiętuje tylko Twoja przeglądarka. Przycisk „Link do planu” zapisuje ustawienia w adresie strony – nie udostępniaj go, jeśli nie chcesz, by ktoś zobaczył Twoje kwoty."),
]

HOURS_TEXT = """<div class="zs-skrot"><strong>W skrócie</strong><ul><li><b>Realna stawka</b> = (zarobki na rękę − koszty dojazdu) ÷ (godziny pracy + godziny dojazdu).</li><li><b>Ile godzin pracy kosztuje rzecz</b> = cena ÷ realna stawka.</li><li>Przykład: 5000 zł na rękę, 8 godzin pracy i 1 godzina dojazdu dziennie, 300 zł za dojazdy → 24,87 zł/h. Telefon za 3999 zł to ok. 161 godzin, czyli ponad 20 dni pracy.</li></ul></div>
<h2>Skąd pomysł, żeby liczyć ceny w godzinach?</h2>
<p>Pomysł spopularyzowała książka „Your Money or Your Life” Vicki Robin i Joe Domingueza (1992): pieniądze to czas Twojego życia, który na nie wymieniasz. Gdy zamiast „3999 zł” widzisz „161 godzin pracy”, łatwiej ocenić, czy zakup jest tego wart – bez poczucia winy i bez zakazów.</p>
<h2>Jak liczymy realną stawkę godzinową?</h2>
<p>Przyjmujemy 21 dni roboczych w miesiącu i liczbę godzin pracy, którą wybierzesz. Jeśli dojeżdżasz, kalkulator dolicza czas dojazdu do czasu pracy i odejmuje koszty dojazdu od zarobków – bo to czas i pieniądze, które poświęcasz, żeby zarobić. Dlatego realna stawka jest zwykle niższa niż „pensja podzielona przez godziny”. Wpisuj kwoty na rękę, czyli to, co faktycznie wpływa na konto.</p>
<h2>Jak korzystać z wyniku przed zakupem?</h2>
<ul><li><strong>Przelicz, zanim klikniesz „kup”.</strong> Szczególnie przy zakupach pod wpływem chwili i promocji.</li>
<li><strong>Daj sobie dobę na decyzję</strong> przy większych wydatkach. Jeśli po 24 godzinach nadal chcesz tę rzecz, kup ją świadomie.</li>
<li><strong>Policz drobne nawyki w skali roku.</strong> Codzienna kawa czy jedzenie z dowozem rzadko bolą jednorazowo, ale w ciągu roku to dziesiątki albo setki godzin pracy.</li>
<li><strong>Odkładaj zamiast kupować na raty.</strong> Kalkulator pokazuje też, ile dni odkładania wystarczy, żeby kupić bez długu.</li></ul>
<p class="zs-hint">Wynik jest szacunkiem na podstawie wpisanych kwot. Kalkulator nie zbiera ani nie wysyła żadnych danych.</p>"""

HOURS_FAQ = [
    ("Jak obliczyć, ile godzin pracy kosztuje zakup?", "Podziel cenę przez swoją realną stawkę godzinową. Realna stawka to zarobki na rękę minus koszty dojazdu, podzielone przez godziny pracy razem z dojazdem. Kalkulator robi to automatycznie."),
    ("Dlaczego moja realna stawka jest niższa niż pensja podzielona przez godziny?", "Bo dojazd też jest Twoim czasem i kosztuje pieniądze. Kalkulator dolicza czas dojazdu do godzin pracy i odejmuje jego koszt od zarobków."),
    ("Ile dni roboczych przyjmuje kalkulator?", "21 dni roboczych w miesiącu i wybraną przez Ciebie liczbę godzin pracy dziennie (domyślnie 8)."),
    ("Czy mogę wpisać stawkę godzinową zamiast pensji?", "Tak. Wybierz „na godzinę” i wpisz stawkę na rękę – kalkulator przeliczy resztę."),
    ("Jak udostępnić wynik?", "Kliknij „Grafika do udostępnienia”. Na telefonie otworzy się menu udostępniania (np. Instagram Stories), a na komputerze pobierze się obrazek. Grafika powstaje w Twojej przeglądarce – nic nie jest wysyłane."),
]


def meals_form():
    osoby = "".join(f'<option value="{i}"{" selected" if i == 2 else ""}>{i} {"osoba" if i == 1 else "osoby" if i < 5 else "osób"}</option>' for i in range(1, 9))
    dni = "".join(f'<option value="{i}">{d}</option>' for i, d in enumerate(["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"]))
    bez = "".join(f'<label class="zs-check"><input type="checkbox" name="bez" value="{v}" data-multi><span>{t}</span></label>' for v, t in [
        ("grzyby", "grzyby"), ("kapusta", "kapusta"), ("ostre", "ostre"), ("straczki", "strączki (soczewica, fasola, ciecierzyca)"), ("nabial", "nabiał (mleko, ser, śmietana)")])
    return f"""<div class="zs-tool" data-planer="obiady"><form novalidate>
<div class="zs-row">
<div><label class="zs-l" for="f-osoby">Dla ilu osób?</label><select id="f-osoby" name="osoby">{osoby}</select></div>
<div><label class="zs-l" for="f-start">Od jakiego dnia?</label><select id="f-start" name="start">{dni}</select></div>
</div>
<fieldset style="margin-top:14px"><legend>Na ile dni?</legend>{_seg("dni", [("7", "cały tydzień (7 dni)"), ("5", "5 dni (dni robocze)")], "7")}</fieldset>
<fieldset><legend>Jak gotujesz?</legend>{_seg("tryb", [("co2", "co drugi dzień – obiad na 2 dni"), ("codziennie", "codziennie coś innego")], "co2")}
<p class="zs-hint">„Gotuj raz, jedz dwa razy”: mniej gotowania, mniej zmywania i mniej marnowania jedzenia. Na dwa dni planer wybiera tylko dania, które dobrze znoszą odgrzewanie.</p></fieldset>
<fieldset><legend>Mięso</legend>{_seg("mieso", [("tak", "może być"), ("malo", "mało (najwyżej 2 dania)"), ("nie", "bez mięsa")], "malo")}</fieldset>
<fieldset><legend>Czego nie jecie? <small style="font-weight:400">(opcjonalnie)</small></legend><div class="zs-checks">{bez}</div>
<label class="zs-check"><input type="checkbox" name="resztki"><span>Ostatni dzień: obiad z resztek (nie gotuję nic nowego)</span></label></fieldset>
<input type="hidden" name="seed"><input type="hidden" name="zamiany">
<button type="submit" class="zs-btn">Pokaż plan i listę zakupów</button>
<p class="zs-hint">Planer nie jest dla osób z alergiami pokarmowymi – składniki zawsze sprawdzaj na etykietach.</p>
</form><div id="wynik" aria-live="polite"></div><div id="arkusz" hidden></div></div>"""


def interview_form():
    role = "".join(f'<option value="{v}">{t}</option>' for v, t in [
        ("biuro", "Biuro i administracja"), ("klient", "Obsługa klienta i sprzedaż"), ("magazyn", "Magazyn, produkcja, logistyka"),
        ("gastro", "Gastronomia i hotelarstwo"), ("opieka", "Opieka i edukacja"), ("kierownik", "Kierowanie zespołem"), ("inne", "Inne stanowisko")])
    sit = "".join(f'<label class="zs-check"><input type="checkbox" name="{k}"><span>{t}</span></label>' for k, t in [
        ("odejscie", "Teraz pracuję albo niedawno odeszłam / odszedłem z pracy"), ("przerwa", "Mam dłuższą przerwę w CV"), ("zmiana", "Zmieniam branżę")])
    return f"""<div class="zs-tool" data-planer="rozmowa"><form novalidate>
<div class="zs-row">
<div><label class="zs-l" for="f-rola">Na jakie stanowisko?</label><select id="f-rola" name="rola">{role}</select></div>
</div>
<fieldset style="margin-top:14px"><legend>Twoje doświadczenie w podobnej pracy</legend>{_seg("staz", [("brak", "brak – to mój start"), ("mlody", "do 3 lat"), ("dosw", "ponad 3 lata")], "mlody")}</fieldset>
<fieldset><legend>Jak odbędzie się rozmowa?</legend>{_seg("forma", [("stacjonarna", "na miejscu"), ("online", "online (wideo)"), ("telefon", "przez telefon")], "stacjonarna")}</fieldset>
<fieldset><legend>Co Cię dotyczy? <small style="font-weight:400">(opcjonalnie)</small></legend>{sit}</fieldset>
<label class="zs-l" for="f-ogl">Wklej treść ogłoszenia <small style="font-weight:400">(opcjonalnie – dobierzemy pytania do wymagań)</small></label>
<textarea id="f-ogl" name="ogloszenie" rows="5" maxlength="8000" placeholder="np. Wymagania: komunikatywność, praca w zespole, dokładność, obsługa komputera…"></textarea>
<button type="submit" class="zs-btn" style="margin-top:12px">Pokaż moje pytania</button>
</form><div id="wynik" aria-live="polite"></div><div id="arkusz" class="zs-print-only"></div></div>"""


MEALS_TEXT = """<div class="zs-skrot"><strong>W skrócie</strong><ul><li><b>Gotuj raz, jedz dwa razy:</b> przy gotowaniu co drugi dzień 4 gotowania wystarczą na 7 obiadów.</li><li><b>Najpierw plan, potem zakupy:</b> sprawdź, co masz w domu, rozpisz obiady i zrób jedną listę według działów sklepu – jedne duże zakupy zamiast kilku małych.</li><li><b>Bezpiecznie:</b> ugotowane danie ostudź, schowaj do lodówki i zjedz w ciągu 2–3 dni. Ryż najlepiej gotować na świeżo.</li></ul></div>
<h2>Jak działa planer tanich obiadów?</h2>
<p>Planer wybiera dania z prostej, domowej kuchni: zupy, dania jednogarnkowe, makarony, kasze i dania z piekarnika. Pilnuje, żeby zupy nie było dzień po dniu, żeby nie powtarzała się ta sama baza (np. dwa makarony z rzędu) i żeby przy gotowaniu „na dwa dni” trafiały tylko dania, które dobrze znoszą odgrzewanie. Placki czy naleśniki wybiera tylko na jeden dzień.</p>
<p>Ilości na liście zakupów są przeliczone na Twoją liczbę osób i zaokrąglone w górę (np. do 50 g), żeby niczego nie zabrakło. Przy produktach sprzedawanych w opakowaniach, takich jak makaron, jajka czy mleko, planer podpowiada, ile opakowań wziąć. Przyprawy i olej są osobno, w części „Sprawdź w szafce”.</p>
<h2>Jak policzyć koszt obiadu?</h2>
<p>Ceny w sklepach się różnią, dlatego planer nie zgaduje cen. Wpisz je przy produktach (ze sklepu, z gazetki albo z paragonu), a policzy koszt całego tygodnia i jednego obiadu. Zaznacz też, co już masz w domu – zniknie z listy i z kosztu. Jeśli podasz budżet, zobaczysz, czy się w nim mieścisz.</p>"""

MEALS_FAQ = [
    ("Jak zaplanować tanie obiady na cały tydzień?", "Sprawdź, co masz w domu, rozpisz obiady na tydzień, zrób jedną listę zakupów według działów sklepu i gotuj na dwa dni. Planer robi plan i listę automatycznie."),
    ("Ile porcji ma jedno danie?", "Ilości na liście są przeliczone na wybraną liczbę osób: jedna porcja obiadowa na osobę na dzień. Przy gotowaniu co drugi dzień jedno gotowanie wystarcza na dwa obiady."),
    ("Jak długo można trzymać ugotowany obiad w lodówce?", "Większość ugotowanych dań: 2–3 dni w lodówce, po ostudzeniu. Jeśli plan się przesunie, zamroź porcję od razu po ostudzeniu. Ugotowany ryż zjedz w ciągu doby, a rozmrożonego jedzenia nie zamrażaj ponownie."),
    ("Czy mogę zmienić danie, które mi nie pasuje?", "Tak. Kliknij 🔄 przy obiedzie – planer podmieni je na inne, zgodne z Twoimi ustawieniami. Przycisk „Inny zestaw dań” losuje cały tydzień od nowa."),
    ("Czy planer zna ceny w sklepach?", "Nie, i celowo ich nie zgaduje – ceny różnią się między sklepami i miastami. Wpisz własne ceny przy produktach, a planer policzy koszt tygodnia i jednego obiadu."),
    ("Czy planer jest dla osób na diecie lub z alergią?", "Nie. To planer tanich, domowych obiadów, a nie dieta. Przy alergiach zawsze sprawdzaj składniki na etykietach i radź się lekarza lub dietetyka."),
]

INTERVIEW_TEXT = """<div class="zs-skrot"><strong>W skrócie</strong><ul><li><b>„Opowiedz o sobie”</b> pada zwykle na początku. Formuła: teraz – wcześniej – dlaczego tu, w 60–90 sekund.</li><li><b>Pytania o sytuacje</b> („Proszę opowiedzieć o sytuacji, gdy…”) najlepiej odpowiadać metodą STAR: Sytuacja, Zadanie, Działanie, Rezultat.</li><li><b>Sześć historii wystarczy</b> na większość takich pytań: sukces, problem, błąd, współpraca, presja i nauka.</li></ul></div>
<h2>Jak działa to narzędzie?</h2>
<p>Wybierz rodzaj stanowiska i – jeśli chcesz – wklej treść ogłoszenia. Narzędzie wyszuka w nim wymagania (np. praca w zespole, odporność na stres, dokładność, obsługa klienta) i dobierze do nich pytania o sytuacje z pracy. Przy każdym pytaniu zobaczysz, co sprawdza rekruter, jak ułożyć odpowiedź i którą historię z banku wykorzystać.</p>
<p>Twoje odpowiedzi zapisują się tylko w tej przeglądarce – nic nie jest wysyłane. Na koniec wydrukuj ściągę albo przećwicz odpowiedzi na głos w trybie ćwiczeń z zegarem.</p>
<h2>Metoda STAR – przykład</h2>
<p><b>Sytuacja:</b> sklep przed świętami, długa kolejka. <b>Zadanie:</b> skrócić czas czekania. <b>Działanie:</b> otworzyłam drugą kasę, poprosiłam kolegę o pomoc przy pakowaniu i ustawiłam osoby z małymi zakupami osobno. <b>Rezultat:</b> kolejka szybko się skróciła, a kierowniczka wprowadziła ten sposób na stałe w szczycie. To przykład – w swojej historii opisz prawdziwą sytuację.</p>"""

INTERVIEW_FAQ = [
    ("Jakie pytania padają na rozmowie kwalifikacyjnej najczęściej?", "Najczęściej: „Proszę opowiedzieć o sobie”, „Dlaczego chce Pan/Pani u nas pracować?”, pytania o mocne i słabe strony, o oczekiwania finansowe oraz pytania o konkretne sytuacje z pracy – współpracę, problem, błąd, pracę pod presją."),
    ("Czym jest metoda STAR?", "To sposób układania odpowiedzi na pytania o sytuacje: Sytuacja (gdzie i kiedy), Zadanie (co było do zrobienia), Działanie (co TY zrobiłaś lub zrobiłeś) i Rezultat (jak się skończyło). Najdłuższą częścią powinno być działanie."),
    ("Ile powinna trwać odpowiedź na „Proszę opowiedzieć o sobie”?", "Około 60–90 sekund. Narzędzie liczy słowa i szacuje czas mówienia (ok. 130 słów na minutę), więc od razu widać, czy odpowiedź nie jest za krótka albo za długa."),
    ("Co odpowiedzieć na pytanie o oczekiwania finansowe?", "Sprawdź wcześniej stawki w podobnych ogłoszeniach, podaj widełki i ustal, czy rozmawiacie o kwocie brutto, czy netto. Zapytaj też o pozostałe elementy oferty."),
    ("Czy moje odpowiedzi są gdzieś wysyłane?", "Nie. Wszystko, co wpiszesz, zostaje w Twojej przeglądarce na tym urządzeniu. Możesz je wydrukować jako ściągę."),
    ("Czy dostanę dokładnie te pytania?", "Nie ma takiej gwarancji – każdy rekruter pyta po swojemu. Narzędzie pokazuje typowe pytania dla stanowiska i wymagań z ogłoszenia. Dobrze przygotowane historie przydadzą się nawet przy innych pytaniach."),
]


def _faq_html(faq):
    return "".join(f"<h3>{html.escape(q)}</h3><p>{html.escape(a)}</p>" for q, a in faq)


def _ld(slug, t, faq, year):
    url = f"{SITE}/narzedzia/{slug}/"
    return [
        {"@context": "https://schema.org", "@type": "WebApplication", "name": t["name"], "url": url, "description": t["desc"],
         "applicationCategory": t.get("category", "FinanceApplication"), "operatingSystem": "Każda przeglądarka", "inLanguage": "pl", "isAccessibleForFree": True,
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


def sheets():
    """Płatne arkusze (test 2) – tylko te z podanym linkiem do sklepu."""
    path = os.path.join(ROOT, "data", "arkusze.json")
    if not os.path.exists(path):
        return []
    return [a for a in json.load(open(path, encoding="utf-8")).get("arkusze", []) if a.get("url", "").startswith("https://")]


def _sheet_box(slug):
    out = ""
    for a in sheets():
        if slug in a.get("tools", []) and a.get("bundle"):
            import pakiet
            out += pakiet.box("narzedzia")
            continue
        if slug in a.get("tools", []):
            link = f"{a['url']}{'&' if '?' in a['url'] else '?'}utm_source=narzedzia&utm_medium=www&utm_campaign=arkusz-{a['id']}&utm_content={slug}"
            out += (f'<div class="zs-cta zs-sheet"><div style="font-size:54px;line-height:1;flex:none">📊</div><div><strong>{html.escape(a["name"])}</strong>'
                    f'<p>{html.escape(a["text"])}</p><a class="zs-btn" href="{html.escape(link)}">Pobierz arkusz – {html.escape(a["price"])}</a></div></div>')
    return out


def _write(rel, page):
    import social
    box = _sheet_box(rel.split("/", 1)[1]) if rel.startswith("narzedzia/") else ""
    if box and '<div class="zs-cta">' in page:
        page = page.replace('<div class="zs-cta">', box + '<div class="zs-cta">', 1)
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

    # plan spłaty długów
    slug, t = "plan-splaty-dlugow", TOOLS["plan-splaty-dlugow"]
    b = books["budzet"]
    body = (crumbs(t["name"]) + f'<h1>{t["h1"]}</h1><p class="lead">Wpisz swoje długi, a pokażemy, w jakiej kolejności je spłacać, kiedy będziesz wolny/wolna od długów '
            f'i ile zaoszczędzisz na odsetkach. Za darmo, bez logowania – dane zostają w Twojej przeglądarce.</p>'
            + debts_form() + _cta(b, slug, "Plan wyjścia z długów, budżet zerowy w 4 krokach i wydatki nieregularne – w jednym poradniku PDF.")
            + DEBTS_TEXT + f'<p>Chcesz zobaczyć, ile godzin pracy kosztują Twoje codzienne wydatki? Sprawdź <a href="{SITE}/narzedzia/ile-godzin-pracy/" style="color:#113d34;font-weight:700">kalkulator godzin pracy</a>. '
            f'Po spłacie długów zbuduj <a href="{SITE}/narzedzia/poduszka-finansowa/" style="color:#113d34;font-weight:700">poduszkę finansową</a>.</p>'
            + f'<section class="faq"><h2>Najczęstsze pytania</h2>{_faq_html(DEBTS_FAQ)}</section>' + script)
    _write(f"narzedzia/{slug}", blog._page(t["title"] + " | Złote Studio", t["desc"], f"{SITE}/narzedzia/{slug}/", body, _head(slug, _ld(slug, t, DEBTS_FAQ, year))))
    out.append((f"{SITE}/narzedzia/{slug}/", None))

    # ile godzin pracy
    slug, t = "ile-godzin-pracy", TOOLS["ile-godzin-pracy"]
    body = (crumbs(t["name"]) + f'<h1>{t["h1"]}</h1><p class="lead">Przelicz cenę na czas swojego życia. Zanim klikniesz „kup”, zobacz, ile godzin musisz na to przepracować – '
            f'razem z dojazdami. Wynik udostępnisz jako grafikę.</p>'
            + hours_form() + _cta(b, slug, "Zobacz, gdzie naprawdę uciekają pieniądze, i zatrzymaj je: budżet w 4 krokach, miesiąc śledzenia wydatków i szablony.")
            + HOURS_TEXT + f'<p>Chcesz odłożyć na większy zakup zamiast brać go na raty? Rozpisz to w <a href="{SITE}/narzedzia/plan-oszczedzania/" style="color:#113d34;font-weight:700">generatorze planu oszczędzania</a>.</p>'
            + f'<section class="faq"><h2>Najczęstsze pytania</h2>{_faq_html(HOURS_FAQ)}</section>'
            + _cta(e, slug, "Rok oszczędzania krok po kroku: poduszka finansowa, wyzwania i 7 szablonów do wydruku.") + script)
    _write(f"narzedzia/{slug}", blog._page(t["title"] + " | Złote Studio", t["desc"], f"{SITE}/narzedzia/{slug}/", body, _head(slug, _ld(slug, t, HOURS_FAQ, year))))
    out.append((f"{SITE}/narzedzia/{slug}/", None))

    # planer obiadów
    script2 = f'<script src="/narzedzia/planery.js?v={VERSION}" defer></script>'
    slug, t = "obiady-na-tydzien", TOOLS["obiady-na-tydzien"]
    g = books["gotowanie"]
    body = (crumbs(t["name"]) + f'<h1>{t["h1"]}</h1><p class="lead">Wybierz, dla ilu osób gotujesz i czego nie jecie. Dostaniesz plan obiadów na tydzień '
            f'i gotową listę zakupów według działów sklepu – z ilościami. Za darmo, bez logowania.</p>'
            + meals_form() + _cta(g, slug, "Cały system taniego gotowania: plan tygodnia, lista zakupów, jak gotować z wyprzedzeniem i wykorzystać resztki – z przepisami.")
            + MEALS_TEXT + f'<section class="faq"><h2>Najczęstsze pytania</h2>{_faq_html(MEALS_FAQ)}</section>'
            + f'<p>Chcesz, żeby zaoszczędzone na jedzeniu pieniądze nie rozeszły się na drobne? Rozpisz je w <a href="{SITE}/narzedzia/plan-oszczedzania/" style="color:#113d34;font-weight:700">generatorze planu oszczędzania</a>.</p>'
            + script2)
    _write(f"narzedzia/{slug}", blog._page(t["title"] + " | Złote Studio", t["desc"], f"{SITE}/narzedzia/{slug}/", body, _head(slug, _ld(slug, t, MEALS_FAQ, year))))
    out.append((f"{SITE}/narzedzia/{slug}/", None))

    # przygotowanie do rozmowy
    slug, t = "pytania-na-rozmowie-kwalifikacyjnej", TOOLS["pytania-na-rozmowie-kwalifikacyjnej"]
    r = books["rozmowa"]
    body = (crumbs(t["name"]) + f'<h1>{t["h1"]}</h1><p class="lead">Wybierz stanowisko i wklej ogłoszenie. Zobaczysz pytania, które najpewniej padną, '
            f'z podpowiedzią, co sprawdza rekruter. Ułożysz odpowiedzi metodą STAR i przećwiczysz je z zegarem. Bez logowania – nic nie wysyłamy.</p>'
            + interview_form() + _cta(r, slug, "Pełne przygotowanie: odpowiedzi na trudne pytania, rozmowa o pieniądzach, rozmowa online i plan na 48 godzin przed spotkaniem.")
            + INTERVIEW_TEXT + f'<section class="faq"><h2>Najczęstsze pytania</h2>{_faq_html(INTERVIEW_FAQ)}</section>'
            + _cta(books["cv"], slug, "Żeby zaproszeń na rozmowy było więcej – CV, które dostaje odpowiedź.") + script2)
    _write(f"narzedzia/{slug}", blog._page(t["title"] + " | Złote Studio", t["desc"], f"{SITE}/narzedzia/{slug}/", body, _head(slug, _ld(slug, t, INTERVIEW_FAQ, year))))
    out.append((f"{SITE}/narzedzia/{slug}/", None))

    # lista narzędzi
    cards = "".join(f'<a href="{SITE}/narzedzia/{s}/"><span>🧮 Darmowe narzędzie</span><b>{html.escape(x["name"])}</b><span>{html.escape(x["card"])}</span><br><em>Otwórz →</em></a>'
                    for s, x in TOOLS.items())
    body = (f'<h1>Darmowe narzędzia: oszczędzanie, budżet, obiady i rozmowa o pracę</h1><p class="lead">Proste kalkulatory i planery, które od razu dają konkretny plan – często z tabelą do wydruku. '
            f'Bez logowania i bez wysyłania danych: wszystko liczy się w Twojej przeglądarce.</p><div class="zs-cards">{cards}</div>')
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": "Darmowe narzędzia Złotego Studia", "url": f"{SITE}/narzedzia/", "inLanguage": "pl",
           "mainEntity": {"@type": "ItemList", "itemListElement": [
               {"@type": "ListItem", "position": i, "url": f"{SITE}/narzedzia/{s}/", "name": x["name"]} for i, (s, x) in enumerate(TOOLS.items(), 1)]}}]
    _write("narzedzia", blog._page("Darmowe narzędzia: kalkulatory i planery – Złote Studio", "Darmowe narzędzia: plan oszczędzania (wyzwanie 52 tygodni), poduszka finansowa, "
                                   "plan spłaty długów, ile godzin pracy kosztuje zakup, planer tanich obiadów z listą zakupów i przygotowanie do rozmowy kwalifikacyjnej. Bez logowania.", f"{SITE}/narzedzia/", body, _head("", ld)))
    out.append((f"{SITE}/narzedzia/", None))
    return out


# ---------------- ramki z linkiem (artykuły, strony tematyczne, strona główna) ----------------

def box(ebook_id):
    slugs = TOOL_FOR.get(ebook_id)
    if not slugs:
        return ""
    slug, t = slugs[0], TOOLS[slugs[0]]
    more = " · ".join(f'<a href="{SITE}/narzedzia/{s}/?utm_source=blog&utm_medium=box" style="color:#113d34">{html.escape(TOOLS[s]["name"])}</a>' for s in slugs[1:])
    return (f'<!--TOOL--><div class="box" style="border-left-color:#113d34"><strong>🧮 {html.escape(t["name"])} – za darmo</strong>'
            f'<p style="font-size:17px;margin:6px 0 0">{html.escape(t["card"])} <a href="{SITE}/narzedzia/{slug}/?utm_source=blog&utm_medium=box" '
            f'style="color:#113d34;font-weight:700">Otwórz narzędzie →</a></p>'
            + (f'<p style="font-size:15px;margin:6px 0 0">Zobacz też: {more}</p>' if more else "") + '</div><!--/TOOL-->')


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
    ("obiady-na-tydzien", "Tanie obiady na cały tydzień + lista zakupów – darmowy planer",
     "Wybierz liczbę osób i czego nie jecie – planer rozpisze obiady na 7 dni i zrobi listę zakupów według działów sklepu. Za darmo, bez logowania.", "gotowanie",
     {"tytul": "Obiady na cały tydzień + lista zakupów", "dania": ["Zupa z czerwonej soczewicy", "Leczo z kiełbasą i pieczywem", "Pierogi leniwe", "Udka z blachy z ziemniakami i warzywami"]}),
    ("poduszka-finansowa", "Poduszka finansowa: 3, 6 czy 12 miesięcy?",
     "Sprawdź, ile miesięcy wydatków potrzebujesz przy Twojej umowie, i rozpisz drogę do celu na kamienie milowe.", "oszczedzanie",
     {"tytul": "Poduszka finansowa: 3, 6 czy 12 miesięcy?", "wyd": 3500, "mies": 9, "ma": 2000, "co": 600}),
    ("pytania-na-rozmowie-kwalifikacyjnej", "Pytania na rozmowie kwalifikacyjnej – dopasowane do Twojego ogłoszenia",
     "Wklej ogłoszenie, a zobaczysz pytania, które najpewniej padną, i co sprawdza rekruter. Darmowe narzędzie z metodą STAR i ściągą do druku.", "rozmowa",
     {"tytul": "Jakie pytania usłyszysz na rozmowie?", "pytania": ["Proszę opowiedzieć coś o sobie.", "Dlaczego chce Pan/Pani u nas pracować?", "Proszę opisać sytuację, gdy pracował(a) Pan/Pani pod presją czasu.", "Jakie są Pana/Pani oczekiwania finansowe?"]}),
    ("plan-oszczedzania", "Wyzwanie 52 tygodni od tyłu – łatwiejsze w grudniu",
     "Wersja malejąca: najwięcej odkładasz na początku roku, a przed świętami wpłaty są małe. Wygeneruj tabelę na swoją kwotę.", "oszczedzanie",
     {"tytul": "Wyzwanie 52 tygodni od tyłu", "cel": 3000, "wariant": "malejaco"}),
    ("obiady-na-tydzien", "Gotuj co drugi dzień: 4 gotowania = 7 obiadów",
     "Gotuj raz, jedz dwa razy. Darmowy planer dobiera dania, które dobrze znoszą odgrzewanie, i liczy zakupy na Twoją liczbę osób.", "gotowanie",
     {"tytul": "Gotuj co drugi dzień: 4 gotowania = 7 obiadów", "dania": ["Kurczak curry z warzywami i ryżem", "Krupnik", "Makaron z warzywami w sosie pomidorowym", "Pulpety w sosie pomidorowym z ziemniakami"]}),
    ("poduszka-finansowa", "Ile miesięcy wytrzymasz bez pensji? Darmowy kalkulator",
     "Wpisz niezbędne wydatki i oszczędności – zobaczysz, na jak długo starczy Ci zapas i jak go powiększyć.", "budzet",
     {"tytul": "Ile miesięcy wytrzymasz bez pensji?", "wyd": 5000, "mies": 6, "ma": 9000, "co": 1000}),
    ("pytania-na-rozmowie-kwalifikacyjnej", "Metoda STAR: jak odpowiadać na pytania o sytuacje z pracy",
     "Sytuacja, Zadanie, Działanie, Rezultat. Przygotuj 6 historii, które odpowiedzą na większość pytań – narzędzie podpowie, czego brakuje.", "rozmowa",
     {"tytul": "Metoda STAR: 6 historii na każdą rozmowę", "star": True}),
    ("plan-oszczedzania", "Oszczędzanie na wakacje: plan wpłat do lipca",
     "Wpisz kwotę i termin wyjazdu – generator rozpisze wpłaty po każdej wypłacie i przygotuje tabelę do wydruku.", "oszczedzanie",
     {"tytul": "Wakacje bez długów: plan wpłat", "cel": 4000, "wariant": "rowno", "mies": 7}),
    ("obiady-na-tydzien", "Tydzień obiadów bez mięsa – plan i lista zakupów do druku",
     "Tanie obiady bez mięsa na 7 dni: zupy, kasze, makarony i dania z piekarnika. Planer liczy zakupy i koszt jednego obiadu.", "gotowanie",
     {"tytul": "Tydzień tanich obiadów bez mięsa", "dania": ["Chili z fasolą i ryżem", "Zupa ogórkowa", "Kasza gryczana z sosem pieczarkowym", "Pieczone warzywa z ciecierzycą i sosem jogurtowym"]}),
    ("poduszka-finansowa", "Pierwszy próg bezpieczeństwa: 1 miesiąc wydatków",
     "Nie musisz mieć całej poduszki od razu. Kalkulator dzieli drogę na progi i pokazuje, kiedy osiągniesz każdy z nich.", "oszczedzanie",
     {"tytul": "Poduszka krok po kroku: progi bezpieczeństwa", "wyd": 3800, "mies": 6, "ma": 0, "co": 500}),
    ("pytania-na-rozmowie-kwalifikacyjnej", "„Opowiedz coś o sobie” – odpowiedź na 60–90 sekund",
     "Teraz – wcześniej – dlaczego tu. Ułóż odpowiedź w darmowym narzędziu: policzy czas mówienia i podpowie, co poprawić.", "rozmowa",
     {"tytul": "„Opowiedz coś o sobie” w 60–90 sekund", "pitch": True}),
    ("plan-oszczedzania", "Wyzwanie oszczędzania w losowej kolejności – tabela do skreślania",
     "Co tydzień skreślasz dowolne pole, na które Cię stać. Wygeneruj tabelę na swoją kwotę i wydrukuj.", "oszczedzanie",
     {"tytul": "Skreślaj pola, na które Cię stać", "cel": 2000, "wariant": "losowo"}),
    ("plan-oszczedzania", "Prezenty na święta bez stresu – odkładaj od stycznia",
     "Rozpisz budżet na prezenty na cały rok i zapomnij o grudniowym zastrzyku wydatków. Darmowa tabela do druku.", "budzet",
     {"tytul": "Prezenty na święta bez stresu", "cel": 1500, "wariant": "rowno", "mies": 11}),
    ("plan-splaty-dlugow", "Plan spłaty długów: lawina czy kula śnieżna? Darmowy kalkulator",
     "Wpisz kredyty, karty i pożyczki – zobaczysz kolejność spłaty, datę wolności od długów i ile zaoszczędzisz na odsetkach. Z tabelą do druku.", "budzet",
     {"tytul": "Kiedy spłacisz wszystkie długi?", "dlugi": [("Karta kredytowa", 3200, 20, 160), ("Raty za telefon", 2400, 0, 200), ("Pożyczka", 6000, 12, 300)], "extra": 300}),
    ("ile-godzin-pracy", "Ile godzin pracy kosztuje nowy telefon? Policz swoje",
     "Przelicz cenę na godziny swojej pracy – razem z dojazdami. Darmowy kalkulator realnej stawki godzinowej.", "budzet",
     {"tytul": "Ile godzin pracy kosztuje nowy telefon?", "co": "Telefon", "cena": 3999, "pensja": 5000, "dojazd": 1, "koszty": 300}),
    ("plan-splaty-dlugow", "Jak wyjść z długów krok po kroku – plan do wydruku",
     "Rozpisz spłatę na miesiące i odhaczaj kolejne raty. Dopłata nawet 100 zł skraca spłatę – sprawdź o ile.", "budzet",
     {"tytul": "Plan wyjścia z długów do wydruku", "dlugi": [("Karta kredytowa", 4500, 22, 225), ("Pożyczka", 8000, 14, 400)], "extra": 200}),
    ("ile-godzin-pracy", "Codzienna kawa na mieście = ile godzin pracy rocznie?",
     "Małe wydatki, duże sumy: przelicz kawę, jedzenie z dowozem i subskrypcje na godziny swojej pracy.", "budzet",
     {"tytul": "Kawa na mieście codziennie przez rok to…", "co": "Kawa codziennie przez rok", "cena": 3750, "pensja": 5000, "dojazd": 1, "koszty": 300}),
    ("plan-splaty-dlugow", "Metoda kuli śnieżnej – spłać najpierw najmniejszy dług",
     "Szybkie sukcesy motywują. Porównaj kulę śnieżną z lawiną na swoich liczbach i wydrukuj plan.", "budzet",
     {"tytul": "Metoda kuli śnieżnej: najpierw najmniejszy dług", "dlugi": [("Raty za laptop", 1800, 0, 150), ("Karta kredytowa", 2500, 20, 125), ("Pożyczka", 5000, 12, 250)], "extra": 150, "metoda": "sniezna"}),
    ("ile-godzin-pracy", "Zanim kupisz na Black Friday – przelicz cenę na godziny pracy",
     "Promocja wygląda inaczej, gdy widzisz, ile godzin musisz na nią przepracować. Darmowy kalkulator z grafiką do udostępnienia.", "budzet",
     {"tytul": "Promocja? Najpierw przelicz na godziny pracy", "co": "Telewizor", "cena": 2499, "pensja": 4500, "dojazd": 0.5, "koszty": 200}),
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


def debt_sim(debts, extra, method="lawina"):
    """Ta sama symulacja co Z.debts w narzedzia.js (do grafik pinów): [(nazwa, kwota, proc, rata)] -> (miesiące, odsetki, {nazwa: miesiąc})."""
    order = sorted(range(len(debts)), key=lambda i: ((debts[i][1], -debts[i][2], i) if method == "sniezna" else (-debts[i][2], debts[i][1], i)))
    bal = [d[1] for d in debts]
    budget = sum(d[3] for d in debts) + extra
    m, interest, done = 0, 0.0, {}
    while any(b > 0.005 for b in bal) and m < 600:
        m += 1
        for i, b in enumerate(bal):
            if b > 0.005:
                it = b * debts[i][2] / 1200
                bal[i] += it
                interest += it
        cash = budget
        for i, b in enumerate(bal):
            if b > 0.005:
                p = min(debts[i][3], b, cash)
                bal[i] -= p
                cash -= p
        for i in order:
            if cash <= 0.005:
                break
            if bal[i] > 0.005:
                p = min(cash, bal[i])
                bal[i] -= p
                cash -= p
        for i, b in enumerate(bal):
            if b <= 0.005 and debts[i][0] not in done:
                bal[i] = 0
                done[debts[i][0]] = m
    return m, interest, done


def real_rate(pay, commute, costs, per_day=8, days=21):
    return (pay - costs) / (per_day * days + commute * days)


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
    elif slug == "plan-splaty-dlugow":
        months, interest, done = debt_sim(v["dlugi"], v["extra"], v.get("metoda", "lawina"))
        base, base_int, _ = debt_sim(v["dlugi"], 0, v.get("metoda", "lawina"))
        steps = sorted(done.items(), key=lambda kv: kv[1])
        rows = "".join(f'<div style="display:flex;justify-content:space-between;padding:16px 0;border-bottom:1px dashed #d9d2c3;font:400 32px Inter">'
                       f'<span>{i + 1}. {html.escape(n)}</span><b>za {m} mies.</b></div>' for i, (n, m) in enumerate(steps))
        cells = "".join(f'<div style="border:2px solid {"#113d34" if i < 3 else "#cfc6b3"};background:{"#113d34" if i < 3 else "#fff"};border-radius:10px;height:52px"></div>'
                        for i in range(min(months, 24)))
        visual = (f'<div style="background:#fffdf8;border-radius:18px;padding:44px 40px;box-shadow:0 20px 50px #0006;transform:rotate(-2deg)">'
                  f'<div style="font:700 22px Inter;letter-spacing:3px;color:#a07d2c">WOLNOŚĆ OD DŁUGÓW</div>'
                  f'<div style="font:900 96px Fraunces;color:{g};margin:8px 0">za {months} miesięcy</div>'
                  f'<div style="font:400 28px/1.4 Inter;color:#555">dopłata {_zl(v["extra"])} miesięcznie · {base - months} mies. szybciej i {_zl(base_int - interest)} mniej odsetek</div>'
                  f'<div style="margin-top:14px">{rows}</div>'
                  f'<div style="display:grid;grid-template-columns:repeat(12,1fr);gap:8px;margin-top:26px">{cells}</div></div>')
    elif slug == "ile-godzin-pracy":
        rate = real_rate(v["pensja"], v["dojazd"], v["koszty"])
        hrs = round(v["cena"] / rate)
        visual = (f'<div style="background:#fffdf8;border-radius:18px;padding:70px 40px;box-shadow:0 20px 50px #0006;transform:rotate(-2deg);text-align:center">'
                  f'<div style="font:400 38px Inter;color:#555">{html.escape(v["co"])} za {_zl(v["cena"])} to</div>'
                  f'<div style="font:900 280px/1 Fraunces;color:{g};margin:20px 0 0">{hrs}</div>'
                  f'<div style="font:800 64px Inter;color:{g}">godzin pracy</div>'
                  f'<div style="font:400 30px/1.5 Inter;color:#555;margin-top:26px">przy {_zl(v["pensja"])} na rękę i dojazdach<br>realna stawka: {f"{rate:.2f}".replace(".", ",")} zł/h</div></div>')
    elif slug == "obiady-na-tydzien":
        days = ["Pon", "Wt", "Śr", "Czw", "Pt", "Sob", "Nd"]
        rows = ""
        for i, d in enumerate(days):
            dish = v["dania"][min(i // 2, len(v["dania"]) - 1)]
            cook = i % 2 == 0
            rows += (f'<div style="display:flex;align-items:center;gap:16px;padding:19px 0;border-bottom:1px dashed #d9d2c3;font:400 29px Inter">'
                     f'<b style="width:80px;color:{g}">{d}</b><span style="flex:1;{"" if cook else "color:#888"}">{html.escape(dish)}</span>'
                     f'<span style="font:700 17px Inter;padding:6px 12px;border-radius:20px;background:{"#113d34;color:#f6f1e4" if cook else "#efe9dc;color:#776"}">{"gotujesz" if cook else "z wczoraj"}</span></div>')
        shop = "".join(f'<span style="display:inline-block;margin:8px 8px 0 0;padding:8px 14px;border-radius:8px;background:#efe9dc;font:400 23px Inter">☐ {x}</span>'
                       for x in ["Warzywa", "Nabiał", "Kasze i makaron", "Puszki"] + ([] if "bez mięsa" in v["tytul"] else ["Mięso"]))
        visual = (f'<div style="background:#fffdf8;border-radius:18px;padding:30px 34px;box-shadow:0 20px 50px #0006;transform:rotate(-2deg)">'
                  f'<div style="font:700 18px Inter;letter-spacing:3px;color:#a07d2c">OBIADY NA 7 DNI · 4 GOTOWANIA</div>{rows}'
                  f'<div style="font:800 28px Inter;color:{g};margin-top:24px">Lista zakupów według działów sklepu</div><div>{shop}</div></div>')
    elif slug == "pytania-na-rozmowie-kwalifikacyjnej":
        if v.get("star"):
            items = [("S", "Sytuacja", "Gdzie i kiedy? 1–2 zdania."), ("T", "Zadanie", "Co było do zrobienia?"),
                     ("A", "Działanie", "Co TY zrobiłaś / zrobiłeś – krok po kroku."), ("R", "Rezultat", "Efekt: liczba, reakcja albo wniosek.")]
            inner = "".join(f'<div style="display:flex;gap:22px;align-items:center;padding:24px 0;border-bottom:1px dashed #d9d2c3">'
                            f'<b style="font:900 76px Fraunces;color:{gold};width:70px;text-align:center">{a}</b><div><b style="font:800 38px Inter;color:{g}">{b}</b>'
                            f'<div style="font:400 26px Inter;color:#555">{c}</div></div></div>' for a, b, c in items)
            foot = "Sukces · Problem · Błąd · Współpraca · Presja · Nauka"
        elif v.get("pitch"):
            items = [("1", "Teraz", "czym się zajmujesz – 1–2 zdania"), ("2", "Wcześniej", "doświadczenie pasujące do tej pracy"), ("3", "Dlaczego tu", "czego szukasz i dlaczego ta firma")]
            inner = "".join(f'<div style="display:flex;gap:22px;align-items:center;padding:36px 0;border-bottom:1px dashed #d9d2c3">'
                            f'<b style="font:900 84px Fraunces;color:{gold};width:70px;text-align:center">{a}</b><div><b style="font:800 42px Inter;color:{g}">{b}</b>'
                            f'<div style="font:400 28px Inter;color:#555">{c}</div></div></div>' for a, b, c in items)
            foot = "⏱ 60–90 sekund · ok. 130–200 słów"
        else:
            inner = "".join(f'<div style="display:flex;gap:18px;padding:26px 0;border-bottom:1px dashed #d9d2c3;font:400 31px/1.35 Inter">'
                            f'<b style="font:900 42px Fraunces;color:{gold};min-width:44px">{i + 1}</b><span>{html.escape(q)}</span></div>' for i, q in enumerate(v["pytania"]))
            foot = "+ co sprawdza rekruter i jak odpowiedzieć"
        visual = (f'<div style="background:#fffdf8;border-radius:18px;padding:32px 36px;box-shadow:0 20px 50px #0006;transform:rotate(-2deg)">{inner}'
                  f'<div style="font:700 26px Inter;color:{g};margin-top:24px">{foot}</div></div>')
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
    foot_note = {"ile-godzin-pracy": "Bez logowania · grafika do udostępnienia", "obiady-na-tydzien": "Bez logowania · lista zakupów do druku",
                 "pytania-na-rozmowie-kwalifikacyjnej": "Bez logowania · ściąga do druku"}.get(slug, "Bez logowania · tabela do druku")
    return f"""<div style="width:1000px;height:1500px;background:{g};position:relative;overflow:hidden">
<div style="position:absolute;right:-160px;top:-160px;width:520px;height:520px;border-radius:50%;background:#1b5246"></div>
<div style="position:absolute;left:70px;right:70px;top:80px;color:{cream}">
<div style="font:700 24px Inter;letter-spacing:5px;color:{gold}">DARMOWE NARZĘDZIE</div>
<div style="font:900 76px/1.04 Fraunces;margin-top:18px">{html.escape(v["tytul"])}</div></div>
<div style="position:absolute;left:70px;right:70px;top:560px">{visual}</div>
<div style="position:absolute;left:70px;right:70px;bottom:70px;display:flex;justify-content:space-between;align-items:center;color:{cream}">
<div style="font:400 26px Inter;opacity:.9">{foot_note}</div>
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
                    "hashtags": {"plan-splaty-dlugow": ["#spłatadługów", "#długi", "#budżetdomowy", "#finanseosobiste", "#złotestudio"],
                                 "ile-godzin-pracy": ["#oszczędzanie", "#budżetdomowy", "#świadomezakupy", "#finanseosobiste", "#złotestudio"],
                                 "obiady-na-tydzien": ["#tanieobiady", "#obiadynatydzień", "#listazakupów", "#taniegotowanie", "#złotestudio"],
                                 "pytania-na-rozmowie-kwalifikacyjnej": ["#rozmowakwalifikacyjna", "#szukampracy", "#metodaSTAR", "#praca", "#złotestudio"]}.get(
                        slug, ["#oszczędzanie", "#poduszkafinansowa", "#wyzwanie52tygodnie", "#finanseosobiste", "#złotestudio"])})
    return out


def tool_pick(ebook_id, day):
    """Które darmowe narzędzie poleca dziś post (co drugi dzień, gdy poradnik ma narzędzie) – albo None."""
    slugs = TOOL_FOR.get(ebook_id)
    if not slugs or day.toordinal() % 2:
        return None
    return slugs[(day.toordinal() // 2) % len(slugs)]


def tool_info(slug):
    t = TOOLS[slug]
    return {"slug": slug, "name": t["name"], "card": t["card"]}


def caption_line(ebook_id, day):
    """Co drugi post o oszczędzaniu/budżecie dostaje zdanie o darmowym narzędziu (link w bio prowadzi na stronę główną z narzędziami)."""
    slug = tool_pick(ebook_id, day)
    if not slug:
        return ""
    return {"plan-oszczedzania": "\n\n🧮 Darmowy generator planu oszczędzania (też wyzwanie 52 tygodni na Twoją kwotę): link w bio → Narzędzia.",
            "poduszka-finansowa": "\n\n🧮 Policz swoją poduszkę finansową w darmowym kalkulatorze: link w bio → Narzędzia.",
            "plan-splaty-dlugow": "\n\n🧮 Darmowy plan spłaty długów – zobacz datę, kiedy będziesz wolny/wolna od długów: link w bio → Narzędzia.",
            "ile-godzin-pracy": "\n\n🧮 Ile godzin pracy kosztuje to, co chcesz kupić? Policz w darmowym kalkulatorze: link w bio → Narzędzia.",
            "obiady-na-tydzien": "\n\n🍲 Darmowy planer obiadów na tydzień z listą zakupów według działów sklepu: link w bio → Narzędzia.",
            "pytania-na-rozmowie-kwalifikacyjnej": "\n\n🎤 Wklej ogłoszenie i zobacz pytania, które najpewniej padną na rozmowie – darmowe narzędzie: link w bio → Narzędzia."}[slug]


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
