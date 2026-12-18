"""Odświeżacz – raz w tygodniu odświeża jeden artykuł, który się starzeje albo traci w Google.

Kandydaci (od najważniejszych):
  1. „spadek”  – w Google wyraźnie gorzej niż 3+ tygodnie temu (pozycja spadła o 3+ albo kliknięcia o 40%+),
                 porównanie zrzutów z data/gsc.json, które Odświeżacz sam archiwizuje co tydzień,
  2. „rok”     – w tytule jest już nieaktualny rok (np. „2026” w 2027),
  3. „wiek”    – artykuł nie był ruszany od 120+ dni.
Odświeżenie (AI, z twardymi zasadami: bez wymyślonych liczb, bez nowych obietnic):
  nowy wstęp, nowe „W skrócie”, do 5 poprawek konkretnych zdań (tylko jeśli zdanie dosłownie jest w tekście),
  opcjonalnie 1 nowa sekcja pod hasła z Google; rok w tytule podbijany automatycznie.
  Data „zaktualizowano” i dateModified idą w górę, więc Google widzi świeżą stronę.
Ten sam artykuł najwyżej raz na COOLDOWN dni (licząc też rozbudowy bota Google).
"""
import datetime as dt
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
STORE = os.path.join(ROOT, "data", "odswiezacz.json")
BLOG = os.path.join(ROOT, "data", "blog.json")
GSC = os.path.join(ROOT, "data", "gsc.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
RUN_DAY = 3        # czwartek
AGE_DAYS = 120
COOLDOWN = 60
COMPARE_DAYS = 21

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "intro": {"type": "STRING"},
        "key_points": {"type": "ARRAY", "items": {"type": "STRING"}},
        "fixes": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "old": {"type": "STRING"}, "new": {"type": "STRING"}}, "required": ["old", "new"]}},
        "section": {"type": "OBJECT", "properties": {"heading": {"type": "STRING"}, "body": {"type": "STRING"}}},
        "summary": {"type": "STRING"},
    },
    "required": ["intro", "key_points", "fixes", "summary"],
}


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def snapshot(state):
    """Archiwizuje cotygodniowe pozycje stron z bota Google (data/gsc.json zawiera tylko ostatni stan)."""
    last = load(GSC, {}).get("last", {})
    if last.get("date") and last.get("pages") and not any(s["date"] == last["date"] for s in state["snapshots"]):
        state["snapshots"].append({"date": last["date"], "pages": last["pages"]})
        state["snapshots"] = state["snapshots"][-16:]


def candidates(posts, state, day):
    gsc_done = load(GSC, {}).get("improved", {})
    snaps = sorted(state["snapshots"], key=lambda s: s["date"])
    newest = snaps[-1] if snaps else None
    older = None
    if newest:
        nd = dt.date.fromisoformat(newest["date"])
        old = [s for s in snaps if (nd - dt.date.fromisoformat(s["date"])).days >= COMPARE_DAYS]
        older = old[-1] if old else None
    out = []
    for p in posts:
        touched = [d for d in (state["done"].get(p["slug"]), gsc_done.get(p["slug"])) if d]
        if touched and (day - dt.date.fromisoformat(max(touched))).days < COOLDOWN:
            continue
        if not os.path.exists(os.path.join(DOCS, "blog", p["slug"], "index.html")):
            continue
        url = f"{SITE}/blog/{p['slug']}/"
        if newest and older and url in newest["pages"] and url in older["pages"]:
            a, b = older["pages"][url], newest["pages"][url]
            if b["position"] - a["position"] >= 3 and b["impressions"] >= 30:
                out.append((3, p, "spadek", f"pozycja w Google {a['position']} → {b['position']}"))
                continue
            if a["clicks"] >= 5 and b["clicks"] <= a["clicks"] * 0.6:
                out.append((3, p, "spadek", f"kliknięcia z Google {a['clicks']} → {b['clicks']}"))
                continue
        years = [int(y) for y in re.findall(r"\b(20\d\d)\b", p["title"])]
        if years and max(years) < day.year:
            out.append((2, p, "rok", f"w tytule jest rok {max(years)}"))
            continue
        age = (day - dt.date.fromisoformat(p.get("updated") or p["date"])).days
        if age >= AGE_DAYS:
            out.append((1, p, "wiek", f"bez zmian od {age} dni"))
    return sorted(out, key=lambda c: (-c[0], c[1].get("updated") or c[1]["date"]))


