"""Symulacja ścieżek rozwoju Złotego Studia (Monte Carlo, 6 miesięcy).

To NIE jest prognoza – to porównanie ścieżek na tych samych, jawnych założeniach. Każde założenie to przedział
(minimum, najbardziej prawdopodobne, maksimum) z researchu rynku albo z naszych danych (ruch ~0, 44 obserwujących,
31 wyświetleń w Google, 0 sprzedaży, lista mailowa ~0). Wynik pokazuje, która ścieżka wygrywa w większości scenariuszy
i od czego to zależy. Gdy będą prawdziwe dane z testów, podmieniamy przedziały i liczymy jeszcze raz.

Uruchomienie: python3 tools/symulacja_sciezek.py
"""
import random
import statistics

N = 10000
MONTHS = 6
random.seed(2026)


def tri(lo, mode, hi):
    return random.triangular(lo, hi, mode)


def poisson(lam):
    """Losowa liczba sprzedaży przy średniej `lam` – przy małych liczbach często wychodzi 0, jak w życiu."""
    if lam <= 0:
        return 0
    if lam > 50:
        return max(0, round(random.gauss(lam, lam ** 0.5)))
    import math
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= random.random()
        if p <= L:
            return k
        k += 1


def flop(p):
    """Z prawdopodobieństwem p kanał „nie zaskakuje” (konto bez zasięgu, tytuł odrzucony, brak ruchu) –
    wtedy popyt to tylko ułamek założonego."""
    return tri(0, 0.05, 0.2) if random.random() < p else 1.0


def ramp(m, months_to_full):
    """Rozkręcanie się kanału: w 1. miesiącu mało, pełna moc po `months_to_full` miesiącach."""
    return min(1.0, (m + 1) / months_to_full)


# ---------------------------------------------------------------- ścieżki
# Każda funkcja zwraca (przychód netto w zł po 6 mies., godziny Twojej pracy, koszt startu w zł, sprzedaże)

def empik():
    """Nasze 9 poradników w Empik Selfpublishing (Empik.com + Empik Go). Autor ~50% ceny netto, bez opłaty startowej.
    Ryzyko: nieznane zasady wobec treści pisanych z AI (szansa odrzucenia części tytułów)."""
    titles = 9 * (1 - tri(0, 0.15, 0.6))           # część tytułów może nie przejść weryfikacji
    per_title = tri(0, 0.15, 2) * flop(0.3)                      # sprzedaże / tytuł / miesiąc po rozkręceniu (nowy autor, bez opinii)
    payout = 37 / 1.05 * 0.5                        # średnia cena 37 zł, VAT 5% na e-booki, 50% dla autora
    sales = sum(poisson(titles * per_title * ramp(m, 3)) for m in range(MONTHS))
    hours = 6 + 0.2 * 26                            # start: konto + EPUB-y; potem raport sprzedaży
    return sales * payout, hours, 0, sales


def arkusze_pl():
    """Płatne arkusze/planery i pakiety po polsku na naszej stronie + EcomFly. Zależy od NASZEGO ruchu."""
    visits = tri(30, 200, 1500)                     # wejścia/miesiąc na stronę za 3–6 mies. (dziś prawie 0)
    conv = tri(0.002, 0.006, 0.02) * flop(0.3)                  # odsetek wejść kończących się zakupem małego produktu
    price = tri(19, 25, 35) * 0.95                  # po prowizji sklepu
    sales = sum(poisson(visits * ramp(m, 5) * conv) for m in range(MONTHS))
    hours = 4 + 0.25 * 26
    return sales * price, hours, 0, sales


def en_pinterest_payhip():
    """Planery po angielsku + piny na Pinterest dla rynku anglojęzycznego, sprzedaż przez Payhip (5% + płatności)."""
    clicks = tri(20, 200, 2500)                     # wejścia z Pinteresta/miesiąc po rozkręceniu (nowe konto EN)
    conv = tri(0.003, 0.01, 0.03) * flop(0.4)
    price = tri(4, 6, 9) * 4.0 * (1 - 0.05 - 0.04)  # dolary → zł, minus Payhip i płatności
    sales = sum(poisson(clicks * ramp(m, 6) * conv) for m in range(MONTHS))
    hours = 10 + 0.5 * 26
    return sales * price, hours, 0, sales


