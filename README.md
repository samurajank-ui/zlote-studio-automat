# Złote Studio – automat do Instagrama i Pinteresta

Codziennie o godzinie z planu (na start pn–pt 11:30, sob–ndz 10:30 czasu polskiego) GitHub sam:

1. pobiera statystyki i według planu na 7 dni (`data/plan.json`) wybiera ebook, format i godzinę,
2. pisze hasło, opis i hashtagi przez Gemini (bez klucza używa gotowych porad z `data/ebooks.json`),
3. robi grafiki, karuzelę albo Reelsa z okładki ebooka oraz pin 1000×1500,
4. publikuje pliki na GitHub Pages; podgląd wszystkich postów: `https://zlotestudio.pl/podglad/`,
5. jeśli zmienna `AUTO_PUBLISH` = `true`, publikuje na Instagramie i Facebooku,
6. tworzy stałą stronę posta (`docs/p/<data>/`) i kanały RSS, z których Pinterest sam robi piny.

## Ustawienia (Settings repozytorium)

| Gdzie | Nazwa | Wartość |
| --- | --- | --- |
| Pages → Source | — | **GitHub Actions** |
| Secrets and variables → Actions → Secrets | `GEMINI_API_KEY` | klucz z aistudio.google.com |
| Secrets | `META_TOKEN` | token użytkownika systemowego z portfolio Meta (nie wygasa): instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement, pages_manage_posts |
| Variables | `FB_PAGE_ID` | ID strony na Facebooku (Instagram musi być połączony z tą stroną) |
| Variables | `IG_USER_ID` | opcjonalnie, ID konta Instagram (wykrywane automatycznie ze strony) |
| Secrets | `PINTEREST_TOKEN` | token z developers.pinterest.com (opcjonalnie) |
| Variables | `AUTO_PUBLISH` | `true`, gdy podgląd Ci się podoba |
| Secrets | `MAILERLITE_KEY` | klucz API z MailerLite → Integrations → API (opcjonalnie; liczenie zapisów i szkice newslettera) |
| Variables | `MAILER_FROM` | opcjonalnie: adres nadawcy zweryfikowany w MailerLite (bez niego newsletter czeka do skopiowania) |
| Variables | `MAILER_AUTOSEND` | opcjonalnie `1` = newsletter wysyła się sam; domyślnie tylko szkic |
| Variables | `PINTEREST_BOARDS` | np. `{"budzet":"ID","cv":"ID","nauka":"ID","bieganie":"ID","stewardessa":"ID"}` |

## Ręczne uruchomienie

Actions → **Codzienny post** → **Run workflow** (można wymusić format: `post`, `carousel`, `reel`, `offer`).

## Zmiana treści

Porady, ceny i linki są w `data/ebooks.json`. Nowy ebook = nowy wpis + okładka w `assets/covers/`.

## Reelsy: muzyka i lektor

- Muzyka: pliki z `assets/music/` (rotacja). Można dodać własne MP3, np. z Pixabay Music albo YouTube Audio Library (sprawdź licencję). Obecne utwory wygenerował `tools/make_music.py`.
- Lektor czyta hak, 3 punkty i zaproszenie do sklepu. Najpierw Gemini TTS (ten sam klucz), a gdy limit się skończy, Piper (głos `pl_PL-gosia-medium`).
- Zmienne (Variables): `GEMINI_VOICE` (np. `Kore`, `Puck`), `VOICE_ENGINE` = `auto` / `gemini` / `piper` / `off`.

## Unikalność postów

- Tematy: AI czyta kolejne fragmenty ebooka (zaszyfrowane w `data/books/*.enc`, klucz w sekrecie `BOOKS_KEY`) i wybiera temat, którego jeszcze nie było (historia w `data/state.json`).
- Wygląd: 4 układy × 4 schematy kolorów × 4 tła × 4 ujęcia okładki = 256 kombinacji; ten sam ebook nie dostaje powtórki, dopóki nie wykorzysta ~200 z nich.

## Pinterest (RSS)

- Witryna `samurajank-ui.github.io` jest potwierdzona na Pintereście (tag w repozytorium `samurajank-ui.github.io`).
- Ustawienia Pinteresta → Utwórz piny zbiorczo → Automatyczne publikowanie: kanały `https://zlotestudio.pl/rss-<ebook>.xml` (budzet, cv, nauka, bieganie, stewardessa), każdy na swojej tablicy.
- Pinterest sprawdza kanały mniej więcej raz dziennie; pin prowadzi do strony posta z przyciskiem „Kup poradnik”.

