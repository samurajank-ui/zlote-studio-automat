"""Bot „Google podpowiada” – raz w tygodniu (wtorek) czyta Search Console i rozbudowuje artykuły,
które są na 2. stronie Google (pozycje ok. 5–20), o odpowiedzi na hasła, które ludzie naprawdę wpisują.

Wymaga sekretu GSC_KEY (klucz JSON konta usługi Google z dostępem do Search Console, tylko odczyt).
python src/main.py gsc   -> statystyki do raportu + rozbudowa do 2 artykułów
"""
import datetime as dt
import html
import json
import os
import re
import urllib.parse
import urllib.request

import content

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
STATE = os.path.join(ROOT, "data", "gsc.json")
BLOG = os.path.join(ROOT, "data", "blog.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
PROPERTY = os.environ.get("GSC_PROPERTY", SITE + "/")
RUN_DAY = 1          # wtorek
MAX_PAGES = 2        # ile artykułów tygodniowo
MIN_IMPRESSIONS = 2  # minimum wyświetleń hasła w 28 dni
COOLDOWN_DAYS = 30   # ten sam artykuł najwyżej raz na miesiąc

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "sections": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "heading": {"type": "STRING"}, "body": {"type": "STRING"}}, "required": ["heading", "body"]}},
        "faq": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "question": {"type": "STRING"}, "answer": {"type": "STRING"}}, "required": ["question", "answer"]}},
    },
    "required": ["sections", "faq"],
}


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def _token():
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account
    info = json.loads(os.environ["GSC_KEY"])
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
    creds.refresh(Request())
    return creds.token


def query(token, days=28, dims=("page", "query")):
    end = dt.date.today() - dt.timedelta(days=2)
    body = {"startDate": (end - dt.timedelta(days=days)).isoformat(), "endDate": end.isoformat(),
            "dimensions": list(dims), "rowLimit": 5000}
    url = f"https://searchconsole.googleapis.com/webmasters/v3/sites/{urllib.parse.quote(PROPERTY, safe='')}/searchAnalytics/query"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r).get("rows", [])


