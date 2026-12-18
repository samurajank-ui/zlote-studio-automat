"""Biuro słów kluczowych – czterech agentów, którzy wspólnie wybierają hasła dla bloga i pinów i uczą się na wynikach.

1. Zwiadowca   – codziennie rozpytuje podpowiedzi wyszukiwarki dla kilku tematów (temat + litery a–z, „jak/czy/ile… temat”)
                 i dokłada prawdziwe hasła z Search Console. Pamięta, jak wysoko i jak często hasło się pojawia
                 oraz kiedy pojawiło się pierwszy raz (nowe = rosnące).
2. Analityk    – ocenia każde hasło: czy poradnik naprawdę ma na nie treść, jaki jest popyt, intencja (pytanie, narzędzie,
                 zakup), czy Google już nas pokazuje blisko pierwszej strony, czy to sezon, czy mamy już o tym artykuł.
                 Hasła z bankami, kryptowalutami, hazardem, lekami itp. odrzuca (zasady treści Złote Studio).
3. Strateg     – ma 6 strategii (pytania, luka w Google, rosnące, sezon, narzędziowe, pewniaki). Co tydzień losuje strategię
                 proporcjonalnie do jej dotychczasowej skuteczności (próbkowanie Thompsona: dobre strategie dostają więcej,
                 ale słabsze dalej są czasem sprawdzane), wybiera najlepsze hasło i wstawia je do kolejki bloga.
                 Magnes ruchu bierze stąd hasła do pinów.
4. Księgowy    – po 28 dniach sprawdza w danych Google (i Pinteresta, gdy działa token), co dało każde przydzielone hasło,
                 i aktualizuje skuteczność strategii. Raport: zakładka Google → „🏢 Biuro słów kluczowych”.

python src/main.py biuro
"""
import datetime as dt
import html
import json
import math
import os
import random
import re
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
STORE = os.path.join(DATA, "biuro.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")

SEEDS_PER_DAY = 3
LETTERS = "abcdgjkmnoprswz"
QUESTIONS = ("jak", "czy", "ile", "co", "kiedy", "dlaczego")
BLOG_DAYS = (0, 3)          # poniedziałek i czwartek: strateg może dać temat do bloga
MAX_PENDING = 2             # tyle tematów biura może czekać w kolejce bloga
EVAL_DAYS = 28
MIN_REL = 0.6
STRATEGIES = {
    "pytania": "Pytania (długi ogon)",
    "luka": "Luka w Google (pozycje 5–20)",
    "rosnace": "Nowe, rosnące hasła",
    "sezon": "Sezon z wyprzedzeniem",
    "narzedziowe": "Narzędzia i do pobrania",
    "pewniaki": "Pewniaki (duży popyt)",
}
TOOL_WORDS = ("kalkulator", "tabela", "szablon", "plan", "lista", "checklista", "wzór", "wzor", "excel", "druk", "generator", "test")
BUY_WORDS = ("poradnik", "książka", "ksiazka", "ebook", "kurs")
BAD = re.compile(r"\b(19|20)\d\d\b|pdf|chomik|allegro|olx|forum|wikipedia|youtube|tiktok|"
                 r"pko|mbank|\bing\b|santander|pekao|millennium|alior|revolut|credit agricole|velo|nest bank|"
                 r"krypto|bitcoin|forex|kasyno|bukmach|zakłady|chwilówk|lek[iu]?\b|tabletk|suplement|depresj|terapi|"
                 r"złote studio|zlote studio|zlotestudio|darmo do pobrania")


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def save(state):
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-ząćęłńóśźż]{4,}", (text or "").lower())}


def _cover(a, b):
    sa = _stems(a)
    return len(sa & _stems(b)) / len(sa) if sa else 0.0


def empty():
    return {"phrases": {}, "strategies": {k: {"a": 1.0, "b": 1.0, "n": 0} for k in STRATEGIES},
            "assigned": [], "scouted": {}, "first_scout": {}, "log": []}


# ------------------------------------------------------------------ 1. zwiadowca

def suggest_raw(q):
    """Podpowiedzi dla dokładnie tego zapytania (w kolejności popularności). None = brak internetu."""
    url = f"https://suggestqueries.google.com/complete/search?client=firefox&hl=pl&gl=pl&q={urllib.parse.quote(q)}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
            return [s.strip().lower() for s in json.loads(r.read().decode("utf-8", "replace"))[1] if s.strip()]
    except Exception as e:
        print("Zwiadowca: podpowiedzi niedostępne:", e)
        return None


