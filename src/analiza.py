"""Rozszerzona analiza do raportu (docs/raport): stan automatu, lejek, trendy, poradniki, Google, kalendarz, cele, zalecenia.

Wszystko liczone z plików w data/ i docs/ – bez dodatkowych zapytań do API (poza opcjonalnym sprawdzeniem uprawnień tokenu Meta).
"""
import datetime as dt
import glob
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")
SITE = "https://zlotestudio.pl"
INK, MUTED, GRID, SERIES = "#1d1d1d", "#666666", "#e6e1d6", "#1f6b57"
STATUS = {"ok": ("✅", "#1b7a3d", "w porządku"), "warn": ("⚠️", "#a86400", "uwaga"),
          "bad": ("⛔", "#b3261e", "do naprawy"), "info": ("ℹ️", "#555555", "informacja")}
EMOJI = {"cv": "💼", "budzet": "💰", "nauka": "📚", "bieganie": "🏃", "stewardessa": "✈️", "oszczedzanie": "🐷", "przemysliwanie": "🌙", "rozmowa": "🤝", "gotowanie": "🍲"}
import katalog  # noqa: E402 – poradniki dodane przez Katalogowego
EMOJI.update({k: v for k, v in katalog.extra("emoji").items() if k not in EMOJI})
MONTHS = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]

CSS = """
.status{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:8px}
.st{display:flex;gap:10px;align-items:flex-start;background:#faf8f3;border-radius:10px;padding:10px 12px;font-size:14px;border-left:4px solid var(--c)}
.st b{display:block;font-size:14px}.st span.l{font-size:12px;color:var(--c);font-weight:700;text-transform:uppercase;letter-spacing:.5px}
.todo li{margin:8px 0;font-size:15px;line-height:1.45}
.funnel .step{display:grid;grid-template-columns:190px 1fr 70px;gap:10px;align-items:center;margin:8px 0;font-size:14px}
.funnel .track{height:22px;background:#f1ede4;border-radius:4px;overflow:hidden}
.funnel .fill{height:100%;background:#1f6b57;border-radius:0 4px 4px 0;min-width:3px}
.funnel .conv{font-size:12px;color:#666;margin:-4px 0 4px 200px}
.charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.charts .card{margin:0}.charts svg{width:100%;height:auto;display:block}
.charts .big{font-size:26px;font-weight:700;margin:2px 0 6px}
.dot{cursor:default}.dot:hover{r:6}
.cal{display:grid;grid-template-columns:repeat(7,1fr);gap:4px;max-width:560px}
.cal div{border-radius:6px;min-height:44px;padding:4px;font-size:11px;color:#555;background:#f1ede4}
.cal div.pub{background:#dcefe6;color:#123}.cal div.miss{background:#fbe3e0}.cal div.fut{background:#fff;border:1px dashed #d9d2c3}
.cal div.hd{background:none;min-height:auto;font-weight:700;text-align:center}
.cal div b{display:block;font-size:16px}
.goal{display:grid;grid-template-columns:220px 1fr 90px;gap:10px;align-items:center;margin:8px 0;font-size:14px}
.goal .track{height:10px;background:#f1ede4;border-radius:5px;overflow:hidden}.goal .fill{height:100%;background:#1f6b57}
td.num,th.num{text-align:right;white-space:nowrap}
"""


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def esc(x):
    return html.escape(str(x))


def n(v):
    return "–" if v is None else f"{v:,}".replace(",", " ")


def pct(a, b):
    return f"{100 * a / b:.0f}%" if a is not None and b else "–"


# ------------------------------------------------------------------ dane wspólne

def gather(brand, now):
    d = {"now": now, "brand": brand, "titles": {e["id"]: e["title"] for e in brand["ebooks"]}}
    d["posts"] = load(os.path.join(DATA, "posts.json"), [])
    d["acc"] = load(os.path.join(DATA, "account.json"), {"days": {}})
    d["plan"] = load(os.path.join(DATA, "plan.json"), {"days": {}})
    d["blog"] = load(os.path.join(DATA, "blog.json"), [])
    d["gsc"] = load(os.path.join(DATA, "gsc.json"), {})
    d["reviews"] = load(os.path.join(DATA, "reviews.json"), {})
    d["leads"] = load(os.path.join(DATA, "leads.json"), {})
    return d


