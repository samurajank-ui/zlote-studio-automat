"""Cztery boty Google (dane z Search Console, bez obchodzenia zasad Google).

1. tematy()       – „Nowe tematy z Google”: hasła, na które Google już nas pokazuje, a nie mamy o nich artykułu
                    → trafiają do kolejki bloga (data/blog_kolejka.json).
2. tytuly()       – „Lepsze tytuły w Google”: strony z wyświetleniami, ale bez kliknięć dostają nowy tytuł i opis;
                    po 4 tygodniach bot porównuje klikalność i w razie pogorszenia przywraca stary tytuł.
3. sezon()        – „Sezon z wyprzedzeniem”: 10–49 dni przed sezonem (data/na_czasie.json) dopisuje temat do kolejki bloga,
                    żeby Google zdążył ocenić artykuł przed szczytem.
4. indeks()       – „Strażnik indeksowania”: sprawdza (URL Inspection API), które strony Google już ma, a których nie.

Kolejka bloga jest czytana przez blog.choose(): najpierw sezon, potem Google, potem zwykła rotacja.
"""
import datetime as dt
import html
import json
import os
import re
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")
QUEUE = os.path.join(DATA, "blog_kolejka.json")
MOMENTS = os.path.join(DATA, "na_czasie.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")

IDEAS_PER_WEEK = 2       # ile nowych tematów z Google tygodniowo
MAX_PENDING_GOOGLE = 3   # tyle tematów z Google może czekać w kolejce
SEASON_FROM, SEASON_TO = 10, 49  # tyle dni przed sezonem piszemy artykuł
TITLE_MIN_IMPR = 30      # strona musi mieć tyle wyświetleń w 28 dni, żeby testować tytuł
TITLE_MAX_CTR = 0.02     # … i klikalność poniżej 2%
TITLE_MAX_POS = 20
TITLE_EVAL_DAYS = 28     # po tylu dniach oceniamy nowy tytuł
TITLE_COOLDOWN = 60      # ta sama strona najwyżej raz na 2 miesiące
INDEX_MAX = 40           # tyle adresów sprawdzamy tygodniowo
BRAND = ("złote studio", "zlote studio", "zlotestudio")


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-ząćęłńóśźż]{4,}", text.lower())}


def _cover(a, b):
    """Jaką część słów hasła `a` zawiera tekst `b`."""
    sa = _stems(a)
    return len(sa & _stems(b)) / len(sa) if sa else 0.0


# ------------------------------------------------------------------ kolejka bloga

def queue_add(item):
    q = load(QUEUE, [])
    if any(_cover(item["keyword"], x["keyword"]) >= 0.8 and _cover(x["keyword"], item["keyword"]) >= 0.8 for x in q):
        return False
    q.append(item)
    save(QUEUE, q[-60:])
    return True


def queue_next(today, used):
    """Pierwszy temat z kolejki, który już czas napisać i którego jeszcze nie ma na blogu (sezon przed Google)."""
    q = load(QUEUE, [])
    ready = [x for x in q if not x.get("done") and x["due"] <= today.isoformat()
             and not any(_cover(x["keyword"], u) >= 0.8 for u in used)]
    ready.sort(key=lambda x: (x["source"] != "sezon", x["due"]))
    return ready[0] if ready else None


def refine(keyword, suggest, coverage, avoid=()):
    """Sprawdza frazę w podpowiedziach Google i w treści poradnika.
    Zwraca (fraza, fragment poradnika, czy potwierdzona w podpowiedziach) albo None, gdy poradnik nie pokrywa tematu.
    Podpowiedzi są w kolejności popularności – bliski wariant, który ludzie wpisują częściej, wygrywa z naszą frazą."""
    words = keyword.split()
    sugg = []
    for q in dict.fromkeys([keyword, " ".join(words[:2])]):
        sugg += [s_.strip().lower() for s_ in suggest(q)]
    sugg = [s_ for s_ in dict.fromkeys(sugg) if 2 <= len(s_.split()) <= 8
            and not re.search(r"\b(19|20)\d\d\b|pdf|chomikuj|allegro|olx|forum|wikipedia", s_)]
    variants = [s_ for s_ in sugg if _cover(keyword, s_) >= 0.6 and _cover(s_, keyword) >= 0.5]
    validated = bool(variants) or keyword in sugg
    order = list(dict.fromkeys(variants + [keyword]))  # popularniejsze warianty najpierw, nasza fraza na końcu
    order = [o for o in order if not any(_cover(o, a) >= 0.8 and _cover(a, o) >= 0.8 for a in avoid)] or [keyword]
    # wariant z podpowiedzi musi być prawie w całości pokryty treścią poradnika (artykuł ma uczciwie odpowiedzieć),
    # nasza fraza – tak jak zwykłe tematy bloga; na koniec wystarczy połowa
    for o in order:
        cov, chunk = coverage(o)
        if cov >= (0.6 if o == keyword else 0.75):
            return o, chunk, validated
    cov, chunk = coverage(order[-1])
    return (order[-1], chunk, validated) if cov >= 0.5 else None


