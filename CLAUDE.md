# Notatki dla Claude – projekt Złote Studio

Ten plik czyta Claude na starcie każdej nowej rozmowy. Zawiera ustalenia z wcześniejszych rozmów z właścicielką projektu.
Szczegóły techniczne każdego bota są w README.md – przeczytaj go, zanim cokolwiek zmienisz.

## Kim jest właścicielka i jak z nią rozmawiać
- Pisze po polsku, nie jest programistką. Odpowiadaj **po polsku, prosto, krok po kroku**, bez żargonu.
- Projekt prowadzi sama; Claude jest „mechanikiem” automatu: buduje, naprawia, sprawdza wyniki.
- Pisz szczerze, także o słabych wynikach i szansach – bez upiększania.

## Czym jest projekt
- Sklep z poradnikami PDF: https://zlote-studio-2.ecomfly.store/ (EcomFly), strona: https://zlotestudio.pl (GitHub Pages z katalogu `docs/`).
- 9 poradników (`data/ebooks.json`): budzet 39 zł, cv 39 zł, nauka 29 zł, bieganie 29 zł, stewardessa 39 zł, oszczedzanie 45 zł, przemysliwanie 39 zł,
  rozmowa 39 zł (Rozmowa kwalifikacyjna, po której dzwonią) i gotowanie 35 zł (Tanie gotowanie na cały tydzień) – dwa ostatnie dodane 18.12.2026.
  Kierunek główny (CORE w learn/blog/magnes): oszczedzanie, budzet, gotowanie, cv, rozmowa, stewardessa – po 1 poście tygodniowo,
  plus 1 post tygodniowo dla pobocznych (nauka, bieganie, przemysliwanie). Właścicielka planuje teraz 2–3 miesiące obserwacji bez nowych poradników.
  Źródła treści nowych poradników (płatne) NIE są w repo – tylko zaszyfrowane `data/books/<id>.enc` + `.key` (klucz publiczny `public.pem`).
- Kontakt publiczny: zlotestudio52@gmail.com (innych adresów nie używaj i nie publikuj).
- Automat: `.github/workflows/codziennie.yml` (job „post” raz dziennie o godzinie z planu) – 25 botów w `src/`.
  Kolejność: learn (statystyki, zasięgi, strażnik, maile, nadzorca, kalibracja, plan, raport) → generate (post) → lead →
  gsc (wtorki) → Biuro → Warsztat → Magnes → blog (artykuł, odświeżacz, strona główna, linkownik, ninja) → commit → deploy.
  Gdy rano artykuł przepadnie (Gemini przeciążone), `blog-nadrob.yml` ponawia go o 12:23 i 16:23 UTC (`blog.missing_today`, bez publikacji na IG/FB).
- Raport z animowanym biurem robotów: https://zlotestudio.pl/raport/ (zakładka 🤖 Ekosystem, `src/ekosystem.py`).

## Boty (szczegóły w README.md)
- Mózg: Zwiadowca, Analityk, Strateg, Księgowy (`biuro.py`), Planista (`learn.plan`).
- Social (IG/FB): Twórca, Redaktor (+ kalibracja), Publikator, Recykling. 2× w tygodniu (wt/sob) post „oferta” =
  realistyczna makieta AI z Cloudflare (`makieta.py`, oznaczenie hashtagiem `#grafikaAI`).
- Pinterest: Pinownik (RSS z `pages.feeds`), Magnes ruchu (`magnes.py`).
- Google: Autor bloga, Google podpowiada, Tester tytułów, Strażnik indeksowania (`google_boty.py`), Odświeżacz,
  Ninja szybkości (`szybkosc.py`), Warsztat – darmowe PDF do druku (`warsztat.py`, pon./czw., `docs/do-druku/`).
- Lejek: Opiekun checklist (`leadpost.py`), Linkownik, Listonosz (`mailer.py`, MailerLite), Strażnik sklepu.
- Wydawca (`wydawca.py`, osobny workflow `wydawca.yml`, co 2 tygodnie): research tematu, cena, gotowy poradnik PDF + okładka +
  karta propozycji w paczce Artifacts (PDF-y na hasło z sekretu EBOOK_HASLO), powiadomienie jako Issue. Treść pisze model – właścicielka czyta przed sprzedażą.
- Katalogowy (`katalog.py`, workflow `katalog.yml`): właścicielka wkleja link z EcomFly w zgłoszeniu „Dodaj poradnik do automatu”,
  bot sam dodaje poradnik wszędzie (dane w polu `"auto"` w `data/ebooks.json`). Nowych poradników nie trzeba już wpisywać w kod.
