"""Zakładka „🤖 Ekosystem” w raporcie: animowane biuro robotów (każdy robot = prawdziwy bot automatu),
karty działów ze stanem i liczbami oraz dziennik dnia. Dane są czytane z plików data/ i docs/ – nic nie jest zmyślone.
Gdy jakiegoś pliku brakuje, robot pokazuje „czeka na dane”.
"""
import datetime as dt
import glob
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")

DEPTS = [  # id, nazwa, emoji, kolor, zakładka ze szczegółami
    ("social", "Studio Social", "📱", "#d9467a", "t1"),
    ("biuro", "Biuro słów kluczowych", "🏢", "#c9a227", "t4"),
    ("google", "Dział Google i Blog", "🔎", "#2f6fd6", "t4"),
    ("pinterest", "Dział Pinterest", "📌", "#d8232a", "t2"),
    ("raporty", "Sala raportów", "📊", "#6b4fbb", "t1"),
    ("lejek", "Lejek i sklep", "🛒", "#1b8a5a", "t1"),
    ("studio", "Studio Złotka", "🎬", "#b7791f", "t5"),
]


def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default
    except Exception:
        return default


def _d(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def _ago(day, today):
    if not day:
        return "brak"
    n = (today - day).days
    return "dziś" if n == 0 else "wczoraj" if n == 1 else f"{n} dni temu" if n > 0 else day.strftime("%d.%m")


def _num(v):
    if v is None:
        return "—"
    return f"{v:,}".replace(",", " ") if isinstance(v, int) else str(v)


def _health(brand, today):
    try:
        import analiza
        items, _ = analiza.health(analiza.gather(brand, today))
        return {t: (s, txt) for s, t, txt in items}
    except Exception as e:
        print("Ekosystem – stan automatu:", e)
        return {}


def _h(h, key, default=("info", "")):
    for k, v in h.items():
        if key.lower() in k.lower():
            return v
    return default


def collect(brand, today):
    """Lista robotów z ich stanem i liczbami (wszystko z prawdziwych plików)."""
    titles = {e["id"]: e["title"] for e in brand["ebooks"]}
    h = _health(brand, today)
    posts = load(os.path.join(DATA, "posts.json"), [])
    plan = load(os.path.join(DATA, "plan.json"), {"days": {}})
    blog = load(os.path.join(DATA, "blog.json"), [])
    queue = load(os.path.join(DATA, "blog_kolejka.json"), [])
    gsc = load(os.path.join(DATA, "gsc.json"), {})
    biuro = load(os.path.join(DATA, "biuro.json"), {})
    magnes = load(os.path.join(DATA, "magnes.json"), {"pins": []})
    leads = load(os.path.join(DATA, "leads.json"), {})
    strz = load(os.path.join(DATA, "straznik.json"), {})
    acc = load(os.path.join(DATA, "account.json"), {"days": {}})
    pin = load(os.path.join(DATA, "pinterest.json"), {})
    fb = load(os.path.join(DATA, "facebook.json"), {})
    t = today.isoformat()
    week = (today - dt.timedelta(days=7)).isoformat()
    meta = load(os.path.join(DOCS, "media", t, "meta.json"), {})
    metas = [load(f, {}) for f in sorted(glob.glob(os.path.join(DOCS, "media", "*", "meta.json")))[-7:]]
    bots = []

    def bot(id_, dept, name, emoji, role, status, lines, stats, last=None):
        bots.append({"id": id_, "dept": dept, "name": name, "emoji": emoji, "role": role, "status": status,
                     "lines": [l for l in lines if l], "stats": stats, "last": last or ""})

    # ---------------- Studio Social
    fmt_pl = {"carousel": "karuzela", "reel": "rolka", "post": "post", "offer": "oferta"}
    s, txt = _h(h, "Teksty napisane przez AI", ("info", ""))
    bot("tworca", "social", "Twórca postów", "🎨", "Codziennie pisze post z treści poradnika i robi grafiki, wideo i lektora.",
        "ok" if meta else "info",
        [f"Dziś: {fmt_pl.get(meta.get('format'), meta.get('format', ''))} – „{meta.get('hook', '')[:40]}”" if meta else "Dzisiejszy post jeszcze w przygotowaniu",
         txt], [("Postów razem", len(posts)), ("W 7 dni", sum(1 for p in posts if p["date"] > week))],
        _ago(_d(meta.get("date")) if meta else _d(posts[-1]["date"]) if posts else None, today))
    scores = [m["review"]["score"] for m in metas if (m.get("review") or {}).get("score")]
    bot("redaktor", "social", "Redaktor postów", "✍️", "Ocenia każdy post przed publikacją (hak, wartość) i poprawia słabe poniżej 7/10.",
        "ok" if scores else "wait",
        [f"Średnia ocena: {sum(scores) / len(scores):.1f}/10" if scores else "Czeka na pierwsze oceny",
         f"Dzisiejszy post: {meta['review']['score']}/10" if (meta.get("review") or {}).get("score") else "",
         _kal_line()],
        [("Ocenionych (7 dni)", len(scores)), ("Poprawionych", sum(1 for m in metas if (m.get("review") or {}).get("rewritten")))])
    s1, t1 = _h(h, "Dzisiejszy post", ("info", ""))
    s2, t2 = _h(h, "Punktualność", ("info", ""))
    bad = "bad" in (s1, s2)
    bot("publikator", "social", "Publikator", "🚀", "Publikuje posty na Instagramie i Facebooku o zaplanowanej godzinie.",
        "bad" if bad else "warn" if "warn" in (s1, s2) else "ok", [t1, t2],
        [("Opublikowane", sum(1 for p in posts if p.get("published_at"))), ("Dziś", "✅" if any(p["date"] == t for p in posts) else "⏳")],
        _ago(_d(posts[-1].get("published_at")) if posts else None, today))
    rec = [d for d, v in plan.get("days", {}).items() if v.get("recykling")]
    bot("recykling", "social", "Recykling hitów", "♻️", "Najlepszy post sprzed 3–17 tygodni wraca w weekend w nowej formie.",
        "ok" if rec else "wait", [f"Zaplanowany na {rec[0][8:]}.{rec[0][5:7]}" if rec else "Czeka na hity (potrzebne ~3 tygodnie danych)"],
        [("W planie", len(rec))])
    days = plan.get("days", {})
    nxt = days.get((today + dt.timedelta(days=1)).isoformat(), {})
    bot("planista", "social", "Planista", "🗓️", "Układa plan na 7 dni: poradnik, format i godzinę. Uczy się na wynikach postów i popycie z biura.",
        "ok" if days else "wait",
        [f"Jutro: {fmt_pl.get(nxt.get('format'), nxt.get('format', ''))} · {titles.get(nxt.get('ebook'), '')[:28]} · {nxt.get('hour', '')}:30" if nxt else "",
         f"Uczy się na {plan.get('rated_posts', 0)} ocenionych postach"],
        [("Dni w planie", len(days)), ("Ocenione posty", plan.get("rated_posts", 0))], _ago(_d(plan.get("updated")), today))

    # ---------------- Biuro słów kluczowych
    P = biuro.get("phrases", {})
    good = [p for p in P.values() if p.get("rel", 0) >= 0.6]
    log = biuro.get("log", [])
    last_b = _d(log[-1]["date"]) if log else None
    bot("zwiadowca", "biuro", "Zwiadowca", "🕵️", "Codziennie rozpytuje podpowiedzi wyszukiwarki i zbiera hasła z Google.",
        "ok" if P else "wait", [f"Mam {len(P)} haseł w banku" if P else "Rusza przy najbliższym przebiegu",
                                f"Nowe w tym tygodniu: {sum(1 for p in P.values() if p.get('first', '') > week)}" if P else ""],
        [("Hasła", len(P)), ("Sprawdzone tematy", len(biuro.get("scouted", {})))], _ago(last_b, today))
    bot("analityk", "biuro", "Analityk", "🔬", "Sprawdza, czy poradnik ma treść na hasło, jaki jest popyt, intencja i sezon. Odrzuca ryzykowne hasła.",
        "ok" if good else "wait", [f"{len(good)} haseł pasuje do poradników" if P else "Czeka na hasła"],
        [("Dobre hasła", len(good)), ("Pytania", sum(1 for p in good if p.get("intent") == "pytanie"))])
    asg = biuro.get("assigned", [])
    st = biuro.get("strategies", {})
    best_s = max(st.items(), key=lambda kv: kv[1]["a"] / (kv[1]["a"] + kv[1]["b"]), default=(None, None))[0] if any(v.get("n") for v in st.values()) else None
    bot("strateg", "biuro", "Strateg", "♟️", "Żongluje 6 strategiami i rozdaje hasła do bloga, postów, pinów i planu.",
        "ok" if asg else "wait", [f"Ostatnio: „{asg[-1]['phrase'][:38]}”" if asg else "Wybierze pierwsze hasło, gdy bank się zapełni",
                                  f"Najskuteczniejsza strategia: {best_s}" if best_s else ""],
        [("Przydzielone", len(asg)), ("Strategie", len(st) or 6)])
    rated = [a for a in asg if a.get("reward") is not None]
    bot("ksiegowy", "biuro", "Księgowy", "📒", "Po czasie sprawdza wyniki haseł (posty, Google, Pinterest) i uczy strategie.",
        "ok" if rated else "wait", [f"Ocenił {len(rated)} haseł" if rated else "Pierwsze oceny po kilku dniach (posty) i 28 dniach (Google)"],
        [("Ocenione", len(rated))])
    ws = load(os.path.join(DATA, "warsztat.json"), {})
    wi = ws.get("items", [])
    wq = ws.get("queue", [])
    bot("warsztat", "biuro", "Warsztat do druku", "🛠️", "Szuka haseł „do druku” i 2× w tygodniu robi darmowy PDF (plan, tabela, tracker) ze stroną i pinami.",
        ("ok" if wi else "info") if ws else "wait",
        [f"Ostatnio: „{wi[-1]['title'][:40]}”" if wi else ("Pierwszy PDF przy najbliższym przebiegu" if ws else "Rusza przy najbliższym przebiegu"),
         f"Następne: „{wq[0]['phrase'][:36]}”" if wq else ""],
        [("Do druku", len(wi)), ("Pomysły", len(ws.get("ideas", {})))], _ago(_d(max((i["date"] for i in wi), default=None)), today))

    # ---------------- Google i Blog
    s, txt = _h(h, "Blog", ("info", ""))
    pend = [q for q in queue if not q.get("done")]
    bot("autor", "google", "Autor bloga", "📝", "Pisze artykuły pod Google na podstawie treści poradników.",
        s, [txt, f"W kolejce: „{pend[0].get('phrase') or pend[0]['keyword']}”" if pend else ""],
        [("Artykuły", len(blog)), ("W kolejce", len(pend))], _ago(_d(max((p["date"] for p in blog), default=None)), today))
    last = gsc.get("last", {})
    bot("podpowiada", "google", "Google podpowiada", "💡", "We wtorki rozbudowuje artykuły z 2. strony Google i szuka nowych tematów.",
        "ok" if last else "wait", [f"Google: {last.get('impressions', 0)} wyświetleń, {last.get('clicks', 0)} kliknięć (28 dni)" if last else "",
                                   f"Średnia pozycja {last.get('position')}" if last.get("position") else ""],
        [("Wyświetlenia", last.get("impressions")), ("Kliknięcia", last.get("clicks"))], _ago(_d(last.get("date")), today))
    tests = gsc.get("titles", {})
    bot("tytuly", "google", "Tester tytułów", "🏷️", "Testuje nowe tytuły stron z wyświetleniami bez kliknięć; gorsze cofa po 4 tygodniach.",
        "ok" if tests else "wait", [f"Testy tytułów: {len(tests)}" if tests else "Czeka na strony z ≥30 wyświetleniami"], [("Testy", len(tests))])
    idx = gsc.get("index", {})
    bot("indeks", "google", "Strażnik indeksowania", "🗂️", "Sprawdza, które strony Google już ma w indeksie.",
        "ok" if idx else "wait", [f"Sprawdzone strony: {len(idx)}" if idx else "Pierwszy przegląd we wtorek"], [("Sprawdzone", len(idx))])

    od = load(os.path.join(DATA, "odswiezacz.json"), {})
    oh, oq = od.get("history", []), od.get("queue", [])
    bot("odswiezacz", "google", "Odświeżacz", "🔄", "Raz w tygodniu odświeża artykuł, który się starzeje albo spada w Google (nowy wstęp, poprawki, nowa sekcja).",
        "ok" if od else "wait",
        [f"Ostatnio: „{oh[-1]['title'][:34]}” ({oh[-1]['why']})" if oh else ("Wszystkie artykuły świeże" if od and not oq else "Pierwszy przegląd w czwartek"),
         f"Następny: „{oq[0]['title'][:34]}” – {oq[0]['why']}" if oq else ""],
        [("Odświeżone", len(oh)), ("W kolejce", len(oq))], _ago(_d(oh[-1]["date"]) if oh else None, today))

    # ---------------- Pinterest
    s, txt = _h(h, "Kanały Pinteresta", ("info", ""))
    feed = 0
    for f in glob.glob(os.path.join(DOCS, "rss-*.xml")):
        feed += open(f, encoding="utf-8").read().count("<item>")
    bot("piny", "pinterest", "Pinownik", "📌", "Z każdego posta, artykułu, checklisty i kalkulatora robi pin w kanałach RSS.",
        s if s != "info" else "ok", [txt, "Statystyki czekają na zatwierdzenie aplikacji" if pin.get("errors") else ""],
        [("Piny w kanałach", feed)])
    mp = magnes.get("pins", [])
    bot("magnes", "pinterest", "Magnes ruchu", "🧲", "Codziennie 3 świeże piny do darmowych checklist, kalkulatorów i artykułów.",
        "ok" if mp else "wait", [f"Dziś: {sum(1 for p in mp if p['date'] == t)} nowe piny" if mp else "Rusza przy najbliższym przebiegu",
                                 f"Ostatnie hasło: „{mp[-1]['phrase'][:36]}”" if mp else ""],
        [("Piny", len(mp)), ("W 7 dni", sum(1 for p in mp if p["date"] > week))], _ago(_d(mp[-1]["date"]) if mp else None, today))

    # ---------------- Raporty
    ad = acc.get("days", {})
    cur = ad[max(ad)] if ad else {}
    bot("statystyki", "raporty", "Zbieracz statystyk", "📡", "Codziennie zbiera dane z Instagrama, Facebooka, Google i Pinteresta.",
        "ok" if ad else "wait", [f"Instagram: {cur.get('ig_followers', '—')} obserwujących" if cur else "",
                                 f"Zasięg 7 dni: {cur.get('ig_reach_7d', '—')}" if cur else ""],
        [("Obserwujący IG", cur.get("ig_followers")), ("Zasięg 7 dni", cur.get("ig_reach_7d"))], _ago(_d(max(ad)) if ad else None, today))
    bot("raport", "raporty", "Reporter", "📰", "Składa ten raport i listę rzeczy do zrobienia.", "ok",
        [f"Raport z {today.strftime('%d.%m')} gotowy"], [("Zakładki", 6)], "dziś")

    nz = load(os.path.join(DATA, "nadzorca.json"), {})
    nch = nz.get("checks", [])
    nbad = [c for c in nch if c.get("status") in ("bad", "warn")]
    bot("nadzorca", "raporty", "Nadzorca", "🩺", "Codziennie sprawdza wszystkie boty i umowy (np. makieta 2× w tygodniu) i sam naprawia awarie: wymusza brakujące posty, artykuły i PDF-y, wykrywa rzeczy odsuwane w planie.",
        ("bad" if any(c.get("status") == "bad" for c in nch) else "warn" if nbad else "ok") if nz else "wait",
        [(nbad[0].get("name", "") + ": " + nbad[0].get("msg", ""))[:70] if nbad else (f"Sprawdził {len(nch)} obszarów – wszystko gra" if nz else "Pierwsza kontrola przy najbliższym przebiegu"),
         ("Naprawy dziś: " + nz["actions"][0][:60]) if nz.get("actions") else ""],
        [("Kontrole", len(nch)), ("Naprawy dziś", len(nz.get("actions", [])))], _ago(_d(nz.get("date")), today))

    sz = load(os.path.join(DATA, "szybkosc.json"), {})
    bot("ninja", "raporty", "Ninja szybkości", "🥷", "Codziennie odchudza obrazki (WebP), ładuje je dopiero przy przewijaniu i przyspiesza strony – Google to lubi.",
        "ok" if sz else "wait",
        [f"{sz['webp']} obrazków w lekkim WebP – lżej o {sz['saved_mb']} MB" if sz else "Rusza przy najbliższym przebiegu bloga",
         f"Obsłużone strony: {sz['pages']}" if sz else ""],
        [("WebP", sz.get("webp", 0)), ("Lżej (MB)", sz.get("saved_mb", 0))], _ago(_d(sz.get("date")), today))

    # ---------------- Lejek i sklep
    bot("checklisty", "lejek", "Opiekun checklist", "✉️", "Posty „napisz CHECKLISTA”, odpowiedzi z linkiem i ramki zapisu na maila.",
        "warn" if leads.get("errors") else "ok",
        [f"Postów z checklistą: {len(leads.get('posts', []))}", f"Odpowiedzi wysłane: {leads.get('replied', 0) if isinstance(leads.get('replied'), int) else len(leads.get('replied', []))}"],
        [("Posty", len(leads.get("posts", []))), ("Darmowe checklisty", len(json.load(open(os.path.join(ROOT, "tools", "checklists.json"), encoding="utf-8"))))])
    probs = []
    try:
        import straznik
        probs = straznik.problems(strz) if strz else []
    except Exception:
        pass
    inner = len((strz.get("internal") or {}).get("broken", [])) if isinstance(strz.get("internal"), dict) else None
    bot("straznik", "lejek", "Strażnik sklepu", "🛡️", "Codziennie sprawdza linki, ceny w sklepie, link w bio i najważniejsze strony.",
        ("bad" if any(l == "bad" for l, _ in probs) else "warn" if probs else "ok") if strz else "wait",
        [probs[0][1][:70] if probs else ("Wszystko działa ✅" if strz else "Pierwszy obchód przy najbliższym przebiegu"),
         f"Zepsute linki: {inner}" if inner is not None else ""],
        [("Problemy", len(probs))], _ago(_d(strz.get("date")), today))
    lk = load(os.path.join(DATA, "linkownik.json"), {})
    bot("linkownik", "lejek", "Linkownik", "🔗", "Wplata linki między artykułami, kalkulatorami i stronami tematycznymi – w zwykłym tekście.",
        "ok" if lk.get("total") else "wait",
        [f"{lk['total']} linków w treści na {len(lk.get('pages', {}))} stronach" if lk.get("total") else "Rusza przy najbliższym przebiegu bloga",
         f"Bez linków przychodzących: {len(lk.get('orphans', []))} art." if lk else ""],
        [("Linki", lk.get("total", 0)), ("Strony", len(lk.get("pages", {})))], _ago(_d(lk.get("date")), today))
    try:
        import mailer
        ms = mailer.summary()
    except Exception:
        ms = {}
    bot("maile", "lejek", "Listonosz (opiekun maili)", "📬", "Liczy zapisy w MailerLite, w piątek szykuje newsletter, trzyma 5 maili powitalnych.",
        ("ok" if ms.get("key") and ms.get("total") is not None else "warn" if ms.get("key") else "info") if ms.get("welcome") else "wait",
        [(f"{ms['total']} subskrybentów" + (f", +{ms['d7']} w 7 dni" if ms.get("d7") is not None else "")) if ms.get("total") is not None
         else ("Brak klucza MailerLite – zapisy nie są liczone" if ms.get("welcome") else "Rusza przy najbliższym przebiegu"),
         f"Newsletter {ms['news']['campaign']}: {ms['news']['status'][:50]}" if ms.get("news") else ""],
        [("Subskrybenci", ms.get("total")), ("Zapis z formularza", f"{ms['rate']}%" if ms.get("rate") is not None else None)])
    wy = load(os.path.join(DATA, "wydawca.json"), {})
    wp = wy.get("proposals", [])
    nxt = (_d(wy["last"]) + dt.timedelta(days=14)).strftime("%d.%m") if wy.get("last") else "jutro rano"
    bot("wydawca", "lejek", "Wydawca", "📚", "Co 2 tygodnie: research tematów, cena i gotowy poradnik PDF do przeczytania i wystawienia w sklepie.",
        "ok" if wp or wy.get("draft") else "wait",
        [f"Ostatnio: „{wp[-1]['title'][:40]}” ({wp[-1]['price']} zł)" if wp else "Pierwsza propozycja wkrótce",
         (f"Pisze „{wy['draft']['title'][:36]}”: {wy['draft']['done']}/{wy['draft']['total']} rozdziałów" if wy.get("draft")
          else f"Następna propozycja: {nxt}")],
        [("Propozycje", len(wp))], _ago(_d(wy.get("last")), today))
    try:
        import mechanik
        ms_ = mechanik.summary()
    except Exception:
        ms_ = None
    bot("mechanik", "raporty", "Mechanik", "🔧", "Co godzinę sprawdza wszystkie zadania automatu: sam ponawia chwilowe awarie, zatrzymuje zawieszone zadania, "
        "przywraca uszkodzone dane i publikację strony. Czego nie może – zgłasza Ci z instrukcją.",
        ("warn" if ms_["waiting"] else "ok") if ms_ else "wait",
        [(f"7 dni: {ms_['n']} zdarzeń, naprawione sam: {ms_['fixed']}" if ms_ else "Pierwsza kontrola w ciągu godziny"),
         (f"Czeka na Ciebie: {len(ms_['waiting'])} (zgłoszenie „🔧 Mechanik”)" if ms_ and ms_["waiting"] else "")],
        [("Naprawione (7 dni)", ms_["fixed"] if ms_ else None), ("Czeka na Ciebie", len(ms_["waiting"]) if ms_ else None)],
        _ago(_d(ms_["date"]) if ms_ else None, today))
    ka = load(os.path.join(DATA, "katalog.json"), {}).get("added", [])
    bot("katalog", "lejek", "Katalogowy", "🗂️", "Wklejasz link do poradnika z EcomFly (zgłoszenie „Dodaj poradnik”) – dodaje go do strony, postów, pinów, bloga i reszty.",
        "ok" if ka else "info",
        [f"Ostatnio: „{ka[-1]['title'][:40]}” ({ka[-1]['price']})" if ka else "Czeka na link do nowego poradnika",
         "Issues → New issue → Dodaj poradnik do automatu"],
        [("Dodane", len(ka))], _ago(_d(ka[-1]["date"]) if ka else None, today))

    # ---------------- Studio Złotka (filmy i obrazki z maskotką)
    try:
        import studio
        zs = studio.summary()
        zup = studio.upcoming(today, 1)
    except Exception:
        zs, zup = {}, []
    zon = load(os.path.join(DATA, "zlotek.json"), {}).get("wlaczony")
    lr = zs.get("last_reel") or {}
    le = zs.get("last") or {}
    zst = ("ok" if zs.get("episodes") else "wait") if zon else "info"
    bot("rezyser", "studio", "Reżyser Złotka", "🎬", "Układa odcinki: wybiera serię (Mit czy prawda, Triki, Zgadnij, Błąd), co trzeci Reel rymowany, "
        "i decyduje, czy na końcu polecić poradnik czy darmowe narzędzie.", zst,
        [f"Następny odcinek: {zup[0][0][8:]}.{zup[0][0][5:7]} – {zup[0][1]}{' (rymowany)' if zup[0][2] else ''}" if zup else "",
         "Złotek wyłączony (data/zlotek.json)" if not zon else ""],
        [("Odcinki", zs.get("episodes", 0)), ("Reelsy", zs.get("reels", 0))], _ago(_d(le.get("date")), today))
    bot("scenarzysta", "studio", "Scenarzysta", "📜", "Pisze, co Złotek mówi: powiedzonka, dowcip w każdym odcinku, rymy i pytanie do komentarzy – fakty tylko z poradnika.",
        zst, [f"Ostatnie pytanie: „{lr['question'][:40]}”" if lr.get("question") else "",
              f"Ostatnio: „{lr['spoken'][0][:40]}”" if lr.get("spoken") else ""],
        [("Rymowane", zs.get("rhymes", 0)), ("Komentarze", zs.get("comments", 0))])
    bot("lektor", "studio", "Lektor", "🎙️", "Nagrywa głos Złotka (Gemini, głos Puck, podwyższony na kreskówkowy) – zapasowo darmowy głos Piper.",
        zst, ["Wesoły, kreskówkowy głos – bez naśladowania znanych postaci"], [("Nagrane Reelsy", zs.get("reels", 0))])
    bot("animator", "studio", "Animator", "🖌️", "Rysuje film: Złotek z ruchem ust do głosu, mruganie, plansze, dymek z napisami, pieczątki i efekty dźwiękowe; robi też obrazki do karuzel i postów.",
        zst, [f"Średnio {zs['avg_views']} wyświetleń na Reelsa (wcześniej {zs['base_views']})" if zs.get("avg_views") else
              "Wyniki odcinków pojawią się po 2–3 dniach od publikacji"],
        [("Filmy", zs.get("reels", 0)), ("Obrazki", zs.get("stills", 0)), ("vs. zwykłe Reelsy", f"{zs['x']}×" if zs.get("x") else None)])
    return bots


def _studio_props():
    try:
        import studio
        return {"views": studio.summary().get("avg_views")}
    except Exception:
        return {}


def _kal_line():
    d = load(os.path.join(DATA, "redaktor.json"), {})
    if not d:
        return ""
    if d.get("status") == "zbiera":
        return f"Kalibracja: zbiera dane ({d['n']}/{d['need']} postów)"
    return f"Kalibracja: oceny vs. wyniki – {d['status']} (korelacja {d.get('corr', {}).get('score')})"


def journal(bots, today):
    order = ["nadzorca", "planista", "tworca", "redaktor", "publikator", "zwiadowca", "strateg", "warsztat", "magnes", "autor", "odswiezacz",
             "linkownik", "maile", "straznik", "statystyki"]
    by = {b["id"]: b for b in bots}
    return [(by[i]["emoji"], by[i]["name"], by[i]["lines"][0], by[i]["status"]) for i in order if i in by and by[i]["lines"]]


STATUS_PL = {"ok": "działa", "warn": "do sprawdzenia", "bad": "problem", "info": "w toku", "wait": "czeka na dane"}
FMT_PL = {"carousel": "karuzela", "reel": "rolka", "post": "post", "offer": "oferta"}


def _series(acc, key, days=30):
    d = acc.get("days", {})
    return [[k, v.get(key)] for k, v in sorted(d.items())[-days:] if v.get(key) is not None]


def _spark(points, w=120, h=34):
    vals = [v for _, v in points]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1
    pts = " ".join(f"{i * w / (len(vals) - 1):.1f},{h - 3 - (v - lo) / rng * (h - 6):.1f}" for i, v in enumerate(vals))
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline points="{pts}" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>')


def _delta(points, days=7):
    if len(points) < 2:
        return ""
    ref = next((v for k, v in reversed(points) if k <= (dt.date.fromisoformat(points[-1][0]) - dt.timedelta(days=days)).isoformat()), points[0][1])
    ch = points[-1][1] - ref
    return f'<em class="{"up" if ch > 0 else "flat" if ch == 0 else "down"}">{"+" if ch > 0 else ""}{ch} w {days} dni</em>'


def timeline(brand, today, bots):
    """Dzień automatu: najważniejsze kroki z godzinami i stanem (zrobione / czeka)."""
    import learn
    try:
        pub = learn.planned_time(today)
    except Exception:
        pub = dt.datetime.combine(today, dt.time(11, 30))
    prep = pub - dt.timedelta(minutes=learn.LEAD_MIN)
    t = today.isoformat()
    by = {b["id"]: b for b in bots}
    posts = load(os.path.join(DATA, "posts.json"), [])
    biuro = load(os.path.join(DATA, "biuro.json"), {})
    magnes = load(os.path.join(DATA, "magnes.json"), {"pins": []})
    blog = load(os.path.join(DATA, "blog.json"), [])
    meta = load(os.path.join(DOCS, "media", t, "meta.json"), {})
    steps = [
        (prep, "📡", "Statystyki, plan i raport", True),
        (prep + dt.timedelta(minutes=5), "🎨", "Twórca i Redaktor piszą post", bool(meta)),
        (prep + dt.timedelta(minutes=12), "🏢", "Biuro słów kluczowych", any(l["date"] == t for l in biuro.get("log", []))),
        (prep + dt.timedelta(minutes=14), "🧲", "Magnes ruchu: 3 piny", any(p["date"] == t for p in magnes.get("pins", []))),
        (prep + dt.timedelta(minutes=16), "📝", "Blog i strona", any(p["date"] == t for p in blog) or bool(meta)),
        (pub, "🚀", "Publikacja na Instagramie i Facebooku", any(p["date"] == t and p.get("published_at") for p in posts)),
    ]
    return [{"t": s[0].strftime("%H:%M"), "m": s[0].hour * 60 + s[0].minute, "e": s[1], "n": s[2], "done": s[3]} for s in steps]


def _stamp():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("Europe/Warsaw")).strftime("%d.%m, godz. %H:%M")
    except Exception:
        return dt.date.today().strftime("%d.%m")


