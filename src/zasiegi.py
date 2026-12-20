"""Zasięgi Pinterest i Facebook do raportu (zakładki w docs/raport).

collect()            – pobiera statystyki (wywoływane w learn.collect / main.py learn)
tab_pinterest(...)   – HTML zakładki „Pinterest”
tab_facebook(...)    – HTML zakładki „Facebook”

Pinterest: oficjalne API v5 (/user_account/analytics), wymaga sekretu PINTEREST_TOKEN z uprawnieniami
user_accounts:read i pins:read. Bez tokenu zakładka pokazuje, ile pinów automat wystawił w kanałach RSS.
Facebook: statystyki strony (Page Insights) – wymagają uprawnienia read_insights w tokenie Meta.
"""
import datetime as dt
import email.utils
import glob
import html
import json
import os
import re
import urllib.parse

import publish

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")
PIN = os.path.join(DATA, "pinterest.json")
FB = os.path.join(DATA, "facebook.json")
PIN_API = "https://api.pinterest.com/v5"
PIN_METRICS = ["IMPRESSION", "SAVE", "PIN_CLICK", "OUTBOUND_CLICK", "ENGAGEMENT"]
PIN_PL = {"IMPRESSION": "Wyświetlenia", "SAVE": "Zapisania", "PIN_CLICK": "Kliknięcia w pin",
          "OUTBOUND_CLICK": "Wejścia na stronę", "ENGAGEMENT": "Interakcje"}
# Meta wycofuje część metryk strony – próbujemy po kolei, zapisujemy te, które działają
FB_METRICS = {"page_total_media_view_unique": "Zasięg (osoby)", "page_impressions_unique": "Zasięg (osoby)",
              "page_media_view": "Wyświetlenia", "page_post_engagements": "Interakcje z postami",
              "page_follows": "Obserwujący", "page_daily_follows_unique": "Nowi obserwujący"}


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _num(v):
    if v is None:
        return "—"
    if isinstance(v, float) and not v.is_integer():
        return f"{v:.1f}".replace(".", ",")
    return f"{int(v):,}".replace(",", " ")


def _tiles(items):
    return '<div class="tiles">' + "".join(
        f'<div class="tile"><small>{a}</small><strong>{b}</strong>{c}</div>' for a, b, c in items) + "</div>"


def _growth(g):
    if g is None:
        return ""
    return f'<small class="{"up" if g >= 0 else "down"}">{"+" if g >= 0 else ""}{_num(g)} w 7 dni</small>'


# ------------------------------------------------------------------ Pinterest

def _pin_get(path, **params):
    url = f"{PIN_API}/{path}" + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
    return publish._call("GET", url, headers={"Authorization": f"Bearer {os.environ['PINTEREST_TOKEN']}"})


def collect_pinterest(today):
    st = load(PIN, {"days": {}, "top": [], "errors": []})
    if not os.environ.get("PINTEREST_TOKEN"):
        st["connected"] = False
        save(PIN, st)
        return
    st["connected"] = True
    errors = []
    start, end = (today - dt.timedelta(days=30)).isoformat(), (today - dt.timedelta(days=1)).isoformat()
    try:
        acc = _pin_get("user_account")
        st["account"] = {"username": acc.get("username"), "followers": acc.get("follower_count"),
                         "monthly_views": acc.get("monthly_views"), "pins": acc.get("pin_count")}
        st.setdefault("followers", {})[today.isoformat()] = acc.get("follower_count")
    except Exception as e:
        errors.append(f"konto: {e}")
    try:
        r = _pin_get("user_account/analytics", start_date=start, end_date=end, metric_types=",".join(PIN_METRICS))
        for d in (r.get("all") or {}).get("daily_metrics", []):
            if d.get("data_status") == "READY":
                st["days"][d["date"]] = {k: d.get("metrics", {}).get(k, 0) for k in PIN_METRICS}
    except Exception as e:
        errors.append(f"statystyki: {e}")
    try:
        r = _pin_get("user_account/analytics/top_pins", start_date=start, end_date=end, sort_by="IMPRESSION",
                     metric_types=",".join(PIN_METRICS), num_of_pins=10)
        top = []
        for p in r.get("pins", []):
            pid = p.get("pin_id") or (p.get("data") or {}).get("id")
            item = {"id": pid, "metrics": p.get("metrics") or {}}
            try:
                d = _pin_get(f"pins/{pid}")
                item.update(title=d.get("title") or "", link=d.get("link") or "")
            except Exception:
                pass
            top.append(item)
        st["top"] = top
    except Exception as e:
        errors.append(f"najlepsze piny: {e}")
    st["errors"] = [e[:300] for e in errors]
    st["updated"] = today.isoformat()
    # trzymamy 120 dni historii
    st["days"] = {k: v for k, v in sorted(st["days"].items())[-120:]}
    save(PIN, st)