def seeds(brand, today):
    """Tematy do rozpytania: lista fraz z keywords.json, frazy sezonowe, hasła z Search Console, tematy kalkulatorów."""
    out = []
    for eid, kws in load(os.path.join(DATA, "keywords.json"), {}).items():
        out += [(k.lower(), eid, "lista") for k in kws]
    for m in load(os.path.join(DATA, "na_czasie.json"), {}).get("momenty", []):
        if m.get("fraza") and 0 <= (dt.date.fromisoformat(m["od"]) - today).days <= 60:
            out.append((m["fraza"].lower(), m["ebook"], "sezon"))
    import google_boty
    for r in (load(os.path.join(DATA, "gsc.json"), {}).get("last", {}).get("queries")
              or load(os.path.join(DATA, "gsc.json"), {}).get("last", {}).get("top", [])):
        q = r["query"].lower()
        if len(q.split()) >= 2 and not BAD.search(q):
            eid = google_boty._ebook_for(q, brand, r.get("page", ""))
            if eid:
                out.append((q, eid, "gsc"))
    seen, uniq = set(), []
    for s in out:
        if s[0] not in seen:
            seen.add(s[0])
            uniq.append(s)
    return uniq


def scout(state, brand, today, suggest=suggest_raw, n=SEEDS_PER_DAY):
    """Rozpytuje n tematów: najpierw sezonowe i z Google, potem najdawniej sprawdzane (poradniki główne częściej)."""
    import learn
    core = set(learn.CORE)
    pool = seeds(brand, today)

    def prio(s):
        last = state["scouted"].get(s[0], "2000-01-01")
        age = (today - dt.date.fromisoformat(last)).days
        return (-(age >= 7 and s[2] in ("sezon", "gsc")), -min(age, 400) * (1.5 if s[1] in core else 1.0))

    done = 0
    for seed, eid, kind in sorted(pool, key=prio):
        if done >= n:
            break
        if (today - dt.date.fromisoformat(state["scouted"].get(seed, "2000-01-01"))).days < 14:
            continue
        queries = [seed] + [f"{seed} {l}" for l in LETTERS] + [f"{q} {seed}" for q in QUESTIONS if not seed.startswith(q + " ")]
        run = {}
        for q in queries:
            res = suggest(q)
            if res is None:
                return done
            for rank, ph in enumerate(res):
                run[ph] = run.get(ph, 0.0) + 1 / (1 + rank)
            time.sleep(0.3 if suggest is suggest_raw else 0)
        for ph, val in run.items():
            if BAD.search(ph) or not (2 <= len(ph.split()) <= 9):
                continue
            p = state["phrases"].setdefault(ph, {"ebook": eid, "first": today.isoformat(), "seed": seed, "demand": 0.0, "seen": []})
            p["demand"] = round(max(p["demand"] * 0.9, val), 3)
            if today.isoformat() not in p["seen"]:
                p["seen"] = (p["seen"] + [today.isoformat()])[-12:]
        state["scouted"][seed] = today.isoformat()
        state.setdefault("first_scout", {}).setdefault(seed, today.isoformat())
        done += 1
        print(f"Zwiadowca: „{seed}” ({eid}) → {len(run)} podpowiedzi")
    return done


def from_gsc(state, brand, today):
    """Prawdziwe hasła z Search Console: wyświetlenia, kliknięcia, pozycja."""
    import google_boty
    last = load(os.path.join(DATA, "gsc.json"), {}).get("last", {})
    rows = last.get("queries") or last.get("top", [])
    for r in rows:
        q = r["query"].strip().lower()
        if BAD.search(q) or len(q.split()) < 2:
            continue
        eid = google_boty._ebook_for(q, brand, r.get("page", ""))
        if not eid:
            continue
        p = state["phrases"].setdefault(q, {"ebook": eid, "first": today.isoformat(), "seed": q, "demand": 0.0, "seen": []})
        p["gsc"] = {"impressions": r["impressions"], "clicks": r["clicks"], "position": r["position"], "page": r.get("page", ""),
                    "date": last.get("date", today.isoformat())}