- Kontrola: Zbieracz statystyk, Reporter, Nadzorca (`nadzorca.py` – „umowy” i samonaprawa przez flagi w `data/nadzorca.json`),
  Mechanik (`mechanik.py`, workflow `mechanik.yml` co godzinę – ponawia chwilowe awarie, zatrzymuje zawieszone zadania,
  przywraca dane; resztę zgłasza w Issue „🔧 Mechanik”). Codziennego posta NIE ponawia (robi to sam learn.gate).

## Studio Złotka (maskotka w Reelsach, od 19.12.2026)
- Złotek = rysunkowa maskotka (obrazek właścicielki `assets/zlotek/wzor.png`), `src/zlotek.py` + `src/zlotek_baza.py` (klatki ust/oczu).
  Stoi z boku „ekranu” z kartami, lipsync z głosu (Gemini, głos `ZLOTEK_VOICE` domyślnie Puck, podwyższony `ZLOTEK_PITCH` 1.12). Nie naśladujemy Myszki Miki.
  Styl „szlachcic” (Skarbnik Koronny, staropolszczyzna) jest w kodzie (`STYLES`), ale właścicielka 21.12 go odrzuciła – zostaje wesoły „kumpel”. Nie włączać bez jej prośby.
- Włącznik: `data/zlotek.json` "wlaczony" (WŁĄCZONY 20.12.2026 – właścicielka zaakceptowała). Gdy true, `render.reel` robi Reel Złotkiem, przy błędzie zwykły Reel; podpis dostaje #grafikaAI.
- Każdy Reel to odcinek serii (rotacja `ORDER`): „MIT CZY PRAWDA?” (pieczątka MIT!/PRAWDA!), „3 SZYBKIE TRIKI”,
  „ZGADNIJ!”, „BŁĄD, KTÓRY KOSZTUJE”. Hak pisze Twórca z regułą serii (`series_prompt`), kwestie mówione – Scenarzysta Złotka (`script`, tylko fakty z napisów).
  Napisy w dymku (słowo po słowie), pasek postępu, efekty dźwiękowe syntezowane w kodzie, pytanie do komentarzy na końcu filmu i w opisie.
- Złotek też w postach: ostatni slajd karuzeli i obrazek posta (`zlotek.still`, `render._zlotek_still`) z dymkiem i okładką albo darmowym narzędziem.
  Darmowe narzędzie (`narzedzia.tool_pick` – co drugi dzień, gdy poradnik ma narzędzie) Złotek poleca też na końcu Reelsa; to samo zdanie jest w opisie.
- Charakter i styl mówienia: `zlotek.CHARACTER` (kumpel od pieniędzy, „Złotko”, „Każda złotówka się liczy!”, „Zero ściemy”, otwarcia serii),
  w każdym odcinku dowcip/suchar (`HUMOR`), co trzeci odcinek rymowany (`RHYME`, `rhymes_today`), pożegnania `bye`/`SIGNOFFS` („Brzdęk!”), dymki na obrazkach `STILL_LINES`, podpis w opisie „— Złotek 🪙”.
- Raport: pokój „🎬 Studio Złotka” w biurze (roboty Reżyser, Scenarzysta, Lektor, Animator + scena ze Złotkiem, `docs/raport/zlotek.png`)
  i zakładka „🎬 Studio Złotka” (`src/studio.py`: odcinki z wynikami IG, porównanie ze zwykłymi Reelsami, serie, najbliższe odcinki).
  Odcinki rozpoznaje pole "zlotek" w meta.json (od 21.12), starsze – #grafikaAI przy formacie innym niż oferta.
- Próbka: workflow `zlotek.yml` (ręcznie, wybór serii i głosu) → https://zlotestudio.pl/zlotek/ .

## 3 testy nowych dróg zarobku (start 19.12.2026, decyzja ok. 13.02.2027) – sekcja w raporcie (`src/testy.py`)
- Test 1 Empik: workflow `epub.yml` (ręcznie) → `tools/epub.py` składa EPUB 3 (epubcheck) → paczka 7z na hasło EBOOK_HASLO w Artifacts.
- Test 2: zamiast osobnych płatnych arkuszy (właścicielka zrezygnowała 19.12 – trudne na telefonie) sprzedajemy **pakiet „Domowe finanse”**.
  Link z EcomFly podłącza zgłoszenie „📦 Podłącz pakiet” (`arkusz.yml` → `src/arkusze.py` → `data/arkusze.json`).
- Test 3 angielski (bez sklepu): `node tools/en_printables.js` (PDF + piny, raz), `src/english.py` (strony /en/, `docs/rss-en.xml`,
  9 pinów po 1 co 2 dni, `data/en.json`, opcjonalny formularz MailerLite `ml_form`). Pomiar: statystyki Pinteresta.