def _feed_pins(today):
    """Piny wystawione w kanałach RSS (to, co Pinterest pobiera automatycznie)."""
    out = {}
    for f in glob.glob(os.path.join(DOCS, "rss-*.xml")):
        eid = os.path.basename(f)[4:-4]
        txt = open(f, encoding="utf-8").read()
        for link, date in re.findall(r"<item><title>.*?</title><link>(.*?)</link>.*?<pubDate>(.*?)</pubDate>", txt, re.S):
            d = email.utils.parsedate_to_datetime(date).date()
            if d <= today:
                kind = "narzędzie" if "/narzedzia/" in link else "artykuł" if "/blog/" in link else "post"
                out.setdefault(eid, []).append((d, kind))
    return out


def _sum(days, since):
    sel = [v for k, v in days.items() if k >= since]
    return {m: sum(v.get(m, 0) for v in sel) for m in PIN_METRICS}, len(sel)


def tab_pinterest(today, titles):
    st = load(PIN, {"days": {}})
    feed = _feed_pins(today)
    week = (today - dt.timedelta(days=7)).isoformat()
    total = sum(len(v) for v in feed.values())
    last7 = sum(1 for v in feed.values() for d, _ in v if d.isoformat() > week)
    parts = []
    if st.get("connected") and st.get("days"):
        s30, n30 = _sum(st["days"], (today - dt.timedelta(days=30)).isoformat())
        s7, _ = _sum(st["days"], week)
        prev = {k: v for k, v in st["days"].items() if (today - dt.timedelta(days=14)).isoformat() < k <= week}
        p7 = {m: sum(v.get(m, 0) for v in prev.values()) for m in PIN_METRICS} if prev else None
        acc = st.get("account") or {}
        fol = st.get("followers", {})
        old = next((fol[d] for d in sorted(fol, reverse=True) if d <= week), None)
        g = acc.get("followers") - old if acc.get("followers") is not None and old is not None else None
        ctr = s30["OUTBOUND_CLICK"] / s30["IMPRESSION"] * 100 if s30["IMPRESSION"] else None
        parts.append(_tiles([
            ("Obserwujący Pinterest", _num(acc.get("followers")), _growth(g)),
            ("Wyświetlenia (7 dni)", _num(s7["IMPRESSION"]), _growth(s7["IMPRESSION"] - p7["IMPRESSION"]) if p7 else ""),
            ("Wyświetlenia (30 dni)", _num(s30["IMPRESSION"]), ""),
            ("Zapisania (30 dni)", _num(s30["SAVE"]), ""),
            ("Wejścia na stronę (30 dni)", _num(s30["OUTBOUND_CLICK"]), ""),
            ("Odsetek wejść", "—" if ctr is None else f"{ctr:.1f}%".replace(".", ","), "<small>wejścia / wyświetlenia</small>")]))
        rows = "".join(
            f'<tr><td>{d[8:]}.{d[5:7]}</td>' + "".join(f"<td>{_num(v.get(m))}</td>" for m in PIN_METRICS) + "</tr>"
            for d, v in sorted(st["days"].items(), reverse=True)[:14])
        parts.append('<section><h2>Dzień po dniu (14 dni)</h2><div class="wrap"><table><tr><th>Dzień</th>'
                     + "".join(f"<th>{PIN_PL[m]}</th>" for m in PIN_METRICS) + f"</tr>{rows}</table></div></section>")
        if st.get("top"):
            trs = "".join(
                f'<tr><td><a href="https://www.pinterest.com/pin/{html.escape(str(p["id"]))}/" target="_blank" rel="noopener">'
                f'{html.escape((p.get("title") or "pin")[:70])}</a></td>'
                + "".join(f'<td>{_num(p["metrics"].get(m))}</td>' for m in ("IMPRESSION", "SAVE", "OUTBOUND_CLICK")) + "</tr>"
                for p in st["top"])
            parts.append("<section><h2>Najlepsze piny (30 dni)</h2><div class=\"wrap\"><table><tr><th>Pin</th><th>Wyświetlenia</th>"
                         f"<th>Zapisania</th><th>Wejścia na stronę</th></tr>{trs}</table></div></section>")
    else:
        parts.append(_tiles([("Piny wystawione dla Pinteresta", _num(total), ""),
                             ("Nowe piny (7 dni)", _num(last7), ""),
                             ("Wyświetlenia, zapisania, wejścia", "—",
                              "<small>czekamy na Pinterest</small>" if st.get("connected") else "<small>po podłączeniu tokenu</small>")]))
        if not st.get("connected"):
            parts.append('<p class="note">ℹ️ Pinterest pobiera piny sam z kanałów RSS, więc automat wie, ile pinów wystawił, '
                         "ale nie widzi ich wyświetleń. Żeby liczby pojawiały się tutaj codziennie, potrzebny jest token Pinterest "
                         "(developers.pinterest.com → aplikacja → token z uprawnieniami <b>user_accounts:read</b> i <b>pins:read</b>), "
                         "zapisany w GitHub Secrets jako <b>PINTEREST_TOKEN</b>. Do tego czasu statystyki zobaczysz w aplikacji "
                         "Pinterest: profil → Analityka.</p>")
    errs = st.get("errors", [])
    if any("consumer type" in e for e in errs):
        parts.append('<p class="note">⏳ Token Pinterest jest zapisany, ale aplikacja „Złote Studio raport” czeka jeszcze na '
                     "zatwierdzenie dostępu (Trial). Pinterest odda statystyki zaraz po zatwierdzeniu – zwykle 1–3 dni, przyjdzie mail. "
                     "Jeśli po zatwierdzeniu ten komunikat zostanie, wygeneruj nowy token i podmień PINTEREST_TOKEN w GitHubie.</p>")
    elif any(" 401" in e for e in errs):
        parts.append('<p class="note">⏳ Token testowy Pinterest wygasa po 24 godzinach, więc nie ma sensu podmieniać go codziennie. '
                     "Statystyki ruszą, gdy Pinterest zatwierdzi dostęp Trial aplikacji „Złote Studio raport” (przyjdzie mail) – wtedy "
                     "automat dostanie stały token odnawiany sam. Piny i Magnes ruchu działają normalnie, bo idą przez kanały RSS.</p>")
    else:
        for e in errs:
            parts.append(f'<p class="note">⚠️ Pinterest: {html.escape(e)}</p>')
    rows = "".join(
        f"<tr><td>{html.escape(titles.get(eid, eid))}</td><td>{len(v)}</td>"
        f"<td>{sum(1 for d, _ in v if d.isoformat() > week)}</td>"
        f"<td>{max(d for d, _ in v).strftime('%d.%m')}</td></tr>"
        for eid, v in sorted(feed.items(), key=lambda x: -len(x[1])))
    if rows:
        parts.append("<section><h2>Piny według poradnika</h2><div class=\"wrap\"><table><tr><th>Poradnik (tablica)</th>"
                     f"<th>Wszystkie piny</th><th>Ostatnie 7 dni</th><th>Ostatni pin</th></tr>{rows}</table></div>"
                     "<p><small>Liczone z kanałów RSS, które podpięte są pod tablice. Wejścia z Pinteresta mają w linku "
                     "oznaczenie utm_source=pinterest – sprzedaże z nich widać w panelu sklepu.</small></p></section>")
    try:
        import magnes
        parts.append(magnes.section(today))
    except Exception as e:  # sekcja magnesu nie może zatrzymać raportu
        print("Magnes w raporcie:", e)
    return "".join(parts)