# ------------------------------------------------------------------ 2. analityk

_CORPUS = {}


def corpus(eid, brand):
    if eid not in _CORPUS:
        import content
        chunks = []
        try:
            chunks = content.book_chunks(eid) or []
        except Exception:
            chunks = []
        e = next((x for x in brand["ebooks"] if x["id"] == eid), {})
        extra = " ".join([e.get("title", ""), e.get("contents", ""), e.get("audience", ""), " ".join(t if isinstance(t, str) else " ".join([t.get("hook", ""), t.get("insight", "")] + t.get("points", []))
                                   for t in e.get("tips", []) or []),
                          " ".join(load(os.path.join(DATA, "keywords.json"), {}).get(eid, []))])
        _CORPUS[eid] = (chunks or []) + [extra]
    return _CORPUS[eid]


def intent(ph):
    w = ph.split()
    if any(t in ph for t in TOOL_WORDS):
        return "narzędzie"
    if w[0] in QUESTIONS or w[0] in ("gdzie", "jaki", "jaka", "jakie", "czym", "po"):
        return "pytanie"
    if any(t in ph for t in BUY_WORDS):
        return "zakup"
    return "temat"


def covered_by(ph, posts):
    return any(_cover(ph, p.get("keyword", "") + " " + p.get("title", "")) >= 0.8 for p in posts)


def analyze(state, brand, today, posts=None):
    import blog
    posts = posts if posts is not None else load(os.path.join(DATA, "blog.json"), [])
    moments = [m for m in load(os.path.join(DATA, "na_czasie.json"), {}).get("momenty", [])
               if 0 <= (dt.date.fromisoformat(m["od"]) - today).days <= 49]
    max_d = max([p["demand"] for p in state["phrases"].values()] + [1.0])
    for ph, p in state["phrases"].items():
        rel = blog._coverage(ph, corpus(p["ebook"], brand))[0]
        g = p.get("gsc") or {}
        demand = p["demand"] / max_d
        gs = math.log1p(g.get("impressions", 0)) / 4
        strat = []
        it = intent(ph)
        if it == "pytanie" and len(ph.split()) >= 4:
            strat.append("pytania")
        if g and 4.5 <= g.get("position", 99) <= 20 and g.get("impressions", 0) >= 2:
            strat.append("luka")
        first = dt.date.fromisoformat(p["first"])
        if (today - first).days <= 21 and state.get("first_scout", {}).get(p["seed"], p["first"]) < p["first"]:
            strat.append("rosnace")
        if any(m["ebook"] == p["ebook"] and _cover(m.get("fraza", m["temat"]), ph) >= 0.5 for m in moments):
            strat.append("sezon")
        if it == "narzędzie":
            strat.append("narzedziowe")
        if demand >= 0.35 and 2 <= len(ph.split()) <= 5:
            strat.append("pewniaki")
        p.update(rel=round(rel, 2), intent=it, strategies=strat, covered=covered_by(ph, posts),
                 score=round(rel * (0.4 + demand + gs) * (1.3 if "luka" in strat else 1.0), 3))


# ------------------------------------------------------------------ 3. strateg

def _beta(rng, a, b):
    return rng.betavariate(max(a, 0.05), max(b, 0.05))


def candidates(state, strategy, used):
    return sorted(((ph, p) for ph, p in state["phrases"].items()
                   if strategy in p.get("strategies", []) and p.get("rel", 0) >= MIN_REL and not p.get("covered")
                   and p.get("intent") != "zakup" and not any(_cover(ph, u) >= 0.8 for u in used)),
                  key=lambda x: -x[1]["score"])


def pick_strategy(state, today, used, rng=None):
    rng = rng or random.Random(today.toordinal())
    draws = {k: _beta(rng, v["a"], v["b"]) for k, v in state["strategies"].items() if candidates(state, k, used)}
    return max(draws, key=draws.get) if draws else None


