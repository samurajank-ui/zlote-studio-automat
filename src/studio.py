"""Zakładka „🎬 Studio Złotka” w raporcie i dane do pokoju Studia w biurze robotów (ekosystem.py).

Odcinki = posty, które zrobił Złotek (Reelsy, ostatni slajd karuzeli, obrazek posta). Rozpoznajemy je po polu "zlotek"
w docs/media/<data>/meta.json (od 21.12.2026), a starsze po #grafikaAI przy formacie innym niż „oferta”.
Wyniki z Instagrama bierzemy z data/posts.json (pole "metrics") – nic nie jest zmyślone.
"""
import datetime as dt
import glob
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")
START = "2026-12-20"   # pierwszy Reel ze Złotkiem
FMT_PL = {"reel": "Reels", "carousel": "karuzela", "post": "post"}


def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default
    except Exception:
        return default


def _is_zlotek(m):
    if m.get("zlotek") is not None:
        return True
    return (m.get("date", "") >= START and m.get("format") in FMT_PL and "#grafikaAI" in (m.get("caption") or ""))


def episodes():
    """Wszystkie posty ze Złotkiem (najnowsze na końcu) z wynikami z Instagrama."""
    posts = {p["date"]: p for p in load(os.path.join(DATA, "posts.json"), [])}
    out = []
    for f in sorted(glob.glob(os.path.join(DOCS, "media", "*", "meta.json"))):
        m = load(f, {})
        if not m or not _is_zlotek(m):
            continue
        z = m.get("zlotek") or {}
        pp = posts.get(m["date"]) or {}
        met = pp.get("ig") or pp.get("metrics") or {}
        files = m.get("files") or {}
        out.append({"date": m["date"], "format": m["format"], "ebook": m.get("ebook"), "hook": m.get("hook", ""),
                    "label": z.get("label") or ("Reels" if m["format"] == "reel" else ""), "rhyme": z.get("rhyme"),
                    "tool": z.get("tool"), "question": z.get("question"), "spoken": z.get("spoken") or [],
                    "published": bool((m.get("published") or {}).get("instagram")),
                    "thumb": files.get("thumb") or (files.get("images") or [None])[-1],
                    "video": files.get("video"), "m": met})
    return out


