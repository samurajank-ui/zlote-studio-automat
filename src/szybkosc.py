"""Ninja szybkości – codziennie przyspiesza wszystkie strony, nikt tego nie widzi.

Dla każdej strony w docs/ (oprócz roboczych):
  * obrazki JPG/PNG dostają lżejszą wersję WebP (zwykle 3–5× mniejszą) w <picture> –
    przeglądarka bierze WebP, stare przeglądarki i Pinterest dalej dostają oryginał,
  * pierwszy obrazek strony (najważniejszy, widoczny od razu) ładuje się priorytetowo,
    pozostałe dopiero przy przewijaniu (loading="lazy"),
  (wymiarów width/height celowo nie dopisujemy – style stron ich nie przewidują i obrazki by się rozciągały).
Szybsza strona = lepsza pozycja w Google (Core Web Vitals) i mniej osób ucieka przed wczytaniem.
Powtarzalny: strony już obrobione zostawia, WebP robi tylko raz (albo po zmianie oryginału).
"""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
STORE = os.path.join(ROOT, "data", "szybkosc.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
SKIP = ("media", "raport", "podglad", "maile", "makieta-podglad")
MAX_W = 900       # szerzej i tak nie wyświetlamy
QUALITY = 78


def _local(src, page_path):
    """Adres obrazka → plik w docs/ (None dla obcych serwerów)."""
    src = src.split("?")[0].split("#")[0]
    if src.startswith(SITE + "/"):
        return os.path.join(DOCS, src[len(SITE) + 1:])
    if src.startswith(("http://", "https://", "//", "data:")):
        return None
    if src.startswith("/"):
        return os.path.join(DOCS, src.lstrip("/"))
    return os.path.normpath(os.path.join(os.path.dirname(page_path), src))


def webp(path, stats):
    """Tworzy (albo odświeża) wersję .webp obok oryginału. Zwraca ścieżkę albo None."""
    out = os.path.splitext(path)[0] + ".webp"
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(path):
        return out if os.path.getsize(out) < os.path.getsize(path) else None
    from PIL import Image
    try:
        im = Image.open(path)
        im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        if im.width > MAX_W:
            im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
        im.save(out, "WEBP", quality=QUALITY, method=6)
    except Exception as e:
        print("Ninja szybkości: nie udało się", os.path.relpath(path, DOCS), e)
        return None
    if os.path.getsize(out) >= os.path.getsize(path):  # nic nie zyskujemy – zostaje oryginał
        os.utime(out)
        return None
    stats["new_webp"] += 1
    return out


def _attr(tag, name):
    m = re.search(rf'\s{name}="([^"]*)"', tag)
    return m.group(1) if m else None


def _set(tag, name, value):
    if _attr(tag, name) is not None:
        return re.sub(rf'\s{name}="[^"]*"', f' {name}="{value}"', tag, count=1)
    return tag[:-1].rstrip("/").rstrip() + f' {name}="{value}">'


def page(path, stats):
    html_ = open(path, encoding="utf-8").read()
    body_at = html_.find("<body")
    imgs = list(re.finditer(r"<img\b[^>]*>", html_))
    if not imgs:
        return False
    out, last, first = [], 0, True
    for m in imgs:
        tag = orig = m.group(0)
        if m.start() < body_at:
            continue
        src = _attr(tag, "src") or ""
        local = _local(src, path)
        exists = local and os.path.exists(local) and local.lower().endswith((".jpg", ".jpeg", ".png"))
        if first:  # najważniejszy obrazek – bez czekania
            if _attr(tag, "loading") == "lazy":
                tag = re.sub(r'\sloading="lazy"', "", tag)
            if _attr(tag, "fetchpriority") is None:
                tag = _set(tag, "fetchpriority", "high")
            first = False
        elif _attr(tag, "loading") is None:
            tag = _set(tag, "loading", "lazy")
        if _attr(tag, "decoding") is None:
            tag = _set(tag, "decoding", "async")
        before = html_[max(0, m.start() - 300):m.start()]
        in_picture = before.rfind("<picture") > before.rfind("</picture>")
        if exists and not in_picture:
            wp = webp(local, stats)
            if wp:
                wsrc = src.rsplit(".", 1)[0] + ".webp"
                stats["saved"] += os.path.getsize(local) - os.path.getsize(wp)
                tag = f'<picture><source srcset="{wsrc}" type="image/webp">{tag}</picture>'
                stats["webp"] += 1
        elif exists and in_picture:
            wp = os.path.splitext(local)[0] + ".webp"
            if os.path.exists(wp):
                webp(local, stats)  # odśwież, gdy oryginał się zmienił
                stats["webp"] += 1
                stats["saved"] += max(0, os.path.getsize(local) - os.path.getsize(wp))
        stats["images"] += 1
        if tag != orig:
            out.append(html_[last:m.start()] + tag)
            last = m.end()
    if not out:
        return False
    new = "".join(out) + html_[last:]
    if "<picture" in new and "picture{display:contents}" not in new and "</head>" in new:
        new = new.replace("</head>", "<style>picture{display:contents}picture>source{display:none}</style></head>", 1)  # układ strony bez zmian
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    return True


def run():
    stats = {"pages": 0, "changed": 0, "images": 0, "webp": 0, "new_webp": 0, "saved": 0}
    for path in glob.glob(os.path.join(DOCS, "**", "*.html"), recursive=True):
        rel = os.path.relpath(path, DOCS).split(os.sep)
        if rel[0] in SKIP:
            continue
        stats["pages"] += 1
        if page(path, stats):
            stats["changed"] += 1
    import datetime as dt
    stats["date"] = dt.date.today().isoformat()
    stats["saved_mb"] = round(stats["saved"] / 1e6, 1)
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    return stats


if __name__ == "__main__":
    s = run()
    print(f"Ninja szybkości: {s['pages']} stron, {s['images']} obrazków, WebP: {s['webp']} (nowe {s['new_webp']}), "
          f"lżej o {s['saved_mb']} MB na wszystkich obrazkach razem")
