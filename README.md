# Złote Studio – automat do Instagrama i Pinteresta

Codziennie ok. 18:00 (zimą) GitHub sam:

1. wybiera ebook (rotacja 5 tytułów) i format według dnia tygodnia: pon. karuzela, wt. Reels, śr. post, czw. Reels, pt. oferta, sob. karuzela, niedz. Reels,
2. pisze hasło, opis i hashtagi przez Gemini (bez klucza używa gotowych porad z `data/ebooks.json`),
3. robi grafiki, karuzelę albo Reelsa z okładki ebooka oraz pin 1000×1500,
4. publikuje pliki na GitHub Pages; podgląd wszystkich postów: `https://<użytkownik>.github.io/zlote-studio-automat/`,
5. jeśli zmienna `AUTO_PUBLISH` = `true`, publikuje na Instagramie i Pintereście.

## Ustawienia (Settings repozytorium)

| Gdzie | Nazwa | Wartość |
| --- | --- | --- |
| Pages → Source | — | **GitHub Actions** |
| Secrets and variables → Actions → Secrets | `GEMINI_API_KEY` | klucz z aistudio.google.com |
| Secrets | `IG_ACCESS_TOKEN` | token z aplikacji Meta (Instagram API with Instagram Login) |
| Secrets | `FB_PAGE_TOKEN` | token strony na Facebooku (Graph API Explorer, uprawnienia pages_manage_posts, pages_read_engagement) |
| Variables | `FB_PAGE_ID` | ID strony na Facebooku |
| Secrets | `PINTEREST_TOKEN` | token z developers.pinterest.com (opcjonalnie) |
| Secrets | `GH_PAT` | token GitHub z uprawnieniem do sekretów, żeby token Instagrama odświeżał się sam (opcjonalnie) |
| Variables | `AUTO_PUBLISH` | `true`, gdy podgląd Ci się podoba |
| Variables | `PINTEREST_BOARDS` | np. `{"budzet":"ID","cv":"ID","nauka":"ID","bieganie":"ID","stewardessa":"ID"}` |

## Ręczne uruchomienie

Actions → **Codzienny post** → **Run workflow** (można wymusić format: `post`, `carousel`, `reel`, `offer`).

## Zmiana treści

Porady, ceny i linki są w `data/ebooks.json`. Nowy ebook = nowy wpis + okładka w `assets/covers/`.