def _text(page_html):
    main = re.search(r"<main>(.*?)</main>", page_html, re.S)
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", main.group(1) if main else page_html, flags=re.S)
    t = re.sub(r"<(h2|h3)[^>]*>", "\n## ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"[ \t]+", " ", html.unescape(t)).strip()


def _md(text):
    import blog
    return blog._md(text)


def improve(entry, queries, day):
    """Dopisuje do artykułu 1–2 sekcje i 2–3 pytania FAQ odpowiadające na podane hasła."""
    path = os.path.join(DOCS, "blog", entry["slug"], "index.html")
    page = open(path, encoding="utf-8").read()
    article = _text(page)[:9000]
    qs = "\n".join(f"- „{q['query']}” (pozycja {q['position']:.0f}, wyświetlenia {q['impressions']})" for q in queries[:8])
    prompt = f"""Jesteś redaktorem polskiego bloga z praktycznymi poradnikami (Złote Studio).
Poniżej jest artykuł „{entry['title']}”. W Google pojawia się on na hasła, na które odpowiada zbyt słabo:
{qs}

Napisz uzupełnienie artykułu, które rzetelnie odpowie na te hasła:
- "sections": 1 lub 2 nowe sekcje (nagłówek + treść 120–220 słów). Nagłówek ma naturalnie zawierać najważniejsze hasło.
  Treść: konkretne kroki i przykłady, krótkie akapity, ewentualnie lista z "- ". Bez lania wody.
- "faq": 2 lub 3 pytania z krótkimi odpowiedziami (2–4 zdania), sformułowane tak, jak ludzie je wpisują.
Zasady: pisz po polsku, w tym samym tonie co artykuł. Nie powtarzaj tego, co już jest w artykule.
Nie wymyślaj statystyk, badań, cen ani nazw instytucji. Nie obiecuj efektów. Bez reklamy poradnika – to robi sam artykuł.

ARTYKUŁ:
{article}"""
    a = content.from_gemini(prompt, schema=SCHEMA, check=lambda x: bool(x.get("sections")) and bool(x.get("faq")), temperature=0.5)
    if not a:
        return False
    existing = re.findall(r'<h2 id="s(\d+)">', page)
    n = max([int(x) for x in existing] or [0])
    new_secs, new_toc = "", ""
    for i, s in enumerate(a["sections"][:2], n + 1):
        new_secs += f'<h2 id="s{i}">{html.escape(s["heading"])}</h2>{_md(s["body"])}'
        new_toc += f'<li><a href="#s{i}">{html.escape(s["heading"])}</a></li>'
    faq_new = a["faq"][:3]
    faq_html = "".join(f"<h3>{html.escape(f['question'])}</h3><p>{html.escape(f['answer'])}</p>" for f in faq_new)
    if '<section class="faq">' not in page:
        return False
    page = page.replace('<section class="faq">', new_secs + '<section class="faq">', 1)
    if "</ol></nav>" in page:  # spis treści (starsze artykuły go nie mają)
        page = page.replace("</ol></nav>", new_toc + "</ol></nav>", 1)
    page = re.sub(r'(<section class="faq"><h2>Najczęstsze pytania</h2>.*?)(</section>)', lambda m: m.group(1) + faq_html + m.group(2), page, count=1, flags=re.S)
    # dane strukturalne: FAQ i data aktualizacji
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    if m:
        ld = json.loads(m.group(1))
        for item in ld if isinstance(ld, list) else [ld]:
            if item.get("@type") == "Article":
                item["dateModified"] = day.isoformat()
            if item.get("@type") == "FAQPage":
                item["mainEntity"] += [{"@type": "Question", "name": f["question"],
                                        "acceptedAnswer": {"@type": "Answer", "text": f["answer"]}} for f in faq_new]
        page = page[:m.start(1)] + json.dumps(ld, ensure_ascii=False) + page[m.end(1):]
    page = re.sub(r'(<p class="meta">\d{4}-\d{2}-\d{2})( · zaktualizowano \d{4}-\d{2}-\d{2})?', rf"\1 · zaktualizowano {day.isoformat()}", page, count=1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return [s["heading"] for s in a["sections"][:2]] + [f["question"] for f in faq_new]


def run(day, force=False):
    if not os.environ.get("GSC_KEY"):
        print("Bot Google: brak GSC_KEY – pomijam")
        return
    if day.weekday() != RUN_DAY and not force:
        print("Bot Google: działa we wtorki")
        return
    state = load(STATE, {"improved": {}, "history": []})
    token = _token()
    totals = query(token, dims=("date",))
    rows = query(token)
    clicks = sum(r["clicks"] for r in totals)
    impr = sum(r["impressions"] for r in totals)
    pos = (sum(r["position"] * r["impressions"] for r in totals) / impr) if impr else 0
    top = sorted(({"query": r["keys"][1], "page": r["keys"][0], "clicks": r["clicks"], "impressions": r["impressions"],
                   "position": round(r["position"], 1)} for r in rows), key=lambda x: -x["impressions"])
    state["last"] = {"date": day.isoformat(), "clicks": clicks, "impressions": impr, "position": round(pos, 1), "top": top[:15],
                     "queries": top[:300]}  # wszystkie hasła – dla Biura słów kluczowych
    import google_boty
    state["last"]["pages"] = {u: {"impressions": v["impressions"], "clicks": v["clicks"], "position": round(v["position"], 1)}
                              for u, v in google_boty._page_stats(rows).items()}
    print(f"Google (28 dni): {impr} wyświetleń, {clicks} kliknięć, średnia pozycja {pos:.1f}")
    tool_rows = [r for r in rows if "/narzedzia/" in r["keys"][0]]
    t_impr = sum(r["impressions"] for r in tool_rows)
    t_clicks = sum(r["clicks"] for r in tool_rows)
    t_top = sorted(tool_rows, key=lambda r: -r["impressions"])[:5]
    state["last"]["tools"] = {"impressions": t_impr, "clicks": t_clicks,
                              "top": [{"query": r["keys"][1], "impressions": r["impressions"], "position": round(r["position"], 1)} for r in t_top]}
    print(f"Narzędzia w Google (28 dni): {t_impr} wyświetleń, {t_clicks} kliknięć")

    posts = load(BLOG, [])
    by_url = {f"{SITE}/blog/{p['slug']}/": p for p in posts}
    cand = {}
    for q in top:
        p = by_url.get(q["page"].split("?")[0].split("#")[0])
        if not p or not (4.5 <= q["position"] <= 30) or q["impressions"] < MIN_IMPRESSIONS:
            continue
        last = state["improved"].get(p["slug"])
        if last and (day - dt.date.fromisoformat(last)).days < COOLDOWN_DAYS:
            continue
        cand.setdefault(p["slug"], []).append(q)
    done = []
    for slug, qs in sorted(cand.items(), key=lambda kv: -sum(q["impressions"] for q in kv[1]))[:MAX_PAGES]:
        entry = next(p for p in posts if p["slug"] == slug)
        added = improve(entry, qs, day)
        if added:
            entry["updated"] = day.isoformat()
            state["improved"][slug] = day.isoformat()
            done.append({"date": day.isoformat(), "slug": slug, "title": entry["title"],
                         "queries": [q["query"] for q in qs[:5]], "added": added})
            print(f"Rozbudowano: {entry['title']} ← {', '.join(q['query'] for q in qs[:5])}")
    if done:
        with open(BLOG, "w", encoding="utf-8") as f:
            json.dump(posts, f, ensure_ascii=False, indent=2)
    else:
        print("Bot Google: na razie brak artykułów na 2. stronie z wystarczającą liczbą wyświetleń")
    state["history"] = (state["history"] + done)[-50:]
    # pozostałe boty: nowe tematy, testy tytułów, strażnik indeksowania
    brand = load(os.path.join(ROOT, "data", "ebooks.json"), {"ebooks": []})
    for name, fn in (("Nowe tematy", lambda: google_boty.tematy(rows, day, brand)),
                     ("Tytuły", lambda: google_boty.tytuly(rows, day, state)),
                     ("Indeksowanie", lambda: google_boty.indeks(token, day, state, PROPERTY))):
        try:
            fn()
        except Exception as e:  # jeden bot nie może zatrzymać pozostałych
            print(f"Bot „{name}”: błąd", str(e)[:200])
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