# ------------------------------------------------------------------ stan automatu

def _planned(d, day):
    import learn
    return learn.planned_time(day)


def health(d):
    now_dt = dt.datetime.now(dt.timezone.utc).astimezone(__import__("zoneinfo").ZoneInfo("Europe/Warsaw"))
    today = d["now"]
    items = []
    by_date = {p["date"]: p for p in d["posts"]}

    # 1. dzisiejszy post
    planned = _planned(d, today)
    if today.isoformat() in by_date:
        p = by_date[today.isoformat()]
        items.append(("ok", "Dzisiejszy post", f"Opublikowany {p.get('published_at', '')[11:] or ''} (plan {planned:%H:%M})."))
    elif now_dt > planned + dt.timedelta(minutes=45):
        items.append(("bad", "Dzisiejszy post", f"Jeszcze nie wyszedł, a plan był na {planned:%H:%M}. Automat ponawia próby przez 3 godziny."))
    else:
        items.append(("info", "Dzisiejszy post", f"Zaplanowany na {planned:%H:%M}."))

    # 2. punktualność i ciągłość (ostatnie 7 dni)
    last7 = [today - dt.timedelta(days=i) for i in range(1, 8)]
    known = [x for x in last7 if x.isoformat() in by_date]
    missing = [x for x in last7 if x.isoformat() not in by_date and x >= dt.date.fromisoformat(min(by_date, default=today.isoformat()))]
    delays = []
    for x in known:
        p = by_date[x.isoformat()]
        if p.get("published_at"):
            t = dt.datetime.strptime(p["published_at"], "%Y-%m-%d %H:%M").replace(tzinfo=planned.tzinfo)
            plan_t = dt.datetime.combine(x, dt.time(p.get("hour", 11), 30), planned.tzinfo)
            delays.append((t - plan_t).total_seconds() / 60)
    if missing:
        items.append(("bad", "Ciągłość publikacji", "Brak posta: " + ", ".join(f"{x.day}.{x.month:02d}" for x in missing) + "."))
    elif known:
        late = [m for m in delays if m > 30]
        txt = f"{len(known)} z {len(known)} dni z postem."
        if delays:
            txt += f" Średnio {sum(delays) / len(delays):+.0f} min względem planu."
        items.append(("warn" if late else "ok", "Punktualność (7 dni)", txt + (f" Spóźnione ponad 30 min: {len(late)}." if late else "")))

    # 3. teksty AI vs zapasowe
    src = [by_date[x.isoformat()].get("source") for x in known if by_date[x.isoformat()].get("source")]
    if src:
        z = src.count("zapas")
        items.append(("ok" if z == 0 else "warn", "Teksty napisane przez AI",
                      f"{len(src) - z} z {len(src)} postów." + (" Pozostałe miały tekst zapasowy (AI było przeciążone)." if z else "")))

    # 4. blog
    if d["blog"]:
        last = max(p["date"] for p in d["blog"])
        age = (today - dt.date.fromisoformat(last)).days
        items.append(("ok" if age <= 4 else "warn", "Blog", f"{len(d['blog'])} artykułów, ostatni {last} ({age} dni temu)."))
    else:
        items.append(("warn", "Blog", "Brak artykułów."))

    # 5. kanały Pinteresta
    empty, total = [], 0
    for e in d["brand"]["ebooks"]:
        f = os.path.join(DOCS, f"rss-{e['id']}.xml")
        c = open(f, encoding="utf-8").read().count("<item>") if os.path.exists(f) else 0
        total += c
        if not c:
            empty.append(e["title"])
    items.append(("warn" if empty else "ok", "Kanały Pinteresta (RSS)",
                  (f"Puste: {', '.join(empty)}." if empty else f"Wszystkie {len(d['brand']['ebooks'])} kanały mają piny") + f" Łącznie {total} pozycji."))

    # 6. uprawnienia tokenu Meta (posty z „CHECKLISTA”)
    if os.environ.get("META_TOKEN"):
        try:
            import publish
            have = set(publish.permissions())
            need = {"instagram_manage_comments", "instagram_manage_messages"} - have
            items.append(("warn" if need else "ok", "Token Meta",
                          ("Brakuje: " + ", ".join(sorted(need)) + ". Posty z „CHECKLISTA” na Instagramie czekają.") if need
                          else "Ma wszystkie potrzebne uprawnienia."))
        except Exception as ex:  # noqa: BLE001
            items.append(("warn", "Token Meta", f"Nie udało się sprawdzić: {esc(ex)[:80]}"))

    # 7. Google
    last = d["gsc"].get("last")
    if last:
        age = (today - dt.date.fromisoformat(last["date"])).days
        items.append(("ok" if age <= 8 else "warn", "Bot Google", f"Ostatni odczyt {last['date']}."))
    else:
        items.append(("info", "Bot Google", "Czeka na pierwsze dane z Search Console."))

    # 8. poradniki dla AI
    miss = [e["title"] for e in d["brand"]["ebooks"] if not os.path.exists(os.path.join(DATA, "books", e["id"] + ".enc"))]
    items.append(("warn" if miss else "ok", "Treść poradników dla AI", ("Brak: " + ", ".join(miss)) if miss else "Wszystkie poradniki zaszyfrowane i dostępne."))

    # 9. checklisty: błędy
    errs = d["leads"].get("errors", [])
    if errs:
        items.append(("warn", "Odpowiedzi „CHECKLISTA”", esc(errs[-1].get("msg", ""))[:140]))

    # 10. strażnik sklepu i linków
    st = load(os.path.join(DATA, "straznik.json"), None)
    if st:
        import straznik
        probs = straznik.problems(st)
        if probs:
            for lvl, msg in probs:
                items.append((lvl, "Sklep i linki", msg))
        else:
            n = len([x for x in (st.get("shop") or []) if x.get("ok")])
            items.append(("ok", "Sklep i linki", f"Sprawdzone {st['date']}: linki na stronie działają"
                          + (f", {n} stron poradników w sklepie odpowiada" if n else "")
                          + (", link w bio działa" if (st.get("bio") or {}).get("ok") else "") + "."))

    try:  # 11. nadzorca – kontrola wszystkich botów
        import nadzorca
        it = nadzorca.health_item()
        if it:
            items.append(it)
    except Exception as e:
        print("Nadzorca w raporcie:", e)
    for mod in ("kalibracja", "odswiezacz", "mailer", "warsztat"):  # kolejne boty z własnym wierszem zdrowia
        try:
            it = __import__(mod).health_item()
            if it:
                items.append(it)
        except Exception as e:
            print(mod, "w raporcie:", e)

    cards = "".join(f'<div class="st" style="--c:{STATUS[s][1]}"><span aria-hidden="true">{STATUS[s][0]}</span><div>'
                    f'<span class="l">{STATUS[s][2]}</span><b>{esc(t)}</b>{esc(x)}</div></div>' for s, t, x in items)
    return items, f'<section><h2>Stan automatu</h2><div class="status">{cards}</div></section>'