def assign_blog(state, today):
    import google_boty
    if today.weekday() not in BLOG_DAYS:
        return None
    q = google_boty.load(google_boty.QUEUE, [])
    if sum(1 for x in q if x["source"] == "biuro" and not x.get("done")) >= MAX_PENDING:
        print("Strateg: tematy biura już czekają w kolejce bloga")
        return None
    if any(a["date"] == today.isoformat() and a["target"] == "blog" for a in state["assigned"]):
        return None
    posts = load(os.path.join(DATA, "blog.json"), [])
    used = [p.get("keyword", "") for p in posts] + [x["keyword"] for x in q] + [a["phrase"] for a in state["assigned"]]
    strat = pick_strategy(state, today, used)
    if not strat:
        print("Strateg: brak dobrych haseł – czekam na zwiadowcę")
        return None
    ph, p = candidates(state, strat, used)[0]
    g = p.get("gsc") or {}
    why = (f"Biuro · {STRATEGIES[strat]}: „{ph}” – treść poradnika pokrywa hasło w {p['rel']:.0%}"
           + (f", Google pokazał nas {g['impressions']}× (pozycja {g['position']:.0f})" if g else "")
           + (f", wysoko w podpowiedziach" if p["demand"] >= 1 else ""))
    item = {"ebook": p["ebook"], "keyword": ph, "source": "biuro", "strategy": strat, "added": today.isoformat(),
            "due": today.isoformat(), "reason": why}
    if google_boty.queue_add(item):
        state["assigned"].append({"date": today.isoformat(), "phrase": ph, "strategy": strat, "ebook": p["ebook"], "target": "blog"})
        print("Strateg:", why)
        return item
    return None


def for_magnes(dest, used, state=None):
    """Najlepsze hasło z banku dla strony docelowej magnesu (pasuje do treści strony i jej rodzaju)."""
    state = state or load(STORE, None)
    if not state:
        return None
    body = f"{dest['title']} {dest['text']}"
    words = _stems(body)
    want = {"lista": ("pytanie", "narzędzie", "temat"), "narzedzie": ("narzędzie", "pytanie", "temat"),
            "artykul": ("pytanie", "temat"), "poradnik": ("temat", "zakup", "pytanie")}[dest["kind"]]
    best = None
    for ph, p in state["phrases"].items():
        if p["ebook"] != dest["ebook"] or ph in used or p.get("intent") not in want:
            continue
        extra = _stems(ph) - _stems(dest["seed"])
        if _cover(ph, body) < 0.6 or not extra <= words:
            continue
        s = p.get("score", 0) * (1.2 if p.get("intent") == want[0] else 1.0)
        if not best or s > best[0]:
            best = (s, ph, (p.get("strategies") or ["pewniaki"])[0])
    return (best[1], best[2]) if best else None


# ------------------------------------------------------------------ 4. księgowy

