"""Nadzorca – szef wszystkich botów. Codziennie (w kroku „learn”) sprawdza, czy każdy bot zrobił swoje,
wykrywa ciche awarie i tam, gdzie się da, sam je naprawia (flagi w data/nadzorca.json czytane przez inne boty).
Czego się nie da naprawić automatem, trafia na górę raportu jako ostrzeżenie z instrukcją.

Naprawy automatyczne:
- blog bez nowego artykułu od 6 dni      → wymusza artykuł przy najbliższym przebiegu (flaga force_blog),
- zwiadowca 3 dni bez podpowiedzi         → przerwa 3 dni (pewnie limit wyszukiwarki), potem sam wraca,
- tematy w kolejce bloga starsze niż 30 dni → pomija je (przeterminowane), żeby nie blokowały nowych,
- rośnie rozmiar strony (limit GitHub Pages 1 GB) → skraca czas trzymania grafik Magnesu.

Umowy (kontrakty) – co ma się dziać i jak często; złamana umowa = naprawa bez udziału człowieka:
- realistyczna makieta (oferta) co najmniej co 5 dni → wymusza ją jutro (flaga force_offer, czyta ją plan),
- każdy rodzaj posta (karuzela, Reels, post) co najmniej co 8 dni → wymusza go jutro (force_format),
- każdy poradnik w postach co najmniej co 21 dni → wymusza go jutro (force_ebook),
- materiał do druku co najmniej co 7 dni → Warsztat robi go dziś (force_druk),
- „odsuwanie w planie”: coś stoi w planie, ale z dnia na dzień przesuwa się dalej i nie wychodzi (tak zginęła
  oferta w grudniu) → wykrywa po 3 przesunięciach i wymusza na jutro,
- „bicie serca” kroków (Linkownik, Ninja szybkości, Warsztat): brak śladu pracy → ostrzeżenie,
- naprawa ponowiona 3× w 14 dni bez skutku → czerwony alarm „naprawa nie pomaga” na górze raportu.
"""
import datetime as dt
import email.utils
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")
STORE = os.path.join(DATA, "nadzorca.json")
PAGES_WARN_MB = 700
PAGES_BAD_MB = 900
OFFER_MAX_GAP = 5     # dni bez realistycznej makiety (plan: co 3–4 dni)
FORMAT_MAX_GAP = 8    # dni bez danego rodzaju posta
EBOOK_MAX_GAP = 21    # dni bez posta o danym poradniku (poboczne poradniki mają z założenia ok. 1 post na 3 tygodnie)
DRUK_MAX_GAP = 7      # dni bez nowego materiału do druku (plan: 2× w tygodniu)
DRIFT_STEPS = 3       # tyle razy z rzędu odsunięte w planie = „odsuwanie”
HEARTBEATS = [  # (id, nazwa, plik, skąd data, ile dni bez pracy to awaria)
    ("hb_linkownik", "Linkownik", "linkownik.json", lambda d: d.get("date"), 2),
    ("hb_ninja", "Ninja szybkości", "szybkosc.json", lambda d: d.get("date"), 2),
    ("hb_warsztat", "Warsztat (research)", "warsztat.json", lambda d: (d.get("log") or [{}])[-1].get("date"), 2),
    ("hb_mechanik", "Mechanik (naprawy)", "mechanik.json", lambda d: d.get("date"), 2),
]
CONTRACT_FLAGS = ("force_offer", "force_format", "force_ebook", "force_druk")
FMT_PL = {"carousel": "karuzela", "reel": "Reels", "post": "post", "offer": "realistyczna makieta"}


def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default
    except Exception:
        return default


def flags():
    """Flagi naprawcze dla innych botów."""
    return load(STORE, {}).get("flags", {})