def queue_mark(item, phrase, validated):
    q = load(QUEUE, [])
    for x in q:
        if x["keyword"] == item["keyword"] and not x.get("done"):
            x["phrase"], x["validated"] = phrase, validated
    save(QUEUE, q)


def queue_skip(item, reason):
    q = load(QUEUE, [])
    for x in q:
        if x["keyword"] == item["keyword"] and not x.get("done"):
            x["done"], x["skipped"] = "pominięty", reason
    save(QUEUE, q)


def queue_source(keyword):
    """Skąd był temat artykułu: „sezon”, „google” albo None (zwykła rotacja)."""
    return next((x["source"] for x in load(QUEUE, []) if x["keyword"] == keyword and not x.get("done")), None)


def queue_done(keyword, day, slug):
    q = load(QUEUE, [])
    for x in q:
        if x["keyword"] == keyword and not x.get("done"):
            x["done"], x["slug"] = day.isoformat(), slug
    save(QUEUE, q)


# ------------------------------------------------------------------ 1. nowe tematy z Google

def _ebook_by_page(url, brand):
    """Poradnik, do którego należy strona: artykuł, post, narzędzie, strona tematyczna albo „Zajrzyj do środka”."""
    path = url.split("?")[0].split("#")[0].replace(SITE, "").strip("/")
    parts = path.split("/")
    if parts[0] == "blog" and len(parts) > 1:
        return next((p["ebook"] for p in load(os.path.join(DATA, "blog.json"), []) if p["slug"] == parts[1]), None)
    if parts[0] == "p" and len(parts) > 1:
        return next((p["ebook"] for p in load(os.path.join(DATA, "posts.json"), []) if p["date"] == parts[1]), None)
    if parts[0] == "narzedzia" and len(parts) > 1:
        import narzedzia
        return narzedzia.TOOLS.get(parts[1], {}).get("ebook")
    if parts[0] == "poradnik" and len(parts) > 1:
        return next((e["id"] for e in brand["ebooks"] if e["url"].rstrip("/").endswith(parts[1])), None)
    import seo
    return next((eid for eid, t in seo.TOPICS.items() if t["slug"] == parts[0]), None)


def _ebook_for(query, brand, page=""):
    eid = _ebook_by_page(page, brand) if page else None
    if eid:
        return eid
    kw = load(os.path.join(DATA, "keywords.json"), {})
    best, score = None, 0.0
    for e in brand["ebooks"]:
        text = " ".join(kw.get(e["id"], [])) + " " + e["title"] + " " + e.get("contents", "") + " " + e.get("audience", "")
        s = _cover(query, text)
        if s > score:
            best, score = e["id"], s
    return best if score >= 0.5 else None


def tematy(rows, day, brand):
    """rows: wiersze Search Console (page, query). Zwraca dodane tematy."""
    posts = load(os.path.join(DATA, "blog.json"), [])
    covered = [p.get("keyword", "") + " " + p.get("title", "") for p in posts]
    pending = [x for x in load(QUEUE, []) if x["source"] == "google" and not x.get("done")]
    room = min(IDEAS_PER_WEEK, MAX_PENDING_GOOGLE - len(pending))
    if room <= 0:
        return []
    agg = {}
    for r in rows:
        page, query = r["keys"][0], r["keys"][1].strip().lower()
        if any(b in query for b in BRAND) or len(query.split()) < 2:
            continue
        a = agg.setdefault(query, {"impressions": 0, "best": 999, "page": page})
        a["impressions"] += r["impressions"]
        if r["position"] < a["best"]:
            a["best"], a["page"] = r["position"], page
    added = []
    for query, a in sorted(agg.items(), key=lambda kv: -kv[1]["impressions"]):
        if len(added) >= room:
            break
        on_article = "/blog/" in a["page"] and a["best"] <= 30  # tym zajmuje się bot rozbudowujący artykuł
        on_tool = "/narzedzia/" in a["page"]  # narzędzie samo jest odpowiedzią – nie piszemy dla niego konkurencji
        if on_article or on_tool or any(_cover(query, c) >= 0.6 for c in covered):
            continue
        eid = _ebook_for(query, brand, a["page"])
        if not eid:
            continue
        item = {"ebook": eid, "keyword": query, "source": "google", "added": day.isoformat(), "due": day.isoformat(),
                "reason": f"Google pokazał stronę na to hasło {a['impressions']}× (pozycja {a['best']:.0f}), a nie mamy o tym artykułu"}
        if queue_add(item):
            added.append(item)
            print(f"Nowy temat z Google: „{query}” → {eid}")
    return added