def _avg(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(sum(xs) / len(xs), 1) if xs else None


def baseline(fmt="reel"):
    """Średnie wyniki postów danego formatu sprzed Złotka (30 dni) – do porównania."""
    since = (dt.date.fromisoformat(START) - dt.timedelta(days=30)).isoformat()
    rows = [p.get("ig") or p.get("metrics") or {} for p in load(os.path.join(DATA, "posts.json"), [])
            if p.get("format") == fmt and since <= p["date"] < START and (p.get("ig") or p.get("metrics"))]
    return {k: _avg([r.get(k) for r in rows]) for k in ("views", "reach", "likes", "comments", "saved", "shares")} | {"n": len(rows)}


def summary():
    """Krótkie liczby dla robotów w pokoju Studia."""
    ep = episodes()
    reels = [e for e in ep if e["format"] == "reel"]
    base = baseline("reel")
    av = _avg([e["m"].get("views") for e in reels if e["m"]])
    return {"episodes": len(ep), "reels": len(reels), "stills": len(ep) - len(reels),
            "rhymes": sum(1 for e in reels if e["rhyme"]), "tools": sum(1 for e in ep if e["tool"]),
            "avg_views": av, "base_views": base.get("views"),
            "x": round(av / base["views"], 1) if av and base.get("views") else None,
            "comments": sum(e["m"].get("comments") or 0 for e in ep),
            "last": ep[-1] if ep else None, "last_reel": reels[-1] if reels else None}


def upcoming(today, n=4):
    """Najbliższe Reelsy z planu i ich seria (żeby było widać, co Złotek nagra)."""
    plan = load(os.path.join(DATA, "plan.json"), {"days": {}}).get("days", {})
    try:
        import zlotek
    except Exception:
        return []
    out = []
    for d, v in sorted(plan.items()):
        if d < today.isoformat() or v.get("format") != "reel":
            continue
        if (load(os.path.join(DOCS, "media", d, "meta.json"), {}).get("published") or {}).get("instagram"):
            continue   # już opublikowany
        o = dt.date.fromisoformat(d).toordinal()
        out.append((d, zlotek.SERIES[zlotek.series_for(o)]["label"], zlotek.rhymes_today(o), v.get("ebook")))
    return out[:n]


def _pl(n):
    return f"{n} " + ("Reels" if n == 1 else "Reelsy" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "Reelsów")


def _num(v):
    if v is None:
        return "—"
    return f"{v:,.1f}".replace(",", " ").replace(".0", "").replace(".", ",") if isinstance(v, float) else f"{v:,}".replace(",", " ")


def tab(today):
    ep = episodes()
    s = summary()
    base = baseline("reel")
    titles = {e["id"]: e["title"] for e in load(os.path.join(DATA, "ebooks.json"), {"ebooks": []})["ebooks"]}
    on = load(os.path.join(DATA, "zlotek.json"), {}).get("wlaczony")
    reels = [e for e in ep if e["format"] == "reel" and e["m"]]

    def tile(k, v, d=""):
        return f'<div class="tile"><small>{html.escape(k)}</small><strong>{v}</strong>{d}</div>'

    x = s["x"]
    tiles = [tile("Odcinki ze Złotkiem", _num(s["episodes"]), f'<small>{_pl(s["reels"])} · {s["stills"]} obrazków</small>'),
             tile("Średnio wyświetleń Reelsa ze Złotkiem", _num(s["avg_views"]),
                  f'<small>przed Złotkiem: {_num(base.get("views"))} ({base["n"]} Reelsów)</small>'),
             tile("Złotek vs. zwykłe Reelsy", f'{_num(x)}×' if x else "—",
                  f'<small class="{"up" if x and x >= 1 else "down"}">{"lepiej" if x and x >= 1 else "gorzej" if x else "czeka na dane"}</small>'),
             tile("Komentarze pod odcinkami", _num(s["comments"]), "<small>Złotek pyta widzów na końcu</small>"),
             tile("Rymowane odcinki", _num(s["rhymes"]), "<small>co trzeci Reel</small>"),
             tile("Polecone darmowe narzędzia", _num(s["tools"]), "<small>Reelsy i obrazki</small>")]
    n_reels = len(reels)
    if n_reels == 0:
        verdict = ("Złotek jest już na antenie – wyniki pierwszych odcinków z Instagrama pojawią się tu po 2–3 dniach. "
                   "Rzetelne porównanie ze zwykłymi Reelsami będzie po 4–6 odcinkach.")
    elif n_reels < 4:
        verdict = (f"Za wcześnie na pewny wniosek: mamy {_pl(n_reels)} ze Złotkiem z wynikami. "
                   "Rzetelne porównanie będzie po 4–6 odcinkach (ok. 2 tygodnie).")
    elif x and x >= 1.3:
        verdict = f"Złotek działa: Reelsy z nim mają średnio {_num(x)}× więcej wyświetleń niż zwykłe."
    elif x and x < 0.8:
        verdict = f"Reelsy ze Złotkiem wypadają słabiej ({_num(x)}× zwykłych) – warto zmienić serię, hak albo długość."
    else:
        verdict = "Reelsy ze Złotkiem mają wyniki podobne do zwykłych – obserwujemy dalej."

    # wyniki według serii
    by = {}
    for e in reels:
        by.setdefault(e["label"] or "Reels", []).append(e["m"].get("views"))
    series_rows = "".join(f'<tr><td>{html.escape(k)}</td><td>{len(v)}</td><td>{_num(_avg(v))}</td></tr>' for k, v in
                          sorted(by.items(), key=lambda kv: -(_avg(kv[1]) or 0)))
    series_html = (f'<table><tr><th>Seria</th><th>Odcinki</th><th>Śr. wyświetleń</th></tr>{series_rows}</table>'
                   if series_rows else '<p class="note">Wyniki serii pojawią się po pierwszych odcinkach z danymi z Instagrama.</p>')

    rows = ""
    for e in reversed(ep[-20:]):
        m = e["m"]
        badge = " · 🎵 rymy" if e["rhyme"] else ""
        badge += f" · 🧮 {html.escape(e['tool'])}" if e["tool"] else ""
        th = f'<img src="../{e["thumb"]}" alt="" loading="lazy">' if e["thumb"] else ""
        if e["video"]:
            th = f'<a href="../{e["video"]}" target="_blank" rel="noopener">{th}</a>'
        rows += (f'<tr><td class="th">{th}</td><td>{e["date"][8:]}.{e["date"][5:7]}<br><small>{FMT_PL.get(e["format"], e["format"])}</small></td>'
                 f'<td><b>{html.escape(e["label"] or "")}</b>{badge}<br>„{html.escape(e["hook"][:70])}”'
                 f'<br><small>{html.escape(titles.get(e["ebook"], ""))}</small></td>'
                 f'<td>{_num(m.get("views"))}</td><td>{_num(m.get("reach"))}</td><td>{_num(m.get("likes"))}</td>'
                 f'<td>{_num(m.get("comments"))}</td><td>{_num(m.get("saved"))}</td><td>{_num(m.get("shares"))}</td></tr>')
    table = (f'<div class="wrap"><table class="zl"><tr><th></th><th>Dzień</th><th>Odcinek</th><th>Wyśw.</th><th>Zasięg</th>'
             f'<th>❤️</th><th>💬</th><th>Zapis.</th><th>Udost.</th></tr>{rows}</table></div>'
             if rows else '<p class="note">Pierwsze odcinki pojawią się tu po publikacji.</p>')

    lr = s["last_reel"]
    script = ""
    if lr and lr["spoken"]:
        script = ('<section><h2>Co Złotek powiedział w ostatnim Reelsie</h2><ol class="spk">'
                  + "".join(f"<li>{html.escape(l)}</li>" for l in lr["spoken"]) + "</ol></section>")
    up = upcoming(today)
    up_html = "".join(f'<li><b>{d[8:]}.{d[5:7]}</b> – {html.escape(lbl)}{" · 🎵 rymowany" if rh else ""} · '
                      f'{html.escape(titles.get(eb, ""))}</li>' for d, lbl, rh, eb in up)
    return (f'<div class="studio"><section class="sthero"><p class="kick">🎬 Studio Złotka · {today.strftime("%d.%m.%Y")}</p>'
            f'<h2>{html.escape(verdict)}</h2><p>Złotek jest {"<b>włączony</b>" if on else "<b>wyłączony</b> (data/zlotek.json)"}: '
            'robi Reelsy (wt, czw, nd), ostatni slajd karuzeli i obrazek posta. Każdy Reel to odcinek serii, z dowcipem, '
            'a co trzeci – rymowany.</p></section>'
            f'<div class="tiles">{"".join(tiles)}</div>'
            f'<div class="two"><section><h2>Najbliższe odcinki</h2><ul>{up_html or "<li>Brak Reelsów w planie na najbliższe dni</li>"}</ul></section>'
            f'<section><h2>Która seria działa najlepiej</h2>{series_html}</section></div>'
            f'<section><h2>Odcinki i wyniki z Instagrama</h2>{table}'
            '<p><small>Wyniki z Instagrama zbiera automat raz dziennie – świeży post ma niepełne liczby przez ok. 2–3 dni. '
            f'Kliknij miniaturę, żeby obejrzeć film.</small></p></section>{script}</div>')


CSS = """
.studio .sthero{background:linear-gradient(135deg,#1d1d1d,#3b2c08);color:#f7f1e2;border-radius:20px;padding:20px 22px;margin:14px 0}
.studio .sthero h2{margin:6px 0 8px;font-family:Outfit,system-ui,sans-serif}.studio .kick{margin:0;color:#e6c36a;font-weight:700}
.studio .two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:14px}
.studio section{background:#fff;border-radius:16px;padding:14px 18px;margin:12px 0}.studio .sthero{background-color:#1d1d1d}
.studio table.zl td{vertical-align:top}.studio td.th img{width:64px;border-radius:8px;display:block}
.studio .spk li{margin:6px 0}
"""
