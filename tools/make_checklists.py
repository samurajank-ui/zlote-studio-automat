"""Tworzy darmowe checklisty PDF (docs/free/<ebook>.pdf) z tools/checklists.json – magnes na zapis do listy mailowej."""
import base64
import html
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = json.load(open(os.path.join(ROOT, "tools/checklists.json"), encoding="utf-8"))
books = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "data/ebooks.json"), encoding="utf-8"))["ebooks"]}
out = os.path.join(ROOT, "docs/free")
os.makedirs(out, exist_ok=True)
tmp = os.path.join(out, "_html")
os.makedirs(tmp, exist_ok=True)

only = [a for a in sys.argv[1:] if a in data]  # np. `make_checklists.py nowy` – tylko wybrane (bez przebudowy pozostałych PDF-ów)
if only:
    data = {k: data[k] for k in only}

for eid, c in data.items():
    b = books[eid]
    cover = base64.b64encode(open(os.path.join(ROOT, b["cover"]), "rb").read()).decode()
    groups = "".join(f'<h2>{html.escape(g)}</h2><ul>' + "".join(f"<li><span class=box></span>{html.escape(i)}</li>" for i in items) + "</ul>"
                     for g, items in c["groups"])
    link = f"{b['url']}?utm_source=checklista&utm_medium=pdf&utm_campaign={eid}"
    page = f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><style>
@page{{size:A4;margin:0}}body{{margin:0;font-family:'DejaVu Sans',sans-serif;color:#1d1d1d}}
.top{{background:#113d34;color:#f7f1e2;padding:34px 48px 28px}}.brand{{color:#e6c36a;font-weight:700;letter-spacing:2px;font-size:12px}}
h1{{margin:12px 0 8px;font-size:34px;line-height:1.15}}.sub{{font-size:15px;opacity:.9}}
.body{{padding:22px 48px}}h2{{font-size:20px;color:#113d34;margin:28px 0 10px;border-bottom:2px solid #e6c36a;padding-bottom:4px}}
ul{{list-style:none;padding:0;margin:0}}li{{display:flex;gap:14px;font-size:16.5px;line-height:1.5;margin:14px 0}}
.box{{flex:0 0 18px;height:18px;border:2px solid #113d34;border-radius:4px;margin-top:2px}}
.cta{{position:absolute;bottom:40px;left:48px;right:48px;display:flex;gap:18px;align-items:center;background:#f6f3ec;border-radius:14px;padding:16px 20px}}
.cta img{{width:74px;border-radius:6px}}.cta b{{font-size:15px}}.cta p{{margin:4px 0 0;font-size:13px}}.cta a{{color:#113d34;font-weight:700}}
.foot{{position:absolute;bottom:14px;left:48px;font-size:10px;color:#888}}</style></head><body>
<div class=top><div class=brand>ZŁOTE STUDIO · DARMOWA CHECKLISTA</div><h1>{html.escape(c['title'])}</h1><div class=sub>{html.escape(c['sub'])}</div></div>
<div class=body>{groups}</div>
<div class=cta><img src="data:image/png;base64,{cover}"><div><b>Chcesz pełny plan krok po kroku?</b>
<p>Wszystko, z przykładami i szablonami, znajdziesz w poradniku „{html.escape(b['title'])}” ({html.escape(b['price'])}).</p>
<p><a href="{link}">Zobacz poradnik →</a></p></div></div>
<div class=foot>© Złote Studio · zlotestudio.pl · Instagram @zlotestudio</div></body></html>"""
    hp = os.path.join(tmp, f"{eid}.html")
    open(hp, "w", encoding="utf-8").write(page)

js = """const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const p = await b.newPage();
for (const id of process.argv.slice(3)) { await p.goto('file://' + process.argv[2] + '/' + id + '.html');
await p.pdf({path: process.argv[2] + '/../' + id + '.pdf', format: 'A4', printBackground: true}); }
await b.close(); })();"""
open(os.path.join(tmp, "pdf.js"), "w").write(js)
subprocess.run(["node", os.path.join(tmp, "pdf.js"), tmp] + list(data), check=True)
import shutil
shutil.rmtree(tmp)
print("Gotowe:", ", ".join(f"docs/free/{i}.pdf" for i in data))