# ------------------------------------------------------------------ 3. sezon z wyprzedzeniem

def sezon(day):
    added = []
    for m in load(MOMENTS, {}).get("momenty", []):
        if not m.get("fraza"):
            continue
        start = dt.date.fromisoformat(m["od"])
        ahead = (start - day).days
        if SEASON_FROM <= ahead <= SEASON_TO:
            item = {"ebook": m["ebook"], "keyword": m["fraza"], "source": "sezon", "added": day.isoformat(),
                    "due": day.isoformat(), "reason": f"sezon od {m['od']}: {m['temat'][:90]}"}
            if queue_add(item):
                added.append(item)
                print(f"Temat sezonowy: „{m['fraza']}” (sezon od {m['od']})")
    return added


# ------------------------------------------------------------------ 2. lepsze tytuły

TITLE_SCHEMA = {"type": "OBJECT", "properties": {"title": {"type": "STRING"}, "description": {"type": "STRING"}},
                "required": ["title", "description"]}


def _head(page):
    t = re.search(r"<title>(.*?)</title>", page, re.S)
    d = re.search(r'<meta name="description" content="(.*?)">', page, re.S)
    return (html.unescape(t.group(1)) if t else ""), (html.unescape(d.group(1)) if d else "")


def _set_head(page, title, desc):
    te, de = html.escape(title), html.escape(desc)
    page = re.sub(r"<title>.*?</title>", lambda m: f"<title>{te}</title>", page, count=1, flags=re.S)
    page = re.sub(r'<meta name="description" content=".*?">', lambda m: f'<meta name="description" content="{de}">', page, count=1, flags=re.S)
    page = re.sub(r'<meta property="og:title" content=".*?">', lambda m: f'<meta property="og:title" content="{te}">', page, count=1, flags=re.S)
    page = re.sub(r'<meta property="og:description" content=".*?">', lambda m: f'<meta property="og:description" content="{de}">', page, count=1, flags=re.S)
    return page


def _page_stats(rows):
    out = {}
    for r in rows:
        url = r["keys"][0].split("#")[0].split("?")[0]
        s = out.setdefault(url, {"impressions": 0, "clicks": 0, "pos_w": 0.0, "queries": []})
        s["impressions"] += r["impressions"]
        s["clicks"] += r["clicks"]
        s["pos_w"] += r["position"] * r["impressions"]
        s["queries"].append((r["impressions"], r["keys"][1]))
    for s in out.values():
        s["position"] = s["pos_w"] / s["impressions"] if s["impressions"] else 0
        s["ctr"] = s["clicks"] / s["impressions"] if s["impressions"] else 0
        s["queries"] = [q for _, q in sorted(s["queries"], reverse=True)[:6]]
    return out


def _related(slug):
    """Pokrewne hasła z Biura słów kluczowych dla poradnika tej strony (do opisu w Google)."""
    try:
        import biuro
        post = next((p for p in load(os.path.join(DATA, "blog.json"), []) if p["slug"] == slug), None)
        ph = biuro.signals().get(post["ebook"], {}).get("phrases", [])[:4] if post else []
        return f"Pokrewne hasła, które ludzie wpisują (użyj jednego w opisie, jeśli pasuje do artykułu): {', '.join(ph)}\n" if ph else ""
    except Exception:
        return ""


