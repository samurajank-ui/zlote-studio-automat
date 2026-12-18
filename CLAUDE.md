# Notatki dla Claude – projekt Złote Studio

Ten plik czyta Claude na starcie każdej nowej rozmowy. Zawiera ustalenia z wcześniejszych rozmów z właścicielką projektu.
Szczegóły techniczne każdego bota są w README.md – przeczytaj go, zanim cokolwiek zmienisz.

## Kim jest właścicielka i jak z nią rozmawiać
- Pisze po polsku, nie jest programistką. Odpowiadaj **po polsku, prosto, krok po kroku**, bez żargonu.
- Projekt prowadzi sama; Claude jest „mechanikiem” automatu: buduje, naprawia, sprawdza wyniki.
- Pisz szczerze, także o słabych wynikach i szansach – bez upiększania.

## Czym jest projekt
- Sklep z poradnikami PDF: https://zlote-studio-2.ecomfly.store/ (EcomFly), strona: https://zlotestudio.pl (GitHub Pages z katalogu `docs/`).
- 7 poradników (`data/ebooks.json`): budzet 39 zł, cv 39 zł, nauka 29 zł, bieganie 29 zł, stewardessa 39 zł, oszczedzanie 45 zł, przemysliwanie 39 zł.
- Kontakt publiczny: zlotestudio52@gmail.com (innych adresów nie używaj i nie publikuj).
- Automat: `.github/workflows/codziennie.yml` (job „post” raz dziennie o godzinie z planu) – 25 botów w `src/`.
  Kolejność: learn (statystyki, zasięgi, strażnik, maile, nadzorca, kalibracja, plan, raport) → generate (post) → lead →
  gsc (wtorki) → Biuro → Warsztat → Magnes → blog (artykuł, odświeżacz, strona główna, linkownik, ninja) → commit → deploy.
- Raport z animowanym biurem robotów: https://zlotestudio.pl/raport/ (zakładka 🤖 Ekosystem, `src/ekosystem.py`).

## Boty (szczegóły w README.md)
- Mózg: Zwiadowca, Analityk, Strateg, Księgowy (`biuro.py`), Planista (`learn.plan`).
- Social (IG/FB): Twórca, Redaktor (+ kalibracja), Publikator, Recykling. 2× w tygodniu (wt/sob) post „oferta” =
  realistyczna makieta AI z Cloudflare (`makieta.py`, zawsze z dopiskiem `makieta.AI_NOTE`).
- Pinterest: Pinownik (RSS z `pages.feeds`), Magnes ruchu (`magnes.py`).
- Google: Autor bloga, Google podpowiada, Tester tytułów, Strażnik indeksowania (`google_boty.py`), Odświeżacz,
  Ninja szybkości (`szybkosc.py`), Warsztat – darmowe PDF do druku (`warsztat.py`, pon./czw., `docs/do-druku/`).
- Lejek: Opiekun checklist (`leadpost.py`), Linkownik, Listonosz (`mailer.py`, MailerLite), Strażnik sklepu.
- Kontrola: Zbieracz statystyk, Reporter, Nadzorca (`nadzorca.py` – „umowy” i samonaprawa przez flagi w `data/nadzorca.json`).

## Zasady, których zawsze się trzymasz
- **Klucze i tokeny tylko w GitHub Secrets** (META_TOKEN, GEMINI_API_KEY, BOOKS_KEY, GSC_KEY, CF_API_TOKEN, CF_ACCOUNT_ID,
  PINTEREST_TOKEN, MAILERLITE_KEY). Nigdy nie proś o nie w czacie; przypominaj, by ich tam nie wklejać. Nie proś o hasła.
- Repozytorium jest **publiczne**: żadnych danych prywatnych w plikach i commitach. Płatnej treści poradników nie commitujemy
  (`content.book_chunks` czyta ją zaszyfrowaną kluczem BOOKS_KEY). Materiały darmowe są skrótem, nie kopią rozdziałów.
- Bez automatyzacji łamiącej regulaminy: żadnego auto-follow/like, masowych DM, spamu, botów do komentarzy/forów,
  kupowania linków ani sztucznego ruchu. Nie scrapujemy wyników wyszukiwania Google.
- Żadnych zmyślonych opinii, statystyk ani faktów spoza poradników. Grafiki AI zawsze z dopiskiem, że to AI.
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

## Stan wyników i ocena (18.12.2026)
- Ruch prawie zerowy: IG zasięg ~29, 46 obserwujących, 0 kliknięć w link; Google 31 wyświetleń, 5 kliknięć; ~32 piny; sprzedaży brak.
- Szczera ocena: silnik gotowy, brakuje ruchu. Najbardziej realna droga: Pinterest + Google (PDF-y, kalkulatory, artykuły).
  Polecone kroki ludzkie: mały test reklamy (50–100 zł), pierwsze prawdziwe opinie znajomych, czasem osobisty post,
  sprawdzenie zakupu w sklepie jako klient.
- Przy kolejnej rozmowie warto zacząć od raportu (Nadzorca, wyniki makiet, Warsztat, dane z Google) i porównać z tym stanem.
