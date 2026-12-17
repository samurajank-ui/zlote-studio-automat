"""Strażnik sklepu i linków – codziennie sprawdza, czy droga klienta do zakupu działa.

1. Linki wewnątrz strony (offline): każdy link do zlotestudio.pl w docs/ musi prowadzić do istniejącego pliku.
2. Sklep: każda strona poradnika w EcomFly odpowiada, a cena z data/ebooks.json jest na stronie.
3. Link w bio na Instagramie: jest ustawiony i działa.
4. Najważniejsze strony zlotestudio.pl odpowiadają (strona główna, narzędzia, kontakt, checklisty).

Wynik: data/straznik.json → raport (sekcja „Stan automatu”).
python src/straznik.py   – ręczne sprawdzenie
"""
import datetime as dt
import glob
import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")
OUT = os.path.join(DATA, "straznik.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept-Language": "pl-PL,pl;q=0.9"}
SKIP_DIRS = ("makieta-podglad", "podglad", "raport")


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def fetch(url, timeout=25):
    """(kod HTTP, treść). Kod 0 = brak połączenia."""
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(400_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


# ------------------------------------------------------------------ 1. linki wewnętrzne (bez internetu)

def _target_exists(path):
    path = urllib.parse.unquote(path.split("#")[0].split("?")[0]).lstrip("/")
    full = os.path.join(DOCS, path)
    if not path or path.endswith("/"):
        return os.path.exists(os.path.join(full, "index.html"))
    return os.path.exists(full) or os.path.exists(os.path.join(full, "index.html"))


def internal_links():
    broken = {}
    files = [f for f in glob.glob(os.path.join(DOCS, "**", "*.html"), recursive=True)
             if not any(f"/{d}/" in f for d in SKIP_DIRS)]
    for f in files:
        page = open(f, encoding="utf-8", errors="replace").read()
        here = "/" + os.path.relpath(os.path.dirname(f), DOCS).replace(os.sep, "/").strip(".") + "/"
        for href in re.findall(r'href="([^"#][^"]*)"', page):
            href = html.unescape(href)
            if href.startswith(SITE):
                path = href[len(SITE):] or "/"
            elif href.startswith("/") and not href.startswith("//"):
                path = href
            elif not re.match(r"^[a-z]+:", href) and not href.startswith("//"):
                path = urllib.parse.urljoin(here.replace("//", "/"), href)  # względny link
            else:
                continue
            if path.split("?")[0].endswith((".xml", ".txt", ".jpg", ".png", ".pdf", ".mp4", ".css", ".js", ".json")) and _target_exists(path):
                continue
            if not _target_exists(path):
                src = "/" + os.path.relpath(f, DOCS).replace(os.sep, "/").replace("index.html", "")
                broken.setdefault(path.split("?")[0], set()).add(src)
    return [{"link": k, "na_stronach": sorted(v)[:5], "ile": len(v)} for k, v in sorted(broken.items())]


# ------------------------------------------------------------------ 2. sklep

def _price_number(price):
    m = re.search(r"\d+(?:[.,]\d{1,2})?", price or "")
    return float(m.group(0).replace(",", ".")) if m else None


def _price_on_page(price, text):
    n = _price_number(price)
    if n is None:
        return True
    whole = int(n)
    variants = {f"{whole}", f"{whole},00", f"{whole}.00", f"{n:.2f}".replace(".", ",")}
    return any(re.search(rf"(?<![\d,.]){re.escape(v)}(?![\d])\s*(zł|pln)", text, re.I) for v in variants)


def shop(brand):
    out = []
    for e in brand["ebooks"]:
        code, body = fetch(e["url"])
        item = {"ebook": e["id"], "title": e["title"], "url": e["url"], "code": code}
        if code == 200:
            text = html.unescape(re.sub(r"<[^>]+>", " ", body))
            item["ok"] = True
            item["price_ok"] = _price_on_page(e.get("price"), text)
            item["price"] = e.get("price")
        elif code in (403, 429, 503) or code == 0:
            item["ok"] = None  # sklep blokuje automaty albo chwilowo nie odpowiada – nie alarmujemy od razu
        else:
            item["ok"] = False
        out.append(item)
    return out


# ------------------------------------------------------------------ 3. link w bio

def bio_link():
    if not os.environ.get("META_TOKEN"):
        return None
    try:
        import publish
        uid = publish.ig_user_id()
        site = (publish._g("GET", uid, fields="website").get("website") or "").strip()
    except Exception as e:
        return {"ok": None, "note": f"nie udało się odczytać profilu: {str(e)[:120]}"}
    if not site:
        return {"ok": False, "note": "W profilu na Instagramie nie ma linku w bio."}
    code, _ = fetch(site if site.startswith("http") else "https://" + site)
    ok = code == 200 if code not in (0, 403, 429) else None
    return {"ok": ok, "url": site, "code": code, "note": "" if ok else f"Link w bio odpowiada kodem {code}."}


# ------------------------------------------------------------------ 4. najważniejsze strony

def key_pages():
    paths = ["/", "/narzedzia/", "/kontakt/", "/checklisty/", "/blog/"]
    paths += ["/narzedzia/" + os.path.basename(os.path.dirname(f)) + "/" for f in glob.glob(os.path.join(DOCS, "narzedzia", "*", "index.html"))]
    out = []
    for p in paths:
        code, _ = fetch(SITE + p)
        out.append({"path": p, "code": code, "ok": code == 200 if code else None})
    return out


def run(today=None):
    today = today or dt.date.today()
    brand = load(os.path.join(DATA, "ebooks.json"), {"ebooks": []})
    prev = load(OUT, {})
    res = {"date": today.isoformat(), "internal": internal_links()}
    for name, fn in (("shop", lambda: shop(brand)), ("bio", bio_link), ("pages", key_pages)):
        try:
            res[name] = fn()
        except Exception as e:  # jeden test nie może zatrzymać reszty
            res[name] = None
            print(f"Strażnik ({name}):", str(e)[:150])
    # sklep blokujący automaty dwa dni z rzędu traktujemy jako ostrzeżenie
    for item in res.get("shop") or []:
        old = next((x for x in (prev.get("shop") or []) if x["ebook"] == item["ebook"]), {})
        item["unknown_days"] = (old.get("unknown_days", 0) + 1) if item["ok"] is None else 0
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    p = problems(res)
    print("Strażnik sklepu i linków:", "wszystko działa" if not p else f"{len(p)} problem(y)")
    for level, msg in p:
        print(" ", level, msg)
    return res


def problems(res):
    """Lista (poziom, opis) do raportu: bad = klient nie kupi, warn = do sprawdzenia."""
    out = []
    for item in res.get("shop") or []:
        if item["ok"] is False:
            out.append(("bad", f"Sklep: strona „{item['title']}” nie działa (kod {item['code']}) – nikt jej nie kupi."))
        elif item["ok"] and not item.get("price_ok"):
            out.append(("warn", f"Sklep: na stronie „{item['title']}” nie widać ceny {item.get('price')} – sprawdź, czy cena w sklepie się zgadza."))
        elif item["ok"] is None and item.get("unknown_days", 0) >= 2:
            out.append(("warn", f"Sklep: strona „{item['title']}” od {item['unknown_days']} dni nie odpowiada automatowi – otwórz ją i sprawdź."))
    b = res.get("bio")
    if b and b.get("ok") is False:
        out.append(("bad", b.get("note") or "Link w bio nie działa."))
    for p in res.get("pages") or []:
        if p["ok"] is False:
            out.append(("bad", f"Strona {p['path']} nie działa (kod {p['code']})."))
    bad_links = res.get("internal") or []
    if bad_links:
        ex = ", ".join(f"{x['link']} (na {x['na_stronach'][0]})" for x in bad_links[:3])
        out.append(("warn", f"Zepsute linki na stronie: {len(bad_links)}. Np. {ex}."))
    return out


if __name__ == "__main__":
    run()