- Kierunek główny od 19.12.2026: „pieniądze w domu” (budżet, oszczędzanie, gotowanie) + drabinka: darmowe narzędzia → arkusze → poradniki →
  **pakiet „Domowe finanse” 69 zł** = jeden PDF (172 s.: okładka, spis, „Zacznij tutaj” 4 s., budżet, rok oszczędzania, gotowanie; osobno 119 zł).
  PDF złożony poza repo (płatna treść). `src/pakiet.py`: strona /pakiet-domowe-finanse/,
  ramki (strona główna, poradniki z pakietu, kalkulatory, artykuły bloga), linijka i link w postach IG/FB, newsletter, 5. mail powitalny, llms.txt, 2 piny – wszystko dopiero, gdy wpis "pakiet" w `data/arkusze.json` ma url
  (zgłoszenie „📦 Podłącz pakiet”). Grafiki: `node tools/pakiet_grafiki.js`. Nowych poradników w tematach pobocznych nie dokładamy.
- Po teście: wpisać prawdziwe liczby do `tools/symulacja_sciezek.py` i przeliczyć.

## Zasady, których zawsze się trzymasz
- **Klucze i tokeny tylko w GitHub Secrets** (META_TOKEN, GEMINI_API_KEY, BOOKS_KEY, GSC_KEY, CF_API_TOKEN, CF_ACCOUNT_ID,
  PINTEREST_TOKEN, MAILERLITE_KEY, EBOOK_HASLO). Nigdy nie proś o nie w czacie; przypominaj, by ich tam nie wklejać. Nie proś o hasła.
- Repozytorium jest **publiczne**: żadnych danych prywatnych w plikach i commitach. Płatnej treści poradników nie commitujemy
  (`content.book_chunks` czyta ją zaszyfrowaną kluczem BOOKS_KEY). Materiały darmowe są skrótem, nie kopią rozdziałów.
- Bez automatyzacji łamiącej regulaminy: żadnego auto-follow/like, masowych DM, spamu, botów do komentarzy/forów,
  kupowania linków ani sztucznego ruchu. Nie scrapujemy wyników wyszukiwania Google.
- Żadnych zmyślonych opinii, statystyk ani faktów spoza poradników. Zdjęcia AI (makiety) oznaczamy krótko hashtagiem `#grafikaAI`
  (właścicielka nie chce osobnego zdania pod postem; całkiem bez oznaczenia – ryzyko z unijnym AI Act, więc zostaje hashtag).
- Linki w postach (Facebook, Pinterest) prowadzą na zlotestudio.pl (`main.site_link` – strona poradnika), nie do EcomFly.
- Finanse wyłącznie edukacyjnie: bez nazw banków i produktów, bez porad prawnych i podatkowych. Bieganie: bez obietnic
  zdrowotnych, z uwagą „skonsultuj się z lekarzem”.
- Nie dodawaj zmiennej PINTEREST_BOARDS.
- Git: przed pushem zawsze `git pull --rebase` (bot commituje codziennie). Żadnych destrukcyjnych komend na repo.
  Nie wpisuj nazw modeli AI w commity.
- Zmiany testuj na kopii repo (bez sieci do zlotestudio.pl/ecomfly – sandbox ich nie widzi), stan uruchomień sprawdzaj przez
  `gh api repos/samurajank-ui/zlote-studio-automat/actions/runs?per_page=5`.

## Na co czeka właścicielka (stan na 18.12.2026)
- Utworzyć sekret **MAILERLITE_KEY** (bez niego newsletter i liczenie zapisów nie działają).
  W `tools/maile-seria.html` jest starsza seria 8 maili – jeśli jest już w MailerLite, nie dublować 5 nowych powitalnych.
- Potwierdzić, że EcomFly wysyła PDF od razu po zakupie (tak mówi FAQ na stronie głównej).
- Odłożone na później na jej prośbę: 3 darmowe narzędzia dla CV, biegania i nauki.
  (18.12.2026 dodane: planer tanich obiadów + przygotowanie do rozmowy – `docs/narzedzia/planery.js`, testy `tools/test_planery*.js`.)
- Utworzyć sekret **EBOOK_HASLO** (hasło do PDF-ów od Wydawcy).
- Przed przerwą: odnowić META_TOKEN (wygasa po ok. 60 dniach).

## Stan wyników i ocena (18.12.2026)
- Ruch prawie zerowy: IG zasięg ~29, 46 obserwujących, 0 kliknięć w link; Google 31 wyświetleń, 5 kliknięć; ~32 piny; sprzedaży brak.
- Szczera ocena: silnik gotowy, brakuje ruchu. Najbardziej realna droga: Pinterest + Google (PDF-y, kalkulatory, artykuły).
  Polecone kroki ludzkie: mały test reklamy (50–100 zł), pierwsze prawdziwe opinie znajomych, czasem osobisty post,
  sprawdzenie zakupu w sklepie jako klient.
- Przy kolejnej rozmowie warto zacząć od raportu (Nadzorca, wyniki makiet, Warsztat, dane z Google) i porównać z tym stanem.