def kdp_planery():
    """Papierowe planery na Amazonie (KDP, druk na żądanie, rynek angielski/niemiecki). Amazon sam przyprowadza kupujących."""
    books = tri(5, 10, 20)                          # ile planerów wystawimy w 6 mies.
    per_book = tri(0, 0.3, 4) * flop(0.4)                       # sprzedaże / tytuł / miesiąc (bardzo zatłoczona kategoria)
    royalty = tri(1.5, 2.5, 4) * 4.0                # tantiema za egzemplarz w zł
    sales = sum(poisson(books * (m + 1) / MONTHS * per_book * ramp(m, 3)) for m in range(MONTHS))
    hours = 8 + 0.4 * 26
    return sales * royalty, hours, 0, sales


def kurs_mailowy():
    """Płatny kurs mailowy po polsku (np. 7 dni do lepszego CV) – sprzedaż do naszej listy mailowej."""
    subs = tri(10, 80, 600)                         # subskrybenci za 3–6 mies. (dziś ~0)
    conv = tri(0.01, 0.03, 0.08) * flop(0.4)
    price = tri(29, 39, 49) * 0.95
    sales = poisson(subs * conv * 1.3)                      # 1–2 kampanie w półroczu
    hours = 6 + 0.2 * 26
    return sales * price, hours, 0, sales


def b2b():
    """Licencje materiałów (CV, rozmowa, budżet) dla szkół, biur karier, fundacji, urzędów pracy – wysyłasz oferty ręcznie."""
    contacts = 6 * tri(5, 10, 20)                   # ręcznie wysłane oferty przez 6 mies.
    p_deal = tri(0.0, 0.01, 0.05)
    value = tri(300, 700, 2000)
    deals = sum(1 for _ in range(int(contacts)) if random.random() < p_deal)
    hours = 6 + 2.5 * 26
    return deals * value, hours, 0, deals


PATHS = [
    ("Empik Selfpublishing (nasze 9 poradników)", empik),
    ("Arkusze i pakiety PL na naszej stronie", arkusze_pl),
    ("Planery EN + Pinterest + Payhip", en_pinterest_payhip),
    ("Papierowe planery na Amazonie (KDP)", kdp_planery),
    ("Płatny kurs mailowy PL", kurs_mailowy),
    ("Licencje dla szkół/instytucji (B2B)", b2b),
]


def run():
    rows = []
    for name, fn in PATHS:
        rev, hrs, sales = [], [], []
        for _ in range(N):
            r, h, c, s = fn()
            rev.append(r - c)
            hrs.append(h)
            sales.append(s)
        rev.sort()
        q = lambda p: rev[int(p * (N - 1))]
        rows.append({
            "name": name, "p10": q(0.10), "median": q(0.5), "p90": q(0.9), "mean": statistics.mean(rev),
            "p_any": sum(1 for s in sales if s >= 1) / N, "p_500": sum(1 for r in rev if r >= 500) / N,
            "hours": statistics.mean(hrs), "per_hour": statistics.median(rev) / statistics.mean(hrs),
        })
    rows.sort(key=lambda r: -r["median"])
    print(f"{'Ścieżka':45} {'pesym.':>7} {'typowo':>7} {'optym.':>7} {'≥1 sprz.':>9} {'≥500 zł':>8} {'Twoje h':>8} {'zł/h':>6}")
    for r in rows:
        print(f"{r['name']:45} {r['p10']:7.0f} {r['median']:7.0f} {r['p90']:7.0f} {r['p_any']:9.0%} {r['p_500']:8.0%} {r['hours']:8.0f} {r['per_hour']:6.1f}")
    return rows


if __name__ == "__main__":
    print("Przychód netto po 6 miesiącach w zł (10% najgorszych / mediana / 10% najlepszych scenariuszy)\n")
    run()