# ------------------------------------------------------------------ zalecenia

def todo(d, items):
    acc = d["acc"]["days"]
    cur = acc[max(acc)] if acc else {}
    tips = []
    if any(t == "Token Meta" and s != "ok" for s, t, _ in items):
        tips.append("Wygeneruj nowy token Meta z uprawnieniami <b>instagram_manage_comments</b> i <b>instagram_manage_messages</b> – włączy to posty z „CHECKLISTA” na Instagramie.")
    if (cur.get("fb_followers") or 0) < 20:
        tips.append("Facebook ma mniej niż 20 obserwujących, więc posty prawie nikomu się nie wyświetlają. Na stronie Złote Studio użyj „Zaproś znajomych”.")
    if (cur.get("ig_followers") or 0) < 50:
        tips.append("Instagram: udostępnij 2–3 posty w swoich prywatnych Stories i poproś znajomych o obserwowanie – pierwsze 50 osób najtrudniej zdobyć.")
    pv, lc = cur.get("ig_profile_views_7d"), cur.get("ig_link_clicks_7d")
    if pv and pv >= 10 and (lc or 0) / pv < 0.05:
        tips.append("Dużo wejść na profil, mało kliknięć w link. Sprawdź, czy opis profilu mówi jasno: „darmowe checklisty i poradniki PDF ↓”.")
    rv = d["reviews"]
    if not rv.get("approved"):
        tips.append("Brak opinii. Dodaj link do formularza opinii w wiadomości po zakupie w EcomFly – sam formularza nie wypełniaj.")
    if any(s == "bad" for s, *_ in items):
        tips.insert(0, "Coś wymaga naprawy (czerwone pole wyżej). Napisz do Claude’a – sprawdzi logi i poprawi.")
    if not tips:
        tips.append("Wszystko działa – nic nie musisz robić. 🎉")
    return "<section><h2>Co warto zrobić teraz</h2><ol class=\"todo\">" + "".join(f"<li>{t}</li>" for t in tips[:5]) + "</ol></section>"


