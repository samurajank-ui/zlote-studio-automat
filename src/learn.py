"""Statystyki, samouczący się plan i raport.

collect()  – pobiera statystyki opublikowanych postów (Instagram, Facebook) i konta
plan()     – na ich podstawie układa plan na 7 dni: ebook, format i godzinę
report()   – strona docs/raport/index.html

Wynik posta = zasięg + 10 × (zapisania + udostępnienia) + 5 × komentarze + 2 × polubienia
(Instagram i Facebook razem). Porównujemy go z medianą postów z tych samych ~3 tygodni,
żeby rosnące konto nie faworyzowało nowszych postów. 1,0 = przeciętny post.
"""
import datetime as dt
import html
import json
import os
import statistics
import sys
from zoneinfo import ZoneInfo

import publish

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")
POSTS = os.path.join(DATA, "posts.json")
ACCOUNT = os.path.join(DATA, "account.json")
PLAN = os.path.join(DATA, "plan.json")
TZ = ZoneInfo("Europe/Warsaw")

FORMATS = ["carousel", "reel", "post"]  # + "offer" (sprzedaż, realistyczna makieta)
OFFERS_WEEK = 2  # postów-ofert z realistycznym zdjęciem tygodniowo
# Kierunek 2027/28: „pieniądze i praca”. 6 z 7 postów tygodniowo to te poradniki, 1 – pozostałe (po kolei).
CORE = ["oszczedzanie", "budzet", "gotowanie", "cv", "rozmowa", "stewardessa"]
import katalog  # noqa: E402
CORE = katalog.core(CORE)  # + poradniki z kierunku głównego dodane przez Katalogowego
MOMENTS = os.path.join(ROOT, "data", "na_czasie.json")
MOMENT_DAY = 3  # czwartek: post „na czasie”


def moment(day):
    """Sezonowy temat „na czasie” na dany dzień (tylko czwartki) albo None."""
    if day.weekday() != MOMENT_DAY:
        return None
    for m in load(MOMENTS, {}).get("momenty", []):
        if m["od"] <= day.isoformat() <= m["do"]:
            return m
    return None
FORMAT_PL = {"carousel": "karuzela", "reel": "Reels", "post": "post", "offer": "oferta (makieta)"}
HOURS = {"weekday": [9, 11, 13, 15], "weekend": [9, 10, 12]}
DEFAULT_HOUR = {"weekday": 11, "weekend": 10}
PRIOR_N = 2          # tyle „wirtualnych” przeciętnych postów ma każda opcja na start
SETTLE_DAYS = 2      # post musi mieć 2 dni, zanim liczymy jego wynik
REFRESH_DAYS = 14    # do tylu dni odświeżamy statystyki posta
DAYS_PL = ["pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz."]


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def today():
    return dt.datetime.now(TZ).date()


def kind(day):
    return "weekday" if day.weekday() < 5 else "weekend"


# ------------------------------------------------------------------ zapis publikacji