# ------------------------------------------------------------------ Facebook

def collect_facebook(today):
    st = load(FB, {"days": {}, "metrics": {}})
    page = os.environ.get("FB_PAGE_ID")
    if not page or not os.environ.get("META_TOKEN"):
        return
    tok = publish.page_token()
    until = int(dt.datetime.combine(today, dt.time()).timestamp())
    since = until - 28 * 86400
    ok, errors = {}, []
    for metric, label in FB_METRICS.items():
        if label in ok.values() and metric == "page_impressions_unique":
            continue  # zasięg już mamy z nowszej metryki
        try:
            r = publish._call("GET", f"{publish.GRAPH}/{page}/insights",
                              {"access_token": tok, "metric": metric, "period": "day", "since": since, "until": until})
            vals = (r.get("data") or [{}])[0].get("values", [])
            if not vals:
                continue
            ok[metric] = label
            for v in vals:
                d = v["end_time"][:10]
                st["days"].setdefault(d, {})[metric] = v.get("value", 0) if isinstance(v.get("value"), (int, float)) else 0
        except Exception as e:
            errors.append(f"{metric}: {str(e)[:200]}")
    st["metrics"] = ok
    st["errors"] = errors if not ok else []
    st["perm"] = bool(ok)
    st["updated"] = today.isoformat()
    st["days"] = {k: v for k, v in sorted(st["days"].items())[-120:]}
    save(FB, st)


