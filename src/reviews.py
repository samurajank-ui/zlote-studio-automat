"""Opinie czytelników – zbierane formularzem Google, publikowane automatycznie i anonimowo.

Źródło: arkusz odpowiedzi formularza opublikowany jako CSV (zmienna REVIEWS_CSV).
Formularz: „Który poradnik?”, „Ocena 1–5”, „Twoja opinia” – bez imienia i e-maila.
Każda opinia przechodzi filtr (linki, e-maile, telefony, wulgaryzmy, długość, duplikaty).
Przepuszczone trafiają na stronę – także te krytyczne. Zatrzymane są w raporcie.

python src/main.py reviews  -> pobiera nowe opinie, odświeża strony „Zajrzyj do środka” i stronę główną
"""
import csv
import datetime as dt
import hashlib
import html
import io
import json
import os
import re
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
STORE = os.path.join(ROOT, "data", "reviews.json")
DISCLOSURE = "Opinie dodają czytelnicy anonimowo. Nie weryfikujemy, czy autor kupił poradnik."
MONTHS = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień",
          "październik", "listopad", "grudzień"]
BAD = ["kurw", "chuj", "huj", "pierdol", "pierdal", "jeba", "jebi", "jebn", "pizd", "skurw", "cipa", "spierd", "wypierd", "zajeb"]
SHOW = 6


def load():
    d = json.load(open(STORE, encoding="utf-8")) if os.path.exists(STORE) else {}
    for k in ("approved", "held", "seen"):
        d.setdefault(k, [])
    return d


def save(data):
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def form_url():
    return os.environ.get("REVIEW_FORM") or load().get("form", "")


def plural(n):
    if n == 1:
        return "opinia"
    return "opinie" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "opinii"


# ---------------- pobieranie i filtr ----------------

def check(text, existing):
    t = (text or "").strip()
    low = t.lower()
    if len(t) < 15:
        return "za krótka"
    if len(t) > 1500:
        return "za długa"
    if re.search(r"https?://|www\.|\.(pl|com|net|eu)\b", low):
        return "zawiera link"
    if re.search(r"[\w.+-]+@[\w-]+\.\w+", t):
        return "zawiera e-mail"
    if re.search(r"(\+?48[\s-]?)?\b\d{3}[\s-]?\d{3}[\s-]?\d{3}\b", t):
        return "zawiera numer telefonu"
    if any(b in re.sub(r"[^a-ząćęłńóśźż]", "", low) for b in BAD):
        return "wulgaryzmy"
    norm = re.sub(r"\W+", "", low)
    if any(re.sub(r"\W+", "", r["text"].lower()) == norm for r in existing):
        return "powtórzona opinia"
    return None


def _ebook_id(answer, brand):
    a = (answer or "").strip().lower()
    for e in brand["ebooks"]:
        if a and (a.startswith(e["title"].lower()[:18]) or e["title"].lower().startswith(a[:18])):
            return e["id"]
    return None


def _col(header, *keys):
    for i, h in enumerate(header):
        if any(k in h.lower() for k in keys):
            return i
    return None


def fetch(brand, url=None):
    url = url or os.environ.get("REVIEWS_CSV") or load().get("csv")
    if not url:
        print("Opinie: brak REVIEWS_CSV – pomijam")
        return False
    raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "zlote-studio-bot"}), timeout=60).read().decode("utf-8")
    rows = list(csv.reader(io.StringIO(raw)))
    if not rows:
        return False
    header, rows = rows[0], rows[1:]
    print(f"Opinie: arkusz odczytany ({len(rows)} odpowiedzi, kolumny: {', '.join(header)})")
    c_time = _col(header, "sygnatura", "timestamp", "czas")
    c_book = _col(header, "poradnik", "ebook")
    c_rate = _col(header, "ocen", "gwiazd")
    c_text = _col(header, "opini", "napisz")
    data = load()
    seen = set(data["seen"])
    changed = False
    for row in rows:
        key = hashlib.sha1("|".join(row).encode()).hexdigest()[:16]
        if key in seen:
            continue
        seen.add(key)
        changed = True
        get = lambda c: row[c].strip() if c is not None and c < len(row) else ""  # noqa: E731
        try:
            rating = int(re.sub(r"\D", "", get(c_rate))[:1])
        except ValueError:
            rating = 0
        eid = _ebook_id(get(c_book), brand)
        text = re.sub(r"\s+\n", "\n", get(c_text)).strip()
        try:
            when = dt.datetime.strptime(get(c_time).split(" ")[0], "%d.%m.%Y").date()
        except ValueError:
            try:
                when = dt.date.fromisoformat(get(c_time)[:10])
            except ValueError:
                when = dt.date.today()
        rec = {"id": key, "ebook": eid, "rating": rating, "text": text, "date": when.isoformat()}
        reason = None if eid and 1 <= rating <= 5 else "brak poradnika lub oceny"
        reason = reason or check(text, data["approved"])
        if reason:
            data["held"].append(dict(rec, reason=reason))
            print(f"Opinia zatrzymana ({reason})")
        else:
            data["approved"].append(rec)
            print(f"Nowa opinia: {eid} {rating}/5")
    data["seen"] = sorted(seen)
    data["held"] = data["held"][-100:]
    save(data)
    return changed


# ---------------- wyświetlanie ----------------

def for_ebook(eid, data=None):
    data = data or load()
    return sorted([r for r in data["approved"] if r["ebook"] == eid], key=lambda r: r["date"], reverse=True)


def summary(eid, data=None):
    rs = for_ebook(eid, data)
    if not rs:
        return None
    return round(sum(r["rating"] for r in rs) / len(rs), 1), len(rs)