## Raport i samouczący się plan

- Strona: `https://zlotestudio.pl/raport/` (odświeżana codziennie przed postem).
- Wynik posta = zasięg + 10 × (zapisania + udostępnienia) + 5 × komentarze + 2 × polubienia, porównany z przeciętnym postem z tych samych ~3 tygodni.
- Plan na 7 dni: każdy ebook co najmniej raz, 2 dodatkowe dni dla najlepszych; każdy format co najmniej raz, oferta raz, 3 dodatkowe dni dla najlepszych formatów; godzina najlepsza z dotychczasowych, raz w tygodniu test innej godziny (9:30, 11:30, 13:30, 15:30; w weekend 9:30, 10:30, 12:30).
- Historia opublikowanych postów: `data/posts.json`, liczby konta: `data/account.json`.
- Uprawnienia tokenu Meta potrzebne do pełnych statystyk: `instagram_manage_insights`, `read_insights` i `pages_read_user_content` (oprócz dotychczasowych). Bez nich plan uczy się tylko z polubień i komentarzy.
  Nowy token: business.facebook.com → Ustawienia firmy → Użytkownicy systemowi → wybierz użytkownika → Wygeneruj nowy token → zaznacz wszystkie dotychczasowe uprawnienia oraz te dwa → wklej jako sekret `META_TOKEN`.
- Ręczne uruchomienie (Run workflow) nie podmienia posta, który już dziś poszedł (chyba że ustawisz `FORCE`).

## Widoczność w Google, Bing i na Pintereście (src/seo.py)
- Strony tematyczne: `/praca-i-cv/`, `/budzet-domowy/`, `/skuteczna-nauka/`, `/bieganie-od-zera/`, `/praca-stewardessy/` – zbierają artykuły z tematu (temat bez artykułów ma noindex).
- Każda strona bloga ma menu tematów, okruszki (BreadcrumbList) i „Przeczytaj też” odświeżane przy każdym nowym artykule.
- Do każdego artykułu powstają do 4 dodatkowych pinów (pytania z FAQ), które trafiają do kanałów RSS po 3, 8, 14 i 21 dniach.
- Po każdej publikacji nowe i zmienione adresy z sitemap.xml są zgłaszane do IndexNow (Bing i inne); klucz w `data/indexnow.json` i `docs/<klucz>.txt`.

## Boty Google (src/google_boty.py, wtorki + blog)
- **Rozbudowa artykułów** (src/gsc.py): artykuły na pozycjach 5–30 dostają sekcje i FAQ pod hasła z Search Console.
- **Nowe tematy z Google**: hasła, na które Google nas pokazuje, a nie mamy artykułu → `data/blog_kolejka.json`.
- **Lepsze tytuły**: strona z ≥30 wyświetleniami i klikalnością <2% dostaje nowy tytuł; po 4 tygodniach ocena i ewentualny powrót.
- **Sezon z wyprzedzeniem**: 10–49 dni przed sezonem z `data/na_czasie.json` (pole „fraza”) temat trafia do kolejki bloga.
- **Strażnik indeksowania**: URL Inspection API, wynik w raporcie (zakładka 🔎 Google).

## Agenci jakości i sprzedaży
- **Redaktor postów** (src/content.py `review_post`): ocenia hak i wartość do zapisania; poniżej 7/10 post jest pisany od nowa. Uczy się na najlepszych i najsłabszych hakach (`learn.examples`).
- **Strażnik sklepu i linków** (src/straznik.py): codziennie linki na stronie (offline), strony poradników w sklepie i ceny, link w bio, najważniejsze strony. Wynik w raporcie („Sklep i linki”).
- **Recykling hitów** (src/recykling.py): post z wynikiem ≥1,3× sprzed 3–17 tygodni wraca w weekend w innej formie i z nowym hakiem (najwyżej raz w tygodniu).

## Magnes ruchu (src/magnes.py, codziennie)

Bot, który napędza górę lejka: codziennie 3 świeże piny prowadzące do darmowych checklist, kalkulatorów,
artykułów (starszych niż 25 dni) i stron „zajrzyj do środka”.
- wybór celów: najpierw darmowe rzeczy (zapis na maila), poradniki główne, strony dawno nie pinowane i te, z których
  Pinterest dał już wejścia; ta sama strona najwyżej raz na 5 dni, każdego dnia 3 różne poradniki,
