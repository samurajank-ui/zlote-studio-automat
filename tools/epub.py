"""Test 1 (Empik Selfpublishing): buduje EPUB 3 z zaszyfrowanych poradników.

Uruchamia go TYLKO workflow .github/workflows/epub.yml (ręcznie): odszyfrowuje treść kluczem BOOKS_KEY,
składa EPUB-y do out/epub/, a workflow pakuje je w archiwum 7z zamknięte hasłem EBOOK_HASLO.
Treść poradników nigdy nie trafia do repozytorium ani do niezaszyfrowanych artefaktów.
Użycie: python tools/epub.py gotowanie,rozmowa,oszczedzanie [katalog_wyjściowy]
Test bez klucza: EPUB_SOURCE=plik.txt python tools/epub.py test out
"""
import datetime as dt
import html
import json
import os
import re
import sys
import uuid
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import sklad  # noqa: E402

CSS = """body{font-family:serif;line-height:1.5;margin:0 4%}h1{font-size:1.6em;line-height:1.15;color:#113d34;margin:1.2em 0 .6em}
h2{font-size:1.2em;color:#113d34;margin:1.2em 0 .4em}h3{font-size:1.05em;margin:1em 0 .3em}.chapno{font-family:sans-serif;font-size:.75em;letter-spacing:.2em;text-transform:uppercase;color:#a8842f;margin-top:2em}
p{margin:0 0 .7em}table{border-collapse:collapse;width:100%;font-size:.85em;margin:.6em 0 1em}th,td{border:1px solid #ccc;padding:.3em .4em;text-align:left;vertical-align:top}th{background:#eee}
.call{background:#f6f1e4;border-left:4px solid #c9a24a;padding:.5em .8em;margin:.8em 0}.call.ex{background:#eef4f1;border-color:#2e7d5b}.call.warn,.call.err{background:#fbeeea;border-color:#c4532d}
.call.tip{background:#f3f0fa;border-color:#6a55b5}.lab{display:block;font-family:sans-serif;font-size:.75em;letter-spacing:.15em;text-transform:uppercase}
ul.check{list-style:none;padding-left:.3em}ul.check li:before{content:"☐ "}.q{font-weight:bold;margin-top:.6em}.a{padding-left:.8em;border-left:2px solid #e2d6b8}
.lines{margin:.3em 0 1em}.lines span{display:block;border-bottom:1px solid #bbb;height:1.6em}td.e{height:2em}.cover{text-align:center;margin:0;padding:0}.cover img{max-width:100%;max-height:100%}"""


def xhtml(fragment):
    """sklad.parse daje HTML – poprawiamy go do XHTML (EPUB tego wymaga)."""
    f = fragment.replace("&nbsp;", "&#160;").replace("<br>", "<br/>")
    f = f.replace("<i></i>", "<span></span>")
    f = re.sub(r'<div class="pb"></div>', "", f)
    f = re.sub(r"class='lab'", 'class="lab"', f)
    return f


def page(title, body):
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="pl" xml:lang="pl">'
            f'<head><meta charset="utf-8"/><title>{html.escape(title)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head><body>{body}</body></html>')


def split(body_html):
    """Dzieli na pliki po rozdziałach (sekcja .chap zaczyna nowy plik)."""
    parts = re.split(r'(?=<section class="chap")', body_html)
    return [p for p in parts if p.strip()]