def _queries(slug):
    url = f"{SITE}/blog/{slug}/"
    qs = [q for q in load(GSC, {}).get("last", {}).get("queries", []) if q.get("page", "").split("?")[0] == url]
    return sorted(qs, key=lambda q: -q["impressions"])[:6]


def refresh(entry, reason, why, day):
    import content
    import gsc
    import linkownik
    path = os.path.join(DOCS, "blog", entry["slug"], "index.html")
    page = linkownik.strip(open(path, encoding="utf-8").read())
    qs = _queries(entry["slug"])
    qtxt = ("\nHasła, na które artykuł pokazuje się w Google (pozycja, wyświetlenia):\n"
            + "\n".join(f"- „{q['query']}” ({q['position']:.0f}, {q['impressions']})" for q in qs)) if qs else ""
    prompt = f"""Jesteś redaktorem polskiego bloga z praktycznymi poradnikami (Złote Studio). Odświeżasz artykuł „{entry['title']}”.
Powód odświeżenia: {why}. Dzisiaj jest {day.isoformat()}.{qtxt}

Zwróć JSON:
- "intro": nowy wstęp (2–4 zdania): od razu konkretna odpowiedź na główne pytanie artykułu, bez ogólników.
- "key_points": 3–5 krótkich punktów „W skrócie” – najważniejsze konkrety z artykułu.
- "fixes": do 5 poprawek zdań, które są nieaktualne, niejasne albo zbyt ogólne. "old" MUSI być DOKŁADNIE skopiowanym zdaniem z artykułu,
  "new" – lepszą wersją. Jeśli nic nie wymaga poprawy – pusta lista.
- "section": tylko jeśli artykuł nie odpowiada na któreś z haseł z Google – jedna nowa sekcja (nagłówek + 120–200 słów); inaczej pomiń.
- "summary": jedno zdanie po polsku, co zmieniłeś.
Zasady: nie wymyślaj statystyk, badań, cen, nazw banków, produktów ani przepisów. Nie dawaj porad prawnych ani podatkowych.
Nie obiecuj efektów. Zachowaj ton artykułu. Bez reklamy poradnika.

ARTYKUŁ:
{gsc._text(page)[:9000]}"""
    a = content.from_gemini(prompt, schema=SCHEMA, temperature=0.4,
                            check=lambda x: isinstance(x.get("intro"), str) and len(x["intro"]) > 40 and isinstance(x.get("fixes"), list))
    if not a:
        return None
    changes = []
    if '<p class="lead">' in page:
        page = re.sub(r'<p class="lead">.*?</p>', lambda _: f'<p class="lead">{html.escape(a["intro"])}</p>', page, count=1, flags=re.S)
        changes.append("nowy wstęp")
    pts = [k for k in a.get("key_points", []) if k.strip()][:5]
    if pts and '<div class="box"><strong>W skrócie</strong>' in page:
        ul = "".join(f"<li>{html.escape(k)}</li>" for k in pts)
        page = re.sub(r'(<div class="box"><strong>W skrócie</strong>)<ul>.*?</ul>', lambda m: m.group(1) + f"<ul>{ul}</ul>", page, count=1, flags=re.S)
        changes.append("nowe „W skrócie”")
    fixed = 0
    for f in a.get("fixes", [])[:5]:
        raw, new = f.get("old", "").strip(), html.escape(f.get("new", "").strip())
        for old in {html.escape(raw), html.escape(raw, quote=False)}:
            if len(old) > 20 and new and page.count(old) == 1:
                page = page.replace(old, new, 1)
                fixed += 1
                break
    if fixed:
        changes.append(f"poprawione zdania: {fixed}")
    sec = a.get("section") or {}
    if sec.get("heading") and len(sec.get("body", "").split()) >= 60 and '<section class="faq">' in page:
        n = max([int(x) for x in re.findall(r'<h2 id="s(\d+)">', page)] or [0]) + 1
        page = page.replace('<section class="faq">', f'<h2 id="s{n}">{html.escape(sec["heading"])}</h2>{gsc._md(sec["body"])}<section class="faq">', 1)
        if "</ol></nav>" in page:
            page = page.replace("</ol></nav>", f'<li><a href="#s{n}">{html.escape(sec["heading"])}</a></li></ol></nav>', 1)
        changes.append(f"nowa sekcja „{sec['heading']}”")
    if reason == "rok":
        old_y = str(max(int(y) for y in re.findall(r"\b(20\d\d)\b", entry["title"])))
        entry["title"] = entry["title"].replace(old_y, str(day.year))
        for rx in (r"<title>.*?</title>", r"<h1>.*?</h1>", r'<meta property="og:title" content="[^"]*">'):
            page = re.sub(rx, lambda m: m.group(0).replace(old_y, str(day.year)), page, count=1, flags=re.S)
        changes.append(f"rok w tytule {old_y} → {day.year}")
    for m in reversed(list(re.finditer(r'<script type="application/ld\+json">(.*?)</script>', page, re.S))):
        try:
            ld = json.loads(m.group(1))
        except ValueError:
            continue
        for item in ld if isinstance(ld, list) else [ld]:
            if item.get("@type") == "Article":
                item["dateModified"] = day.isoformat()
                if reason == "rok":
                    item["headline"] = entry["title"]
        page = page[:m.start(1)] + json.dumps(ld, ensure_ascii=False) + page[m.end(1):]
    page = re.sub(r'(<p class="meta">\d{4}-\d{2}-\d{2})( · zaktualizowano \d{4}-\d{2}-\d{2})?', rf"\1 · zaktualizowano {day.isoformat()}", page, count=1)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(page)
    return {"changes": changes, "summary": a.get("summary", "")}