# ------------------------------------------------------------------ lejek

def funnel(d):
    acc = d["acc"]["days"]
    cur = acc[max(acc)] if acc else {}
    steps = [("Zasięg Instagram (7 dni)", cur.get("ig_reach_7d")), ("Wejścia na profil", cur.get("ig_profile_views_7d")),
             ("Kliknięcia w link w bio", cur.get("ig_link_clicks_7d"))]
    top = max([v or 0 for _, v in steps] + [1])
    out = ""
    for i, (label, v) in enumerate(steps):
        prev = steps[i - 1][1] if i else None
        if i and v is not None and prev and v <= prev:
            out += f'<div class="conv">↓ {pct(v, prev)} z poprzedniego kroku</div>'
        w = 100 * (v or 0) / top
        out += (f'<div class="step"><span>{label}</span><div class="track" title="{label}: {n(v)}">'
                f'<div class="fill" style="width:{w:.1f}%"></div></div><b style="text-align:right">{n(v)}</b></div>')
    g = d["gsc"].get("last") or {}
    extra = (f'<p style="font-size:14px;margin:10px 0 0">Dodatkowo z Google (28 dni): <b>{n(g.get("impressions"))}</b> wyświetleń w wynikach, '
             f'<b>{n(g.get("clicks"))}</b> wejść na stronę.</p>') if g else ""
    try:
        import mailer
        ms = mailer.summary()
    except Exception:
        ms = {}
    if ms.get("total") is not None:
        extra += (f'<p style="font-size:14px;margin:6px 0 0">Zapisy na maila (MailerLite): <b>{n(ms["total"])}</b> subskrybentów'
                  + (f', <b>+{n(ms["d7"])}</b> w 7 dni' if ms.get("d7") is not None else "")
                  + (f'; formularz: <b>{n(ms["form_signups"])}</b> zapisów z <b>{n(ms["form_opens"])}</b> wyświetleń ({ms["rate"]}%)' if ms.get("rate") is not None else "")
                  + '. Formularz jest jeden na wielu stronach, więc MailerLite nie pokazuje, z której strony był zapis.</p>')
    elif ms.get("welcome"):
        extra += '<p style="font-size:14px;margin:6px 0 0">Zapisy na maila: brak klucza MailerLite (sekret MAILERLITE_KEY) – liczba zapisów pojawi się po jego dodaniu.</p>'
    return (f'<section class="funnel"><h2>Lejek: od zasięgu do sklepu</h2>{out}{extra}'
            '<p><small>Sprzedaże sprawdzisz w panelu EcomFly – linki mają oznaczenie źródła (utm_source: instagram, facebook, pinterest, blog), '
            'więc widać, skąd przyszedł kupujący.</small></p></section>')