def evaluate(state, today):
    """Nagroda 0–1 za każde przydzielone hasło po 28 dniach: artykuł – wyświetlenia i kliknięcia w Google,
    pin – wejścia i zapisania z Pinteresta (gdy jest token)."""
    gsc = load(os.path.join(DATA, "gsc.json"), {}).get("last", {})
    pages = gsc.get("pages", {})
    gdate = gsc.get("date", "2000-01-01")
    posts = load(os.path.join(DATA, "blog.json"), [])
    pin = load(os.path.join(DATA, "pinterest.json"), {})
    magnes = load(os.path.join(DATA, "magnes.json"), {"pins": []})["pins"]
    for p in magnes:  # piny magnesu z hasłem od biura – też podlegają ocenie
        src = p.get("phrase_source", "")
        if src.startswith("biuro:") and not any(a.get("link") == p["link"] for a in state["assigned"]):
            state["assigned"].append({"date": p["date"], "phrase": p["phrase"], "strategy": src[6:], "ebook": p["ebook"],
                                      "target": "pin", "link": p["link"]})
    changed = []
    for a in state["assigned"]:
        if "reward" in a:
            continue
        if a["target"] == "post":
            import learn
            post = next((x for x in learn.rated(learn.load(learn.POSTS, []), today) if x["date"] == a["date"]), None)
            if not post:
                if (today - dt.date.fromisoformat(a["date"])).days > 30:
                    a["reward"], a["note"] = None, "brak statystyk posta"
                continue
            r = min(1.0, max(0.0, (post["rel"] - 0.6) / 0.9))
            a["result"] = f"post {post['rel']:.1f}× przeciętnego"
        elif a["target"] == "blog":
            post = next((x for x in posts if x.get("seed") == a["phrase"] or x.get("keyword") == a["phrase"]), None)
            if not post:
                if (today - dt.date.fromisoformat(a["date"])).days > 45:
                    a["reward"], a["note"] = None, "artykuł nie powstał"
                continue
            a["slug"] = post["slug"]
            if (dt.date.fromisoformat(gdate) - dt.date.fromisoformat(post["date"])).days < EVAL_DAYS:
                continue
            st = pages.get(f"{SITE}/blog/{post['slug']}/", {"impressions": 0, "clicks": 0})
            r = min(1.0, st["impressions"] / 30 + st["clicks"] / 2)
            a["result"] = f"{st['impressions']} wyświetleń, {st['clicks']} kliknięć"
        elif a["target"] == "druk":  # materiał do druku z Warsztatu – Google po 28 dniach
            if (dt.date.fromisoformat(gdate) - dt.date.fromisoformat(a["date"])).days < EVAL_DAYS:
                continue
            st = pages.get(f"{SITE}/do-druku/{a.get('ref', '')}/", {"impressions": 0, "clicks": 0})
            r = min(1.0, st["impressions"] / 40 + st["clicks"] / 3)
            a["result"] = f"{st['impressions']} wyświetleń, {st['clicks']} kliknięć"
        else:
            if (today - dt.date.fromisoformat(a["date"])).days < EVAL_DAYS or not pin.get("days") or pin.get("errors"):
                continue
            top = next((t for t in pin.get("top", []) if t.get("link") == a["link"]), None)
            m = (top or {}).get("metrics", {})
            r = min(1.0, m.get("OUTBOUND_CLICK", 0) / 3 + m.get("SAVE", 0) / 5)
            a["result"] = f"{m.get('OUTBOUND_CLICK', 0)} wejść, {m.get('SAVE', 0)} zapisań"
        a["reward"] = round(r, 2)
        s = state["strategies"].setdefault(a["strategy"], {"a": 1.0, "b": 1.0, "n": 0})
        s["a"] += r
        s["b"] += 1 - r
        s["n"] += 1
        changed.append(a)
        print(f"Księgowy: „{a['phrase']}” ({STRATEGIES.get(a['strategy'], a['strategy'])}) → {a['result']} → ocena {r:.2f}")
    return changed


# ------------------------------------------------------------------ przebieg dzienny

def run(day, brand, suggest=suggest_raw):
    state = load(STORE, None) or empty()
    for k in STRATEGIES:
        state["strategies"].setdefault(k, {"a": 1.0, "b": 1.0, "n": 0})
    try:  # nadzorca daje zwiadowcy przerwę, gdy wyszukiwarka przestała odpowiadać
        import nadzorca
        pause = "biuro_pause" in nadzorca.flags() and suggest is suggest_raw
    except Exception:
        pause = False
    n = 0 if pause else scout(state, brand, day, suggest)
    if pause:
        print("Zwiadowca: przerwa zlecona przez nadzorcę")
    from_gsc(state, brand, day)
    analyze(state, brand, day)
    evaluate(state, day)
    item = assign_blog(state, day)
    state["log"] = (state["log"] + [{"date": day.isoformat(), "scouted": n, "phrases": len(state["phrases"]),
                                     "blog": item["keyword"] if item else None}])[-60:]
    save(state)
    good = sum(1 for p in state["phrases"].values() if p.get("rel", 0) >= MIN_REL)
    print(f"Biuro: {len(state['phrases'])} haseł w banku, {good} pasuje do poradników")
    return state


# ------------------------------------------------------------------ sygnały dla reszty automatu

MIN_GOOD_FOR_BOOST = 30   # tyle dobrych haseł musi mieć bank, żeby biuro wpływało na plan postów
BOOST_RANGE = (0.85, 1.25)


