"""Nadzorca – szef wszystkich botów. Codziennie (w kroku „learn”) sprawdza, czy każdy bot zrobił swoje,
wykrywa ciche awarie i tam, gdzie się da, sam je naprawia (flagi w data/nadzorca.json czytane przez inne boty).
Czego się nie da naprawić automatem, trafia na górę raportu jako ostrzeżenie z instrukcją.

Naprawy automatyczne:
- blog bez nowego artykułu od 6 dni      → wymusza artykuł przy najbliższym przebiegu (flaga force_blog),
- zwiadowca 3 dni bez podpowiedzi         → przerwa 3 dni (pewnie limit wyszukiwarki), potem sam wraca,
- tematy w kolejce bloga starsze niż 30 dni → pomija je (przeterminowane), żeby nie blokowały nowych,
- rośnie rozmiar strony (limit GitHub Pages 1 GB) → skraca czas trzymania grafik Magnesu.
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

    ws = load(os.path.join(DATA, "warsztat.json"), None)
    if ws:
        last = max((i["date"] for i in ws.get("items", [])), default=None)
        a = _age(_d(last), today) if last else None
        if a is None or a > 10:
            check("warsztat", "Warsztat (do druku)", "warn",
                  f"Ostatni materiał do druku {a} dni temu." if a is not None else "Jeszcze żadnego materiału do druku.",
                  "Sprawdź krok „Warsztat” w GitHub Actions – zwykle brak GEMINI_API_KEY albo kontroler odrzucił wszystkie pomysły.")
        else:
            check("warsztat", "Warsztat (do druku)", "ok", f"{len(ws['items'])} materiałów do druku, ostatni {a} dni temu.")

    # 8. rozmiar strony (GitHub Pages ma limit 1 GB)
    mb = _size_mb(DOCS)
    if mb > PAGES_WARN_MB:
        fl["magnes_keep"] = {"until": (today + dt.timedelta(days=30)).isoformat(), "days": 30, "why": f"strona ma {mb:.0f} MB"}
        actions.append(f"Strona ma {mb:.0f} MB – Magnes trzyma grafiki krócej (30 dni).")
    check("rozmiar", "Rozmiar strony", "bad" if mb > PAGES_BAD_MB else "warn" if mb > PAGES_WARN_MB else "ok",
          f"{mb:.0f} MB z limitu 1000 MB.", "Trzeba usunąć stare grafiki z docs/media." if mb > PAGES_BAD_MB else "")

    out = {"date": today.isoformat(), "checks": checks, "actions": actions, "flags": fl,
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