def run(day, force=False):
    state = load(STORE, {"snapshots": [], "done": {}, "history": []})
    state.setdefault("snapshots", []); state.setdefault("done", {}); state.setdefault("history", [])
    snapshot(state)
    posts = load(BLOG, [])
    cands = candidates(posts, state, day)
    state["queue"] = [{"slug": p["slug"], "title": p["title"], "reason": r, "why": w} for _, p, r, w in cands[:10]]
    state["checked"] = day.isoformat()
    if (day.weekday() == RUN_DAY or force) and cands and state.get("last_run") != day.isoformat():
        if not os.environ.get("GEMINI_API_KEY"):
            print("Odświeżacz: brak GEMINI_API_KEY – tylko lista kandydatów")
        else:
            _, entry, reason, why = cands[0]
            res = refresh(entry, reason, why, day)
            state["last_run"] = day.isoformat()
            if res and res["changes"]:
                entry["updated"] = day.isoformat()
                state["done"][entry["slug"]] = day.isoformat()
                state["history"] = (state["history"] + [{"date": day.isoformat(), "slug": entry["slug"], "title": entry["title"],
                                                         "reason": reason, "why": why, **res}])[-30:]
                with open(BLOG, "w", encoding="utf-8") as f:
                    json.dump(posts, f, ensure_ascii=False, indent=2)
                print(f"Odświeżono: {entry['title']} ({why}) – {', '.join(res['changes'])}")
            else:
                print("Odświeżacz: AI nie zwróciło poprawnej wersji – spróbuję w przyszłym tygodniu")
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    return state


def health_item():
    d = load(STORE, {})
    if not d:
        return None
    h = d.get("history", [])
    txt = (f"ostatnio odświeżony: „{h[-1]['title']}” ({h[-1]['date']}, {h[-1]['why']})" if h else "jeszcze nic nie odświeżał")
    q = d.get("queue", [])
    txt += f"; w kolejce: {len(q)}" + (f" – następny: „{q[0]['title']}” ({q[0]['why']})" if q else " (wszystkie artykuły świeże)")
    return ("ok" if not q or h else "info", "Odświeżacz artykułów", txt)


if __name__ == "__main__":
    import sys
    st = run(dt.date.today(), force="--force" in sys.argv)
    print(json.dumps(st.get("queue", []), ensure_ascii=False, indent=2))