# ------------------------------------------------------------------ trendy (wykresy liniowe, jedna seria na wykres)

def line_chart(points, title, fmt=n):
    """points: [(date, value)] – mały wykres liniowy SVG z podpisem ostatniej wartości i podpowiedziami."""
    pts = [(day, v) for day, v in points if v is not None]
    if len(pts) < 2:
        val = fmt(pts[-1][1]) if pts else "–"
        return (f'<div class="card"><h3>{esc(title)}</h3><div class="big">{val}</div>'
                '<p><small>Wykres pojawi się, gdy będą dane z co najmniej 2 dni.</small></p></div>')
    W, H, L, R, T, B = 320, 140, 34, 14, 10, 24
    vals = [v for _, v in pts]
    import math
    lo, hi = 0, max(2, math.ceil(max(vals) * 1.15))
    hi += hi % 2
    xs = [L + (W - L - R) * i / (len(pts) - 1) for i in range(len(pts))]
    ys = [T + (H - T - B) * (1 - (v - lo) / (hi - lo)) for v in vals]
    grid = ""
    for k in range(3):
        gv = lo + (hi - lo) * k / 2
        gy = T + (H - T - B) * (1 - k / 2)
        grid += (f'<line x1="{L}" x2="{W - R}" y1="{gy:.1f}" y2="{gy:.1f}" stroke="{GRID}" stroke-width="1"/>'
                 f'<text x="{L - 6}" y="{gy + 4:.1f}" text-anchor="end" font-size="10" fill="{MUTED}">{gv:.0f}</text>')
    path = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in zip(xs, ys))
    area = path + f" L{xs[-1]:.1f} {H - B} L{xs[0]:.1f} {H - B} Z"
    dots = "".join(f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{SERIES}" stroke="#fff" stroke-width="2">'
                   f'<title>{day[8:]}.{day[5:7]}: {fmt(v)}</title></circle>' for (day, v), x, y in zip(pts, xs, ys))
    lab = "".join(f'<text x="{x:.1f}" y="{H - 6}" text-anchor="middle" font-size="10" fill="{MUTED}">{day[8:]}.{day[5:7]}</text>'
                  for i, ((day, _), x) in enumerate(zip(pts, xs)) if i in (0, len(pts) - 1) or (len(pts) <= 8))
    first, last = vals[0], vals[-1]
    ch = last - first
    delta = f'<small class="{"up" if ch >= 0 else "down"}">{"+" if ch >= 0 else ""}{fmt(ch)} od {pts[0][0][8:]}.{pts[0][0][5:7]}</small>'
    return (f'<div class="card"><h3>{esc(title)}</h3><div class="big">{fmt(last)} {delta}</div>'
            f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(title)}: {", ".join(f"{a}: {b}" for a, b in pts)}">'
            f'{grid}<path d="{area}" fill="{SERIES}" fill-opacity=".1"/><path d="{path}" fill="none" stroke="{SERIES}" stroke-width="2" '
            f'stroke-linejoin="round" stroke-linecap="round"/>{dots}{lab}</svg></div>')


def trends(d):
    acc = d["acc"]["days"]
    days = sorted(acc)[-60:]
    series = [("Obserwujący Instagram", "ig_followers"), ("Obserwujący Facebook", "fb_followers"),
              ("Zasięg Instagram – ostatnie 7 dni", "ig_reach_7d"), ("Kliknięcia w link w bio – 7 dni", "ig_link_clicks_7d")]
    charts = "".join(line_chart([(x, acc[x].get(k)) for x in days], t) for t, k in series)
    return f'<h2>Jak rośnie konto</h2><div class="charts">{charts}</div>'


# ------------------------------------------------------------------ poradniki