def tab(brand, today):
    bots = collect(brand, today)
    st = {b["id"]: dict(b["stats"]) for b in bots}
    acc = load(os.path.join(DATA, "account.json"), {"days": {}})
    gsc = load(os.path.join(DATA, "gsc.json"), {})
    plan = load(os.path.join(DATA, "plan.json"), {"days": {}})
    biuro = load(os.path.join(DATA, "biuro.json"), {})
    titles = {e["id"]: e["title"] for e in brand["ebooks"]}
    fol = _series(acc, "ig_followers")
    reach = _series(acc, "ig_reach_7d")
    cur = acc["days"][max(acc["days"])] if acc.get("days") else {}
    g = gsc.get("last", {})
    depts = [{"id": d, "name": n, "emoji": e, "color": c, "tab": tb} for d, n, e, c, tb in DEPTS]
    today_plan = plan.get("days", {}).get(today.isoformat(), {})
    meta = load(os.path.join(DOCS, "media", today.isoformat(), "meta.json"), {})
    strategies = []
    try:
        import biuro as B
        for k, name in B.STRATEGIES.items():
            s = biuro.get("strategies", {}).get(k, {"a": 1, "b": 1})
            strategies.append([name.split(" (")[0], round(s["a"] / (s["a"] + s["b"]), 2)])
    except Exception:
        pass
    good = sorted(((ph, p) for ph, p in biuro.get("phrases", {}).items() if p.get("rel", 0) >= 0.6), key=lambda x: -x[1].get("score", 0))
    props = {
        "post": meta.get("hook") or (today_plan and f"{FMT_PL.get(today_plan.get('format'), '')} · {titles.get(today_plan.get('ebook'), '')}") or "",
        "plan": [[d[8:] + "." + d[5:7], FMT_PL.get(v.get("format"), v.get("format", "")), titles.get(v.get("ebook"), "")[:22]]
                 for d, v in sorted(plan.get("days", {}).items())[:4]],
        "phrase": good[0][0] if good else "", "strategies": strategies,
        "followers": [v for _, v in fol][-14:], "pins": st["piny"].get("Piny w kanałach") or 0,
        "funnel": [cur.get("ig_reach_7d") or 0, cur.get("ig_profile_views_7d") or 0, cur.get("ig_link_clicks_7d") or 0],
        "studio": _studio_props(),
    }
    tl = timeline(brand, today, bots)
    data = json.dumps({"bots": bots, "depts": depts, "status": STATUS_PL, "props": props, "tl": tl}, ensure_ascii=False).replace("</", "<\\/")

    worst = {}
    for d in depts:
        ss = {b["status"] for b in bots if b["dept"] == d["id"]}
        worst[d["id"]] = "bad" if "bad" in ss else "warn" if "warn" in ss else "ok" if "ok" in ss else "wait"
    ok = sum(1 for b in bots if b["status"] == "ok")
    warn = sum(1 for b in bots if b["status"] in ("warn", "bad"))
    wait = len(bots) - ok - warn
    if warn:
        finding = f"{warn} {'robot wymaga' if warn == 1 else 'roboty wymagają'} uwagi – reszta pracuje"
    elif wait > ok:
        finding = f"Automat się rozkręca: {ok} robotów pracuje, {wait} zbiera pierwsze dane"
    else:
        finding = f"Wszystko działa: {ok} z {len(bots)} robotów pracuje"

    kpis = [("Obserwujący Instagram", cur.get("ig_followers"), _spark(fol), _delta(fol)),
            ("Zasięg Instagram (7 dni)", cur.get("ig_reach_7d"), _spark(reach), _delta(reach)),
            ("Wyświetlenia w Google (28 dni)", g.get("impressions"), "", f'<em class="flat">{_num(g.get("clicks"))} kliknięć</em>' if g else ""),
            ("Artykuły · piny", f'{_num(st["autor"].get("Artykuły"))} · {_num(st["piny"].get("Piny w kanałach"))}', "", ""),
            ("Hasła w biurze", st["zwiadowca"].get("Hasła"), "", "")]
    tiles = "".join(f'<div class="kpi"><small>{html.escape(k)}</small><strong>{v if isinstance(v, str) else _num(v)}</strong>{d}{s}</div>'
                    for k, v, s, d in kpis)

    cards = ""
    for d in depts:
        members = [b for b in bots if b["dept"] == d["id"]]
        rows = "".join(f'<li class="s-{b["status"]}" data-bot="{b["id"]}"><i></i><b>{b["emoji"]} {html.escape(b["name"])}</b>'
                       f'<span>{html.escape((b["lines"] or [STATUS_PL[b["status"]]])[0])}</span></li>' for b in members)
        stats = "".join(f'<div><strong>{_num(v)}</strong><small>{html.escape(k)}</small></div>' for b in members[:3] for k, v in b["stats"][:1])
        cards += (f'<article class="dept" id="dept-{d["id"]}" style="--dc:{d["color"]}"><header><span class="ic">{d["emoji"]}</span>'
                  f'<h3>{html.escape(d["name"])}</h3><em class="s-{worst[d["id"]]}">{STATUS_PL[worst[d["id"]]]}</em></header>'
                  f'<div class="kpis">{stats}</div><ul>{rows}</ul>'
                  f'<label class="more" for="{d["tab"]}">Szczegóły →</label></article>')

    f = props["funnel"]
    top = max(f + [1])
    fsteps = [("Zasięg Instagram (7 dni)", f[0]), ("Wejścia na profil", f[1]), ("Kliknięcia w link", f[2])]
    funnel = "".join(f'<div class="fs"><span>{n}</span><div class="ft"><div style="width:{max(2, 100 * v / top):.1f}%"></div></div><b>{_num(v)}</b></div>'
                     for n, v in fsteps)
    funnel += (f'<div class="fs g"><span>Google: wyświetlenia → kliknięcia</span><div class="ft"><div style="width:100%"></div></div>'
               f'<b>{_num(g.get("impressions"))} → {_num(g.get("clicks"))}</b></div>' if g else "")

    try:
        import mailer
        ms = mailer.summary()
    except Exception:
        ms = {}
    if ms.get("form_opens"):
        funnel += (f'<div class="fs g"><span>Formularz checklist: wyświetlenia → zapisy</span><div class="ft"><div style="width:100%"></div></div>'
                   f'<b>{_num(ms["form_opens"])} → {_num(ms["form_signups"])}</b></div>')
    jr = "".join(f'<li class="s-{s}"><span>{e}</span><b>{html.escape(n)}</b><p>{html.escape(l)}</p></li>' for e, n, l, s in journal(bots, today))
    tl_html = "".join(f'<li class="{"done" if x["done"] else "todo"}" data-m="{x["m"]}"><time>{x["t"]}</time><span>{x["e"]}</span>'
                      f'<p>{html.escape(x["n"])}</p><b>{"✓" if x["done"] else "…"}</b></li>' for x in tl)
    return (f'<div class="eco"><section class="hero"><div class="hl"><p class="kick">Ekosystem Złote Studio · {today.strftime("%d.%m.%Y")}</p>'
            f'<h2>{html.escape(finding)}</h2><div class="pills"><span class="p-ok">● {ok} pracuje</span>'
            f'<span class="p-warn">● {warn} do sprawdzenia</span><span class="p-wait">● {wait} czeka na dane</span></div></div>'
            f'<div class="kpirow">{tiles}</div></section>'
            f'<div class="stage"><div class="stage-top"><b>Biuro · dane z {html.escape(_stamp())}</b><span id="clock"></span></div>'
            '<div class="svgwrap"><svg id="office" viewBox="0 0 1595 760" role="img" aria-label="Animowane biuro robotów Złote Studio"></svg></div>'
            '<p class="small" style="margin:6px 8px 0">Liczby w dymkach i na ścianach to prawdziwe dane z ostatniego przebiegu automatu (raport odświeża się raz dziennie). Ruch robotów to animacja pokazująca, jak dane płyną między działami – nie zapis na żywo.</p>'
            '<div id="botcard" class="botcard"><p class="hint">Kliknij robota, żeby zobaczyć, co robi i jakie ma liczby. Kliknij pokój, żeby przejść do jego karty.</p></div></div>'
            f'<div class="two"><section class="panel2"><h2>Dzień automatu</h2><ol class="tl">{tl_html}</ol>'
            '<p class="small">Godziny są orientacyjne: GitHub uruchamia automat co 15 minut, publikacja czeka na swoją minutę.</p></section>'
            f'<section class="panel2"><h2>Lejek: od zasięgu do kliknięcia</h2>{funnel}'
            '<p class="small">Sprzedaże widać w panelu sklepu – linki mają oznaczenie źródła.</p></section></div>'
            f'<h2 class="eh">Działy</h2><div class="depts">{cards}</div>'
            f'<section class="journal"><h2 class="eh">Co dziś mówią roboty</h2><ul>{jr}</ul></section>'
            f'<script>window.ECO={data};</script><script>{JS}</script></div>')