def record(meta, hour):
    """Wywoływane po publikacji: trwały wpis (pliki w docs/media są kasowane po 3 tygodniach)."""
    posts = load(POSTS, [])
    entry = next((p for p in posts if p["date"] == meta["date"]), None)
    if not entry:
        entry = {"date": meta["date"]}
        posts.append(entry)
    entry.update({"format": meta["format"], "ebook": meta["ebook"], "title": meta["title"], "hook": meta.get("hook", ""),
                  "style": meta.get("style", ""), "hour": entry.get("hour", hour), "source": meta.get("source", entry.get("source")),
                  "points": meta.get("points", entry.get("points")), "review": meta.get("review", entry.get("review")),
                  "recykling": meta.get("recykling", entry.get("recykling")),
                  "published_at": entry.get("published_at") or dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")})
    for net in ("instagram", "facebook"):
        if meta["published"].get(net):
            entry[net] = meta["published"][net]
    posts.sort(key=lambda p: p["date"])
    save(POSTS, posts)


# ------------------------------------------------------------------ pobieranie statystyk

def _values(resp):
    out = {}
    for m in resp.get("data", []):
        if "total_value" in m:
            out[m["name"]] = m["total_value"].get("value", 0)
        elif m.get("values"):
            out[m["name"]] = m["values"][-1].get("value", 0)
    return out


def ig_media(mid, notes):
    for metrics in ("reach,saved,likes,comments,shares,total_interactions,views", "reach,saved,likes,comments,shares"):
        try:
            return _values(publish._g("GET", f"{mid}/insights", metric=metrics))
        except Exception as e:
            err = str(e)
    if "permission" in err.lower() or "(#10)" in err or "(#200)" in err:
        notes.add("ig_perm")
    f = publish._g("GET", mid, fields="like_count,comments_count")
    return {"likes": f.get("like_count", 0), "comments": f.get("comments_count", 0)}


def fb_post(pid):
    tok = publish.page_token()
    out = {}
    if "_" in pid:  # wpis na stronie
        f = publish._call("GET", f"{publish.GRAPH}/{pid}", {"access_token": tok,
                          "fields": "shares,reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0)"})
        out["shares"] = f.get("shares", {}).get("count", 0)
        out["reactions"] = f.get("reactions", {}).get("summary", {}).get("total_count", 0)
    else:  # wideo
        f = publish._call("GET", f"{publish.GRAPH}/{pid}", {"access_token": tok,
                          "fields": "likes.summary(true).limit(0),comments.summary(true).limit(0)"})
        out["reactions"] = f.get("likes", {}).get("summary", {}).get("total_count", 0)
    out["comments"] = f.get("comments", {}).get("summary", {}).get("total_count", 0)
    for metric in ("post_impressions_unique", "post_total_media_view_unique"):
        try:
            v = _values(publish._call("GET", f"{publish.GRAPH}/{pid}/insights", {"access_token": tok, "metric": metric}))
            if v.get(metric):
                out["reach"] = v[metric]
                break
        except Exception:
            pass
    return out


SOCIALS = os.path.join(DATA, "socials.json")


def socials(uid=None):
    """Adresy profili (do przycisków „Obserwuj” i oznaczenia dla Google) – pobierane z Mety."""
    soc = load(SOCIALS, {})
    try:
        uid = uid or publish.ig_user_id()
        name = publish._g("GET", uid, fields="username").get("username")
        if name:
            soc["instagram"] = f"https://www.instagram.com/{name}/"
    except Exception as e:
        print("Adres Instagrama:", e)
    try:
        if os.environ.get("FB_PAGE_ID"):
            link = publish._call("GET", f"{publish.GRAPH}/{os.environ['FB_PAGE_ID']}",
                                 {"access_token": publish.page_token(), "fields": "link"}).get("link")
            soc["facebook"] = link or f"https://www.facebook.com/{os.environ['FB_PAGE_ID']}"
    except Exception as e:
        print("Adres Facebooka:", e)
    save(SOCIALS, soc)


def collect():
    notes = set()
    posts = load(POSTS, [])
    now = today()
    for p in posts:
        age = (now - dt.date.fromisoformat(p["date"])).days
        if age > REFRESH_DAYS and p.get("final"):
            continue
        try:
            if p.get("instagram"):
                p["ig"] = ig_media(p["instagram"], notes)
        except Exception as e:
            print("Statystyki Instagram", p["date"], e)
        try:
            if p.get("facebook") and os.environ.get("FB_PAGE_ID"):
                p["fb"] = fb_post(p["facebook"])
        except Exception as e:
            print("Statystyki Facebook", p["date"], e)
            if "(#10)" in str(e):
                notes.add("fb_perm")
        p["fetched"] = now.isoformat()
        p["final"] = age > REFRESH_DAYS
    save(POSTS, posts)

    acc = load(ACCOUNT, {"days": {}})
    snap = {}
    try:
        uid = publish.ig_user_id()
        snap["ig_followers"] = publish._g("GET", uid, fields="followers_count").get("followers_count")
        until = int(dt.datetime.combine(now, dt.time(), TZ).timestamp())
        try:
            v = _values(publish._g("GET", f"{uid}/insights", metric="reach,profile_views,website_clicks,accounts_engaged",
                                   period="day", metric_type="total_value", since=until - 7 * 86400, until=until))
            snap.update({"ig_reach_7d": v.get("reach"), "ig_profile_views_7d": v.get("profile_views"),
                         "ig_link_clicks_7d": v.get("website_clicks"), "ig_engaged_7d": v.get("accounts_engaged")})
        except Exception as e:
            print("Statystyki konta Instagram:", e)
            notes.add("ig_perm")
    except Exception as e:
        print("Instagram:", e)
    try:
        if os.environ.get("FB_PAGE_ID"):
            f = publish._call("GET", f"{publish.GRAPH}/{os.environ['FB_PAGE_ID']}",
                              {"access_token": publish.page_token(), "fields": "followers_count,fan_count"})
            snap["fb_followers"] = f.get("followers_count") or f.get("fan_count")
    except Exception as e:
        print("Facebook:", e)
    socials()
    if snap:
        acc["days"][now.isoformat()] = snap
    acc["notes"] = sorted(notes)
    save(ACCOUNT, acc)


# ------------------------------------------------------------------ przykłady dla redaktora postów

def examples(n=3):
    """Haki najlepszych i najsłabszych postów (z ocenionych) – redaktor postów uczy się na nich."""
    r = sorted(rated(load(POSTS, []), today()), key=lambda p: p["rel"])
    if len(r) < 6:
        return {}
    return {"good": [p["hook"] for p in r[::-1][:n] if p.get("hook") and p["rel"] >= 1.2],
            "weak": [p["hook"] for p in r[:n] if p.get("hook") and p["rel"] <= 0.8]}


# ------------------------------------------------------------------ ocena

def score(p):
    ig, fb = p.get("ig") or {}, p.get("fb") or {}
    if not ig and not fb:
        return None
    return (ig.get("reach", 0) + fb.get("reach", 0)
            + 10 * (ig.get("saved", 0) + ig.get("shares", 0) + fb.get("shares", 0))
            + 5 * (ig.get("comments", 0) + fb.get("comments", 0))
            + 2 * (ig.get("likes", 0) + fb.get("reactions", 0)))


def rated(posts, now):
    """Posty z wynikiem względnym (1,0 = przeciętny post z tego samego okresu)."""
    ready = [p for p in posts if score(p) is not None and (now - dt.date.fromisoformat(p["date"])).days >= SETTLE_DAYS]
    out = []
    for p in ready:
        d = dt.date.fromisoformat(p["date"])
        near = [score(q) for q in ready if abs((dt.date.fromisoformat(q["date"]) - d).days) <= 10]
        base = statistics.median(near if len(near) >= 3 else [score(q) for q in ready])
        rel = score(p) / base if base > 0 else 1.0
        out.append(dict(p, score=score(p), rel=max(0.2, min(5.0, rel))))
    return out


def means(items, key, options, prior=None):
    prior = prior or {}
    res = {}
    for o in options:
        vals = [p["rel"] for p in items if key(p) == o]
        pr = prior.get(o, 1.0)
        res[o] = {"mean": (sum(vals) + PRIOR_N * pr) / (len(vals) + PRIOR_N), "n": len(vals),
                  "raw": statistics.mean(vals) if vals else None}
    return res


def _allocate(base, extra, weights, cap=None):
    """Każda opcja dostaje `base`, a `extra` slotów dzielimy proporcjonalnie do wag (największe reszty)."""
    counts = {k: base for k in weights}
    total = sum(weights.values())
    shares = {k: extra * w / total for k, w in weights.items()}
    for k in counts:
        counts[k] += int(shares[k])
    left = extra - sum(int(s) for s in shares.values())
    for k in sorted(shares, key=lambda k: (shares[k] - int(shares[k]), weights[k]), reverse=True):
        if left <= 0:
            break
        if cap and counts[k] >= cap:
            continue
        counts[k] += 1
        left -= 1
    return counts


# ------------------------------------------------------------------ plan

def plan(brand):
    now = today()
    posts = load(POSTS, [])
    r = rated(posts, now)
    ebook_ids = [e["id"] for e in brand["ebooks"]]

    f_stats = means(r, lambda p: p["format"], FORMATS + ["offer"], prior={"reel": 1.1, "carousel": 1.05})
    e_stats = means(r, lambda p: p["ebook"], ebook_ids)
    h_stats = {k: means([p for p in r if kind(dt.date.fromisoformat(p["date"])) == k], lambda p: p.get("hour"), hrs,
                        prior={DEFAULT_HOUR[k]: 1.05}) for k, hrs in HOURS.items()}

    f_count = _allocate(1, 7 - 3 - OFFERS_WEEK, {f: f_stats[f]["mean"] ** 3 for f in FORMATS})
    f_count["offer"] = OFFERS_WEEK
    last_ebook = {p["ebook"]: p["date"] for p in posts}
    core = [e for e in CORE if e in ebook_ids]
    side = [e for e in ebook_ids if e not in core]
    try:  # Biuro słów kluczowych: poradniki z większym popytem w wyszukiwarce dostają nieco więcej postów
        import biuro
        sig = biuro.signals()
    except Exception as e:
        print("Biuro:", e)
        sig = {}
    e_count = _allocate(1, max(0, 6 - len(core)), {e: e_stats[e]["mean"] ** 1.5 * sig.get(e, {}).get("boost", 1.0) for e in core}, cap=3)
    if side:  # jeden post tygodniowo dla pozostałych tematów – ten, który najdłużej czekał
        e_count[min(side, key=lambda e: (last_ebook.get(e, ""), e))] = 1
    prev_f = posts[-1]["format"] if posts else None
    prev_e = posts[-1]["ebook"] if posts else None
    # najlepsza godzina wybierana tylko spośród już sprawdzonych; nowe godziny wchodzą przez „test godziny”
    best_h = {k: max([h for h in HOURS[k] if h_stats[k][h]["n"] or h == DEFAULT_HOUR[k]],
                     key=lambda h: (h_stats[k][h]["mean"], h == DEFAULT_HOUR[k])) for k in HOURS}
    least_h = {k: min(HOURS[k], key=lambda h: (h_stats[k][h]["n"], h != DEFAULT_HOUR[k], h)) for k in HOURS}
    tested = set()

    # oferta (makieta / realistyczne zdjęcie) ma stały termin: 2× w tygodniu, na zmianę co 3 i co 4 dni, a pierwsza – jak najszybciej.
    # Bez tego plan przeliczany codziennie wciąż odsuwał ją na ostatni dzień okna i nigdy nie wychodziła.
    offs = sorted(p["date"] for p in posts if p.get("format") == "offer")
    gap = 4 if len(offs) >= 2 and (dt.date.fromisoformat(offs[-1]) - dt.date.fromisoformat(offs[-2])).days == 3 else 3
    offer_due = dt.date.fromisoformat(offs[-1]) + dt.timedelta(days=gap) if offs else now

    def placed_offer(day):
        nonlocal offer_due, gap
        offer_due = day + dt.timedelta(days=gap)
        gap = 7 - gap
    try:  # naprawy Nadzorcy: wymuszony rodzaj posta / poradnik na najbliższy wolny dzień
        import nadzorca
        nf = nadzorca.flags()
    except Exception:
        nf = {}
    want_f = "offer" if "force_offer" in nf else nf.get("force_format", {}).get("format")
    want_e = nf.get("force_ebook", {}).get("ebook")
    if want_f and want_f not in f_count:
        want_f = None
    if want_e not in ebook_ids:
        want_e = None
    last_fmt = {p["format"]: p["date"] for p in posts}  # żaden format nie czeka dłużej niż 6 dni (to samo zjawisko co z ofertą)
    last_offer_e = {p["ebook"]: p["date"] for p in posts if p.get("format") == "offer"}  # oferta za każdym razem dla innego poradnika
    days = {}
    # dzisiejszy wpis się nie zmienia – automat już według niego przygotowuje i publikuje post
    kept = load(PLAN, {}).get("days", {}).get(now.isoformat())
    for i in range(7):
        d = now + dt.timedelta(days=i)
        fs = [f for f in f_count if f_count[f] > 0 and f != prev_f and f != "offer"] or [f for f in f_count if f_count[f] > 0]
        starving = [f for f in fs if f != "offer" and (d - dt.date.fromisoformat(last_fmt.get(f, "2000-01-01"))).days >= 6]
        fmt = min(starving, key=lambda f: last_fmt.get(f, "")) if starving else max(fs, key=lambda f: (f_count[f], f_stats[f]["mean"]))
        if f_count.get("offer", 0) > 0 and d >= offer_due and not (i == 0 and kept):
            fmt = "offer"
        forced = False
        if want_f and not (i == 0 and kept):
            fmt, want_f, forced = want_f, None, True
            f_count[fmt] = max(f_count[fmt], 1)
        m = moment(d)
        if i == 0 and kept and kept.get("format") in f_count and kept.get("ebook") in ebook_ids:
            fmt, eid = kept["format"], kept["ebook"]
            f_count[fmt] -= 1
            if eid in e_count:
                e_count[eid] -= 1
            elif eid in side:  # dzisiejszy post zajął już tygodniowe miejsce pozostałych poradników
                for e in side:
                    e_count.pop(e, None)
            prev_f, prev_e, last_ebook[eid], last_fmt[fmt] = fmt, eid, d.isoformat(), d.isoformat()
            if fmt == "offer":
                placed_offer(d)
            days[d.isoformat()] = kept
            continue
        if m and m["ebook"] in ebook_ids:
            if f_count.get("carousel", 0) > 0 and fmt != "offer" and not forced:
                fmt = "carousel"  # karuzele najczęściej się zapisuje i udostępnia
            eid = m["ebook"]
            if e_count.get(eid, 0) <= 0:  # zabieramy slot temu poradnikowi, który ma ich najwięcej
                donor = max((e for e in e_count if e_count[e] > 0), key=lambda e: e_count[e], default=None)
                if donor:
                    e_count[donor] -= 1
                e_count[eid] = 1
        else:
            es = [e for e in e_count if e_count[e] > 0 and e != prev_e] or [e for e in e_count if e_count[e] > 0]
            eid = min(es, key=lambda e: (last_ebook.get(e, ""), -e_stats[e]["mean"]))
            if fmt == "offer":
                pool = [e for e in e_count if e_count[e] > 0] or es
                eid = min(pool, key=lambda e: (last_offer_e.get(e, ""), last_ebook.get(e, "")))
                last_offer_e[eid] = d.isoformat()
        if want_e and not (i == 0 and kept) and not (m and m["ebook"] == eid):
            eid, want_e, forced = want_e, None, True
            e_count[eid] = max(e_count.get(eid, 0), 1)
        f_count[fmt] -= 1
        e_count[eid] -= 1
        if fmt == "offer":
            placed_offer(d)
        prev_f, prev_e, last_ebook[eid], last_fmt[fmt] = fmt, eid, d.isoformat(), d.isoformat()

        k = kind(d)
        hour, why = best_h[k], ""
        # raz w tygodniu (w dzień roboczy) i co drugi tydzień w weekend sprawdzamy mniej znaną godzinę
        explore = (k == "weekday" or d.isocalendar()[1] % 2 == 0) and i > 0
        if explore and k not in tested and least_h[k] != best_h[k]:
            hour, why = least_h[k], "test godziny"
            tested.add(k)
        days[d.isoformat()] = {"format": fmt, "ebook": eid, "hour": hour, "note": why + (", " if why and forced else "") + ("naprawa Nadzorcy" if forced else "")}
        if m and m["ebook"] == eid:
            days[d.isoformat()].update(moment=m["temat"], note=(why + ", " if why else "") + "na czasie")

    import recykling
    if recykling.backfill_points(posts):
        save(POSTS, posts)
        r = rated(posts, now)
    rec = recykling.apply(days, r, posts, now)
    if rec:
        print(f"Plan: recykling hitu z {rec}")
    result = {"updated": now.isoformat(), "rated_posts": len(r), "days": days,
              "stats": {"format": f_stats, "ebook": e_stats, "hour": h_stats}}
    save(PLAN, result)
    return result


def for_day(day):
    return load(PLAN, {}).get("days", {}).get(day.isoformat())


# ------------------------------------------------------------------ raport

def _bar(m):
    pct = 0 if m["raw"] is None else min(100, m["raw"] / 2 * 100)
    label = "brak danych" if m["raw"] is None else f"{m['raw']:.2f}".replace(".", ",")
    return f'<div class="bar"><span style="width:{pct:.0f}%"></span></div><b>{label}</b> <small>({m["n"]} post.)</small>'


def _num(v):
    return "—" if v is None else f"{v:,}".replace(",", " ")


def _thumb(date):
    m = load(os.path.join(DOCS, "media", date, "meta.json"), None)
    if not m:
        return ""
    f = m["files"]
    src = f.get("thumb") or (f.get("images") or [f.get("pin")])[0]
    return f'<img src="../{src}" alt="">'


def _eko_css():
    try:
        import ekosystem
        return ekosystem.CSS
    except Exception:
        return ""


def _eko(brand, now):
    try:
        import ekosystem
        return ekosystem.tab(brand, now)
    except Exception as e:  # zakładka ekosystemu nie może zatrzymać raportu
        print("Ekosystem w raporcie:", e)
        return '<p class="note">Zakładka Ekosystem chwilowo niedostępna – szczegóły w logach automatu.</p>'


def _studio(now):
    try:
        import studio
        return studio.tab(now.date() if hasattr(now, "date") else now)
    except Exception as e:  # zakładka Studia nie może zatrzymać raportu
        print("Studio Złotka w raporcie:", e)
        return '<p class="note">Zakładka Studio Złotka chwilowo niedostępna – szczegóły w logach automatu.</p>'


def _studio_css():
    try:
        import studio
        return studio.CSS
    except Exception:
        return ""


def _warsztat(now):
    try:
        import warsztat
        return warsztat.section(now.date() if hasattr(now, "date") else now)
    except Exception as e:
        print("Warsztat w raporcie:", e)
        return ""


def _wydawca(now):
    try:
        import wydawca
        return wydawca.section(now.date() if hasattr(now, "date") else now)
    except Exception as e:
        print("Wydawca w raporcie:", e)
        return ""


def _mechanik():
    try:
        import mechanik
        return mechanik.section()
    except Exception as e:  # sekcja Mechanika nie może zatrzymać raportu
        print("Mechanik w raporcie:", e)
        return ""


def _testy():
    try:
        import testy
        return testy.section()
    except Exception as e:  # sekcja testów nie może zatrzymać raportu
        print("Testy w raporcie:", e)
        return ""


def _biuro(now):
    try:
        import biuro
        return biuro.section(now)
    except Exception as e:  # sekcja biura nie może zatrzymać raportu
        print("Biuro w raporcie:", e)
        return ""


def report(brand):
    now = today()
    posts = load(POSTS, [])
    acc = load(ACCOUNT, {"days": {}})
    pl = load(PLAN, None) or plan(brand)
    titles = {e["id"]: e["title"] for e in brand["ebooks"]}
    r = {p["date"]: p for p in rated(posts, now)}

    days = sorted(acc["days"])
    cur = acc["days"][days[-1]] if days else {}
    week_ago = next((acc["days"][d] for d in reversed(days) if (now - dt.date.fromisoformat(d)).days >= 7), None)

    def growth(key):
        if not cur.get(key) or not week_ago or week_ago.get(key) is None:
            return ""
        g = cur[key] - week_ago[key]
        return f'<small class="{"up" if g >= 0 else "down"}">{"+" if g >= 0 else ""}{g} w 7 dni</small>'

    tiles = [("Obserwujący Instagram", _num(cur.get("ig_followers")), growth("ig_followers")),
             ("Obserwujący Facebook", _num(cur.get("fb_followers")), growth("fb_followers")),
             ("Zasięg IG (7 dni)", _num(cur.get("ig_reach_7d")), ""),
             ("Wejścia na profil IG (7 dni)", _num(cur.get("ig_profile_views_7d")), ""),
             ("Kliknięcia w link w bio (7 dni)", _num(cur.get("ig_link_clicks_7d")), "")]
    tiles_html = "".join(f'<div class="tile"><small>{a}</small><strong>{b}</strong>{c}</div>' for a, b, c in tiles)

    recent = [p for p in reversed(posts) if (now - dt.date.fromisoformat(p["date"])).days <= 14]
    week = [r[p["date"]] for p in recent if p["date"] in r and (now - dt.date.fromisoformat(p["date"])).days <= 9]
    best = max(week, key=lambda p: p["rel"]) if week else None
    best_html = ""
    if best:
        best_html = (f'<section class="best">{_thumb(best["date"])}<div><h2>🏆 Najlepszy post ostatnich dni</h2>'
                     f'<p><b>{html.escape(best.get("hook") or "")}</b></p><p>{best["date"]} · {FORMAT_PL[best["format"]]} · '
                     f'{html.escape(titles.get(best["ebook"], ""))}</p><p>Wynik {best["rel"]:.1f}× przeciętnego posta.</p></div></section>')

    rows = []
    for p in recent:
        ig, fb = p.get("ig") or {}, p.get("fb") or {}
        rel = r.get(p["date"], {}).get("rel")
        rel_txt = "liczy się (2 dni)" if rel is None else f"{rel:.2f}×".replace(".", ",")
        rows.append(f'<tr><td>{p["date"]}<br><small>{p.get("hour", "?")}:30</small></td><td>{FORMAT_PL.get(p["format"], p["format"])}</td>'
                    f'<td>{html.escape(titles.get(p["ebook"], p["ebook"]))}<br><small>{"♻️ " if p.get("recykling") else ""}{html.escape(p.get("hook") or "")}'
                    f'{(" · ✍️ " + str(p["review"]["score"]) + "/10") if p.get("review") else ""}</small></td>'
                    f'<td>{_num(ig.get("reach"))}</td><td>{_num(ig.get("likes"))}</td><td>{_num(ig.get("saved"))}</td>'
                    f'<td>{_num(ig.get("shares"))}</td><td>{_num(ig.get("comments"))}</td>'
                    f'<td>{_num(fb.get("reactions"))} / {_num(fb.get("comments"))} / {_num(fb.get("shares"))}</td><td><b>{rel_txt}</b></td></tr>')
    table = ("<table><tr><th>Dzień</th><th>Format</th><th>Ebook i temat</th><th>Zasięg IG</th><th>❤️</th><th>Zapisania</th>"
             "<th>Udostęp.</th><th>Koment.</th><th>Facebook ❤️/💬/↗</th><th>Wynik</th></tr>" + "".join(rows) + "</table>") if rows \
        else "<p>Jeszcze brak opublikowanych postów ze statystykami.</p>"

    st = pl["stats"]
    def block(title, stats, names):
        return (f'<div class="card"><h3>{title}</h3>' +
                "".join(f'<div class="row"><span>{html.escape(names(k))}</span>{_bar(v)}</div>' for k, v in stats.items()) + "</div>")
    learn_html = (block("Format", st["format"], lambda k: FORMAT_PL[k]) +
                  block("Ebook", st["ebook"], lambda k: titles.get(k, k)) +
                  block("Godzina – dni robocze", st["hour"]["weekday"], lambda k: f"{k}:30") +
                  block("Godzina – weekend", st["hour"]["weekend"], lambda k: f"{k}:30"))

    plan_rows = "".join(
        f'<tr><td>{DAYS_PL[dt.date.fromisoformat(d).weekday()]} {d[8:]}.{d[5:7]}</td><td>{v["hour"]}:30</td>'
        f'<td>{FORMAT_PL[v["format"]]}</td><td>{html.escape(titles.get(v["ebook"], v["ebook"]))}</td><td>{v["note"]}</td></tr>'
        for d, v in pl["days"].items())

    notes = []
    if "ig_perm" in acc.get("notes", []):
        notes.append("Token Meta nie ma jeszcze uprawnienia <b>instagram_manage_insights</b>, więc brakuje zasięgów, zapisań i udostępnień "
                     "z Instagrama. Plan uczy się wtedy tylko z polubień i komentarzy. Instrukcja dodania uprawnienia jest w README.")
    if "fb_perm" in acc.get("notes", []):
        notes.append("Brakuje uprawnienia <b>pages_read_user_content</b> – bez niego nie widać reakcji i komentarzy z Facebooka.")
    if pl["rated_posts"] < 6:
        notes.append(f"Ocenionych postów: {pl['rated_posts']}. Plan zaczyna wyraźnie się zmieniać po ok. 2–3 tygodniach – "
                     "do tego czasu każda opcja jest traktowana prawie jednakowo.")
    rv_path = os.path.join(ROOT, "data", "reviews.json")
    if os.path.exists(rv_path):
        rv = json.load(open(rv_path, encoding="utf-8"))
        recent = [h for h in rv.get("held", []) if h.get("date", "") >= (today() - dt.timedelta(days=14)).isoformat()]
        if recent:
            notes.append("Opinie zatrzymane przez filtr (ostatnie 14 dni): " + "; ".join(
                f"„{html.escape(h['text'][:80])}” – {html.escape(h['reason'])}" for h in recent[-5:]))
        if rv.get("approved"):
            notes.append(f"Opinie na stronie: {len(rv['approved'])}.")
    gsc_path = os.path.join(ROOT, "data", "gsc.json")
    if os.path.exists(gsc_path):
        g = json.load(open(gsc_path, encoding="utf-8"))
        if g.get("last"):
            l = g["last"]
            tq = ", ".join(f"„{html.escape(q['query'])}” ({q['impressions']})" for q in l["top"][:5])
            notes.append(f"Google, ostatnie 28 dni (stan na {l['date']}): {l['impressions']} wyświetleń, {l['clicks']} kliknięć, "
                         f"średnia pozycja {l['position']}." + (f" Najczęstsze hasła: {tq}." if tq else ""))
            t = l.get("tools")
            if t:
                tt = ", ".join(f"„{html.escape(q['query'])}” ({q['impressions']}, poz. {q['position']})" for q in t["top"])
                notes.append(f"Darmowe narzędzia w Google (28 dni): {t['impressions']} wyświetleń, {t['clicks']} kliknięć."
                             + (f" Hasła: {tt}." if tt else " Na razie brak wyświetleń – Google potrzebuje kilku tygodni."))
        for h in g.get("history", [])[-3:]:
            notes.append(f"Bot Google rozbudował {h['date']}: „{html.escape(h['title'])}” – pod hasła: "
                         + ", ".join(html.escape(q) for q in h["queries"]))
    leads_path = os.path.join(ROOT, "data", "leads.json")
    if os.path.exists(leads_path):
        for e in json.load(open(leads_path, encoding="utf-8")).get("errors", [])[-3:]:
            notes.append("Checklisty: " + html.escape(e["msg"]))
    notes_html = "".join(f'<p class="note">ℹ️ {n}</p>' for n in notes)
    import analiza
    import zasiegi
    top_html, middle_html = analiza.sections(brand, now, r)

    main_html = f"""{top_html}<div class="tiles">{tiles_html}</div>{best_html}{_mechanik()}{_testy()}{_wydawca(now)}{middle_html}{notes_html}
<section><h2>Posty z ostatnich 2 tygodni</h2><div class="wrap">{table}</div>
<p><small>Wynik = zasięg + 10 × (zapisania + udostępnienia) + 5 × komentarze + 2 × polubienia, porównany z przeciętnym postem z tego samego okresu (1,0× = przeciętny).</small></p></section>
<h2>Czego automat się nauczył</h2><p><small>Średni wynik (1,0 = przeciętny post). Im dłuższy pasek, tym lepiej.</small></p>
<div class="grid">{learn_html}</div>
<section><h2>Plan na najbliższe 7 dni</h2><table><tr><th>Dzień</th><th>Godzina</th><th>Format</th><th>Ebook</th><th>Uwagi</th></tr>{plan_rows}</table>
<p><small>Zasady: każdy ebook co najmniej raz w tygodniu, a 2 dodatkowe dni dostają ebooki z najlepszym wynikiem. Każdy format co najmniej raz, oferta raz w tygodniu, 3 dodatkowe dni dla najlepszych formatów.
Godzina: najlepsza z dotychczasowych; raz w tygodniu automat sprawdza mniej znaną godzinę, żeby się czegoś nauczyć.</small></p></section>"""
    import google_boty
    tabs_html = zasiegi.tabs(main_html, zasiegi.tab_pinterest(now, titles), zasiegi.tab_facebook(now, titles, posts, acc),
                             google_boty.tab(analiza.google({"gsc": load(os.path.join(DATA, "gsc.json"), {})})) + _biuro(now) + _warsztat(now),
                             _eko(brand, now), _studio(now))
    page = f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Raport – Złote Studio</title><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link href="https://fonts.googleapis.com/css2?family=Outfit:wght@500;600;700&display=swap" rel="stylesheet">
<style>body{{font-family:system-ui,sans-serif;max-width:1100px;margin:auto;padding:16px;background:#f6f3ec;color:#1d1d1d}}
h1{{margin-bottom:0}}.sub{{color:#666;margin-top:4px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;margin:18px 0}}
.tile{{background:#fff;border-radius:12px;padding:14px}}.tile small{{color:#666;display:block}}.tile strong{{font-size:28px;display:block;margin:4px 0}}
.up{{color:#1b7a3d}}.down{{color:#b3261e}}
section,.card{{background:#fff;border-radius:12px;padding:16px;margin:14px 0}}
.best{{display:flex;gap:16px;align-items:center}}.best img{{width:140px;border-radius:10px}}.best h2{{margin:0 0 6px;font-size:18px}}.best p{{margin:4px 0}}
table{{width:100%;border-collapse:collapse;font-size:14px}}th,td{{text-align:left;padding:8px 6px;border-bottom:1px solid #eee;vertical-align:top}}
th{{color:#666;font-weight:600}}small{{color:#777}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px}}.grid .card{{margin:0}}
.card h3{{margin:0 0 10px;font-size:16px}}.row{{display:grid;grid-template-columns:150px 1fr auto auto;gap:8px;align-items:center;margin:6px 0;font-size:14px}}
.bar{{background:#eee;border-radius:6px;height:10px;overflow:hidden}}.bar span{{display:block;height:100%;background:#113d34}}
.note{{background:#fff7e0;border-radius:10px;padding:10px 14px}}.wrap{{overflow-x:auto}}{analiza.CSS}{zasiegi.TABS_CSS}{_eko_css()}{_studio_css()}</style></head><body>
<h1 style="font-family:Outfit,system-ui,sans-serif">✨ Złote Studio · Centrum dowodzenia</h1><p class="sub">Aktualizacja: {now.strftime("%d.%m.%Y")} · odświeża się codziennie przed nowym postem</p>
{tabs_html}
</body></html>"""
    os.makedirs(os.path.join(DOCS, "raport"), exist_ok=True)
    with open(os.path.join(DOCS, "raport", "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


LEAD_MIN = 80     # tyle minut przed czasem automat zaczyna przygotowywać post (GitHub potrafi spóźnić start)
RETRY_HOURS = 3   # jeśli publikacja się nie udała, kolejne uruchomienia próbują jeszcze przez tyle godzin


def planned_time(day):
    hour = (for_day(day) or {}).get("hour") or DEFAULT_HOUR[kind(day)]
    return dt.datetime.combine(day, dt.time(hour, 30), TZ)


def gate():
    """Harmonogram startuje co 15 min. Post jest przygotowywany z wyprzedzeniem, a publikacja czeka na swoją minutę."""
    now = dt.datetime.now(TZ)
    day = now.date()
    at = planned_time(day)
    path = os.path.join(DOCS, "media", day.isoformat(), "meta.json")
    done = os.path.exists(path)
    published = done and bool(json.load(open(path, encoding="utf-8")).get("published"))
    print(f"Zaplanowano na {at:%H:%M}, teraz {now:%H:%M}, post: "
          f"{'opublikowany' if published else 'przygotowany' if done else 'jeszcze nie powstał'}", file=sys.stderr)
    if not done:
        return now >= at - dt.timedelta(minutes=LEAD_MIN)
    # ratunek: post jest, ale nic nie poszło (np. przerwane zadanie) – spróbuj ponownie
    auto = os.environ.get("AUTO_PUBLISH") == "true"
    return auto and not published and at + dt.timedelta(minutes=30) <= now <= at + dt.timedelta(hours=RETRY_HOURS)


def wait():
    """Czeka do zaplanowanej minuty (najwyżej LEAD_MIN + 10 min), żeby post wyszedł punktualnie."""
    import time
    now = dt.datetime.now(TZ)
    secs = (planned_time(now.date()) - now).total_seconds()
    if secs > 0:
        secs = min(secs, (LEAD_MIN + 10) * 60)
        print(f"Czekam {secs / 60:.0f} min do zaplanowanej godziny publikacji")
        time.sleep(secs)
    else:
        print("Zaplanowana godzina już minęła – publikuję od razu")


if __name__ == "__main__" and sys.argv[1:] == ["gate"]:
    print("run=" + ("true" if gate() else "false"))
elif __name__ == "__main__" and sys.argv[1:] == ["wait"]:
    wait()