def ebooks(d, rated):
    now = d["now"]
    gtop = (d["gsc"].get("last") or {}).get("top", [])
    slug2book = {p["slug"]: p["ebook"] for p in d["blog"]}
    rows = ""
    for e in d["brand"]["ebooks"]:
        eid = e["id"]
        ps = [p for p in d["posts"] if p["ebook"] == eid and (now - dt.date.fromisoformat(p["date"])).days <= 30]
        sc = [rated[p["date"]]["rel"] for p in ps if p["date"] in rated]
        arts = [p for p in d["blog"] if p["ebook"] == eid]
        impr = sum(q["impressions"] for q in gtop if slug2book.get(q["page"].rstrip("/").split("/")[-1]) == eid)
        rv = [r for r in d["reviews"].get("approved", []) if r["ebook"] == eid]
        rv_txt = f'{sum(r["rating"] for r in rv) / len(rv):.1f} ★ ({len(rv)})'.replace(".", ",") if rv else "–"
        nxt = next((day for day, v in sorted(d["plan"].get("days", {}).items()) if v["ebook"] == eid and day >= now.isoformat()), None)
        last = max((p["date"] for p in ps), default=None)
        rows += (f'<tr><td>{EMOJI.get(eid, "📘")} <b>{esc(e["title"])}</b><br><small>{esc(e["price"])}</small></td>'
                 f'<td class="num">{len(ps)}</td><td class="num">{(f"{sum(sc) / len(sc):.2f}×".replace(".", ",")) if sc else "–"}</td>'
                 f'<td class="num">{len(arts)}</td><td class="num">{n(impr) if gtop else "–"}</td><td class="num">{rv_txt}</td>'
                 f'<td>{last[8:] + "." + last[5:7] if last else "–"}</td><td>{nxt[8:] + "." + nxt[5:7] if nxt else "–"}</td></tr>')
    return ('<section><h2>Poradniki – przegląd</h2><div class="wrap"><table><tr><th>Poradnik</th><th class="num">Posty (30 dni)</th>'
            '<th class="num">Średni wynik</th><th class="num">Artykuły na blogu</th><th class="num">Wyświetlenia w Google</th>'
            '<th class="num">Opinie</th><th>Ostatni post</th><th>Następny post</th></tr>' + rows + '</table></div>'
            '<p><small>Średni wynik: 1,0× = przeciętny post. Wyświetlenia w Google: artykuły z bloga danego poradnika, ostatnie 28 dni.</small></p></section>')


# ------------------------------------------------------------------ Google

def google(d):
    g = d["gsc"]
    last = g.get("last")
    if not last:
        return ""
    top = last.get("top", [])[:10]
    rows = "".join(f'<tr><td>{esc(q["query"])}</td><td class="num">{n(q["impressions"])}</td><td class="num">{n(q["clicks"])}</td>'
                   f'<td class="num">{str(q["position"]).replace(".", ",")}</td><td><small>{esc(q["page"].replace(SITE, ""))}</small></td></tr>' for q in top)
    table = ('<table><tr><th>Hasło wpisane w Google</th><th class="num">Wyświetlenia</th><th class="num">Kliknięcia</th>'
             f'<th class="num">Pozycja</th><th>Strona</th></tr>{rows}</table>') if rows else "<p>Google nie pokazało jeszcze żadnych haseł – to normalne w pierwszych tygodniach.</p>"
    hist = "".join(f'<li>{h["date"]}: „{esc(h["title"])}” ← {esc(", ".join(h["queries"][:3]))}</li>' for h in g.get("history", [])[-5:][::-1])
    tiles = (f'<div class="tiles"><div class="tile"><small>Wyświetlenia (28 dni)</small><strong>{n(last["impressions"])}</strong></div>'
             f'<div class="tile"><small>Kliknięcia (28 dni)</small><strong>{n(last["clicks"])}</strong></div>'
             f'<div class="tile"><small>CTR</small><strong>{pct(last["clicks"], last["impressions"])}</strong></div>'
             f'<div class="tile"><small>Średnia pozycja</small><strong>{str(last["position"]).replace(".", ",") if last["impressions"] else "–"}</strong></div></div>')
    return (f'<section><h2>Google</h2><p><small>Stan na {last["date"]}. Pozycja 1–10 = pierwsza strona wyników.</small></p>{tiles}'
            f'<div class="wrap">{table}</div>' + (f'<h3>Artykuły rozbudowane przez bota</h3><ul>{hist}</ul>' if hist else "") + '</section>')