CSS = """
.eco{--g:#113d34;--g2:#1d5a4b;--gold:#e6c36a;--cream:#f7f1e2;font-feature-settings:"tnum"}
.eco h2,.eco h3,.eco .kpi strong{font-family:Outfit,system-ui,sans-serif}
.eco .hero{display:grid;grid-template-columns:minmax(0,1fr);gap:18px;background:radial-gradient(120% 140% at 0% 0%,#24705d 0%,var(--g) 55%,#0c2c25 100%);
color:var(--cream);border-radius:22px;padding:clamp(18px,3vw,30px);margin:14px 0;overflow:hidden;position:relative}
.eco .hero:after{content:"";position:absolute;right:-60px;top:-60px;width:220px;height:220px;border-radius:50%;background:radial-gradient(circle,#e6c36a44,transparent 70%)}
.eco .kick{margin:0;color:var(--gold);font-weight:600;font-size:14px}
.eco .hero h2{margin:6px 0 10px;font-size:clamp(24px,3.4vw,36px);line-height:1.1;font-weight:700;max-width:820px}
.pills{display:flex;flex-wrap:wrap;gap:8px}.pills span{background:#ffffff14;border-radius:999px;padding:5px 12px;font-size:14px}
.p-ok{color:#7ee2a8}.p-warn{color:#ffd166}.p-wait{color:#c9d2da}
.kpirow{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:10px;position:relative;z-index:1}
.kpi{background:#ffffff12;border:1px solid #ffffff1f;border-radius:16px;padding:12px 14px;color:var(--cream)}
.kpi small{display:block;font-size:13px;color:#e9dfc7}.kpi strong{display:block;font-size:30px;line-height:1.15;margin:2px 0}
.kpi em{font-style:normal;font-size:13px;display:block}.kpi em.up{color:#7ee2a8}.kpi em.down{color:#ff9b8f}.kpi em.flat{color:#e9dfc7}
.kpi .spark{display:block;width:100%;height:30px;margin-top:6px;color:var(--gold)}
.stage{background:#fff;border-radius:22px;padding:12px;box-shadow:0 10px 30px #113d3414}
.stage-top{display:flex;justify-content:space-between;align-items:center;padding:4px 8px 10px;font-size:15px}
.stage-top b:before{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;background:#1b8a5a;margin-right:8px}
@keyframes rec{50%{opacity:.25}}#clock{color:#666;font-variant-numeric:tabular-nums}
.svgwrap{overflow-x:auto;border-radius:14px}#office{width:100%;min-width:900px;height:auto;display:block;will-change:transform;contain:layout paint}
#office .bot,#office .room{cursor:pointer}#office .bot:focus{outline:none}
@keyframes roomin{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
#office .room{animation:roomin .7s cubic-bezier(.2,.8,.2,1) both;transform-box:fill-box}
#office .bot{transition:filter .2s}#office .bot:hover,#office .bot:focus-visible{filter:drop-shadow(0 0 6px #e6c36a) brightness(1.07)}
#office .edge{transition:stroke-width .2s}#office .room:hover .edge,#office .room:focus-visible .edge{stroke-width:5}
.botcard{margin:12px 4px 4px;padding:16px 18px;border-radius:16px;background:#faf8f3;min-height:70px;font-size:16px;border-left:6px solid var(--bc,#e6c36a);transition:border-color .3s}
.botcard .hint{margin:0;color:#666}.botcard h3{margin:0 0 4px;font-size:21px}.botcard .role{margin:4px 0 8px;color:#444}
.botcard ul{margin:8px 0;padding-left:20px}.botcard .chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
.botcard .chips div{background:#fff;border-radius:12px;padding:8px 12px;box-shadow:0 2px 8px #0000000a}
.botcard .chips strong{display:block;font-size:20px;font-family:Outfit,system-ui,sans-serif}.botcard .chips small{color:#666}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:14px;margin-top:14px}
.panel2{background:#fff;border-radius:20px;padding:18px 20px;margin:0}.panel2 h2{margin:0 0 12px;font-size:20px}
.small{font-size:13px;color:#777;margin:10px 0 0}
.tl{list-style:none;margin:0;padding:0;position:relative}.tl:before{content:"";position:absolute;left:58px;top:8px;bottom:8px;width:2px;background:#e8e2d4}
.tl li{display:grid;grid-template-columns:48px 26px minmax(0,1fr) 24px;gap:10px;align-items:center;padding:7px 0;position:relative}
.tl time{font-weight:700;font-variant-numeric:tabular-nums;color:#555}.tl span{font-size:18px;z-index:1;background:#fff;text-align:center;border-radius:50%}
.tl p{margin:0;font-size:15px}.tl b{width:22px;height:22px;border-radius:50%;display:grid;place-items:center;font-size:13px}
.tl .done b{background:#1b8a5a;color:#fff}.tl .todo b{background:#eef1f4;color:#778}.tl .now p{font-weight:700}
.tl .nowline{position:absolute;left:0;right:0;height:0;border-top:2px dashed #e53935}.tl .nowline:after{content:"teraz";position:absolute;right:0;top:-18px;font-size:12px;color:#e53935;font-weight:700}
.fs{display:grid;grid-template-columns:minmax(0,190px) minmax(0,1fr) auto;gap:10px;align-items:center;margin:10px 0;font-size:15px}
.ft{background:#f1ece0;border-radius:999px;height:14px;overflow:hidden}.ft div{height:100%;border-radius:999px;background:linear-gradient(90deg,#1d5a4b,#113d34)}
.fs.g .ft div{background:linear-gradient(90deg,#4f8ff0,#2f6fd6)}.fs b{font-family:Outfit,system-ui,sans-serif;font-size:17px}
.eh{margin:26px 0 12px;font-size:24px}
.depts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:14px}
.dept{background:#fff;border-radius:20px;padding:18px;box-shadow:0 6px 20px #113d340d;position:relative;overflow:hidden;transition:transform .2s,box-shadow .2s}
.dept:hover{transform:translateY(-2px);box-shadow:0 12px 28px #113d341a}
.dept:before{content:"";position:absolute;inset:0 0 auto 0;height:70px;background:linear-gradient(180deg,color-mix(in srgb,var(--dc) 16%,#fff),#fff)}
.dept>*{position:relative}.dept.flash{box-shadow:0 0 0 3px var(--dc)}
.dept header{display:flex;align-items:center;gap:10px}.dept .ic{font-size:24px;width:42px;height:42px;display:grid;place-items:center;border-radius:12px;background:#fff;box-shadow:0 2px 8px #0000000f}
.dept h3{margin:0;font-size:18px;flex:1}
.dept em{font-style:normal;font-size:12px;font-weight:700;padding:4px 10px;border-radius:20px}
.kpis{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}.kpis div{background:#faf8f3;border-radius:12px;padding:6px 12px}
.kpis strong{display:block;font-size:22px;font-family:Outfit,system-ui,sans-serif}.kpis small{color:#666;font-size:13px}
.dept ul{list-style:none;margin:0;padding:0}.dept li{display:grid;grid-template-columns:12px minmax(0,1fr);column-gap:10px;padding:8px 6px;border-bottom:1px solid #f0ece2;cursor:pointer;border-radius:8px}
.dept li:hover{background:#faf8f3}
.dept li i{width:10px;height:10px;border-radius:50%;margin-top:6px;grid-row:span 2}.dept li b{font-size:15px}.dept li span{font-size:14px;color:#555}
.dept .more{display:inline-block;margin-top:12px;color:var(--dc);font-weight:700;cursor:pointer}
.s-ok i{background:#1b8a5a}em.s-ok{background:#e3f4ea;color:#1b6b45}
.s-warn i{background:#e0a100}em.s-warn{background:#fff3cf;color:#8a6200}
.s-bad i{background:#c62828}em.s-bad{background:#fde4e4;color:#a11}
.s-wait i,.s-info i{background:#9aa5b1}em.s-wait,em.s-info{background:#eef1f4;color:#556}
.journal ul{list-style:none;margin:0;background:#fff;border-radius:20px;padding:6px 18px}
.journal li{display:grid;grid-template-columns:36px minmax(0,180px) minmax(0,1fr);gap:10px;align-items:center;padding:10px 0;border-bottom:1px solid #f0ece2}
.journal li:last-child{border:0}.journal li span{font-size:22px}.journal li p{margin:0;color:#444;font-size:15px}
@media(max-width:640px){.journal li{grid-template-columns:32px minmax(0,1fr)}.journal li p{grid-column:2}.fs{grid-template-columns:minmax(0,1fr) auto}.fs .ft{grid-column:1/-1;grid-row:2}}
@media(prefers-reduced-motion:reduce){.stage-top b:before{animation:none}.dept{transition:none}#office .room{animation:none}}
"""