- hasło z prawdziwych podpowiedzi wyszukiwarki – każde słowo hasła musi występować na stronie docelowej,
- tekst pina pisze AI wyłącznie z treści strony (bez wymyślonych liczb), bez AI – szablon,
- grafika w wyglądzie, którego poradnik jeszcze nie miał; link z utm_campaign=magnes; grafiki starsze niż 60 dni są usuwane,
- artykuły i kalkulatory dostają dopasowaną ramkę „🎁 Darmowa checklista”, która przewija do formularza zapisu,
- wyniki: raport → zakładka Pinterest → „🧲 Magnes ruchu”. Dane: data/magnes.json.

## Biuro słów kluczowych (src/biuro.py, codziennie)

Czterech agentów, którzy wybierają hasła dla bloga i Magnesu ruchu i uczą się na wynikach:
1. **Zwiadowca** – codziennie 3 tematy: podpowiedzi wyszukiwarki dla „temat + litera” i „jak/czy/ile… temat” (~22 zapytania na temat,
   ten sam temat najwyżej co 14 dni) + prawdziwe hasła z Search Console. Pamięta popyt (jak wysoko i jak często hasło się pojawia)
   i datę pierwszego pojawienia (nowe = rosnące).
2. **Analityk** – pokrycie hasła treścią poradnika, popyt, intencja (pytanie / narzędzie / zakup / temat), pozycja w Google,
   sezon, czy mamy już artykuł. Odrzuca nazwy banków, kryptowaluty, hazard, leki, lata, „pdf/chomikuj”, markę.
3. **Strateg** – 6 strategii: pytania, luka w Google (poz. 5–20), rosnące, sezon, narzędziowe, pewniaki. W poniedziałki i czwartki
   losuje strategię próbkowaniem Thompsona (skuteczne częściej, słabsze dalej testowane) i wstawia najlepsze hasło do kolejki bloga
   (najwyżej 2 czekające). Magnes ruchu bierze z banku hasła do pinów (pasujące do treści strony i jej rodzaju).
4. **Księgowy** – po 28 dniach ocenia (0–1) każde przydzielone hasło: artykuł – wyświetlenia i kliknięcia w Google, pin – wejścia
   i zapisania z Pinteresta; aktualizuje skuteczność strategii.
Raport: zakładka Google → „🏢 Biuro słów kluczowych”. Dane: data/biuro.json.

**Wpływ biura na resztę automatu** (biuro.signals()):
- codzienny post: AI dostaje 4 najlepsze hasła poradnika – pin_title i opis zaczynają się od hasła, jeśli pasuje do treści;
  użyte hasło trafia do meta posta („biuro”) i do oceny księgowego (wynik posta względem przeciętnego),
- plan postów: poradniki z większym popytem dostają mnożnik 0,85–1,25× (gdy bank ma ≥30 dobrych haseł); wyniki postów ważą więcej,
- blog: w zwykłej rotacji hasła biura mają pierwszeństwo i są oceniane po 28 dniach,
- testy tytułów w Google: pokrewne hasła do opisu; Magnes ruchu: hasła do pinów.

## Warsztat – darmowe materiały do druku (src/warsztat.py, codziennie)

Szczyt lejka: ludzie wpisują w Google i Pinterest „plan … do druku”, „tabela …”, „tracker …” i chcą gotowej rzeczy.
Warsztat robi takie rzeczy dla wszystkich 9 poradników.

- **Research (codziennie):** startowe pomysły + podpowiedzi wyszukiwarki dla 2 poradników dziennie (rotacja tematów i dopisków
  „do druku”, „pdf”, „szablon”…), hasła z Biura (z markerem typu „plan”, „tabela”) i zapytania z Google Search Console.
  Odpada wszystko ryzykowne (banki, krypto, leki, diety) i to, czego nie ma w treści poradnika.
- **Ranking:** popyt × dopasowanie do treści ebooka × luka (poradniki bez darmowych materiałów mają pierwszeństwo) ×
  nauka (próbkowanie Thompsona po formacie i poradniku). Kolejka i odrzucone hasła są w raporcie (zakładka Google).