def _d(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def _age(day, today):
    return (today - day).days if day else 999


def _size_mb(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total / 1e6


def run(today, planned_passed=None):
    """Zwraca listę kontroli; zapisuje data/nadzorca.json. `planned_passed` – czy minęła już dzisiejsza godzina publikacji."""
    prev = load(STORE, {})
    fl = {k: v for k, v in prev.get("flags", {}).items() if _d(v.get("until")) and _d(v["until"]) >= today}
    checks, actions = [], []

    def check(id_, name, status, msg, how=""):
        checks.append({"id": id_, "name": name, "status": status, "msg": msg, "how": how})

    # 1. publikacja postów
    posts = load(os.path.join(DATA, "posts.json"), [])
    have = {p["date"] for p in posts if p.get("published_at")}
    start = min(have, default=today.isoformat())
    missing = [d for d in ((today - dt.timedelta(days=i)).isoformat() for i in range(1, 4)) if d >= start and d not in have]
    if missing:
        check("posty", "Publikacja postów", "bad" if len(missing) >= 2 else "warn",
              f"Brak opublikowanego posta: {', '.join(m[8:] + '.' + m[5:7] for m in missing)}.",
              "Zajrzyj do GitHub → Actions → „Codzienny post”. Najczęściej to wygasły token Meta (META_TOKEN).")
    else:
        check("posty", "Publikacja postów", "ok", "Posty z ostatnich 3 dni wyszły.")

    # 2. teksty AI
    metas = []
    for i in range(0, 4):
        m = load(os.path.join(DOCS, "media", (today - dt.timedelta(days=i)).isoformat(), "meta.json"), None)
        if m:
            metas.append(m)
    zapas = sum(1 for m in metas[:3] if m.get("source") == "zapas")
    check("ai", "Teksty AI (Gemini)", "warn" if zapas >= 2 else "ok",
          f"{zapas} z ostatnich {min(3, len(metas))} postów miało tekst zapasowy – Gemini był przeciążony." if zapas >= 2 else "AI pisze posty normalnie.",
          "Jeśli trwa to dłużej niż tydzień, sprawdź klucz GEMINI_API_KEY (limity darmowego planu)." if zapas >= 2 else "")

    # 3. blog
    blog = load(os.path.join(DATA, "blog.json"), [])
    last_blog = max((_d(p["date"]) for p in blog), default=None)
    age = _age(last_blog, today)
    if age >= 6:
        fl["force_blog"] = {"until": (today + dt.timedelta(days=1)).isoformat(), "why": f"brak artykułu od {age} dni"}
        actions.append(f"Wymuszono artykuł na blogu (ostatni {age} dni temu).")
        check("blog", "Blog", "warn", f"Ostatni artykuł {age} dni temu – nadzorca wymusił nowy przy najbliższym przebiegu.")
    else:
        check("blog", "Blog", "ok", f"Ostatni artykuł {age} dni temu." if last_blog else "Brak artykułów.")
    rej = [r for r in load(os.path.join(DATA, "blog_odrzucone.json"), []) if _age(_d(r["date"]), today) <= 7]
    if len(rej) >= 3:
        check("blog_odrz", "Redaktor bloga", "warn", f"{len(rej)} artykułów odrzuconych w tydzień – tematy słabo pokryte treścią poradników.",
              "Automat sam zmienia tematy; jeśli to trwa, dodaj frazy do data/keywords.json.")

    # 4. kolejka bloga – przeterminowane tematy
    qpath = os.path.join(DATA, "blog_kolejka.json")
    q = load(qpath, [])
    stale = [x for x in q if not x.get("done") and _age(_d(x.get("due")), today) > 30]
    if stale:
        for x in stale:
            x["done"], x["skipped"] = "pominięty", "przeterminowany (nadzorca)"
        with open(qpath, "w", encoding="utf-8") as f:
            json.dump(q, f, ensure_ascii=False, indent=2)
        actions.append(f"Pominięto {len(stale)} przeterminowane tematy w kolejce bloga.")

    # 5. biuro słów kluczowych
    biuro = load(os.path.join(DATA, "biuro.json"), None)
    if biuro is None:
        check("biuro", "Biuro słów kluczowych", "info", "Jeszcze nie ruszyło.")
    else:
        log = biuro.get("log", [])
        last_b = _d(log[-1]["date"]) if log else None
        zero = log[-3:] if len(log) >= 3 and all(x.get("scouted", 0) == 0 for x in log[-3:]) else None
        if _age(last_b, today) > 2:
            check("biuro", "Biuro słów kluczowych", "warn", f"Biuro nie pracowało od {_age(last_b, today)} dni.",
                  "Zajrzyj do kroku „Biuro słów kluczowych” w GitHub Actions.")
        elif zero and "biuro_pause" not in fl:
            fl["biuro_pause"] = {"until": (today + dt.timedelta(days=3)).isoformat(), "why": "3 dni bez podpowiedzi wyszukiwarki"}
            actions.append("Zwiadowca dostał 3 dni przerwy (wyszukiwarka nie odpowiadała 3 dni z rzędu).")
            check("biuro", "Biuro słów kluczowych", "warn", "Zwiadowca 3 dni bez podpowiedzi – przerwa 3 dni, potem sam wróci.")
        else:
            check("biuro", "Biuro słów kluczowych", "ok", f"{len(biuro.get('phrases', {}))} haseł w banku.")

    # 6. magnes ruchu i kanały Pinteresta
    mp = load(os.path.join(DATA, "magnes.json"), {"pins": []}).get("pins", [])
    if mp:
        a = _age(max(_d(p["date"]) for p in mp), today)
        check("magnes", "Magnes ruchu", "warn" if a > 2 else "ok",
              f"Ostatnie piny {a} dni temu." if a > 2 else f"{sum(1 for p in mp if _age(_d(p['date']), today) < 7)} pinów w 7 dni.",
              "Zajrzyj do kroku „Magnes ruchu” w GitHub Actions." if a > 2 else "")
    rss = os.path.join(DOCS, "rss.xml")
    if os.path.exists(rss):
        dates = [email.utils.parsedate_to_datetime(x).date() for x in re.findall(r"<pubDate>(.*?)</pubDate>", open(rss, encoding="utf-8").read())]
        a = _age(max(dates), today) if dates else 999
        check("rss", "Kanały Pinteresta", "warn" if a > 3 else "ok",
              f"Najnowszy pin w kanale sprzed {a} dni." if a > 3 else "Kanały mają świeże piny.")

    # 7. statystyki i inne dane
    acc = load(os.path.join(DATA, "account.json"), {"days": {}}).get("days", {})
    a = _age(_d(max(acc)) if acc else None, today)
    check("stat", "Statystyki Instagram/Facebook", "warn" if a > 2 else "ok",
          f"Ostatnie statystyki {a} dni temu." if a > 2 else "Statystyki aktualne.",
          "Najczęściej wygasł token Meta – wygeneruj nowy i podmień META_TOKEN w GitHubie." if a > 2 else "")
    g = load(os.path.join(DATA, "gsc.json"), {}).get("last", {})
    if g:
        a = _age(_d(g.get("date")), today)
        check("gsc", "Dane z Google", "warn" if a > 10 else "ok", f"Ostatnie dane z Google {a} dni temu.",
              "Sprawdź krok „Bot Google podpowiada” (wtorki) i sekret GSC_KEY." if a > 10 else "")
    s = load(os.path.join(DATA, "straznik.json"), None)
    if s:
        a = _age(_d(s.get("date")), today)
        check("straznik", "Strażnik sklepu", "warn" if a > 2 else "ok", f"Ostatni obchód {a} dni temu." if a > 2 else "Strażnik pracuje.")
    ml = load(os.path.join(DATA, "maile.json"), None)
    if ml:
        if ml.get("errors"):
            check("maile", "Opiekun maili", "warn", "MailerLite: " + ml["errors"][-1][:120], "Sprawdź sekret MAILERLITE_KEY.")
        days = ml.get("days", {})
        ks = sorted(days)
        if len(ks) >= 15 and days[ks[-1]].get("total") == days[ks[-15]].get("total"):
            check("zapisy", "Zapisy na maila", "warn", "Brak nowych zapisów od 14 dni.",
                  "Ruch nie zamienia się w zapisy – warto sprawdzić, czy formularz na stronie działa.")

    # 9. umowy – co ma się dziać i jak często; złamana umowa = naprawa bez udziału człowieka
    out_state = {}
    contracts(today, posts, prev, fl, check, actions, out_state)

    # 8. rozmiar strony (GitHub Pages ma limit 1 GB)
    mb = _size_mb(DOCS)
    if mb > PAGES_WARN_MB:
        fl["magnes_keep"] = {"until": (today + dt.timedelta(days=30)).isoformat(), "days": 30, "why": f"strona ma {mb:.0f} MB"}
        actions.append(f"Strona ma {mb:.0f} MB – Magnes trzyma grafiki krócej (30 dni).")
    check("rozmiar", "Rozmiar strony", "bad" if mb > PAGES_BAD_MB else "warn" if mb > PAGES_WARN_MB else "ok",
          f"{mb:.0f} MB z limitu 1000 MB.", "Trzeba usunąć stare grafiki z docs/media." if mb > PAGES_BAD_MB else "")

    out = {"date": today.isoformat(), "checks": checks, "actions": actions, "flags": fl, **out_state,
           "history": (prev.get("history", []) + ([{"date": today.isoformat(), "actions": actions}] if actions else []))[-30:]}
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    bad = [c for c in checks if c["status"] in ("warn", "bad")]
    print(f"Nadzorca: {len(checks)} kontroli, {len(bad)} ostrzeżeń, {len(actions)} napraw")
    for c in bad:
        print(f"  {c['status']}: {c['name']} – {c['msg']}")
    for a in actions:
        print("  naprawa:", a)
    return out


def _last(posts, pred, today):
    ds = [p["date"] for p in posts if pred(p) and p["date"] < today.isoformat()]
    return _d(max(ds)) if ds else None


def contracts(today, posts, prev, fl, check, actions, out_state):
    """Umowy z opisu modułu. Zapisuje w out_state: tries (historia napraw), plan_seen (migawki planu), missing_since."""
    tries = {k: [d for d in v if _age(_d(d), today) <= 14] for k, v in prev.get("tries", {}).items()}
    for k in CONTRACT_FLAGS:  # flagi umów liczone codziennie od nowa – gdy naprawa zadziałała, znikają
        fl.pop(k, None)
    until = (today + dt.timedelta(days=1)).isoformat()
    tomorrow = today + dt.timedelta(days=1)

    def remedy(key, flag, val, msg, name, why):
        """Ustawia flagę naprawczą; po 3 nieudanych naprawach w 14 dni – czerwony alarm."""
        t = tries.setdefault(key, [])
        if today.isoformat() not in t:
            t.append(today.isoformat())
        fl[flag] = dict(val, until=until, why=why)
        actions.append(msg)
        if len(t) >= 3:
            check(key, name, "bad", f"{why} – naprawa ponawiana {len(t)}× w 14 dni i nie pomaga.",
                  "Automat sam tego nie naprawi – zajrzyj do logów kroku w GitHub Actions albo napisz do Claude.")
        else:
            check(key, name, "warn", f"{why} – {msg[0].lower() + msg[1:]}")

    first = _d(min((p["date"] for p in posts), default=today.isoformat()))
    plan = load(os.path.join(DATA, "plan.json"), {}).get("days", {})
    tp = plan.get(today.isoformat()) or {}  # dzisiejszy post (powstaje w tym samym przebiegu) też się liczy
    if tp:
        posts = posts + [{"date": (today - dt.timedelta(days=1)).isoformat(), "format": tp.get("format"), "ebook": tp.get("ebook"), "planned": True}]
    # a) realistyczna makieta (oferta)
    lo = _last(posts, lambda p: p.get("format") == "offer", today)
    gap = _age(lo or first, today)
    if gap >= OFFER_MAX_GAP:
        remedy("u_oferta", "force_offer", {}, f"Wymuszono realistyczną makietę na jutro ({tomorrow.strftime('%d.%m')}).",
               "Realistyczna makieta", f"Brak makiety od {gap} dni")
    else:
        tries.pop("u_oferta", None)
        offers = [p for p in posts if p.get("format") == "offer" and not p.get("planned")][-2:]
        drawn = [p for p in offers if str(p.get("style", "")).startswith("makieta|")]
        if len(offers) == 2 and len(drawn) == 2:
            check("u_oferta", "Realistyczna makieta", "warn", "Dwie ostatnie makiety bez zdjęcia AI (rysowana scena zastępcza).",
                  "Zdjęcia AI robi Cloudflare – sprawdź sekrety CF_API_TOKEN i CF_ACCOUNT_ID (może wygasły).")
        else:
            check("u_oferta", "Realistyczna makieta", "ok", f"Ostatnia {gap} dni temu (plan: 2× w tygodniu).")
    # b) rodzaje postów
    for f in ("carousel", "reel", "post"):
        g = _age(_last(posts, lambda p, f=f: p.get("format") == f, today) or first, today)
        if g >= FORMAT_MAX_GAP and "force_format" not in fl:
            remedy("u_f_" + f, "force_format", {"format": f}, f"Wymuszono {FMT_PL[f]} na jutro.", f"Rodzaj posta: {FMT_PL[f]}", f"Brak: {FMT_PL[f]} od {g} dni")
        elif g < FORMAT_MAX_GAP:
            tries.pop("u_f_" + f, None)
    # c) poradniki
    try:
        ebooks = [e["id"] for e in load(os.path.join(DATA, "ebooks.json"), {"ebooks": []})["ebooks"]]
    except Exception:
        ebooks = []
    late = sorted(((_age(_last(posts, lambda p, e=e: p.get("ebook") == e, today) or first, today), e) for e in ebooks), reverse=True)
    if late and late[0][0] >= EBOOK_MAX_GAP:
        g, e = late[0]
        remedy("u_e_" + e, "force_ebook", {"ebook": e}, f"Wymuszono jutro post o poradniku „{e}”.", f"Poradnik w postach: {e}", f"Brak posta o „{e}” od {g} dni")
    for g, e in late:
        if g < EBOOK_MAX_GAP:
            tries.pop("u_e_" + e, None)
    # d) odsuwanie w planie – migawki: najbliższa zaplanowana data każdego rodzaju posta i poradnika
    snap = {"date": today.isoformat(), "next": {}}
    for d, v in sorted(plan.items()):
        if d >= today.isoformat():
            for k in ("f:" + v.get("format", ""), "e:" + v.get("ebook", "")):
                snap["next"].setdefault(k, d)
    seen = [x for x in prev.get("plan_seen", []) if x["date"] < today.isoformat()][-(DRIFT_STEPS + 2):] + [snap]
    for k in snap["next"]:
        hist = [x["next"].get(k) for x in seen[-(DRIFT_STEPS + 1):]]
        if len(hist) == DRIFT_STEPS + 1 and all(hist) and all(hist[i] < hist[i + 1] for i in range(DRIFT_STEPS)):
            kind, val = k.split(":", 1)
            done = _last(posts, (lambda p: p.get("format") == val) if kind == "f" else (lambda p: p.get("ebook") == val), today)
            if _age(done, today) >= 7:
                name = FMT_PL.get(val, val) if kind == "f" else f"poradnik „{val}”"
                why = f"{name} w planie odsuwa się z dnia na dzień ({', '.join(h[8:] + '.' + h[5:7] for h in hist)})"
                if kind == "f" and val == "offer":
                    remedy("u_drift_" + k, "force_offer", {}, "Wymuszono na jutro.", "Odsuwanie w planie", why)
                elif kind == "f" and "force_format" not in fl:
                    remedy("u_drift_" + k, "force_format", {"format": val}, "Wymuszono na jutro.", "Odsuwanie w planie", why)
                elif kind == "e" and "force_ebook" not in fl:
                    remedy("u_drift_" + k, "force_ebook", {"ebook": val}, "Wymuszono na jutro.", "Odsuwanie w planie", why)
    # e) materiały do druku
    ws = load(os.path.join(DATA, "warsztat.json"), None)
    if ws is not None:
        last = max((i["date"] for i in ws.get("items", [])), default=None)
        g = _age(_d(last), today) if last else _age(_d((ws.get("log") or [{"date": today.isoformat()}])[0]["date"]), today) + DRUK_MAX_GAP
        if g >= DRUK_MAX_GAP:
            remedy("u_druk", "force_druk", {}, "Warsztat zrobi materiał do druku przy dzisiejszym przebiegu.", "Warsztat (do druku)",
                   f"Brak nowego materiału do druku od {g} dni" if last else "Jeszcze żadnego materiału do druku")
        else:
            tries.pop("u_druk", None)
            check("u_druk", "Warsztat (do druku)", "ok", f"{len(ws['items'])} materiałów, ostatni {g} dni temu.")
    # f) bicie serca kroków, które zostawiają ślad pracy
    missing = dict(prev.get("missing_since", {}))
    for id_, name, fn, get, max_age in HEARTBEATS:
        d = load(os.path.join(DATA, fn), None)
        if d is None:
            since = missing.setdefault(id_, today.isoformat())
            if _age(_d(since), today) >= 3:
                check(id_, name, "warn", f"Brak śladu pracy od {_age(_d(since), today)} dni (plik {fn} nie powstał).",
                      "Krok najpewniej kończy się błędem – zajrzyj do logów w GitHub Actions.")
            continue
        missing.pop(id_, None)
        a = _age(_d(get(d)), today)
        if a > max_age:
            check(id_, name, "warn", f"Ostatnia praca {a} dni temu.", "Krok najpewniej kończy się błędem – zajrzyj do logów w GitHub Actions.")
    out_state.update(tries={k: v for k, v in tries.items() if v}, plan_seen=seen, missing_since=missing)


def health_item():
    """(status, tytuł, opis) do listy „Stan automatu” w raporcie."""
    st = load(STORE, None)
    if not st:
        return None
    bad = [c for c in st["checks"] if c["status"] in ("warn", "bad")]
    status = "bad" if any(c["status"] == "bad" for c in bad) else "warn" if bad else "ok"
    txt = ("; ".join(f"{c['name']}: {c['msg']}" + (f" {c['how']}" if c.get("how") else "") for c in bad)
           if bad else f"Wszystkie {len(st['checks'])} kontrole w porządku.")
    if st.get("actions"):
        txt += " Naprawiono samodzielnie: " + " ".join(st["actions"])
    return status, "Nadzorca (kontrola botów)", txt