def build(ebook, text, out_dir):
    body, chapters = sklad.parse(text)
    parts = split(xhtml(body))
    book_id = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "https://zlotestudio.pl/" + ebook["id"]))
    title = ebook["title"]
    files, nav = [], []
    for n, p in enumerate(parts):
        m = re.search(r"<h1>(.*?)</h1>", p)
        name = re.sub(r"<[^>]+>", "", m.group(1)) if m else ("Wstęp" if n == 0 else f"Część {n}")
        files.append((f"c{n:02d}.xhtml", page(name, p)))
        nav.append((f"c{n:02d}.xhtml", html.unescape(name)))
    cover = os.path.join(ROOT, ebook.get("cover", ""))
    has_cover = bool(ebook.get("cover")) and os.path.exists(cover)
    legal = page("Informacje", f"<h1>{html.escape(title)}</h1><p>Złote Studio · zlotestudio.pl · kontakt: zlotestudio52@gmail.com</p>"
                 f"<p>© {dt.date.today().year} Złote Studio. Wszelkie prawa zastrzeżone. Materiał ma charakter edukacyjny"
                 + (" i nie stanowi porady finansowej, prawnej ani podatkowej." if ebook["id"] in ("budzet", "oszczedzanie") else ".") + "</p>")
    navx = page("Spis treści", '<nav epub:type="toc" id="toc"><h1>Spis treści</h1><ol>'
                + "".join(f'<li><a href="{f}">{html.escape(t)}</a></li>' for f, t in nav) + "</ol></nav>")
    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="css" href="style.css" media-type="text/css"/>', '<item id="legal" href="legal.xhtml" media-type="application/xhtml+xml"/>']
    spine = []
    if has_cover:
        manifest += ['<item id="cover-img" href="cover.png" media-type="image/png" properties="cover-image"/>',
                     '<item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>']
        spine.append('<itemref idref="cover"/>')
    spine += ['<itemref idref="legal"/>', '<itemref idref="nav"/>']
    for f, _ in files:
        manifest.append(f'<item id="{f[:-6]}" href="{f}" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="{f[:-6]}"/>')
    modified = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="pl">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="bookid">{book_id}</dc:identifier><dc:title>{html.escape(title)}</dc:title>
<dc:language>pl</dc:language><dc:creator>Złote Studio</dc:creator><dc:publisher>Złote Studio</dc:publisher>
<meta property="dcterms:modified">{modified}</meta>{'<meta name="cover" content="cover-img"/>' if has_cover else ''}</metadata>
<manifest>{''.join(manifest)}</manifest><spine>{''.join(spine)}</spine></package>"""
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{ebook['id']}.epub")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                   '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>', zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/style.css", CSS, zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", navx, zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/legal.xhtml", legal, zipfile.ZIP_DEFLATED)
        if has_cover:
            z.write(cover, "OEBPS/cover.png", zipfile.ZIP_DEFLATED)
            z.writestr("OEBPS/cover.xhtml", page(title, f'<div class="cover"><img src="cover.png" alt="{html.escape(title)}"/></div>'), zipfile.ZIP_DEFLATED)
        for f, x in files:
            z.writestr("OEBPS/" + f, x, zipfile.ZIP_DEFLATED)
    return path, len(chapters), len(text.split())


def source(eid):
    if os.environ.get("EPUB_SOURCE"):
        return open(os.environ["EPUB_SOURCE"], encoding="utf-8").read()
    import content
    path = os.path.join(ROOT, "data/books", eid + ".enc")
    wrapped = os.path.join(ROOT, "data/books", eid + ".key")
    if os.path.exists(wrapped):
        return content._open_wrapped(path, wrapped)
    import subprocess
    return subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-in", path, "-pass", "env:BOOKS_KEY"],
                          capture_output=True, check=True).stdout.decode("utf-8")


if __name__ == "__main__":
    ids = [x.strip() for x in sys.argv[1].split(",") if x.strip()]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "out", "epub")
    books = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "data/ebooks.json"), encoding="utf-8"))["ebooks"]}
    report = ["| Poradnik | Rozdziały | Słowa | Uwagi |", "|---|---|---|---|"]
    for eid in ids:
        e = books.get(eid) or {"id": eid, "title": "Test EPUB"}
        p, ch, words = build(e, source(eid), out)
        note = "OK" if ch else "brak nagłówków rozdziałów – starszy format, przejrzyj przed wysłaniem"
        report.append(f"| {e['title']} | {ch} | {words} | {note} |")
        print("EPUB:", p)
    open(os.path.join(out, "RAPORT.md"), "w", encoding="utf-8").write("\n".join(report) + "\n")
    print("\n".join(report))
