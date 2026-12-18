"""Skład poradników PDF w stylu Złotego Studia (używa go Wydawca – src/wydawca.py).
Użycie: python3 sklad.py <plik_tresci.txt> <konfiguracja.json> <wyjscie.pdf>
Lekki znacznik treści:
  # Rozdział            – nowy rozdział (nowa strona, trafia do spisu treści)
  ## Podtytuł / ### mały
  - punkt / 1. punkt / [ ] punkt do odhaczenia
  > Ważne: tekst  (Ważne, Przykład, Uwaga, Zadanie, Wskazówka, Błąd)
  | a | b |  – tabela (pierwszy wiersz to nagłówek)
  ___ 5     – 5 linii do pisania
  P: pytanie / O: odpowiedź
  ::: nowa-strona
  **pogrubienie**, *kursywa*
"""
import base64
import html
import json
import os
import re
import subprocess
import sys

FONTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")


def font(name):
    return base64.b64encode(open(os.path.join(FONTS, name), "rb").read()).decode()


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    return t


CALL = {"ważne": "imp", "przykład": "ex", "uwaga": "warn", "zadanie": "task", "wskazówka": "tip", "błąd": "err"}


def parse(text):
    out, chapters = [], []
    lines = text.split("\n")
    i = 0
    para = []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()

    while i < len(lines):
        ln = lines[i].rstrip()
        s = ln.strip()
        if not s:
            flush(); i += 1; continue
        if s.startswith("# "):
            flush()
            n = len(chapters) + 1
            chapters.append(s[2:])
            out.append(f'<section class="chap" id="r{n}"><div class="chapno">Rozdział {n}</div><h1>{inline(s[2:])}</h1></section>')
        elif s.startswith("### "):
            flush(); out.append(f"<h3>{inline(s[4:])}</h3>")
        elif s.startswith("## "):
            flush(); out.append(f"<h2>{inline(s[3:])}</h2>")
        elif s.startswith("::: nowa-strona"):
            flush(); out.append('<div class="pb"></div>')
        elif s.startswith("___"):
            flush()
            n = int(s[3:].strip() or 3)
            out.append('<div class="lines">' + '<i></i>' * n + "</div>")
        elif s.startswith(">"):
            flush()
            body = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                body.append(lines[i].strip()[1:].strip()); i += 1
            first = body[0]
            m = re.match(r"([A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]+):\s*(.*)", first)
            kind, label = "imp", ""
            if m and m.group(1).lower() in CALL:
                kind, label, body[0] = CALL[m.group(1).lower()], m.group(1), m.group(2)
            inner, items = [], []
            for b in body:
                if b.startswith("- "):
                    items.append(f"<li>{inline(b[2:])}</li>")
                else:
                    if items:
                        inner.append("<ul>" + "".join(items) + "</ul>"); items = []
                    if b:
                        inner.append(f"<p>{inline(b)}</p>")
            if items:
                inner.append("<ul>" + "".join(items) + "</ul>")
            out.append(f'<div class="call {kind}">' + (f"<b class='lab'>{label}</b>" if label else "") + "".join(inner) + "</div>")
            continue
        elif s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            h = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
            b = "".join("<tr>" + "".join((f"<td>{inline(c)}</td>" if c != '.' else '<td class="e">&nbsp;</td>') for c in r) + "</tr>" for r in rows[1:])
            out.append(f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>")
            continue
        elif s.startswith("[ ] "):
            flush()
            items = []
            while i < len(lines) and lines[i].strip().startswith("[ ] "):
                items.append(f"<li>{inline(lines[i].strip()[4:])}</li>"); i += 1
            out.append('<ul class="check">' + "".join(items) + "</ul>")
            continue
        elif s.startswith("- "):
            flush()
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(f"<li>{inline(lines[i].strip()[2:])}</li>"); i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue
        elif re.match(r"\d+\. ", s):
            flush()
            items = []
            while i < len(lines) and re.match(r"\d+\. ", lines[i].strip()):
                items.append(f"<li>{inline(re.sub(r'^\d+\. ', '', lines[i].strip()))}</li>"); i += 1
            out.append('<ol>' + "".join(items) + "</ol>")
            continue
        elif s.startswith("P: "):
            flush()
            q = s[3:]
            a = []
            i += 1
            while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith("P: "):
                a.append(re.sub(r"^O:\s*", "", lines[i].strip())); i += 1
            m = re.match(r"(\d+)\s*\|\s*(.*)", q)
            qh = (f'<b class="nr">{m.group(1)}</b><span>{inline(m.group(2))}</span>' if m else f'<span>{inline(q)}</span>')
            out.append(f'<div class="qa"><div class="q">{qh}</div><div class="a">' + "".join(f"<p>{inline(x)}</p>" for x in a) + '</div></div>')
            continue
        else:
            para.append(s)
        i += 1
    flush()
    return "\n".join(out), chapters


CSS = """
@font-face{font-family:F;src:url(data:font/woff2;base64,%(fr)s) format('woff2');unicode-range:U+0000-00FF}
@font-face{font-family:F;src:url(data:font/woff2;base64,%(frx)s) format('woff2');unicode-range:U+0100-024F,U+2000-206F}
@font-face{font-family:S;src:url(data:font/woff2;base64,%(se)s) format('woff2');unicode-range:U+0000-00FF}
@font-face{font-family:S;src:url(data:font/woff2;base64,%(sex)s) format('woff2');unicode-range:U+0100-024F,U+2000-206F}
@font-face{font-family:I;font-weight:400;src:url(data:font/woff2;base64,%(in)s) format('woff2');unicode-range:U+0000-00FF}
@font-face{font-family:I;font-weight:400;src:url(data:font/woff2;base64,%(inx)s) format('woff2');unicode-range:U+0100-024F,U+2000-206F}
@font-face{font-family:I;font-weight:700;src:url(data:font/woff2;base64,%(ib)s) format('woff2');unicode-range:U+0000-00FF}
@font-face{font-family:I;font-weight:700;src:url(data:font/woff2;base64,%(ibx)s) format('woff2');unicode-range:U+0100-024F,U+2000-206F}
@page{size:148mm 210mm;margin:17mm 15mm 18mm 15mm}
*{box-sizing:border-box}
html{font-family:S,Georgia,serif;font-size:10.6pt;line-height:1.55;color:#1f2a27;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0}
p{margin:0 0 8pt;text-align:left;hyphens:auto;orphans:3;widows:3}
strong{font-family:I;font-weight:700;font-size:.93em}
h1,h2,h3,.chapno,th,.lab,.q,.toc,.kick{font-family:I}
.chap{break-before:page;padding-top:6mm;margin-bottom:10pt}
.chapno{color:var(--acc);font-weight:700;font-size:8.5pt;letter-spacing:2.5pt;text-transform:uppercase}
.chap:after{content:"";display:block;width:16mm;height:2.2pt;background:var(--acc);margin-top:8pt}
h1{font-family:F,serif;font-weight:900;font-size:23pt;line-height:1.08;margin:5pt 0 0;color:var(--ink)}
h2{font-size:13pt;margin:15pt 0 6pt;color:var(--ink);break-after:avoid;line-height:1.25}
h3{font-size:10.8pt;margin:11pt 0 4pt;color:var(--ink);break-after:avoid}
ul,ol{margin:0 0 9pt;padding-left:15pt}li{margin:0 0 3pt}
ol li::marker{font-family:I;font-weight:700;color:var(--acc)}
ul li::marker{color:var(--acc)}
ul.check{list-style:none;padding-left:2pt}ul.check li{padding-left:17pt;position:relative;break-inside:avoid}
ul.check li:before{content:"";position:absolute;left:0;top:2.5pt;width:9pt;height:9pt;border:1.2pt solid var(--ink);border-radius:2pt}
.call{border-radius:7pt;padding:9pt 11pt 3pt;margin:10pt 0 11pt;break-inside:avoid;background:#f6f1e4;border-left:3.5pt solid var(--acc)}
.call .lab{display:block;font-size:7.8pt;letter-spacing:1.6pt;text-transform:uppercase;color:var(--acc);margin-bottom:3pt}
.call.ex{background:#eef4f1;border-color:#2e7d5b}.call.ex .lab{color:#2e7d5b}
.call.warn,.call.err{background:#fbeeea;border-color:#c4532d}.call.warn .lab,.call.err .lab{color:#c4532d}
.call.task{background:#fff;border:1.2pt dashed var(--acc);border-left-width:3.5pt}
.call.tip{background:#f3f0fa;border-color:#6a55b5}.call.tip .lab{color:#6a55b5}
table{width:100%%;border-collapse:collapse;margin:6pt 0 12pt;font-family:I;font-size:8.4pt;line-height:1.35;break-inside:auto}
thead{display:table-header-group}tr{break-inside:avoid}
th{background:var(--ink);color:#fff;text-align:left;padding:5pt 6pt;font-weight:700}
td{border-bottom:.7pt solid #ddd3bd;padding:5pt 6pt;vertical-align:top}tbody tr:nth-child(even) td{background:#faf7ef}
.lines{margin:4pt 0 12pt}.lines i{display:block;height:19pt;border-bottom:.7pt solid #c9bea6}
.qa{margin:0 0 10pt;break-inside:avoid}.q{font-weight:700;color:var(--ink);font-size:10pt;margin-bottom:2pt}
.q{display:flex;gap:6pt;align-items:baseline}.q span:before{content:"„"}.q span:after{content:"”"}.q .nr{flex:none;min-width:15pt;height:15pt;border-radius:8pt;background:var(--acc);color:#fff;font-size:7.5pt;text-align:center;line-height:15pt;padding:0 3pt}.a p{margin:0 0 4pt;font-size:10pt}
.a{padding-left:9pt;border-left:2pt solid #e2d6b8}
.pb{break-after:page}td.e{height:30pt}
.toc{break-after:page}.toc h1{margin-bottom:14pt}
.toc a{display:flex;align-items:baseline;text-decoration:none;color:#1f2a27;font-size:10pt;padding:4.2pt 0;border-bottom:.6pt dotted #cbbf9f}
.toc a b{color:var(--acc);width:20pt;font-weight:700}.toc a span{flex:1}.toc a em{font-style:normal;font-weight:700}
.intro{font-size:11.2pt}
.note{font-family:I;font-size:7.8pt;color:#6b746f;line-height:1.45;margin-top:14pt}
"""


def build(content_path, cfg_path, out_pdf):
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    body, chapters = parse(open(content_path, encoding="utf-8").read())
    css = CSS % {"fr": font("fraunces-latin-900-normal.woff2"), "frx": font("fraunces-latin-ext-900-normal.woff2"),
                 "se": font("source-serif-4-latin-400-normal.woff2"), "sex": font("source-serif-4-latin-ext-400-normal.woff2"),
                 "in": font("inter-latin-400-normal.woff2"), "inx": font("inter-latin-ext-400-normal.woff2"),
                 "ib": font("inter-latin-700-normal.woff2"), "ibx": font("inter-latin-ext-700-normal.woff2")}
    var = f":root{{--acc:{cfg['accent']};--ink:{cfg['ink']}}}"
    work = os.path.dirname(os.path.abspath(out_pdf))
    pages = cfg.get("_pages") or [""] * len(chapters)

    def page(toc_pages):
        toc = "".join(f'<a href="#r{n}"><b>{n:02d}</b><span>{html.escape(t)}</span><em>{p}</em></a>'
                      for n, (t, p) in enumerate(zip(chapters, toc_pages), 1))
        return (f'<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><style>{css}{var}</style></head><body>'
                f'<div class="toc"><div class="chapno">Spis treści</div><h1>{html.escape(cfg["title"])}</h1>{toc}</div>{body}</body></html>')

    foot = (f'<div style="width:100%;font-family:Arial;font-size:7px;color:#8a8f8c;padding:0 15mm;display:flex;justify-content:space-between">'
            f'<span>{html.escape(cfg["title"])} · Złote Studio</span><span class="pageNumber"></span></div>')
    cover = os.path.join(work, cfg["id"] + "_cover.html")

    def render(toc_pages):
        hp = os.path.join(work, cfg["id"] + "_body.html")
        open(hp, "w", encoding="utf-8").write(page(toc_pages))
        bp = os.path.join(work, cfg["id"] + "_body.pdf")
        subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "sklad_pdf.js"), hp, bp, foot], check=True)
        return bp

    bp = render(pages)
    # numery stron rozdziałów – takie, jakie widać w stopce
    txt = subprocess.run(["pdftotext", "-layout", bp, "-"], capture_output=True, text=True).stdout.split("\f")
    found = []
    for n, t in enumerate(chapters, 1):
        p = next((k + 1 for k, pg in enumerate(txt) if k > 0 and re.search(rf"ROZDZIAŁ\s+{n}\b", pg.upper())), None)
        found.append(str(p) if p else "")
    bp = render(found)
    from pypdf import PdfReader, PdfWriter
    cp = os.path.join(work, cfg["id"] + "_cover.pdf")
    subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "sklad_pdf.js"), cover, cp, ""], check=True)
    w = PdfWriter()
    for r in (PdfReader(cp), PdfReader(bp)):
        for pg in r.pages:
            w.add_page(pg)
    w.add_metadata({"/Title": cfg["title"], "/Author": "Złote Studio"})
    w.write(out_pdf)
    print(out_pdf, len(PdfReader(out_pdf).pages), "stron;", "rozdziały na stronach:", found)


if __name__ == "__main__":
    build(*sys.argv[1:4])