# ------------------------------------------------------------------ kalendarz

def calendar(d):
    now = d["now"]
    by_date = {p["date"]: p for p in d["posts"]}
    start_pub = min(by_date, default=now.isoformat())
    start = now - dt.timedelta(days=now.weekday() + 21)
    plan = d["plan"].get("days", {})
    cells = "".join(f'<div class="hd">{x}</div>' for x in ["pon", "wt", "śr", "czw", "pt", "sob", "niedz"])
    for i in range(35):
        day = start + dt.timedelta(days=i)
        k = day.isoformat()
        label = f"<b>{day.day}</b>"
        if k in by_date:
            p = by_date[k]
            tip = f'{d["titles"].get(p["ebook"], p["ebook"])} · {p["format"]}'
            cells += f'<div class="pub" title="{esc(tip)}">{label}{EMOJI.get(p["ebook"], "📘")} {p.get("published_at", "")[11:]}</div>'
        elif day > now or (day == now and k not in by_date):
            v = plan.get(k)
            cells += f'<div class="fut" title="{esc(d["titles"].get(v["ebook"], "") if v else "")}">{label}{EMOJI.get(v["ebook"], "") if v else ""}</div>'
        elif k >= start_pub:
            cells += f'<div class="miss" title="brak posta">{label}brak</div>'
        else:
            cells += f'<div>{label}</div>'
    legend = ('<p><small><span style="background:#dcefe6;padding:2px 6px;border-radius:4px">zielone</span> opublikowane (z godziną) · '
              '<span style="background:#fbe3e0;padding:2px 6px;border-radius:4px">czerwone</span> brak posta · '
              '<span style="border:1px dashed #d9d2c3;padding:1px 6px;border-radius:4px">przerywane</span> zaplanowane</small></p>')
    keys = " · ".join(f'{EMOJI.get(e["id"], "📘")} {esc(e["title"])}' for e in d["brand"]["ebooks"])
    return f'<section><h2>Kalendarz publikacji</h2><div class="cal">{cells}</div>{legend}<p><small>{keys}</small></p></section>'


# ------------------------------------------------------------------ cele

def goals(d):
    acc = d["acc"]["days"]
    cur = acc[max(acc)] if acc else {}
    g = d["gsc"].get("last") or {}
    rv = len(d["reviews"].get("approved", []))
    items = [("100 obserwujących na Instagramie", cur.get("ig_followers") or 0, 100),
             ("50 obserwujących na Facebooku", cur.get("fb_followers") or 0, 50),
             ("10 kliknięć w link w tygodniu", cur.get("ig_link_clicks_7d") or 0, 10),
             ("100 wejść z Google w miesiąc", g.get("clicks") or 0, 100),
             ("30 artykułów na blogu", len(d["blog"]), 30),
             ("5 opinii czytelników", rv, 5)]
    rows = "".join(f'<div class="goal"><span>{"🏁" if v >= t else "🎯"} {t_}</span><div class="track" title="{v} z {t}">'
                   f'<div class="fill" style="width:{min(100, 100 * v / t):.0f}%"></div></div><b style="text-align:right">{n(v)} / {t}</b></div>'
                   for t_, v, t in items)
    return f'<section><h2>Cele na start</h2>{rows}<p><small>Gdy cel zostanie osiągnięty, ikona zmienia się na 🏁.</small></p></section>'


# ------------------------------------------------------------------ całość

def sections(brand, now, rated):
    d = gather(brand, now)
    items, health_html = health(d)
    top = health_html + todo(d, items)
    middle = funnel(d) + trends(d) + ebooks(d, rated) + calendar(d) + goals(d)
    return top, middle
