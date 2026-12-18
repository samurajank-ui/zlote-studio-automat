"""Linkownik – linki wewnętrzne w treści.

Google i czytelnik lepiej rozumieją stronę, gdy artykuły linkują do siebie
naturalnymi słowami w tekście (nie tylko w ramce „Przeczytaj też”).
Linkownik:
  * w każdym artykule wstawia do 3 linków w zwykłych akapitach/punktach
    (nigdy w nagłówkach, ramkach, FAQ ani w istniejących linkach),
  * linkuje do innych artykułów, kalkulatorów i stron tematycznych,
  * na stronach kalkulatorów dokłada ramkę „Przeczytaj też” z artykułami z tego tematu,
  * jest powtarzalny: przy każdym przebiegu najpierw zdejmuje swoje stare linki
    (class="ll"), więc nowe artykuły od razu dostają linki ze starszych.
"""
import datetime as dt
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
STORE = os.path.join(ROOT, "data", "linkownik.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
MAX_ARTICLE = 3
MAX_TOOL = 2

# Kalkulatory: frazy, które naturalnie do nich prowadzą
TOOLS = {
    "poduszka-finansowa": ["poduszka finansowa", "fundusz awaryjny", "fundusz bezpieczeństwa"],
    "plan-oszczedzania": ["wyzwanie 52 tygodni", "wyzwanie 52 tygodnie", "plan oszczędzania"],
    "plan-splaty-dlugow": ["plan spłaty długów", "spłata długów", "metoda kuli śnieżnej", "metoda lawiny"],
    "ile-godzin-pracy": ["godzin pracy", "realna stawka godzinowa"],
    "obiady-na-tydzien": ["obiady na cały tydzień", "obiady na tydzień", "lista zakupów", "plan obiadów", "jadłospis na tydzień"],
    "pytania-na-rozmowie-kwalifikacyjnej": ["pytania na rozmowie kwalifikacyjnej", "metoda STAR", "metodą STAR", "opowiedz coś o sobie", "opowiedz o sobie"],
}
STOP = {"jak", "co", "czy", "ile", "na", "w", "we", "z", "ze", "do", "dla", "i", "o", "od", "po", "się", "to", "a",
        "zrobić", "napisać", "który", "które", "która", "jest", "są", "bez", "przez", "za", "u", "oraz"}


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _stem(w):
    w = w.lower()
    return re.escape(w[:max(4, len(w) - 3)] if len(w) > 4 else w)


def pattern(phrase):
    """Fraza → wyrażenie odporne na odmianę („poduszka finansowa” łapie „poduszki finansowej”)."""
    words = re.findall(r"\w+", phrase.lower())
    return r"(?<!\w)" + r"\s+".join(_stem(w) + r"\w{0,4}" for w in words) + r"(?!\w)"


def _ngrams(keyword):
    words = re.findall(r"\w+", keyword.lower())
    out = []
    for n in (3, 2):
        for i in range(len(words) - n + 1):
            g = words[i:i + n]
            if g[0] in STOP or g[-1] in STOP or g[0].isdigit():
                continue
            out.append(" ".join(g))
    return out


def destinations(posts, brand=None):
    """Lista celów: (poziom, url, fraza, klucz celu). Niższy poziom = ważniejszy."""
    import seo
    cands = []
    for slug, phrases in TOOLS.items():
        if os.path.exists(os.path.join(DOCS, "narzedzia", slug, "index.html")):
            cands += [(1, f"{SITE}/narzedzia/{slug}/", ph, "t:" + slug) for ph in phrases]
    import warsztat  # darmowe materiały do druku – kotwica od AI (np. „tabela wydatków do druku”)
    for i in warsztat.items():
        anchor = " ".join(re.findall(r"\w+", (i.get("anchor") or "").lower()))
        if 2 <= len(anchor.split()) <= 6 and os.path.exists(os.path.join(DOCS, warsztat.OUT, i["slug"], "index.html")):
            cands.append((1, f"{SITE}/{warsztat.OUT}/{i['slug']}/", anchor, "d:" + i["slug"]))
    for p in posts:
        kw = p.get("keyword", "")
        words = [w for w in re.findall(r"\w+", kw.lower())]
        while words and words[0] in STOP:
            words = words[1:]
        if 2 <= len(words) <= 6:
            cands.append((2, f"{SITE}/blog/{p['slug']}/", " ".join(words), "b:" + p["slug"]))
    for cid, t in seo.TOPICS.items():
        if os.path.exists(os.path.join(DOCS, t["slug"], "index.html")):
            cands.append((3, f"{SITE}/{t['slug']}/", t["name"], "h:" + cid))
    for p in posts:
        cands += [(4, f"{SITE}/blog/{p['slug']}/", g, "b:" + p["slug"]) for g in _ngrams(p.get("keyword", ""))]
    # fraza prowadząca do dwóch różnych celów na tym samym poziomie jest niejednoznaczna – odpada
    owners = {}
    for lvl, url, ph, key in cands:
        owners.setdefault((lvl, ph), set()).add(key)
    seen, out = set(), []
    for c in cands:
        if len(owners[(c[0], c[2])]) > 1 or (c[2], c[3]) in seen:
            continue
        seen.add((c[2], c[3]))
        out.append(c)
    return out


def strip(page):
    return re.sub(r'<a class="ll" href="[^"]*">(.*?)</a>', r"\1", page, flags=re.S)


def _blocked(page, start, end):
    """Zakresy, w których nie linkujemy: ramki, istniejące linki, nagłówki."""
    spans = []
    for rx in (r"<div\b.*?</div>", r"<aside\b.*?</aside>", r"<a\b.*?</a>", r"<h[1-6]\b.*?</h[1-6]>", r"<nav\b.*?</nav>",
               r"<section\b.*?</section>", r"<script\b.*?</script>", r"<style\b.*?</style>", r"<!--[A-Z]+-->.*?<!--/[A-Z]+-->"):
        spans += [m.span() for m in re.finditer(rx, page[start:end], flags=re.S)]
    return [(a + start, b + start) for a, b in spans]


def link(page, region, dests, self_key, limit):
    """Wstawia do `limit` linków w akapitach <p> i punktach <li> w zakresie `region`."""
    start, end = region
    if start < 0 or end <= start:
        return page, []
    blocked = _blocked(page, start, end)
    blocks = [m for m in re.finditer(r"<(p|li)>(.*?)</\1>", page[start:end], flags=re.S)
              if not any(a <= m.start() + start < b for a, b in blocked)]
    used_keys, used_blocks, used_text, edits = {self_key}, set(), set(), []
    for lvl, url, ph, key in sorted(dests, key=lambda d: d[0]):
        if len(edits) >= limit:
            break
        if key in used_keys:
            continue
        rx = re.compile(pattern(ph), flags=re.I)
        for bi, m in enumerate(blocks):
            if bi in used_blocks:
                continue
            inner, off = m.group(2), start + m.start(2)
            # szukamy tylko w tekście (poza znacznikami)
            hit = None
            for t in re.finditer(r"[^<>]+(?=<|$)", inner):
                h = rx.search(t.group(0))
                if h:
                    hit = (off + t.start() + h.start(), off + t.start() + h.end())
                    break
            if hit and (any(a <= hit[0] < b for a, b in blocked) or page[hit[0]:hit[1]].lower() in used_text):
                hit = None
            if hit:
                edits.append((hit, url, key))
                used_keys.add(key)
                used_blocks.add(bi)
                used_text.add(page[hit[0]:hit[1]].lower())
                break
    for (a, b), url, _ in sorted(edits, reverse=True):
        page = page[:a] + f'<a class="ll" href="{url}">' + page[a:b] + "</a>" + page[b:]
    return page, [k for _, _, k in edits]


def read_more(posts, ebooks, titles):
    items = [p for p in sorted(posts, key=lambda p: p["date"], reverse=True) if p["ebook"] in ebooks][:3]
    if not items:
        return ""
    li = "".join(f'<li><a href="{SITE}/blog/{p["slug"]}/">{html.escape(p["title"])}</a></li>' for p in items)
    return ('<!--LLREAD--><section class="related" style="margin:32px 0;font-family:Georgia,serif"><h2>Przeczytaj też</h2>'
            f"<ul>{li}</ul></section><!--/LLREAD-->")


def run(today=None, brand=None):
    today = today or dt.date.today()
    posts = load(os.path.join(ROOT, "data", "blog.json"), [])
    dests = destinations(posts, brand)
    stats = {"date": today.isoformat(), "pages": {}, "total": 0, "inbound": {}}
    # artykuły
    for p in posts:
        path = os.path.join(DOCS, "blog", p["slug"], "index.html")
        if not os.path.exists(path):
            continue
        page = open(path, encoding="utf-8").read()
        new = strip(page)
        s = new.find("<main>")  # starsze artykuły nie mają id w nagłówkach – ramki i tak są wykluczone
        e = new.find('<section class="faq">')
        new, keys = link(new, (s, e if e > 0 else new.find("</main>")), dests, "b:" + p["slug"], MAX_ARTICLE)
        if keys:
            stats["pages"]["blog/" + p["slug"]] = keys
        if new != page:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)
    # kalkulatory: linki w tekście + „Przeczytaj też”
    import narzedzia
    tool_books = {}
    for slug, _, _, board, _ in narzedzia.PINS:
        tool_books.setdefault(slug, set()).add(board)
    for slug in TOOLS:
        path = os.path.join(DOCS, "narzedzia", slug, "index.html")
        if not os.path.exists(path):
            continue
        page = open(path, encoding="utf-8").read()
        new = re.sub(r"<!--LLREAD-->.*?<!--/LLREAD-->", "", strip(page), flags=re.S)
        s = new.find("<main>")
        e = new.find('<section class="faq">')
        new, keys = link(new, (s, e if e > 0 else new.find("</main>")), [d for d in dests if not d[3].startswith("t:")], "t:" + slug, MAX_TOOL)
        box = read_more(posts, tool_books.get(slug, set()), None)
        if box:
            anchor = '<section id="checklisty"' if '<section id="checklisty"' in new else "</main>"
            new = new.replace(anchor, box + anchor, 1)
            keys += ["b:" + x for x in re.findall(r'/blog/([^/"]+)/', box)]
        if keys:
            stats["pages"]["narzedzia/" + slug] = keys
        if new != page:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)
    for keys in stats["pages"].values():
        stats["total"] += len(keys)
        for k in keys:
            stats["inbound"][k] = stats["inbound"].get(k, 0) + 1
    stats["orphans"] = [p["slug"] for p in posts if not stats["inbound"].get("b:" + p["slug"])]
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    return stats


if __name__ == "__main__":
    st = run()
    print("Linki w treści:", st["total"], "· strony:", len(st["pages"]), "· artykuły bez linków przychodzących:", len(st["orphans"]))