- **Majster (pon. i czw., 1 materiał):** AI pisze treść wyłącznie na podstawie fragmentów poradnika, kontroler ocenia (min. 7/10),
  słabe idzie do poprawki, a jeśli dalej słabe – odpada. Powstaje: PDF (plan, tabela, lista, tracker 31 dni, karta pracy),
  podgląd, strona `/do-druku/<slug>/` (FAQ, dane strukturalne, link do poradnika, przy bieganiu uwaga o lekarzu) i 2 piny
  (drugi po 10 dniach). Bez `GEMINI_API_KEY` Warsztat tylko zbiera hasła.
- **Księgowy (po 28 dniach):** wyświetlenia i kliknięcia w Google + wejścia z Pinteresta → uczy, które formaty i tematy działają;
  hasła od Biura wracają do Biura jako wynik (cel „materiały do druku”).
- **Wpływ na resztę:** piny w RSS, Magnes daje starszym materiałom kolejne piny, Linkownik linkuje do nich z artykułów,
  mapa strony, sekcja „Darmowe do druku” na stronie głównej, newsletter w piątki, Nadzorca pilnuje, czy coś powstaje.
- Ręcznie: `python src/main.py warsztat` (z `FORCE_DRUK=1` robi materiał od razu).

## Wydawca – propozycja nowego poradnika (src/wydawca.py, co 2 tygodnie)
Osobny workflow `.github/workflows/wydawca.yml` (codziennie 09:17 UTC; działa, gdy od ostatniej propozycji minęło 14 dni lub jest niedokończony szkic,
albo ręcznie: Actions → Wydawca → Run workflow → „Zrób propozycję teraz”).
1. **Research** – tylko „rodzeństwo” obecnych poradników (ten sam czytelnik, naturalne polecenie razem z obecnym; bliskość
   oceniana 1–10, poniżej 6 odrzucane). Pomysły z bazy tematów (każdy z poradnikiem-rodzicem), z modelu i z sygnałów innych botów
   (`signals()`): zaangażowanie postów z planu, wyświetlenia w Search Console, piny z Pinteresta, wyniki darmowych druków
   z Warsztatu, popyt i wyniki haseł z Biura, hasła wokół poradników, których żaden nie pokrywa (Biuro, Warsztat, GSC).
   Siła poradnika-rodzica (0,85–1,2) wzmacnia temat, który uzupełnia to, co już ciągnie ruch. Popyt z podpowiedzi wyszukiwarki
   (liczba i intencja „plan / lista / pdf”). Odrzuca tematy ryzykowne (zdrowie, prawo, podatki, inwestycje, kredyty, lokaty)
   i zbyt podobne do istniejących poradników lub ostatnich propozycji.
2. **Analityk** – ocena: czy zapłacą, dopasowanie do marki, ponadczasowość, nasycenie; wynik mnożony przez to, jak sprzedają się
   kategorie (statystyki z planu). **Cena** z cennika marki (29/35/39/45 zł).
3. **Redaktor, autor, korektor** – plan 13–16 rozdziałów (z sytuacjami z życia i narzędziem w każdym rozdziale), sprawdzany
   przez drugiego „wydawcę”. Autor dostaje wzorzec poziomu: fragmenty ręcznie dopracowanych poradników (rozmowa, gotowanie –
   odszyfrowane w pamięci sekretem `BOOKS_KEY`) i skrót poprzednich rozdziałów. Korektor ocenia każdy rozdział (prawdziwość
   i bezpieczeństwo porad, wartość, spójność, język, znaczniki); poniżej 8/10 – do 2 poprawek. Na koniec redakcja całej książki
   w 2 przebiegach (bezpieczeństwo/sprzeczności oraz odwołania/powtórzenia/język) i filtr zakazanych treści.
   Darmowy dzienny limit modelu nie wystarcza na cały poradnik naraz: Wydawca pisze najwyżej 4 rozdziały dziennie
   (`WYDAWCA_ROZDZIALY`), szkic (plan + gotowe rozdziały) trzyma zaszyfrowany w `data/books/propozycje/_szkic.enc`
   i dokańcza go w kolejne dni. Postęp widać w raporcie i w Ekosystemie.