def tytuly(rows, day, state, gen=None):
    """Ocena wcześniejszych testów i nowe testy tytułów. `gen` – funkcja AI (domyślnie Gemini), podmieniana w testach."""
    import content
    gen = gen or (lambda prompt: content.from_gemini(prompt, schema=TITLE_SCHEMA, temperature=0.6,
                                                     check=lambda x: 20 <= len(x.get("title", "")) <= 65 and 100 <= len(x.get("description", "")) <= 165))
    tests = state.setdefault("titles", {})
    stats = _page_stats(rows)
    log = []
    # ocena
    for slug, t in tests.items():
        if t.get("result") or (day - dt.date.fromisoformat(t["date"])).days < TITLE_EVAL_DAYS:
            continue
        s = stats.get(f"{SITE}/blog/{slug}/", {"impressions": 0, "clicks": 0, "ctr": 0})
        t["after"] = {"impressions": s["impressions"], "clicks": s["clicks"], "ctr": round(s["ctr"], 4)}
        path = os.path.join(DOCS, "blog", slug, "index.html")
        if s["impressions"] >= TITLE_MIN_IMPR and s["ctr"] < t["before"]["ctr"] * 0.8 and os.path.exists(path):
            page = open(path, encoding="utf-8").read()
            open(path, "w", encoding="utf-8").write(_set_head(page, t["old_title"], t["old_desc"]))
            t["result"] = "przywrócono stary tytuł (nowy klikał się gorzej)"
        else:
            t["result"] = "nowy tytuł zostaje"
        log.append(f"Tytuł „{t['new_title']}”: {t['result']}")
    # nowe testy
    for url, s in sorted(stats.items(), key=lambda kv: -kv[1]["impressions"]):
        if "/blog/" not in url or s["impressions"] < TITLE_MIN_IMPR or s["ctr"] >= TITLE_MAX_CTR or s["position"] > TITLE_MAX_POS:
            continue
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        prev = tests.get(slug)
        if prev and (day - dt.date.fromisoformat(prev["date"])).days < TITLE_COOLDOWN:
            continue
        path = os.path.join(DOCS, "blog", slug, "index.html")
        if not os.path.exists(path):
            continue
        page = open(path, encoding="utf-8").read()
        old_t, old_d = _head(page)
        prompt = f"""Popraw tytuł strony i opis widoczny w wynikach Google dla artykułu z polskiego bloga z poradnikami.
Strona pokazuje się w Google, ale prawie nikt jej nie klika.
Obecny tytuł: {old_t}
Obecny opis: {old_d}
Hasła, na które Google ją pokazuje (od najczęstszego): {", ".join(s["queries"])}
{_related(slug)}Zasady:
- "title": 40–60 znaków, zaczyna się od najczęstszego hasła (może być odmienione), konkretna korzyść, bez nazwy marki, bez wykrzykników i CAPS LOCK,
- "description": 130–155 znaków, odpowiada wprost na hasło, zachęca do kliknięcia, bez obietnic efektów, bez wymyślonych liczb i statystyk,
- treść musi zgadzać się z artykułem – nie obiecuj czegoś, czego tam nie ma."""
        a = gen(prompt)
        if not a:
            continue
        open(path, "w", encoding="utf-8").write(_set_head(page, a["title"].strip(), a["description"].strip()))
        tests[slug] = {"date": day.isoformat(), "old_title": old_t, "old_desc": old_d, "new_title": a["title"].strip(),
                       "new_desc": a["description"].strip(), "queries": s["queries"],
                       "before": {"impressions": s["impressions"], "clicks": s["clicks"], "ctr": round(s["ctr"], 4),
                                  "position": round(s["position"], 1)}}
        log.append(f"Nowy tytuł: „{old_t}” → „{a['title'].strip()}”")
        break  # jeden test tygodniowo – łatwiej ocenić efekt
    for line in log:
        print(line)
    return log


# ------------------------------------------------------------------ 4. strażnik indeksowania

COVERAGE_PL = {
    "Submitted and indexed": "w Google ✅",
    "Indexed, not submitted in sitemap": "w Google ✅",
    "Discovered - currently not indexed": "Google zna adres, jeszcze nie dodał",
    "Crawled - currently not indexed": "Google odwiedził, ale jeszcze nie dodał",
    "URL is unknown to Google": "Google jeszcze nie zna strony",
    "Duplicate, Google chose different canonical than user": "Google uznał za duplikat innej strony",
    "Page with redirect": "przekierowanie",
    "Excluded by ‘noindex’ tag": "wyłączona z Google (noindex)",
}


def _urls():
    path = os.path.join(DOCS, "sitemap.xml")
    urls = re.findall(r"<loc>(.*?)</loc>", open(path, encoding="utf-8").read()) if os.path.exists(path) else []
    def prio(u):
        return (0 if u.rstrip("/") == SITE else 1 if "/narzedzia/" in u else 2 if "/blog/" in u else 4 if "/p/" in u else 3)
    return sorted(dict.fromkeys(urls), key=prio)