def tab_facebook(today, titles, posts, acc):
    st = load(FB, {"days": {}, "metrics": {}})
    days = sorted(acc.get("days", {}))
    cur = acc["days"][days[-1]] if days else {}
    week = (today - dt.timedelta(days=7)).isoformat()
    old = next((acc["days"][d] for d in reversed(days) if d <= week), None)
    g = cur["fb_followers"] - old["fb_followers"] if cur.get("fb_followers") is not None and old and old.get("fb_followers") is not None else None

    fbp = [p for p in posts if p.get("facebook")]
    recent = [p for p in fbp if p["date"] > (today - dt.timedelta(days=30)).isoformat()]
    tot = {k: sum((p.get("fb") or {}).get(k, 0) for p in recent) for k in ("reach", "reactions", "comments", "shares")}
    has_reach = any((p.get("fb") or {}).get("reach") for p in recent)

    def page_sum(metric, since):
        return sum(v.get(metric, 0) for d, v in st["days"].items() if d > since) if metric in st.get("metrics", {}) else None

    reach_m = next((m for m in ("page_total_media_view_unique", "page_impressions_unique") if m in st.get("metrics", {})), None)
    tiles = [("Obserwujący Facebook", _num(cur.get("fb_followers")), _growth(g)),
             ("Posty na Facebooku (30 dni)", _num(len(recent)), "")]
    if reach_m:
        tiles += [("Zasięg strony (7 dni)", _num(page_sum(reach_m, week)), "<small>suma dzienna</small>"),
                  ("Zasięg strony (28 dni)", _num(page_sum(reach_m, (today - dt.timedelta(days=28)).isoformat())), "")]
    if "page_post_engagements" in st.get("metrics", {}):
        tiles.append(("Interakcje (28 dni)", _num(page_sum("page_post_engagements", (today - dt.timedelta(days=28)).isoformat())), ""))
    tiles += [("Zasięg postów (30 dni)", _num(tot["reach"]) if has_reach else "—",
               "" if has_reach else "<small>Meta nie podaje dla postów</small>" if st.get("perm") else "<small>brak uprawnienia</small>"),
              ("Reakcje / komentarze / udostęp.", f'{_num(tot["reactions"])} / {_num(tot["comments"])} / {_num(tot["shares"])}', "<small>30 dni</small>")]
    parts = [_tiles(tiles)]

    if not st.get("perm"):
        parts.append('<p class="note">ℹ️ Zasięgu strony i postów z Facebooka nie widać, bo token Meta nie ma uprawnienia '
                     "<b>read_insights</b> (oraz <b>pages_read_engagement</b>). Dodasz je przy najbliższym odnawianiu tokenu "
                     "META_TOKEN – razem z uprawnieniami do komentarzy z Instagrama. Do tego czasu raport pokazuje "
                     "obserwujących, reakcje, komentarze i udostępnienia.</p>")
    if st.get("days") and st.get("metrics"):
        cols = list(dict.fromkeys(st["metrics"]))
        rows = "".join(f"<tr><td>{d[8:]}.{d[5:7]}</td>" + "".join(f"<td>{_num(v.get(m))}</td>" for m in cols) + "</tr>"
                       for d, v in sorted(st["days"].items(), reverse=True)[:14])
        parts.append('<section><h2>Strona dzień po dniu (14 dni)</h2><div class="wrap"><table><tr><th>Dzień</th>'
                     + "".join(f"<th>{st['metrics'][m]}</th>" for m in cols) + f"</tr>{rows}</table></div></section>")

    rows = []
    for p in sorted(fbp, key=lambda p: p["date"], reverse=True)[:14]:
        f = p.get("fb") or {}
        rows.append(f'<tr><td>{p["date"][8:]}.{p["date"][5:7]}</td><td>{html.escape(titles.get(p["ebook"], p["ebook"]))}'
                    f'<br><small>{html.escape(p.get("hook") or "")}</small></td><td>{_num(f.get("reach"))}</td>'
                    f'<td>{_num(f.get("reactions"))}</td><td>{_num(f.get("comments"))}</td><td>{_num(f.get("shares"))}</td></tr>')
    if rows:
        parts.append("<section><h2>Posty na Facebooku (ostatnie 14)</h2><div class=\"wrap\"><table><tr><th>Dzień</th><th>Poradnik i temat</th>"
                     "<th>Zasięg</th><th>❤️</th><th>💬</th><th>↗</th></tr>" + "".join(rows) + "</table></div>"
                     "<p><small>Statystyki posta odświeżają się przez 14 dni od publikacji. Nowe posty potrzebują dnia lub dwóch.</small></p></section>")
    else:
        parts.append("<p>Jeszcze brak postów na Facebooku ze statystykami.</p>")
    return "".join(parts)