4. **Skład** – `src/sklad.py` + `src/sklad_pdf.js` (Playwright): PDF A5 ze spisem treści, okładka PNG, karta propozycji (A4).
5. **Dostawa** – PDF-y zabezpieczone hasłem z sekretu `EBOOK_HASLO` (bez sekretu PDF-y nie powstają – repo jest publiczne),
   paczka „propozycja-ebooka” w Artifacts na 90 dni, powiadomienie jako zgłoszenie (Issue). Tekst źródłowy zapisywany tylko
   zaszyfrowany w `data/books/propozycje/` (klucz `public.pem`). Stan: `data/wydawca.json`, sekcja w raporcie i robot w Ekosystemie.
Sekrety: `GEMINI_API_KEY`, `EBOOK_HASLO`, `BOOKS_KEY` (wzorzec), opcjonalnie `GSC_KEY`.

## Mechanik – samonaprawa automatu (src/mechanik.py, co godzinę)
Osobny workflow `.github/workflows/mechanik.yml` (o :41 co godzinę), niezależny od codziennego przebiegu. Czyta przez API GitHuba
wszystkie zadania z ostatnich 26 h i ich logi:
- **nieudane zadania** – rozpoznaje przyczynę (chwilowa / token / błąd w kodzie / brak AI). Chwilowe awarie publikacji strony,
  Wydawcy, testów i przygotowania Katalogowego uruchamia ponownie (raz). **Codziennego posta i odpowiedzi nie powtarza** – same
  ponawiają się co 15/20 minut, powtórka mogłaby opublikować post 2 razy. Po godzinie sprawdza, czy powtórka się udała.
- **ciche awarie** w udanym codziennym przebiegu (kroki z continue-on-error): błąd w kodzie bota, odrzucony token, brak AI.
  Brak AI w codziennych botach → flaga `wydawca_rozdzialy=2` na 7 dni (Wydawca pisze mniej rozdziałów dziennie).
- **zawieszone zadania** (ponad 4 h) – zatrzymuje; **strona** nie odpowiada / nieudana publikacja – ponawia `strona.yml`;
- **uszkodzone `data/*.json`** – przywraca ostatnią poprawną wersję z historii.
- Czego nie może naprawić – jedno zgłoszenie „🔧 Mechanik: potrzebna Twoja pomoc” (etykieta `mechanik`) z instrukcją; zamyka się
  samo po 3 dniach spokoju. Stan w `data/mechanik.json` (zapis tylko przy zmianie), sekcja w raporcie, robot w Ekosystemie,
  Nadzorca pilnuje, czy Mechanik działa. Test bez działań: `MECHANIK_DRY=1 python src/mechanik.py`.
Codzienny przebieg przy zapisie do repozytorium dociąga zmiany i ponawia push (inne zadania też zapisują).

## Katalogowy – nowy poradnik z samego linku (src/katalog.py)
Workflow `.github/workflows/katalog.yml`. Właściciel repozytorium otwiera zgłoszenie z formularza **„Dodaj poradnik do automatu”**
(Issues → New issue), wkleja link `https://zlote-studio-2.ecomfly.store/p/...` i zatwierdza. Zgłoszenia innych osób są ignorowane.
1. Czyta stronę produktu: tytuł, cena (albo z pola „Cena”), opis, okładka. Odrzuca złe linki i duplikaty.
2. Jeśli tytuł pasuje do propozycji Wydawcy, podpina jej treść (zaszyfrowaną, `data/books/<id>.enc`) – posty i blog mogą z niej cytować.
3. Model przygotowuje dane: dla kogo, zawartość, zasady, hashtagi, 5 wskazówek do postów, pin, hasła do Google, kategorię, haczyki,
   scenki do makiet, stronę tematu, hasła do Warsztatu i Wydawcy, darmową checklistę. Filtr zakazanych treści jak w innych botach.
4. Zapis: `data/ebooks.json` (wpis z polem `"auto"`), `data/keywords.json`, `tools/checklists.json`, okładka w `assets/covers/` i `docs/img/`,
   checklista `docs/free/<id>.pdf`, dziennik `data/katalog.json`. Potem `python src/main.py strona` (strony bez nowego artykułu),
   commit i publikacja strony. Wynik bot opisuje w komentarzu do zgłoszenia i je zamyka.
Pozostałe moduły czytają pole `"auto"` przez `katalog.extra()/core()/order()` – poradniki wpisane w kodzie się nie zmieniają.
Kierunek główny: kategorie Pieniądze/Praca (albo wybór w formularzu), maks. 7 poradników głównych. Sekrety: `GEMINI_API_KEY`, `BOOKS_KEY`.