def indeks(token, day, state, prop):
    old = {p["url"]: p for p in (state.get("index") or {}).get("pages", [])}
    pages, errors = [], 0
    for url in _urls()[:INDEX_MAX]:
        prev = old.get(url)
        if prev and prev.get("indexed") and (day - dt.date.fromisoformat(prev["checked"])).days < 28:
            pages.append(prev)  # zaindeksowane strony sprawdzamy raz na 4 tygodnie
            continue
        body = json.dumps({"inspectionUrl": url, "siteUrl": prop, "languageCode": "pl"}).encode()
        req = urllib.request.Request("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect", data=body, method="POST",
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.load(r).get("inspectionResult", {}).get("indexStatusResult", {})
        except Exception as e:
            errors += 1
            print("Indeksowanie:", url, str(e)[:150])
            if errors >= 3:
                break
            continue
        cov = res.get("coverageState", "")
        pages.append({"url": url, "indexed": res.get("verdict") == "PASS", "coverage": COVERAGE_PL.get(cov, cov or "brak danych"),
                      "last_crawl": (res.get("lastCrawlTime") or "")[:10], "checked": day.isoformat()})
    if pages:
        state["index"] = {"date": day.isoformat(), "pages": pages}
        ok = sum(p["indexed"] for p in pages)
        print(f"Indeksowanie: {ok}/{len(pages)} sprawdzonych stron jest w Google")


# ------------------------------------------------------------------ zakładka raportu

def tab(google_html, esc=html.escape):
    g = load(os.path.join(DATA, "gsc.json"), {})
    parts = [google_html or '<p class="note">ℹ️ Bot Google czeka na pierwsze dane z Search Console (odczyt we wtorki).</p>']
    idx = g.get("index")
    if idx:
        pages = idx["pages"]
        ok = sum(p["indexed"] for p in pages)
        bad = [p for p in pages if not p["indexed"]]
        rows = "".join(f'<tr><td><a href="{esc(p["url"])}" target="_blank" rel="noopener">{esc(p["url"].replace(SITE, "") or "/")}</a></td>'
                       f'<td>{esc(p["coverage"])}</td><td>{esc(p.get("last_crawl") or "–")}</td></tr>' for p in bad[:15])
        if len(bad) > 15:
            rows += f'<tr><td colspan="3"><small>… i {len(bad) - 15} kolejnych (głównie strony postów – te są najmniej ważne)</small></td></tr>'
        parts.append(f'<section><h2>🛡️ Strażnik indeksowania</h2><p>Stan na {idx["date"]}: <b>{ok} z {len(pages)}</b> sprawdzonych stron jest w Google.</p>'
                     + (f'<p><small>Te strony warto zgłosić w Search Console: wklej adres u góry → „Poproś o zindeksowanie” '
                        f'(nie częściej niż raz na stronę).</small></p><div class="wrap"><table><tr><th>Strona</th><th>Stan w Google</th>'
                        f'<th>Ostatnia wizyta Google</th></tr>{rows}</table></div>' if bad else "<p>Wszystkie sprawdzone strony są w Google 🎉</p>")
                     + "</section>")
    q = load(QUEUE, [])
    if q:
        src = {"google": "🔎 z Google", "sezon": "📅 sezon", "biuro": "🏢 biuro"}
        open_ = [x for x in q if not x.get("done")]
        done = [x for x in q if x.get("done")][-5:][::-1]
        def check(x):
            if "validated" not in x:
                return "sprawdzi przy pisaniu"
            return ("✅ ludzie tego szukają" if x["validated"] else "⚠️ brak w podpowiedziach") + (
                f' → „{esc(x["phrase"])}”' if x.get("phrase") and x["phrase"] != x["keyword"] else "")
        rows = "".join(f'<tr><td>{esc(x["keyword"])}</td><td>{src.get(x["source"], x["source"])}</td><td><small>{esc(x["reason"])}</small></td>'
                       f'<td><small>{check(x)}</small></td></tr>' for x in open_)
        drows = "".join(f'<li>{x["done"]}: „{esc(x.get("phrase") or x["keyword"])}” ({src.get(x["source"], x["source"])})'
                        + (f' – pominięty: {esc(x["skipped"])}' if x.get("skipped") else "")
                        + (f' – <a href="{SITE}/blog/{x["slug"]}/">artykuł</a>' if x.get("slug") else "") + "</li>" for x in done)
        parts.append('<section><h2>📝 Kolejka tematów bloga</h2>'
                     + (f'<div class="wrap"><table><tr><th>Temat (fraza)</th><th>Skąd</th><th>Dlaczego</th><th>Podpowiedzi Google</th></tr>{rows}</table></div>' if rows
                        else "<p>Kolejka pusta – blog pisze według zwykłej rotacji.</p>")
                     + (f"<h3>Ostatnio napisane z kolejki</h3><ul>{drows}</ul>" if drows else "")
                     + "<p><small>Najpierw tematy sezonowe (pisane 10–49 dni przed sezonem), potem hasła z Google, potem zwykła rotacja poradników.</small></p></section>")
    pages = (g.get("last") or {}).get("pages") or {}
    arts = load(os.path.join(DATA, "blog.json"), [])
    if arts and pages:
        names = {"sezon": "📅 sezon z wyprzedzeniem", "google": "🔎 tematy z Google", "biuro": "🏢 biuro słów kluczowych", "rotacja": "zwykła rotacja"}
        groups = {}
        for a in arts:
            st = pages.get(f"{SITE}/blog/{a['slug']}/", {})
            gr = groups.setdefault(a.get("source", "rotacja"), {"n": 0, "impressions": 0, "clicks": 0, "pos": [], "age": []})
            gr["n"] += 1
            gr["impressions"] += st.get("impressions", 0)
            gr["clicks"] += st.get("clicks", 0)
            if st.get("impressions"):
                gr["pos"].append(st["position"])
            gr["age"].append((dt.date.fromisoformat(g["last"]["date"]) - dt.date.fromisoformat(a["date"])).days)
        rows = "".join(f'<tr><td>{names.get(k, k)}</td><td>{v["n"]}</td><td>{sum(v["age"]) // len(v["age"])} dni</td>'
                       f'<td>{v["impressions"] / v["n"]:.1f}</td><td>{v["clicks"]}</td>'
                       f'<td>{(sum(v["pos"]) / len(v["pos"])):.1f}</td></tr>'.replace(".", ",") if v["pos"] else
                       f'<tr><td>{names.get(k, k)}</td><td>{v["n"]}</td><td>{sum(v["age"]) // len(v["age"])} dni</td><td>0</td><td>0</td><td>–</td></tr>'
                       for k, v in sorted(groups.items()))
        parts.append('<section><h2>📈 Czy boty działają?</h2><div class="wrap"><table><tr><th>Skąd temat artykułu</th><th>Artykuły</th>'
                     '<th>Średni wiek</th><th>Wyświetlenia na artykuł (28 dni)</th><th>Kliknięcia</th><th>Średnia pozycja</th></tr>'
                     f'{rows}</table></div><p><small>Porównuj grupy o podobnym wieku – Google potrzebuje 4–8 tygodni, żeby ocenić nowy artykuł. '
                     'Artykuły sprzed botów liczą się jako „zwykła rotacja”.</small></p></section>')
    tests = g.get("titles") or {}
    if tests:
        def pc(v):
            return f"{v * 100:.1f}%".replace(".", ",")
        rows = "".join(f'<tr><td>{t["date"]}</td><td><small>{esc(t["old_title"])}</small><br>→ <b>{esc(t["new_title"])}</b></td>'
                       f'<td>{pc(t["before"]["ctr"])}</td><td>{pc(t["after"]["ctr"]) if t.get("after") else "–"}</td>'
                       f'<td>{esc(t.get("result") or "test trwa (4 tygodnie)")}</td></tr>'
                       for _, t in sorted(tests.items(), key=lambda kv: kv[1]["date"], reverse=True)[:8])
        parts.append('<section><h2>✏️ Testy tytułów w Google</h2><div class="wrap"><table><tr><th>Start</th><th>Tytuł</th>'
                     f'<th>Klikalność przed</th><th>Po</th><th>Wynik</th></tr>{rows}</table></div></section>')
    else:
        parts.append('<p class="note">✏️ Testy tytułów ruszą, gdy któryś artykuł zbierze ok. 30 wyświetleń w Google w 28 dni '
                     "przy klikalności poniżej 2%. Bot zmienia wtedy tytuł, a po 4 tygodniach sprawdza, czy pomogło.</p>")
    return "".join(parts)