def collect(today):
    for name, fn in (("Pinterest", collect_pinterest), ("Facebook", collect_facebook)):
        try:
            fn(today)
        except Exception as e:
            print(f"Zasięgi {name}:", e)


TABS_CSS = """.tabs{display:flex;gap:6px;margin:16px 0 0;flex-wrap:wrap;position:sticky;top:0;z-index:5;background:#f6f3ec;padding:8px 0}
.tabs label{background:#e8e2d4;border-radius:999px;padding:10px 16px;cursor:pointer;font-weight:600;transition:.2s}.tabs label:hover{background:#ddd4c0}
input.tab{display:none}.panel{display:none;animation:fade .25s}@keyframes fade{from{opacity:0;transform:translateY(4px)}to{opacity:1}}
#t0:checked~.tabs label[for=t0],#t1:checked~.tabs label[for=t1],#t2:checked~.tabs label[for=t2],#t3:checked~.tabs label[for=t3],#t4:checked~.tabs label[for=t4],#t5:checked~.tabs label[for=t5]{background:#113d34;color:#fff}
#t0:checked~#p0,#t1:checked~#p1,#t2:checked~#p2,#t3:checked~#p3,#t4:checked~#p4,#t5:checked~#p5{display:block}"""


def tabs(main_html, pin_html, fb_html, google_html="", eco_html="", studio_html=""):
    return ('<input type="radio" name="tab" id="t0" class="tab" checked><input type="radio" name="tab" id="t1" class="tab">'
            '<input type="radio" name="tab" id="t2" class="tab"><input type="radio" name="tab" id="t3" class="tab"><input type="radio" name="tab" id="t4" class="tab">'
            '<input type="radio" name="tab" id="t5" class="tab">'
            '<div class="tabs"><label for="t0">🤖 Ekosystem</label><label for="t1">📊 Ogólne i Instagram</label><label for="t5">🎬 Studio Złotka</label>'
            '<label for="t4">🔎 Google</label><label for="t2">📌 Pinterest</label><label for="t3">👍 Facebook</label></div>'
            f'<div class="panel" id="p0">{eco_html}</div><div class="panel" id="p1">{main_html}</div><div class="panel" id="p2">{pin_html}</div>'
            f'<div class="panel" id="p3">{fb_html}</div><div class="panel" id="p4">{google_html}</div><div class="panel" id="p5">{studio_html}</div>'
            "<script>(function(){var H={t0:'',t1:'#ogolne',t2:'#pinterest',t3:'#facebook',t4:'#google',t5:'#studio'},m={};for(var k in H)if(H[k])m[H[k]]=k;"
            "if(m[location.hash])document.getElementById(m[location.hash]).checked=true;"
            "document.querySelectorAll('input.tab').forEach(function(i){i.addEventListener('change',function(){"
            "history.replaceState(null,'',H[i.id]||location.pathname);window.scrollTo({top:0,behavior:'smooth'})})})})()</script>")