## 3 testy nowych dróg zarobku (src/testy.py – sekcja w raporcie)
- **Empik (EPUB)**: Actions → „EPUB dla Empiku (test 1)” → Run workflow. `tools/epub.py` odszyfrowuje wybrane poradniki (BOOKS_KEY),
  składa EPUB 3, sprawdza epubcheck i oddaje archiwum 7z na hasło EBOOK_HASLO (Artifacts, 3 dni). Treść nie trafia do repozytorium.
- **Pakiet „Domowe finanse”** (zamiast osobnych arkuszy): zgłoszenie „📦 Podłącz pakiet” (workflow `arkusz.yml`, `src/arkusze.py`)
  wpisuje link z EcomFly do `data/arkusze.json`.
- **Angielskie printables**: `node tools/en_printables.js` robi PDF-y i piny w `docs/en/<slug>/`; `src/english.py` (w przebudowie strony)
  robi strony /en/ i kanał `docs/rss-en.xml` (piny po 1 co 2 dni). Tablica po angielsku w Pintereście czyta ten kanał.

## Pakiet „Domowe finanse” (src/pakiet.py)
3 poradniki (budżet, oszczędzanie, gotowanie) w jednym PDF + „Zacznij tutaj” za 69 zł (osobno 119 zł). Dane: wpis z `"bundle": true` w `data/arkusze.json`.
Po podłączeniu linku (zgłoszenie „📦 Podłącz pakiet”) powstaje strona /pakiet-domowe-finanse/, ramki „Taniej w pakiecie”
na stronie głównej, na stronach 3 poradników i na kalkulatorach, a w rss.xml 2 piny (co 7 dni). Grafiki: `node tools/pakiet_grafiki.js`.
Pakiet jest też w: artykułach bloga z tematów budżet/oszczędzanie/gotowanie (ramka między znacznikami `<!--pakiet-->`, `inject_articles`),
postach IG/FB (linijka o pakiecie w każdym poście „oferta” i co 4. dzień; w nieparzyste tygodnie link posta „oferta” prowadzi na stronę pakietu),
newsletterze (gdy poradnik jest w pakiecie lub co 3. tydzień), 5. mailu powitalnym (MailerLite – wkleja się ręcznie) i w llms.txt.

## Darmowe narzędzia (src/narzedzia.py → docs/narzedzia/)
Sześć narzędzi liczonych w przeglądarce (bez logowania i bez wysyłania danych), każde z FAQ, danymi dla Google, pinami i ramką w artykułach:
- finanse (`narzedzia.js`): plan oszczędzania / wyzwanie 52 tygodni, poduszka finansowa, plan spłaty długów, ile godzin pracy;
- `planery.js`: **planer tanich obiadów na tydzień** (`/narzedzia/obiady-na-tydzien/`, poradnik gotowanie) – 29 dań na 4 porcje,
  gotowanie co drugi dzień tylko daniami, które znoszą odgrzewanie, limity zup i mięsa, wykluczenia, lista zakupów według działów sklepu
  z zaokrągleniem i opakowaniami, „mam w domu”, własne ceny i budżet (planer nie zgaduje cen), druk, link do planu;
  **przygotowanie do rozmowy** (`/narzedzia/pytania-na-rozmowie-kwalifikacyjnej/`, poradnik rozmowa) – pytania wg etapów rozmowy
  dobrane do stanowiska i wymagań wykrytych w ogłoszeniu, bank 6 historii STAR z podpowiedziami, „opowiedz o sobie” z licznikiem
  czasu (60–90 s), tryb ćwiczeń z zegarem, ściąga do druku; notatki tylko w localStorage.
- Testy: `node tools/test_narzedzia.js`, `node tools/test_planery.js` (wszystkie kombinacje ustawień planera, ok. 0,5 mln sprawdzeń;
  oba w workflow „Testy narzędzi”) oraz test przeglądarkowy jak użytkownik na telefonie i komputerze: `tools/test_planery_e2e.js`
  (instrukcja na górze pliku).

## Raport: zakładka „🤖 Ekosystem” (src/ekosystem.py)