JS = r"""
{
const D=window.ECO,svg=document.getElementById('office'),NS='http://www.w3.org/2000/svg';
const reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
function el(t,a,p){const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);(p||svg).appendChild(e);return e}
function tx(x,y,s,a,p){const e=el('text',Object.assign({x:x,y:y},a||{}),p);e.textContent=s;return e}
const LAMP={ok:'#2ecc71',warn:'#f5b301',bad:'#e53935',info:'#5b8def',wait:'#9aa5b1'};
const R={social:[20,20],biuro:[415,20],google:[810,20],pinterest:[20,500],raporty:[415,500],lejek:[810,500],studio:[1205,20]},W=370,H=240,VW=1595;
const P=D.props||{};
// ---------- pora dnia (prawdziwa godzina w Polsce)
function hourPL(){try{return Number(new Intl.DateTimeFormat('pl-PL',{hour:'numeric',hour12:false,timeZone:'Europe/Warsaw'}).format(new Date()))}catch(e){return new Date().getHours()}}
const hr=hourPL(),night=hr<6||hr>=20,dusk=!night&&(hr<8||hr>=17);
const SKY=night?['#0d1b3d','#24365f']:dusk?['#f6a15b','#7d6db8']:['#7fc6f2','#cfeeff'];
const defs=el('defs',{});
function grad(id,c1,c2,vert){const g=el('linearGradient',Object.assign({id:id},vert===false?{x2:1,y2:0}:{x2:0,y2:1}),defs);el('stop',{offset:0,'stop-color':c1},g);el('stop',{offset:1,'stop-color':c2},g);return 'url(#'+id+')'}
grad('sky',SKY[0],SKY[1]);grad('wood','#c99a63','#a7743f');grad('tbl','#b07b45','#8a5a33');grad('desk','#e7d6b3','#cdb58a');
grad('glass','#ffffff','#ffffff00');grad('cone','#fff6c8','#fff6c800');
const tp=el('pattern',{id:'tile',width:28,height:14,patternUnits:'userSpaceOnUse'},defs);el('rect',{width:28,height:14,fill:'#f6efe0'},tp);
el('path',{d:'M0 13.5H28M14 0V14',stroke:'#e7dcc6','stroke-width':1},tp);
const LIGHT=night?.55:dusk?.32:.13,clouds=[],clocks=[],lamps=[],plants=[];let wid=0;
const sh=el('filter',{id:'sh',x:'-20%',y:'-20%',width:'140%',height:'140%'},defs);el('feDropShadow',{dx:0,dy:4,stdDeviation:4,'flood-color':'#3b2a12','flood-opacity':.18},sh);
// ---------- podłoga i korytarz
el('rect',{x:0,y:0,width:VW,height:760,fill:'#efe6d3'});
const fl=el('pattern',{id:'pl',width:120,height:24,patternUnits:'userSpaceOnUse'},defs);
el('rect',{width:120,height:24,fill:'#d8b98a'},fl);el('path',{d:'M0 23.5H120M60 0V24',stroke:'#c7a473','stroke-width':1},fl);
el('rect',{x:0,y:268,width:VW,height:224,fill:'url(#pl)'});
el('rect',{x:0,y:268,width:VW,height:224,fill:'#fff',opacity:night?.0:.08});
if(night)el('rect',{x:0,y:268,width:VW,height:224,fill:'#0d1b3d',opacity:.2});
// dywan pod stołem
el('ellipse',{cx:600,cy:388,rx:250,ry:92,fill:'#113d34',opacity:.9});el('ellipse',{cx:600,cy:388,rx:236,ry:82,fill:'none',stroke:'#e6c36a','stroke-width':2,opacity:.7});
// rośliny w korytarzu
function plant(x,y,s){const g=el('g',{transform:'translate('+x+','+y+') scale('+(s||1)+')'});plants.push([g,x,y,s||1]);el('ellipse',{cx:0,cy:26,rx:20,ry:5,fill:'#0002'},g);
 el('path',{d:'M-14 0 L14 0 L10 26 L-10 26 Z',fill:'#c4683b'},g);el('rect',{x:-15,y:-3,width:30,height:6,rx:2,fill:'#d97c4b'},g);
 [[-14,-30,-35],[12,-34,30],[0,-44,0],[-20,-14,-60],[20,-16,60]].forEach(function(l){el('ellipse',{cx:l[0],cy:l[1],rx:8,ry:20,fill:'#2f8a57',transform:'rotate('+l[2]+' '+l[0]+' '+l[1]+')'},g)});
 el('ellipse',{cx:2,cy:-40,rx:4,ry:14,fill:'#4fb37a',transform:'rotate(8 2 -40)'},g)}
plant(40,420);plant(1160,420);plant(1555,420);plant(300,452,.8);plant(900,452,.8);
// ---------- stół narad z krzesłami i hologramem planu
[[-200,0],[200,0],[-120,-62],[120,-62],[-120,62],[120,62]].forEach(function(c){el('ellipse',{cx:600+c[0],cy:388+c[1],rx:22,ry:12,fill:'#264f45'})});
el('ellipse',{cx:600,cy:396,rx:186,ry:56,fill:'#0003'});
el('ellipse',{cx:600,cy:384,rx:180,ry:52,fill:'url(#tbl)'});
el('ellipse',{cx:600,cy:378,rx:172,ry:46,fill:'url(#wood)'});
el('ellipse',{cx:600,cy:372,rx:150,ry:30,fill:'none',stroke:'#ffffff40','stroke-width':2});
tx(600,421,'Stół narad',{'text-anchor':'middle','font-size':13,'font-weight':700,fill:'#fff3dc',opacity:.9});
// hologram planu
const holo=el('g',{opacity:.95});
el('path',{d:'M530 380 L490 360 L710 360 L670 380 Z',fill:'#7ff3ff',opacity:.18},holo);
el('rect',{x:490,y:296,width:220,height:64,rx:10,fill:'#0b2f3a',opacity:.82,stroke:'#7ff3ff','stroke-width':1.5},holo);
const ring=el('ellipse',{cx:600,cy:372,rx:128,ry:22,fill:'none',stroke:'#7ff3ff','stroke-width':2,'stroke-dasharray':'14 10',opacity:.55});
const scan=el('rect',{x:492,y:298,width:216,height:3,fill:'#7ff3ff',opacity:.35},holo);
tx(502,311,'Plan na najbliższe dni',{'font-size':12,'font-weight':700,fill:'#7ff3ff'},holo);
(P.plan||[]).slice(0,3).forEach(function(r,i){tx(502,325+i*13,r[0]+'  '+r[1]+' · '+r[2],{'font-size':11,fill:'#d9fbff'},holo)});
const deptBy={};D.depts.forEach(function(d){deptBy[d.id]=d});
// ---------- pokoje
function windowAt(x,y,w,h,p){el('rect',{x:x-3,y:y-3,width:w+6,height:h+6,rx:5,fill:'#fff'},p);el('rect',{x:x,y:y,width:w,height:h,rx:3,fill:'url(#sky)'},p);
 const cid='wc'+(wid++),cp=el('clipPath',{id:cid},defs);el('rect',{x:x,y:y,width:w,height:h,rx:3},cp);
 const cg=el('g',{'clip-path':'url(#'+cid+')'},p),cl=el('g',{},cg);
 [[0,h*0.35,1],[w*0.55,h*0.72,.75]].forEach(function(c){const g2=el('g',{transform:'translate('+c[0]+','+c[1]+') scale('+c[2]+')',opacity:night?.22:.92},cl);
  el('ellipse',{cx:10,cy:0,rx:12,ry:5,fill:'#fff'},g2);el('ellipse',{cx:4,cy:-3,rx:7,ry:5,fill:'#fff'},g2);el('ellipse',{cx:14,cy:-4,rx:6,ry:4,fill:'#fff'},g2)});
 clouds.push([cl,x,w,Math.random()*200,y]);
 if(night){for(let i=0;i<5;i++)el('circle',{cx:x+6+((i*37)%(w-12)),cy:y+5+((i*23)%(h-10)),r:1.2,fill:'#fff'},p);el('circle',{cx:x+w-12,cy:y+11,r:6,fill:'#f4f1d0'},p)}
 else if(!dusk){el('circle',{cx:x+w-14,cy:y+12,r:7,fill:'#ffe066'},p);el('ellipse',{cx:x+18,cy:y+h-10,rx:14,ry:5,fill:'#fff',opacity:.9},p)}
 else el('circle',{cx:x+w/2,cy:y+h-4,r:9,fill:'#ffcf6b'},p);
 el('path',{d:'M'+(x+w/2)+' '+y+'V'+(y+h)+'M'+x+' '+(y+h/2)+'H'+(x+w),stroke:'#fff','stroke-width':2},p);
 el('path',{d:'M'+(x+4)+' '+(y+h-4)+'L'+(x+w*0.45)+' '+(y+4),stroke:'#ffffff55','stroke-width':6},p)}
function wallProp(d,x,y,p){const c=d.color;
 if(d.id==='social'){el('rect',{x:x+250,y:y+44,width:46,height:82,rx:8,fill:'#1d2733'},p);el('rect',{x:x+254,y:y+52,width:38,height:66,rx:4,fill:c},p);
  tx(x+273,y+70,'POST',{'text-anchor':'middle','font-size':9,'font-weight':700,fill:'#fff'},p);
  const t=(P.post||'').slice(0,40);[t.slice(0,10),t.slice(10,20),t.slice(20,30)].forEach(function(l,i){tx(x+273,y+84+i*10,l,{'text-anchor':'middle','font-size':7,fill:'#fff'},p)});
  el('path',{d:'M'+(x+258)+' '+(y+112)+'h10m6 0h10',stroke:'#fff','stroke-width':2},p)}
 if(d.id==='biuro'){el('rect',{x:x+222,y:y+44,width:128,height:84,rx:6,fill:'#fff',stroke:'#d9cfb8'},p);tx(x+230,y+58,'Strategie',{'font-size':10,'font-weight':700,fill:'#333'},p);
  (P.strategies||[]).slice(0,6).forEach(function(s,i){el('rect',{x:x+230,y:y+64+i*10,width:Math.max(4,s[1]*110),height:6,rx:3,fill:c,opacity:.85},p)})}
 if(d.id==='google'){el('rect',{x:x+200,y:y+52,width:150,height:28,rx:14,fill:'#fff',stroke:'#cfd8e8'},p);el('circle',{cx:x+216,cy:y+66,r:5,fill:'none',stroke:c,'stroke-width':2},p);
  tx(x+226,y+70,(P.phrase||'jak zrobić budżet domowy').slice(0,22),{'font-size':10,fill:'#333'},p);
  [[0,30,c],[1,48,'#2ecc71'],[2,22,'#f5b301']].forEach(function(b){el('rect',{x:x+214+b[0]*40,y:y+120-b[1],width:26,height:b[1],rx:3,fill:b[2],opacity:.8},p)})}
 if(d.id==='pinterest'){el('rect',{x:x+226,y:y+44,width:124,height:84,rx:6,fill:'#c8a27a'},p);
  for(let i=0;i<8;i++){const px=x+234+(i%4)*29,py=y+52+Math.floor(i/4)*36;el('rect',{x:px,y:py,width:22,height:30,rx:3,fill:['#fff','#ffe1e1','#fff4d6','#e5f3ff'][i%4]},p);el('circle',{cx:px+11,cy:py+2,r:3,fill:c},p)}
  tx(x+288,y+142,(P.pins||0)+' pinów',{'text-anchor':'middle','font-size':11,'font-weight':700,fill:'#7a1a1a'},p)}
 if(d.id==='raporty'){el('rect',{x:x+212,y:y+44,width:140,height:86,rx:8,fill:'#1d2733'},p);tx(x+222,y+60,'Obserwujący IG',{'font-size':10,fill:'#cfd6ff'},p);
  const v=P.followers||[];if(v.length>1){const lo=Math.min.apply(0,v),hi=Math.max.apply(0,v)||1,r=(hi-lo)||1;
   el('polyline',{points:v.map(function(n,i){return (x+222+i*120/(v.length-1)).toFixed(1)+','+(y+120-(n-lo)/r*44).toFixed(1)}).join(' '),fill:'none',stroke:'#e6c36a','stroke-width':2.5,'stroke-linejoin':'round'},p);
   tx(x+342,y+60,String(v[v.length-1]),{'text-anchor':'end','font-size':13,'font-weight':700,fill:'#fff'},p)}}
 if(d.id==='studio'){el('rect',{x:x+212,y:y+44,width:140,height:86,rx:8,fill:'#1d1d1d'},p);el('rect',{x:x+218,y:y+50,width:128,height:66,rx:4,fill:'#3b2c08'},p);
  el('path',{d:'M'+(x+274)+' '+(y+70)+'l18 13 -18 13Z',fill:'#e6c36a'},p);tx(x+282,y+126,'Złotek: '+((P.studio&&P.studio.views!=null)?P.studio.views+' wyśw./Reels':'na antenie'),{'text-anchor':'middle','font-size':9,'font-weight':700,fill:'#fff'},p);
  el('circle',{cx:x+344,cy:y+52,r:4,fill:'#e53935'},p)}
 if(d.id==='lejek'){const f=P.funnel||[0,0,0],m=Math.max(f[0],1);
  f.forEach(function(n,i){const w=40+90*Math.sqrt(n/m);el('rect',{x:x+285-w/2,y:y+46+i*28,width:w,height:22,rx:6,fill:c,opacity:1-i*0.22},p);
   tx(x+285,y+61+i*28,String(n),{'text-anchor':'middle','font-size':11,'font-weight':700,fill:'#fff'},p)})}}
D.depts.forEach(function(d){const o=R[d.id],x=o[0],y=o[1],top=y<200;
 const room=el('g',{'class':'room',tabindex:0,role:'button','aria-label':d.name,style:'animation-delay:'+(D.depts.indexOf(d)*90)+'ms'});
 el('rect',{x:x+1,y:y+6,width:W,height:H,rx:20,fill:'#3b2a12',opacity:.10},room);el('rect',{x:x,y:y,width:W,height:H,rx:20,fill:'#fffdf8'},room);
 el('rect',{x:x,y:y+34,width:W,height:112,fill:d.color,opacity:.10},room);
 const fp='M'+(x+2)+' '+(y+146)+'H'+(x+W-2)+'V'+(y+H-20)+'a18 18 0 0 1 -18 18H'+(x+20)+'a18 18 0 0 1 -18 -18Z';
 el('path',{d:fp,fill:'url(#tile)'},room);el('path',{d:fp,fill:d.color,opacity:.05},room);
 el('rect',{x:x+1,y:y+143,width:W-2,height:5,fill:shade(d.color,-0.2),opacity:.35},room);
 el('rect',{x:x,y:y,width:W,height:H,rx:20,fill:'none',stroke:d.color,'stroke-width':3,'class':'edge'},room);
 el('path',{d:'M'+x+' '+(y+34)+'V'+(y+20)+'a20 20 0 0 1 20 -20H'+(x+W-20)+'a20 20 0 0 1 20 20V'+(y+34)+'Z',fill:d.color},room);
 tx(x+18,y+23,d.emoji+'  '+d.name,{'font-size':16,'font-weight':700,fill:'#fff','font-family':'Outfit,system-ui,sans-serif'},room);
 windowAt(x+22,y+46,70,46,room);windowAt(x+108,y+46,70,46,room);
 if(night){el('ellipse',{cx:x+W/2,cy:y+150,rx:170,ry:70,fill:'#fff3b0',opacity:.18},room)}
 wallProp(d,x,y,room);
 [x+100,x+190].forEach(function(lx){el('line',{x1:lx,y1:y+34,x2:lx,y2:y+41,stroke:'#555','stroke-width':1.5},room);
  el('path',{d:'M'+(lx-6)+' '+(y+47)+'L'+(lx-58)+' '+(y+H-8)+'H'+(lx+58)+'L'+(lx+6)+' '+(y+47)+'Z',fill:'url(#cone)',opacity:LIGHT,'pointer-events':'none'},room);
  el('path',{d:'M'+(lx-9)+' '+(y+48)+'a9 7 0 0 1 18 0Z',fill:shade(d.color,-0.15)},room);
  el('circle',{cx:lx,cy:y+48,r:2.6,fill:'#fff3b0'},room);});
 const ck=el('g',{transform:'translate('+(x+W-24)+','+(y+17)+')'},room);el('circle',{r:10,fill:'#fff',opacity:.95},ck);el('circle',{r:10,fill:'none',stroke:'#00000022'},ck);
 clocks.push([el('line',{x1:0,y1:0,x2:0,y2:-5,stroke:'#222','stroke-width':2,'stroke-linecap':'round'},ck),el('line',{x1:0,y1:0,x2:0,y2:-8,stroke:'#444','stroke-width':1.2,'stroke-linecap':'round'},ck),
  el('line',{x1:0,y1:1.5,x2:0,y2:-8.5,stroke:'#e53935','stroke-width':.7},ck)]);el('circle',{r:1.4,fill:'#222'},ck);
 el('rect',{x:x+W/2-36,y:top?y+H-5:y-3,width:72,height:8,rx:3,fill:'#d8b98a'},room);
 const go=function(){const c=document.getElementById('dept-'+d.id);if(c){c.scrollIntoView({behavior:reduce?'auto':'smooth',block:'center'});c.classList.add('flash');setTimeout(function(){c.classList.remove('flash')},1400)}};
 room.addEventListener('click',go);room.addEventListener('keydown',function(e){if(e.key==='Enter')go()})});
// ---------- scena Złotka (gwiazda studia) pod pokojem Studia
{const sx=1205,sy=500,sg=el('g',{'class':'room',tabindex:0,role:'button','aria-label':'Złotek – gwiazda Studia'});
 el('rect',{x:sx,y:sy,width:W,height:H,rx:20,fill:'#2a1f0a'},sg);
 for(let i=0;i<9;i++)el('rect',{x:sx+i*W/9,y:sy,width:W/18,height:H-40,fill:'#7a1f1f',opacity:.55},sg);
 el('path',{d:'M'+(sx+W/2-30)+' '+(sy+4)+'L'+(sx+W/2-150)+' '+(sy+H-30)+'H'+(sx+W/2+150)+'L'+(sx+W/2+30)+' '+(sy+4)+'Z',fill:'#fff6c8',opacity:.18},sg);
 el('ellipse',{cx:sx+W/2,cy:sy+H-34,rx:150,ry:20,fill:'#c99a63'},sg);el('ellipse',{cx:sx+W/2,cy:sy+H-38,rx:150,ry:20,fill:'#e0b77f'},sg);
 const zi=el('image',{href:'zlotek.png',x:sx+W/2-58,y:sy+28,width:116,height:200},sg);
 tx(sx+W/2,sy+H-10,'⭐ Złotek – gwiazda studia',{'text-anchor':'middle','font-size':13,'font-weight':700,fill:'#e6c36a'},sg);
 window._zl=zi;sg.addEventListener('click',function(){const c=document.getElementById('dept-studio');if(c){c.scrollIntoView({behavior:reduce?'auto':'smooth',block:'center'})}})}
// ---------- odkurzacz krąży wokół dywanu
const vac=el('g',{});el('ellipse',{cx:0,cy:3,rx:15,ry:5,fill:'#0002'},vac);el('ellipse',{cx:0,cy:0,rx:14,ry:7,fill:'#2b3440'},vac);
el('ellipse',{cx:0,cy:-2,rx:12,ry:5,fill:'#3c4756'},vac);const vacL=el('circle',{cx:0,cy:-2,r:2,fill:'#2ecc71'},vac);
const trail=el('g',{'pointer-events':'none'});
// ---------- roboty
const bots=[],byId={};D.bots.forEach(function(b){byId[b.id]=b});
D.depts.forEach(function(d){const m=D.bots.filter(function(b){return b.dept===d.id}),o=R[d.id],n=m.length;
 m.forEach(function(b,i){const x=o[0]+W*(i+1)/(n+1),y=o[1]+182;
  el('ellipse',{cx:x,cy:y-30,rx:16,ry:6,fill:'#5a4630',opacity:.5});
  el('rect',{x:x-32,y:y-64,width:64,height:12,rx:4,fill:'url(#desk)'});el('rect',{x:x-30,y:y-52,width:60,height:6,fill:'#b89b6a'});
  el('rect',{x:x-28,y:y-46,width:4,height:16,fill:'#9b7f52'});el('rect',{x:x+24,y:y-46,width:4,height:16,fill:'#9b7f52'});
  el('rect',{x:x-15,y:y-86,width:30,height:21,rx:3,fill:'#1d2733'});el('rect',{x:x-3,y:y-66,width:6,height:4,fill:'#1d2733'});
  const scr=el('rect',{x:x-12,y:y-83,width:24,height:15,rx:2,fill:d.color,opacity:.8});
  const bars=[0,1,2].map(function(k){return el('rect',{x:x-9+k*7,y:y-72,width:4,height:3,fill:'#fff',opacity:.9})});
  const kb=el('rect',{x:x-11,y:y-61,width:22,height:4,rx:1.5,fill:'#3a4350'});
  b.home=[x,y];b.pos=[x,y];b.scr=scr;b.bars=bars;b.kb=kb;b.kbc=shade(d.color,0.25);b.color=d.color;b.busy=false;b.path=null;draw(b);bots.push(b)})});
const fx=el('g',{'pointer-events':'none'}),parts=[];
function part(kind,x,y,o){const e=kind==='t'?tx(x,y,o.s,{'text-anchor':'middle','font-size':o.fs||9,'font-weight':700,fill:o.c,'font-family':'monospace'},o.p||fx)
 :el('ellipse',{cx:x,cy:y,rx:o.r||2.5,ry:o.ry||o.r||2.5,fill:o.c},o.p||fx);parts.push({e:e,x:x,y:y,vx:o.vx||0,vy:o.vy||0,g:o.g||0,life:o.life,max:o.life,k:kind,o0:o.o0||1});return e}
function burst(x,y,c){if(parts.length>160)return;for(let i=0;i<12;i++){const a=i/12*6.283+Math.random()*.4,v=.05+Math.random()*.09;part('c',x,y-10,{c:i%3?c:'#e6c36a',r:2+Math.random()*1.8,vx:Math.cos(a)*v,vy:Math.sin(a)*v-.05,g:.00018,life:650+Math.random()*300})}
 part('t',x,y-62,{s:'+1',c:c,fs:13,vy:-.03,life:900})}
function draw(b){
 const gid='bg'+b.id;grad(gid,b.color,shade(b.color,-0.25));
 const gg=el('g',{'class':'bot',tabindex:0,role:'button','aria-label':b.name});
 b.shadow=el('ellipse',{cx:0,cy:30,rx:18,ry:5,fill:'#0003'},gg);
 b.halo=(b.status==='warn'||b.status==='bad')?el('ellipse',{cx:0,cy:30,rx:24,ry:7,fill:'none',stroke:LAMP[b.status],'stroke-width':2},gg):null;
 const body=el('g',{},gg);
 b.legL=el('rect',{x:-10,y:14,width:7,height:14,rx:3,fill:'#56606b'},body);b.legR=el('rect',{x:3,y:14,width:7,height:14,rx:3,fill:'#56606b'},body);
 el('rect',{x:-16,y:-10,width:32,height:28,rx:10,fill:'url(#'+gid+')'},body);
 el('path',{d:'M-12 -8 Q0 -12 12 -8',stroke:'#ffffff80','stroke-width':2,fill:'none'},body);
 el('rect',{x:-9,y:-1,width:18,height:10,rx:3,fill:'#0b2f3a'},body);
 b.chest=el('rect',{x:-7,y:4,width:5,height:3,rx:1,fill:'#7ff3ff'},body);
 b.armL=el('rect',{x:-22,y:-6,width:7,height:18,rx:3.5,fill:b.color},body);
 b.armR=el('rect',{x:15,y:-6,width:7,height:18,rx:3.5,fill:b.color},body);
 el('rect',{x:-16,y:-40,width:32,height:28,rx:11,fill:'#f4f6f8',stroke:b.color,'stroke-width':2},body);
 el('path',{d:'M-11 -36 Q0 -40 11 -36',stroke:'#fff','stroke-width':2,fill:'none'},body);
 el('rect',{x:-12,y:-33,width:24,height:13,rx:6.5,fill:'#1d2733'},body);
 b.eyes=[el('circle',{cx:-5,cy:-26.5,r:2.7,fill:'#7ff3ff'},body),el('circle',{cx:5,cy:-26.5,r:2.7,fill:'#7ff3ff'},body)];
 b.mouth=el('path',{d:'M-3 -22.5 Q0 -21.5 3 -22.5',stroke:'#7ff3ff','stroke-width':1.3,fill:'none','stroke-linecap':'round'},body);
 el('line',{x1:0,y1:-40,x2:0,y2:-50,stroke:'#56606b','stroke-width':2},body);
 b.glow=el('circle',{cx:0,cy:-52,r:8,fill:LAMP[b.status]||'#999',opacity:.25},body);
 b.lamp=el('circle',{cx:0,cy:-52,r:4.5,fill:LAMP[b.status]||'#999'},body);
 b.lbl=el('g',{},gg);const nm=b.name.split(' ')[0],lw=nm.length*6.4+14;
 el('rect',{x:-lw/2,y:34,width:lw,height:17,rx:8.5,fill:'#ffffffe6',stroke:'#e4dccb'},b.lbl);tx(0,46,nm,{'text-anchor':'middle','font-size':11,'font-weight':600,fill:'#2d2d2d'},b.lbl);
 b.pk=el('g',{opacity:0},gg);el('rect',{x:-13,y:-4,width:26,height:22,rx:5,fill:'#fff',stroke:'#c9b88f'},b.pk);
 b.pkt=tx(0,12,'',{'text-anchor':'middle','font-size':13},b.pk);
 b.bub=el('g',{opacity:0},gg);b.bubr=el('rect',{x:-90,y:-104,width:180,height:34,rx:13,fill:'#fff',stroke:'#d9cfb8'},b.bub);
 el('path',{d:'M-6 -71 L0 -62 L6 -71 Z',fill:'#fff',stroke:'#d9cfb8'},b.bub);el('rect',{x:-7,y:-73,width:14,height:4,fill:'#fff'},b.bub);
 b.bubt=tx(0,-82,'',{'text-anchor':'middle','font-size':12,fill:'#222'},b.bub);
 if(b.status==='warn'||b.status==='bad'){const ex=el('g',{},gg);el('circle',{cx:20,cy:-42,r:9,fill:LAMP[b.status]},ex);tx(20,-37.5,'!',{'text-anchor':'middle','font-size':13,'font-weight':700,fill:'#fff'},ex)}
 b.g=gg;gg.addEventListener('click',function(ev){ev.stopPropagation();show(b)});gg.addEventListener('keydown',function(e){if(e.key==='Enter')show(b)});
}
function shade(hex,k){const n=parseInt(hex.slice(1),16);let r=n>>16,g=(n>>8)&255,bl=n&255;r=Math.round(r*(1+k));g=Math.round(g*(1+k));bl=Math.round(bl*(1+k));return 'rgb('+r+','+g+','+bl+')'}
function say(b,txt,ms){if(!txt)return;txt=txt.length>36?txt.slice(0,35)+'…':txt;b.bubt.textContent=txt;
 const w=Math.max(80,txt.length*6.3+22),sx=Math.max(8-(b.pos[0]-w/2),Math.min(0,VW-8-(b.pos[0]+w/2)));
 b.bubr.setAttribute('x',-w/2+sx);b.bubr.setAttribute('width',w);b.bubt.setAttribute('x',sx);b.bub.setAttribute('opacity',1);
 clearTimeout(b.bt);b.bt=setTimeout(function(){b.bub.setAttribute('opacity',0)},ms||3200)}
function door(id){const o=R[id];return [o[0]+W/2,o[1]<200?o[1]+H+18:o[1]-18]}
function lane(id){return R[id][1]<200?282:482}
function route(b,target){const a=door(b.dept),ly=lane(b.dept);
 if(target==='table'){const sx=600+(Math.random()*300-150),sy=ly<380?338:452;return [a,[a[0],ly],[sx,ly],[sx,sy],2600,[sx,ly],[a[0],ly],a,b.home]}
 if(target.dept===b.dept){const dd=[target.home[0]+(b.home[0]<=target.home[0]?-46:46),target.home[1]+8];return [[b.home[0],b.home[1]+8],dd,'drop',[b.home[0],b.home[1]+8],b.home]}
 const td=door(target.dept),tl=lane(target.dept),dest=[target.home[0]+(b.home[0]<=target.home[0]?-46:46),target.home[1]],go=[a,[a[0],ly]];
 if(tl!==ly){const cx=Math.abs(a[0]-600)>230?a[0]:Math.abs(td[0]-600)>230?td[0]:330;go.push([cx,ly],[cx,tl])}
 go.push([td[0],tl],td);const back=go.slice().reverse();return go.concat([dest,'drop'],back,[b.home])}
let FLOWS=[['zwiadowca','analityk','🔑','hasła'],['analityk','strateg','📋','ocenione hasła'],['strateg','autor','📝','temat artykułu'],
 ['strateg','tworca','🔑','hasła do posta'],['strateg','magnes','🔑','hasła do pinów'],['statystyki','planista','📊','wyniki postów'],
 ['statystyki','ksiegowy','📊','wyniki'],['ksiegowy','strateg','📒','skuteczność strategii'],['tworca','redaktor','📄','szkic posta'],
 ['redaktor','publikator','✅','gotowy post'],['autor','piny','📰','nowy artykuł'],['magnes','checklisty','🧲','ruch do zapisu'],
 ['straznik','raport','🛡️','wynik obchodu'],['podpowiada','autor','💡','rozbudowa'],['planista','tworca','🗓️','plan na jutro'],
 ['publikator','statystyki','🚀','nowy post'],['indeks','raport','🗂️','stan indeksu'],['tytuly','podpowiada','🏷️','nowy tytuł'],
 ['nadzorca','raport','🩺','kontrola botów'],['nadzorca','autor','⚡','pilny artykuł'],['statystyki','redaktor','🎯','kalibracja ocen'],
 ['podpowiada','odswiezacz','📉','spadki w Google'],['odswiezacz','linkownik','🔄','odświeżony tekst'],['autor','linkownik','🔗','nowy artykuł'],
 ['autor','maile','📰','artykuły tygodnia'],['checklisty','maile','✉️','nowe zapisy'],['maile','statystyki','📬','liczba zapisów'],['autor','ninja','🖼️','nowe obrazki'],['ninja','indeks','⚡','szybsze strony'],
 ['zwiadowca','warsztat','🔑','hasła do druku'],['warsztat','magnes','🖨️','nowy PDF'],['warsztat','linkownik','🔗','nowa strona'],['warsztat','maile','📄','do newslettera'],['zwiadowca','wydawca','🔑','tematy'],['wydawca','raport','📚','propozycja'],['wydawca','katalog','📘','nowy poradnik'],['katalog','magnes','🗂️','dane poradnika'],['mechanik','nadzorca','🔧','naprawy'],['nadzorca','mechanik','🩺','czy działa'],['planista','rezyser','🗓️','plan Reelsów'],['rezyser','scenarzysta','🎬','seria odcinka'],['tworca','scenarzysta','💡','hak i punkty'],['scenarzysta','lektor','📜','kwestie z dowcipem'],['lektor','animator','🎙️','nagrany głos'],['animator','publikator','🎞️','gotowy film'],['statystyki','rezyser','📊','wyniki odcinków']];
FLOWS=FLOWS.filter(function(f){return byId[f[0]]&&byId[f[1]]});
function send(f){const b=byId[f[0]],t=byId[f[1]];if(!b||b.busy||t.busy)return;b.busy=true;b.path=route(b,t);b.step=0;b.pkt.textContent=f[2];b.pk.setAttribute('opacity',1);
 b.onDrop=function(){b.pk.setAttribute('opacity',0);say(t,'📥 '+f[3],2600);t.thanks=900;t.flash=380;burst(t.pos[0],t.pos[1],t.color)};say(b,'Niosę: '+f[3],2000)}
function meeting(){const free=bots.filter(function(b){return !b.busy});if(free.length<3)return;
 for(let i=0;i<3;i++){const b=free.splice(Math.floor(Math.random()*free.length),1)[0];b.busy=true;b.path=route(b,'table');b.step=0;b.pk.setAttribute('opacity',0);b.onDrop=null}
 say(holoBot(),'Narada przy planie!',2200)}
function holoBot(){return bots.filter(function(b){return b.busy})[0]||bots[0]}
let last=performance.now(),fi=0,tFlow=0,tTalk=0,tMeet=9000,tBits=0,tClk=-1e9,fc=0,avg=16,low=window.innerWidth<700,running=false,visible=true;
// zapis atrybutu tylko gdy wartość się zmieniła – przeglądarka nie przerysowuje niepotrzebnie
function sa(e,k,v){const c=e._c||(e._c={});if(c[k]!==v){c[k]=v;e.setAttribute(k,v)}}
function r1(v){return (Math.round(v*2)/2).toString()}
function tick(now){const dt=Math.min(50,now-last);last=now;fc++;avg=avg*0.95+dt*0.05;if(avg>24)low=true;
 tFlow+=dt;tTalk+=dt;tMeet+=dt;
 if(tFlow>1500){tFlow=0;send(FLOWS[fi++%FLOWS.length])}
 if(tTalk>2400){tTalk=0;const b=bots[Math.floor(Math.random()*bots.length)];if(!b.busy&&b.lines.length)say(b,b.lines[Math.floor(Math.random()*b.lines.length)])}
 if(tMeet>16000){tMeet=0;meeting()}
 if(fc%2===0){ // tło: co drugą klatkę
  sa(holo,'opacity',(0.85+0.12*Math.sin(now/500)).toFixed(2));
  sa(ring,'stroke-dashoffset',String(Math.round(-(now/40)%24)));sa(scan,'y',String(Math.round(298+((now/18)%60))));
  clouds.forEach(function(c){const off=((now/90+c[3])%(c[2]+60))-40;sa(c[0],'transform','translate('+Math.round(c[1]+off)+','+c[4]+')')});
  const va=now/9000;sa(vac,'transform','translate('+Math.round(600+292*Math.cos(va))+','+Math.round(388+101*Math.sin(va))+')');sa(vacL,'opacity',Math.sin(now/200)>0?'1':'.3');
  if(!low)plants.forEach(function(q,i){sa(q[0],'transform','translate('+q[1]+','+q[2]+') scale('+q[3]+') rotate('+(Math.round(Math.sin(now/1300+i)*22)/10)+' 0 26)')})}
 if(now-tClk>1000){tClk=now;let t;try{t=new Date(new Date().toLocaleString('en-US',{timeZone:'Europe/Warsaw'}))}catch(e){t=new Date()}
  const hA=(t.getHours()%12+t.getMinutes()/60)*30,mA=t.getMinutes()*6,sA=t.getSeconds()*6;
  clocks.forEach(function(c){sa(c[0],'transform','rotate('+hA+')');sa(c[1],'transform','rotate('+mA+')');sa(c[2],'transform','rotate('+sA+')')})}
 tBits+=dt;if(!low&&tBits>350){tBits=0;const b=bots[Math.floor(Math.random()*bots.length)];if(!b.busy&&parts.length<60)part('t',b.home[0]+(Math.random()*16-8),b.home[1]-88,{s:Math.random()<.5?'0':'1',c:b.color,fs:8,vy:-.025,life:1300,o0:.8})}
 for(let i=parts.length-1;i>=0;i--){const q=parts[i];q.life-=dt;if(q.life<=0){q.e.remove();parts.splice(i,1);continue}
  if(q.vx||q.vy||q.g){q.vy+=q.g*dt;q.x+=q.vx*dt;q.y+=q.vy*dt;
   if(q.k==='t'){sa(q.e,'x',r1(q.x));sa(q.e,'y',r1(q.y))}else{sa(q.e,'cx',r1(q.x));sa(q.e,'cy',r1(q.y))}}
  sa(q.e,'opacity',((q.life/q.max)*q.o0).toFixed(2))}
 const every=low?4:3;
 bots.forEach(function(b,bi){let walking=false;
  if(b.path){const p=b.path[b.step];
   if(b.wait>0){b.wait-=dt}
   else if(p==='drop'){if(b.onDrop)b.onDrop();b.step++;b.wait=700}
   else if(typeof p==='number'){b.wait=p;b.step++}
   else{const dx=p[0]-b.pos[0],dy=p[1]-b.pos[1],d=Math.hypot(dx,dy),s=0.12*dt;walking=true;if(Math.abs(dx)>1)b.face=dx>0?1:-1;
    if(d<=s){b.pos=[p[0],p[1]];b.step++}else{b.pos=[b.pos[0]+dx/d*s,b.pos[1]+dy/d*s]}}
   if(b.step>=b.path.length){b.path=null;b.busy=false;b.pos=b.home.slice()}}
  if(walking&&!low){b.ft=(b.ft||0)+dt;if(b.ft>220&&parts.length<60){b.ft=0;b.side=-(b.side||1);part('c',b.pos[0]+b.side*5,b.pos[1]+28,{c:b.color,r:3,ry:1.5,life:1200,o0:.35,p:trail})}}
  if(b.flash>0)b.flash-=dt;
  sa(b.scr,'fill',b.flash>0?'#fff':b.color);
  const active=walking||b.thanks>0||b.wasActive;b.wasActive=walking||b.thanks>0;
  // spokojni roboty przy biurkach: co kilka klatek, na zmianę (każdy w innej klatce)
  if(!active&&(fc+bi)%every!==0)return;
  const ph=now/110+b.home[0],hop=walking?Math.abs(Math.sin(ph))*-3.5:(b.thanks>0?Math.abs(Math.sin(now/80))*-5:0);if(b.thanks>0)b.thanks-=dt*(active?1:every);
  sa(b.g,'transform','translate('+r1(b.pos[0])+','+r1(b.pos[1]+hop)+')');
  sa(b.shadow,'rx',r1(18+hop));
  if(walking){sa(b.legL,'transform','translate(0,'+r1(Math.sin(ph)*3)+')');sa(b.legR,'transform','translate(0,'+r1(-Math.sin(ph)*3)+')');
   sa(b.armL,'transform','rotate('+Math.round(Math.sin(ph)*28)+' -18 -6)');sa(b.armR,'transform','rotate('+Math.round(-Math.sin(ph)*28)+' 18 -6)')}
  else{const ty=Math.round(Math.sin(now/85+b.home[0])*9);sa(b.armL,'transform','rotate('+(150+ty)+' -18 -6)');sa(b.armR,'transform','rotate('+(-150-ty)+' 18 -6)');
   sa(b.legL,'transform','translate(0,0)');sa(b.legR,'transform','translate(0,0)');
   sa(b.scr,'opacity',(0.6+0.3*Math.abs(Math.sin(now/420+b.home[0]))).toFixed(1));
   sa(b.kb,'fill',Math.sin(now/70+b.home[0]*3)>0.55?b.kbc:'#3a4350');
   b.bars.forEach(function(r,k){const h=Math.round(3+Math.abs(Math.sin(now/260+k*1.7+b.home[0]))*8);sa(r,'height',String(h));sa(r,'y',String(b.home[1]-69-h))})}
  sa(b.chest,'width',String(Math.round(3+Math.abs(Math.sin(now/300+b.home[0]))*11)));
  const blink=((now+b.home[0]*37)%3800)<160;b.eyes.forEach(function(e){sa(e,'r',blink?'0.6':'2.7')});
  const ex=walking?(b.face||0)*1.6:0;sa(b.eyes[0],'cx',String(-5+ex));sa(b.eyes[1],'cx',String(5+ex));
  sa(b.mouth,'d',b.thanks>0?'M-4 -23.5 Q0 -19 4 -23.5':'M-3 -22.5 Q0 -21.5 3 -22.5');
  sa(b.glow,'r',r1(7+3*Math.abs(Math.sin(now/(b.status==='ok'?900:300)))));
  if(b.halo){const k=Math.sin(now/250);sa(b.halo,'rx',r1(23+4*k));sa(b.halo,'opacity',(0.55+0.4*k).toFixed(1))}});
 if(visible&&!document.hidden)requestAnimationFrame(tick);else running=false}
// animacja śpi, gdy biura nie widać (inna zakładka raportu, przewinięta strona, ukryta karta przeglądarki)
function wake(){if(!running&&visible&&!document.hidden&&!reduce){running=true;last=performance.now();requestAnimationFrame(tick)}}
if('IntersectionObserver' in window)new IntersectionObserver(function(es){visible=es[0].isIntersecting;wake()}).observe(svg);
document.addEventListener('visibilitychange',wake);
if(!reduce)wake();else bots.forEach(function(b){b.armL.setAttribute('transform','rotate(150 -18 -6)');b.armR.setAttribute('transform','rotate(-150 18 -6)')});
// ---------- karta robota
const card=document.getElementById('botcard');
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function show(b){const d=deptBy[b.dept];say(b,b.lines[0]||D.status[b.status],3500);card.style.setProperty('--bc',d.color);
 card.innerHTML='<h3>'+b.emoji+' '+esc(b.name)+' <small style="color:'+d.color+'">· '+esc(d.name)+'</small></h3>'+
 '<div class="role">'+esc(b.role)+'</div><div><b style="color:'+(LAMP[b.status])+'">● '+esc(D.status[b.status])+'</b>'+(b.last?' · ostatnio: '+esc(b.last):'')+'</div>'+
 (b.lines.length?'<ul>'+b.lines.map(function(l){return '<li>'+esc(l)+'</li>'}).join('')+'</ul>':'')+
 '<div class="chips">'+b.stats.map(function(s){return '<div><strong>'+esc(s[1]===null?'—':s[1])+'</strong><small>'+esc(s[0])+'</small></div>'}).join('')+'</div>'+
 '<p style="margin:10px 0 0"><label for="'+d.tab+'" style="color:'+d.color+';font-weight:700;cursor:pointer">Szczegóły w zakładce →</label></p>';
 if(window.innerWidth<700)card.scrollIntoView({behavior:reduce?'auto':'smooth',block:'nearest'})}
document.querySelectorAll('.dept li[data-bot]').forEach(function(li){li.addEventListener('click',function(){const b=byId[li.dataset.bot];if(b){show(b);document.querySelector('.stage').scrollIntoView({behavior:reduce?'auto':'smooth'})}})});
// ---------- zegar i linia „teraz” na osi dnia
const clock=document.getElementById('clock');
function nowM(){try{const s=new Intl.DateTimeFormat('pl-PL',{hour:'2-digit',minute:'2-digit',hour12:false,timeZone:'Europe/Warsaw'}).format(new Date());return [s,Number(s.slice(0,2))*60+Number(s.slice(3,5))]}catch(e){const d=new Date();return [d.toTimeString().slice(0,5),d.getHours()*60+d.getMinutes()]}}
function upd(){const n=nowM();clock.textContent=(night?'🌙 ':dusk?'🌇 ':'☀️ ')+'czas w Polsce '+n[0];
 const items=[].slice.call(document.querySelectorAll('.tl li'));items.forEach(function(li){li.classList.remove('now')});
 const old=document.querySelector('.tl .nowline');if(old)old.remove();
 const nxt=items.find(function(li){return Number(li.dataset.m)>n[1]});
 const line=document.createElement('div');line.className='nowline';
 if(nxt){nxt.classList.add('now');line.style.top=(nxt.offsetTop-2)+'px'}else if(items.length){const l=items[items.length-1];line.style.top=(l.offsetTop+l.offsetHeight)+'px'}
 document.querySelector('.tl').appendChild(line)}
upd();setInterval(upd,30000);
}
"""