def stars(value, size=18):
    full = int(round(value))
    s = "★" * full + "☆" * (5 - full)
    return f'<span class="stars" style="color:#c99a2e;font-size:{size}px;letter-spacing:1px" aria-label="{str(value).replace(".", ",")} na 5">{s}</span>'


def _num(v):
    return str(v).replace(".", ",")


def badge(eid, data=None, link=None):
    """Krótka linijka z oceną (pod tytułem) – pusta, gdy nie ma opinii."""
    s = summary(eid, data)
    if not s:
        return ""
    avg, n = s
    inner = f'{stars(avg, 17)} {_num(avg)} · {n} {plural(n)}'
    if link:
        inner = f'<a href="{link}" style="color:inherit;text-decoration:none">{inner}</a>'
    return f'<p class="rating" style="margin:4px 0;font:600 15px system-ui,sans-serif;color:#1d1d1d">{inner}</p>'


def section(eid, data=None):
    """Sekcja „Opinie czytelników” na stronie poradnika."""
    rs = for_ebook(eid, data)
    form = form_url()
    add = (f'<a href="{html.escape(form)}" target="_blank" rel="noopener" '
           f'style="color:#113d34;font:700 16px system-ui,sans-serif">Przeczytałaś/eś? Dodaj anonimową opinię →</a>') if form else ""
    if not rs:
        return f'<!--REVIEWS--><p class="meta" style="margin:18px 0">{add}</p><!--/REVIEWS-->' if add else "<!--REVIEWS--><!--/REVIEWS-->"
    avg, n = summary(eid, data)

    def item(r):
        d = dt.date.fromisoformat(r["date"])
        body = html.escape(r["text"]).replace("\n", "<br>")
        return (f'<li style="padding:14px 0;border-top:1px solid #eee5d3">{stars(r["rating"], 16)}'
                f'<p style="margin:6px 0;font-size:17px;line-height:1.6">{body}</p>'
                f'<small style="color:#777">Anonimowy czytelnik · {MONTHS[d.month - 1]} {d.year}</small></li>')
    shown = "".join(item(r) for r in rs[:SHOW])
    more = ""
    if len(rs) > SHOW:
        more = (f'<details><summary style="cursor:pointer;font:600 15px system-ui,sans-serif;color:#113d34;padding:8px 0">'
                f'Pokaż wszystkie opinie ({n})</summary><ul style="list-style:none;padding:0;margin:0">'
                f'{"".join(item(r) for r in rs[SHOW:])}</ul></details>')
    dist = "".join(
        f'<div style="display:flex;align-items:center;gap:8px;font:14px system-ui,sans-serif">{k}★'
        f'<span style="flex:1;height:8px;background:#eee5d3;border-radius:4px;overflow:hidden;max-width:180px">'
        f'<span style="display:block;height:100%;width:{100 * sum(1 for r in rs if r["rating"] == k) / n:.0f}%;background:#c99a2e"></span></span>'
        f'{sum(1 for r in rs if r["rating"] == k)}</div>' for k in (5, 4, 3, 2, 1))
    return f"""<!--REVIEWS--><div class="paper" id="opinie"><p class="lbl">Opinie czytelników</p>
<div style="display:flex;flex-wrap:wrap;gap:24px;align-items:center;margin-bottom:6px">
<div><div style="font:800 44px system-ui,sans-serif;line-height:1">{_num(avg)}</div>{stars(avg, 20)}<div style="font:14px system-ui,sans-serif;color:#666">{n} {plural(n)}</div></div>
<div style="flex:1;min-width:180px">{dist}</div></div>
<ul style="list-style:none;padding:0;margin:0">{shown}</ul>{more}
<p style="font:13px system-ui,sans-serif;color:#777;margin:14px 0 4px">{DISCLOSURE}</p>
{f'<p style="margin:6px 0 0">{add}</p>' if add else ''}</div><!--/REVIEWS-->"""


def json_ld(eid, data=None):
    s = summary(eid, data)
    if not s or s[1] < 3:
        return None
    return {"@type": "AggregateRating", "ratingValue": s[0], "reviewCount": s[1], "bestRating": 5, "worstRating": 1}


def landing(brand, data=None):
    """Ocena pod tytułem na kartach strony głównej."""
    path = os.path.join(DOCS, "index.html")
    if not os.path.exists(path):
        return
    page = open(path, encoding="utf-8").read()
    page = re.sub(r"<!--R:\w+-->.*?<!--/R-->", "", page, flags=re.S)
    for e in brand["ebooks"]:
        b = badge(e["id"], data)
        if not b:
            continue
        slug = e["url"].rstrip("/").split("/")[-1]
        m = re.search(r'(<div class="card"><a class="cardlink" href="[^"]*/p/' + re.escape(slug) + r'[^"]*">.*?</h2>)', page, re.S)
        if m:
            page = page[:m.end()] + f"<!--R:{e['id']}-->{b}<!--/R-->" + page[m.end():]
    page = re.sub(r"<!--ADDREVIEW-->.*?<!--/ADDREVIEW-->", "", page, flags=re.S)
    form = form_url()
    if form and "</main>" in page:
        page = page.replace("</main>", "</main>" + (
            '<!--ADDREVIEW--><p style="text-align:center;margin:18px 16px 0;font:600 16px system-ui,sans-serif">'
            f'Czytałaś/eś któryś poradnik? <a href="{html.escape(form)}" target="_blank" rel="noopener" style="color:#113d34">'
            'Dodaj anonimową opinię →</a></p><!--/ADDREVIEW-->'), 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)


def refresh(brand):
    import inside
    inside.pages(brand)
    landing(brand)