Pierwsza zakładka raportu: animowane biuro – każdy robot to prawdziwy bot automatu, w 6 działach (Studio Social, Biuro słów
kluczowych, Google i Blog, Pinterest, Sala raportów, Lejek i sklep). Roboty pracują przy biurkach, noszą sobie dane
(hasła, szkice, wyniki) według prawdziwego przepływu w automacie i spotykają się przy stole narad. Lampka na antenie = stan
(zielona działa, żółta do sprawdzenia, czerwona problem, szara czeka na dane). Kliknięcie robota pokazuje, co robi i jego liczby.
Pod spodem karty działów i dziennik dnia. Wszystkie liczby są czytane z data/ i docs/.

## Opiekunowie jakości (codziennie, same się pilnują)

- **Nadzorca** (`src/nadzorca.py`, krok raportu): sprawdza wszystkie boty – posty, teksty AI, blog, kolejkę, biuro, magnes,
  RSS, statystyki, Google, strażnika, maile i rozmiar strony. Proste awarie naprawia sam: wymusza artykuł, gdy blog stoi
  6+ dni, usuwa przeterminowane tematy z kolejki, pauzuje biuro po 3 pustych dniach, skraca trzymanie grafik, gdy strona
  rośnie. Flagi trzyma w `data/nadzorca.json` (wygasają same).
  **Umowy:** pilnuje, jak często co ma się dziać, i sam naprawia odchylenia – realistyczna makieta najpóźniej co 5 dni,
  każdy rodzaj posta co 8 dni, każdy poradnik co 21 dni (wymusza je na jutro w planie), materiał do druku co 7 dni
  (Warsztat robi go od razu). Wykrywa „odsuwanie w planie” (coś stoi w planie, ale z dnia na dzień przesuwa się dalej)
  i sprawdza ślady pracy kroków (Linkownik, Ninja, Warsztat). Naprawa powtarzana 3× w 14 dni bez skutku = czerwony alarm.
- **Kalibracja redaktora** (`src/kalibracja.py`): od 8 ocenionych postów z wynikami porównuje oceny redaktora (hak,
  wartość, ogólna) z prawdziwymi wynikami. Ocenę, która naprawdę przewiduje wynik, redaktor sprawdza najsurowiej, a
  przykłady pomyłek trafiają do jego instrukcji (`data/redaktor.json`).
- **Linkownik** (`src/linkownik.py`, po blogu): do 3 linków w zwykłym tekście artykułu (do innych artykułów,
  kalkulatorów i stron tematycznych) i ramka „Przeczytaj też” na kalkulatorach. Przy każdym przebiegu odświeża swoje linki
  (`class="ll"`), więc nowe artykuły od razu dostają linki ze starszych. `python src/main.py linki`.
- **Odświeżacz** (`src/odswiezacz.py`, czwartki): 1 artykuł tygodniowo – spadek w Google (archiwizuje cotygodniowe
  pozycje), nieaktualny rok w tytule albo 120+ dni bez zmian. Nowy wstęp, „W skrócie”, poprawki zdań, ewentualnie nowa
  sekcja; data aktualizacji idzie w górę. `python src/main.py odswiez` wymusza.
- **Listonosz – opiekun maili** (`src/mailer.py`, krok raportu): z kluczem `MAILERLITE_KEY` liczy subskrybentów i
  skuteczność formularza (wyświetlenia → zapisy) – trafia to do lejka, Ekosystemu i Nadzorcy. W piątek przygotowuje
  newsletter (nowe/odświeżone artykuły, porada tygodnia, kalkulator, poradnik z ceną – linki z `utm_source=newsletter`):
  podgląd na `/maile/tydzien-RRRR-TT/`, a z `MAILER_FROM` także szkic kampanii w MailerLite (wysyłka sama tylko z
  `MAILER_AUTOSEND=1`). Sekwencja powitalna 5 maili z instrukcją ustawienia: `/maile/powitanie/` (strony robocze,
  `noindex`, zablokowane w robots.txt). Uwaga: formularz jest jeden na wielu stronach, więc MailerLite nie mówi, z której
  strony przyszedł zapis.
- **Ninja szybkości** (`src/szybkosc.py`, na końcu kroku bloga): każdy obrazek JPG/PNG na stronach dostaje lżejszą wersję
  WebP w `<picture>` (oryginał zostaje dla Pinteresta i starych przeglądarek), pierwszy obrazek ładuje się priorytetowo,
  reszta przy przewijaniu. Układ stron się nie zmienia (`picture{display:contents}`). `python src/main.py szybkosc`.