def signals(state=None):
    """Co biuro mówi reszcie automatu: najlepsze hasła każdego poradnika i siła popytu (mnożnik dla planu postów)."""
    state = state if state is not None else load(STORE, None)
    out = {}
    if not state:
        return out
    by = {}
    for ph, p in state["phrases"].items():
        if p.get("rel", 0) >= MIN_REL and p.get("intent") != "zakup":
            by.setdefault(p["ebook"], []).append((ph, p))
    good = sum(len(v) for v in by.values())
    power = {}
    for eid, items in by.items():
        items.sort(key=lambda x: -x[1]["score"])
        power[eid] = sum(p["score"] for _, p in items[:8]) + 0.2 * sum(1 for _, p in items if {"rosnace", "sezon"} & set(p.get("strategies", [])))
        out[eid] = {"phrases": [ph for ph, _ in items[:6]], "strategy": {ph: (p.get("strategies") or ["pewniaki"])[0] for ph, p in items[:6]},
                    "boost": 1.0}
    if good >= MIN_GOOD_FOR_BOOST and len(power) >= 2:
        lo, hi = min(power.values()), max(power.values())
        for eid in out:
            out[eid]["boost"] = round(BOOST_RANGE[0] + (BOOST_RANGE[1] - BOOST_RANGE[0]) * ((power[eid] - lo) / (hi - lo) if hi > lo else 0.5), 2)
    return out


def boost(eid, sig=None):
    sig = sig if sig is not None else signals()
    return sig.get(eid, {}).get("boost", 1.0)


def post_prompt(eid, sig=None):
    """Dopisek do polecenia dla AI przy codziennym poście: hasła, które ludzie teraz wpisują."""
    sig = sig if sig is not None else signals()
    ph = sig.get(eid, {}).get("phrases", [])[:4]
    if not ph:
        return ""
    return ("Biuro słów kluczowych – hasła, które ludzie teraz wpisują w wyszukiwarkę o tym temacie: "
            + "; ".join(f"„{p}”" for p in ph) + ".\n- pin_title zacznij od jednego z tych haseł (może być lekko odmienione), "
            "jeśli pasuje do treści posta; pin_description: to hasło w pierwszym zdaniu,\n"
            "- w opisie posta użyj go raz, naturalnie; nie upychaj haseł na siłę, treść i fakty mają pierwszeństwo.")


def used_phrase(eid, text, sig=None):
    """Które hasło biura naprawdę trafiło do tekstu (None, jeśli żadne)."""
    sig = sig if sig is not None else signals()
    best = None
    for ph in sig.get(eid, {}).get("phrases", []):
        c = _cover(ph, text)
        if c >= 0.75 and (not best or c > best[0]):
            best = (c, ph)
    return best[1] if best else None


def record_use(target, phrase, eid, day, ref=None):
    """Zapisuje, gdzie użyto hasła biura – księgowy oceni wynik i nauczy strategię."""
    state = load(STORE, None)
    if not state or not phrase:
        return
    p = state["phrases"].get(phrase, {})
    item = {"date": day.isoformat(), "phrase": phrase, "strategy": (p.get("strategies") or ["pewniaki"])[0], "ebook": eid, "target": target}
    if ref:
        item["ref"] = ref
    if not any(a["date"] == item["date"] and a["target"] == target and a["phrase"] == phrase for a in state["assigned"]):
        state["assigned"].append(item)
        save(state)


# ------------------------------------------------------------------ raport

TARGET_PL = {"blog": "artykuły", "pin": "piny (Magnes)", "post": "posty IG/FB", "tytul": "tytuły w Google", "druk": "materiały do druku"}


def _impact(state, today):
    month = (today - dt.timedelta(days=30)).isoformat()
    cnt = {}
    for a in state["assigned"]:
        if a["date"] > month:
            cnt[a["target"]] = cnt.get(a["target"], 0) + 1
    sig = signals(state)
    boosts = "".join(f"<tr><td>{eid}</td><td>{v['boost']:.2f}×</td><td>{html.escape(', '.join(v['phrases'][:3]))}</td></tr>"
                     for eid, v in sorted(sig.items(), key=lambda x: -x[1]["boost"]))
    uses = " · ".join(f"{TARGET_PL.get(k, k)}: <b>{v}</b>" for k, v in cnt.items()) or "jeszcze nigdzie"
    return ("<h3>Wpływ na resztę automatu (30 dni)</h3>"
            f"<p>Hasła biura użyte w: {uses}.</p>"
            + (f"<div class=\"wrap\"><table><tr><th>Poradnik</th><th>Mnożnik w planie postów</th><th>Hasła podawane AI</th></tr>{boosts}</table></div>"
               "<p><small>Mnożnik działa, gdy bank ma co najmniej 30 dobrych haseł: poradniki z większym popytem dostają nieco więcej "
               "postów (0,85–1,25×), ale wyniki postów nadal ważą najwięcej.</small></p>" if boosts else ""))


def section(today):
    state = load(STORE, None)
    if not state:
        return ('<section><h2>🏢 Biuro słów kluczowych</h2><p class="note">Biuro rusza przy najbliższym przebiegu automatu.</p></section>')
    import zasiegi
    P = state["phrases"]
    week = (today - dt.timedelta(days=7)).isoformat()
    good = [(ph, p) for ph, p in P.items() if p.get("rel", 0) >= MIN_REL]
    tiles = zasiegi._tiles([("Hasła w banku", len(P), ""), ("Pasują do poradników", len(good), ""),
                            ("Nowe w tym tygodniu", sum(1 for p in P.values() if p["first"] > week), ""),
                            ("Przydzielone hasła", len(state["assigned"]), "")])
    rows = []
    for k, name in STRATEGIES.items():
        s = state["strategies"].get(k, {"a": 1, "b": 1, "n": 0})
        mean = s["a"] / (s["a"] + s["b"])
        cnt = sum(1 for p in P.values() if k in p.get("strategies", []) and p.get("rel", 0) >= MIN_REL)
        rows.append(f"<tr><td>{name}</td><td>{cnt}</td><td>{s['n']}</td>"
                    f"<td>{'—' if not s['n'] else f'{mean:.0%}'}</td><td><div style=\"background:#e6c36a;height:10px;width:{mean * 120:.0f}px;border-radius:5px\"></div></td></tr>")
    top = sorted((x for x in good if not x[1].get("covered")), key=lambda x: -x[1]["score"])[:15]
    trs = "".join(f"<tr><td>{html.escape(ph)}</td><td>{p['ebook']}</td><td>{p['intent']}</td>"
                  f"<td>{', '.join(STRATEGIES[s].split(' (')[0] for s in p.get('strategies', [])) or '—'}</td>"
                  f"<td>{p['rel']:.0%}</td><td>{p['score']:.2f}</td></tr>" for ph, p in top)
    asg = "".join(f"<tr><td>{a['date'][8:]}.{a['date'][5:7]}</td><td>{'artykuł' if a['target'] == 'blog' else 'pin'}</td>"
                  f"<td>{html.escape(a['phrase'])}</td><td>{STRATEGIES.get(a['strategy'], a['strategy'])}</td>"
                  f"<td>{html.escape(a.get('result') or ('czeka 28 dni na wyniki' if a.get('reward', 0) is not None else a.get('note', '')))}</td></tr>"
                  for a in sorted(state["assigned"], key=lambda a: a["date"], reverse=True)[:12])
    return ("<section><h2>🏢 Biuro słów kluczowych</h2><p>Zwiadowca codziennie zbiera hasła z podpowiedzi wyszukiwarki i z Google, "
            "analityk sprawdza, czy poradnik ma na nie treść i jaki jest popyt, strateg wybiera strategię według jej skuteczności, "
            f"a księgowy po 28 dniach ocenia wynik i przestawia wagi.</p>{tiles}"
            "<h3>Strategie i ich skuteczność</h3><div class=\"wrap\"><table><tr><th>Strategia</th><th>Dobre hasła</th>"
            f"<th>Ocenione</th><th>Skuteczność</th><th></th></tr>{''.join(rows)}</table></div>"
            "<p><small>Skuteczność rośnie, gdy artykuły i piny z hasłami tej strategii dostają wyświetlenia, kliknięcia, wejścia. "
            "Na start wszystkie są równe – pierwsze oceny po ok. 4 tygodniach.</small></p>"
            + (f"<h3>Najlepsze wolne hasła</h3><div class=\"wrap\"><table><tr><th>Hasło</th><th>Poradnik</th><th>Intencja</th>"
               f"<th>Strategie</th><th>Treść</th><th>Ocena</th></tr>{trs}</table></div>" if trs else "")
            + _impact(state, today)
            + (f"<h3>Przydzielone hasła</h3><div class=\"wrap\"><table><tr><th>Dzień</th><th>Gdzie</th><th>Hasło</th>"
               f"<th>Strategia</th><th>Wynik</th></tr>{asg}</table></div>" if asg else "")
            + "</section>")
