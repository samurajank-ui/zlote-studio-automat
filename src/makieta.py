"""Cotygodniowy post „makieta”: poradnik pokazany na tablecie i telefonie, bez niczyjej twarzy.

Dwa tryby:
1. Zdjęcie AI (gdy są sekrety CF_API_TOKEN i CF_ACCOUNT_ID): Cloudflare Workers AI (FLUX.1 schnell, darmowy
   dzienny limit) robi realistyczne zdjęcie dłoni / biurka z urządzeniem, którego ekran jest jednolicie zielony.
   Zielony ekran wykrywamy i wklejamy w niego w perspektywie prawdziwą stronę poradnika (okładka albo spis treści).
   Palce, które zachodzą na ekran, zostają na wierzchu.
2. Scena rysowana (zawsze działa, także gdy AI zawiedzie): biurko z tabletem, telefonem, wydrukiem i kawą.

Strony na ekranach powstają z danych publicznych (okładka, spis treści i wstęp z data/inside.json,
checklista z tools/checklists.json) – płatna treść poradnika nie trafia do repozytorium.

python src/makieta.py podglad [ebook]  -> docs/makieta-podglad/ (bez publikacji; workflow „Makieta – podgląd”)
"""
import base64
import glob
import html
import io
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "assets/fonts")
CF_MODEL = "@cf/black-forest-labs/flux-1-schnell"
MODEL = "@cf/black-forest-labs/flux-2-klein-9b"  # model do zdjęć: wybrany 14.12 po porównaniu realizmu (ekran wykryty 2/2, naturalne dłonie)
GREEN = "#113d34"
GOLD = "#f0b84a"
CREAM = "#f6f1e4"

# Sceny: zawsze dłonie trzymające JEDNO urządzenie (tablet albo telefon), nigdy twarz. Scena składa się z miejsca, ujęcia,
# światła i rękawa – miejsca nie powtarzają się, dopóki nie zostaną użyte wszystkie (pamięć w data/makieta.json).
# Ekran ma być jednolicie zielony – tam trafia strona poradnika.
PLACES = [  # (klucz, opis, rekwizyty – bez żadnej elektroniki)
    ("kuchnia", "at a wooden kitchen table in a bright apartment kitchen", "a ceramic mug of coffee and a bowl of fruit"),
    ("kanapa", "sitting on a soft linen sofa in a cozy living room", "a knitted blanket and a cushion"),
    ("lozko", "sitting in bed with white rumpled linen", "a cup of tea on the duvet"),
    ("biurko", "at a tidy wooden home desk by a window", "a closed paper notebook and a pen"),
    ("balkon", "on a small city balcony with a wooden chair", "a glass of lemonade on the railing table"),
    ("kawiarnia", "at a small marble table in a busy cafe", "a cappuccino in a white cup"),
    ("pociag", "in a train seat next to a window with countryside passing by", "a paper coffee cup on the fold-down table"),
    ("park", "on a park bench in autumn with orange leaves on the ground", "a scarf and a paper bag"),
    ("pikinik", "on a checkered picnic blanket in a summer park", "a basket with bread and strawberries"),
    ("biblioteka", "at a long oak table in a quiet library with bookshelves in the background", "a stack of closed books"),
    ("parapet", "sitting on a wide window sill with cushions, rainy window behind", "a mug of hot chocolate"),
    ("taras", "on a wooden terrace at golden hour sunset", "a glass of iced tea"),
    ("hamak", "lying in a hammock in a garden", "a straw hat"),
    ("gory", "on a wooden porch of a mountain cabin with pine forest view", "a thermos cup with steaming tea"),
    ("jezioro", "sitting on a wooden pier by a calm lake", "a canvas tote bag"),
    ("plaza", "on a striped beach towel on sand", "sunglasses and a bottle of water"),
    ("zima", "on a bench in a snowy park in winter, wearing gloves with exposed fingertips", "a takeaway cup of hot coffee"),
    ("piekarnia", "at a counter by the window of a small bakery", "a croissant on a paper napkin"),
    ("ksiegarnia", "in a leather armchair in a cozy bookstore", "a closed hardcover book on the armrest"),
    ("cowork", "at a large shared wooden table in a bright coworking space", "a glass of water and a paper planner, closed"),
    ("schody", "sitting on stone steps of an old European building", "a backpack"),
    ("dach", "on a rooftop terrace with city skyline at dusk", "a small potted lavender"),
    ("ogrod", "on a garden chair among flower beds", "a watering can"),
    ("namiot", "sitting at the entrance of a camping tent in the forest", "an enamel camping mug"),
    ("prom", "on a ferry deck by the railing with sea in the background", "a windbreaker jacket"),
    ("hotel", "sitting on a neatly made hotel bed", "a breakfast tray with orange juice"),
    ("wanna", "relaxing in a bathroom, sitting on the edge of a bathtub", "a rolled white towel and a candle"),
    ("jadalnia", "at a dining table with a linen tablecloth", "a plate with a slice of cake"),
    ("poczekalnia", "on a chair in a calm, bright waiting room", "a coat on the next chair"),
    ("las", "on a fallen log on a forest trail", "a hiking backpack"),
    ("tramwaj", "seated by the window of a city tram", "a folded umbrella"),
    ("kuchnia-wieczor", "at a kitchen island in the evening", "a pot of herbs and a mug of tea"),
    ("swieta", "on a sofa in a living room decorated for winter holidays with a pine wreath", "a mug of cocoa with cinnamon"),
    ("akademik", "at a small desk in a student dorm room", "sticky notes and highlighters"),
    ("ogrod-zimowy", "in a sunlit conservatory with wicker furniture", "a teapot and a cup"),
]
EBOOK_PLACES = {  # miejsca pasujące do konkretnego poradnika (losowane częściej)
    "bieganie": [("bieznia", "sitting on a bench next to an outdoor running track, wearing a sports jacket", "running shoes and a water bottle"),
                 ("trasa", "on a park path at sunrise, wearing running gloves", "a sports water bottle")],
    "stewardessa": [("lotnisko", "in an airport departure lounge seat with large windows and airplanes outside", "a small carry-on suitcase"),
                    ("samolot", "in an airplane window seat with clouds outside", "a cup of tea on the tray table")],
    "cv": [("rozmowa", "in a bright office reception area, wearing a blazer sleeve", "a paper folder")],
    "nauka": [("nauka", "at a desk covered with open paper notes and highlighters", "a cup of coffee")],
    "budzet": [("zakupy", "at a kitchen table with paper grocery bags", "a paper receipt and a jar of coins")],
    "oszczedzanie": [("skarbonka", "at a desk next to a glass jar of coins", "a ceramic piggy bank")],
    "przemysliwanie": [("wieczor", "sitting on a sofa in a calm, dim evening room with candles", "a cup of chamomile tea")],
    "rozmowa": [("przed-rozmowa", "at a small table in a bright cafe before a job interview, wearing a blazer sleeve", "a paper folder with a printed CV")],
    "gotowanie": [("kuchnia-obiad", "at a wooden kitchen table with fresh vegetables and a pot on the stove in the background", "a handwritten paper shopping list")],
}
import katalog  # noqa: E402 – poradniki dodane przez Katalogowego
for _k, _v in katalog.extra("places").items():
    EBOOK_PLACES.setdefault(_k, [tuple(x) for x in _v])
POSES = {
    "tablet": ["both hands holding the tablet in front of the camera", "the tablet resting on the lap, both hands holding its sides",
               "one hand holding the tablet, the other hand's finger lightly touching the edge of the screen",
               "both hands holding the tablet slightly tilted towards the camera"],
    "phone": ["one hand holding the smartphone, thumb resting on the side of the phone", "both hands holding the smartphone",
              "one hand holding the smartphone above the table", "a hand holding the smartphone at chest height"],
}
VIEWS = ["first-person point of view looking down at the hands", "over-the-shoulder view, head and face out of frame",
         "close-up from slightly above, shallow depth of field", "close-up from the side at eye level with the device, background softly blurred"]
LIGHTS = ["soft morning window light", "warm golden hour sunlight", "overcast natural daylight", "bright midday light with soft shadows",
          "warm evening light from a window", "cool blue hour light"]
SLEEVES = ["a beige knitted sweater sleeve", "a white linen shirt sleeve", "a grey hoodie sleeve", "a denim jacket sleeve",
           "a cream turtleneck sleeve", "a green cardigan sleeve", "rolled-up shirt sleeves"]
REALISM = ("Candid real-life photo taken with a smartphone camera, natural colors, slight natural grain, imperfect casual framing, "
           "realistic skin texture with visible pores and fine lines, natural relaxed hands with exactly five fingers each, realistic nails. "
           "No studio lighting, not a stock photo, not CGI, not an illustration.")
SCREEN_RULE = ("The device screen is turned on and shows a completely flat, uniform, pure bright chroma-key green color (#00FF00) "
               "filling the whole screen edge to edge, no text, no icons, no reflections. "
               "This {device} is the ONLY electronic device in the photo: no laptop, no second phone, no tablet, no headphones, no smartwatch, "
               "no TV, no lamp, no cables, no chargers. No faces. No logos. Absolutely no text, letters, words, captions, watermarks or banners "
               "anywhere; any paper or notebook is blank or closed. No green objects and no plants.")
MEMORY = os.path.join(ROOT, "data/makieta.json")


def scene_prompt(ebook, rng, used=()):
    """Losuje scenę z nieużytego jeszcze miejsca. Zwraca (urządzenie, prompt, klucz miejsca)."""
    own = EBOOK_PLACES.get(ebook["id"], [])
    pool = [p for p in own if p[0] not in used] if own and rng.random() < 0.35 else []
    pool = pool or [p for p in PLACES if p[0] not in used] or PLACES
    key, place, props = rng.choice(pool)
    device = rng.choice(["tablet", "phone"])
    dev_txt = "tablet" if device == "tablet" else "smartphone"
    sleeve = "" if "wearing" in place else f" and {rng.choice(SLEEVES)}"
    view = rng.choice(VIEWS)
    prompt = (f"Photo of a person's hands{sleeve}, {rng.choice(POSES[device])}, {place}, {props} nearby. "
              f"{view[0].upper() + view[1:]}, {rng.choice(LIGHTS)}. {REALISM} {SCREEN_RULE.format(device=dev_txt)}")
    return device, prompt, key


def _memory():
    return json.load(open(MEMORY, encoding="utf-8")) if os.path.exists(MEMORY) else {"used": []}


# ---------- pomocnicze ----------

def _b64(path, mime="image/png"):
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()


def _font_css():
    def face(fam, file_, weight):
        lat = os.path.join(FONTS, file_.format("latin"))
        ext = os.path.join(FONTS, file_.format("latin-ext"))
        return (f"@font-face{{font-family:{fam};src:url({_b64(ext, 'font/woff2')});font-weight:{weight};unicode-range:U+0100-024F}}"
                f"@font-face{{font-family:{fam};src:url({_b64(lat, 'font/woff2')});font-weight:{weight};"
                f"unicode-range:U+0000-00FF,U+2000-206F,U+20AC}}")
    return (face("Fraunces", "fraunces-{}-900-normal.woff2", 900) + face("Inter", "inter-{}-700-normal.woff2", 700)
            + face("Inter", "inter-{}-400-normal.woff2", 400) + face("Serif", "source-serif-4-{}-400-normal.woff2", 400))


def chrome():
    for p in [os.environ.get("CHROME"), shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser"),
              *sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome"))]:
        if p and os.path.exists(p):
            return p
    return None


def shot(body, w, h, out):
    """Renderuje HTML do PNG przeglądarką Chrome (headless)."""
    exe = chrome()
    if not exe:
        raise RuntimeError("brak przeglądarki Chrome do renderowania")
    page = (f"<!DOCTYPE html><html><head><meta charset=utf-8><style>{_font_css()}"
            f"html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden}}{CSS}</style></head>"
            f"<body>{unicodedata.normalize('NFC', body)}</body></html>")
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "p.html")
        open(src, "w", encoding="utf-8").write(page)
        png = os.path.join(tmp, "p.png")
        subprocess.run([exe, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        f"--window-size={w},{h}", "--virtual-time-budget=4000", f"--screenshot={png}", f"file://{src}"],
                       check=True, capture_output=True, timeout=120)
        from PIL import Image
        img = Image.open(png).convert("RGB")
        if img.size != (w, h):
            img = img.crop((0, 0, w, h))
        if out.endswith(".png"):
            img.save(out)
        else:
            img.save(out, quality=92)
    return out


def _inside(eid):
    p = os.path.join(ROOT, "data/inside.json")
    return json.load(open(p, encoding="utf-8")).get(eid, {}) if os.path.exists(p) else {}


def _checklist(eid):
    p = os.path.join(ROOT, "tools/checklists.json")
    return json.load(open(p, encoding="utf-8")).get(eid) if os.path.exists(p) else None


# ---------- strony na ekranach (z danych publicznych) ----------

def page_toc(ebook, w, h):
    ins = _inside(ebook["id"])
    rows = [t for t in ins.get("toc", []) if t["title"] != "Wstęp" and t["page"] >= 3 and not t["title"].isupper()][:11]
    s = min(w / 430, h / 760)
    items = "".join(f'<div class="tr"><span>{html.escape(t["title"])}</span><i></i><b>{t["page"]}</b></div>' for t in rows)
    return (f'<div class="pg" style="width:{w}px;height:{h}px;padding:{54*s}px {48*s}px;font-size:{19*s}px">'
            f'<div class="kick" style="font-size:{14*s}px">{html.escape(ebook["title"])}</div>'
            f'<h2 style="font-size:{46*s}px;margin:{14*s}px 0 {26*s}px">Spis treści</h2>{items}</div>')


def page_intro(ebook, w, h):
    ins = _inside(ebook["id"])
    intro = ins.get("intro", "")
    s = w / 600
    return (f'<div class="pg" style="width:{w}px;height:{h}px;padding:{54*s}px {48*s}px;font-size:{20*s}px">'
            f'<div class="kick" style="font-size:{14*s}px">{html.escape(ebook["title"])}</div>'
            f'<h2 style="font-size:{46*s}px;margin:{14*s}px 0 {22*s}px">Wstęp</h2>'
            f'<p class="body">{html.escape(intro)}</p></div>')


def page_sheet(ebook, w):
    c = _checklist(ebook["id"])
    s = w / 600
    if not c:
        return page_toc(ebook, w, int(w * 1.41))
    rows = ""
    for name, items in c["groups"][:2]:
        rows += f'<div class="gh" style="font-size:{17*s}px;margin:{18*s}px 0 {8*s}px">{html.escape(name)}</div>'
        rows += "".join(f'<div class="ck" style="font-size:{14*s}px;padding:{6*s}px 0"><u></u>{html.escape(i)}</div>' for i in items[:4])
    return (f'<div class="pg" style="width:{w}px;height:{int(w*1.41)}px;padding:{44*s}px;font-size:{15*s}px">'
            f'<div class="kick" style="font-size:{12*s}px">Checklista · do wydruku</div>'
            f'<h2 style="font-size:{34*s}px;margin:{10*s}px 0 {6*s}px">{html.escape(c["title"])}</h2>{rows}</div>')


def screen_png(ebook, kind, w, h, path):
    """Obraz ekranu: okładka, spis treści albo wstęp. Proporcje dopasowane do ekranu ze zdjęcia."""
    cover = _b64(os.path.join(ROOT, ebook["cover"]))
    if kind == "cover":
        if w > h * 1.1:  # ekran poziomy: okładka + spis treści obok siebie
            body = (f'<div style="display:flex;width:{w}px;height:{h}px;background:#fff">'
                    f'<img src="{cover}" style="height:{h}px;width:auto;display:block">'
                    f'<div style="flex:1;overflow:hidden">{page_toc(ebook, w - int(h * 873 / 1240), h)}</div></div>')
        else:
            from PIL import Image
            bg = "#%02x%02x%02x" % Image.open(os.path.join(ROOT, ebook["cover"])).convert("RGB").getpixel((12, 12))
            fit = "cover" if abs(w / h - 873 / 1240) < 0.08 else "contain"
            body = (f'<div style="width:{w}px;height:{h}px;background:{bg};display:flex;align-items:center;justify-content:center">'
                    f'<img src="{cover}" style="width:{w}px;height:{h}px;object-fit:{fit}"></div>')
    elif kind == "intro":
        body = page_intro(ebook, w, h)
    else:
        body = page_toc(ebook, w, h)
    return shot(body, w, h, path)


# ---------- scena rysowana ----------

def scene(w, h, screen, sheet, phone):
    """Biurko z góry: drewno, tablet z okładką, wydruk z długopisem, telefon ze spisem treści, kawa, roślina."""
    s = w / 1080
    return f"""<div class="scene" style="width:{w}px;height:{h}px">
<svg class="wood" width="{w}" height="{h}"><filter id="g"><feTurbulence type="fractalNoise" baseFrequency="0.006 0.18" numOctaves="4" seed="7"/>
<feColorMatrix values="0 0 0 0 .42  0 0 0 0 .27  0 0 0 0 .15  0 0 0 .55 0"/></filter>
<rect width="100%" height="100%" fill="#c89462"/><rect width="100%" height="100%" filter="url(#g)"/>
<filter id="n"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2"/><feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .12 0"/></filter>
<rect width="100%" height="100%" filter="url(#n)"/></svg>
<div class="light"></div>
<div class="sheet" style="left:{560*s}px;top:{690*s}px;width:{430*s}px;transform:rotate(9deg)"><img src="{sheet}"></div>
<div class="pen" style="left:{600*s}px;top:{1010*s}px;width:{360*s}px;transform:rotate(-28deg)"></div>
<div class="tablet" style="left:{70*s}px;top:{250*s}px;width:{560*s}px;height:{780*s}px;transform:rotate(-7deg);border-radius:{38*s}px;padding:{26*s}px">
<img src="{screen}" style="border-radius:{10*s}px"><i class="glare"></i></div>
<div class="phone" style="left:{735*s}px;top:{150*s}px;width:{250*s}px;height:{520*s}px;transform:rotate(11deg);border-radius:{36*s}px;padding:{12*s}px">
<img src="{phone}" style="border-radius:{26*s}px;object-position:top"><i class="glare"></i></div>
<div class="cup" style="left:{330*s}px;top:{-120*s}px;width:{300*s}px;height:{300*s}px"><div class="coffee"></div><div class="handle" style="width:{90*s}px;height:{46*s}px;right:{-58*s}px;top:{130*s}px"></div></div>
<svg class="plant" style="left:{720*s}px;top:{-140*s}px" width="{420*s}" height="{360*s}" viewBox="0 0 420 360">
<defs><linearGradient id="lf" x1="0" x2="1"><stop offset="0" stop-color="#2f7a4b"/><stop offset="1" stop-color="#1d5535"/></linearGradient></defs>
<g filter="drop-shadow(0 18px 14px rgba(0,0,0,.35))">
<path d="M210 330 C120 300 60 210 90 120 C150 150 220 230 210 330Z" fill="url(#lf)"/>
<path d="M215 330 C240 230 320 160 400 170 C390 260 310 320 215 330Z" fill="url(#lf)"/>
<path d="M212 330 C200 220 230 110 300 40 C330 140 290 260 212 330Z" fill="#2a6d43"/>
<path d="M210 330 L120 160 M215 330 L360 200 M212 330 L290 80" stroke="#7fbf8f" stroke-width="3" opacity=".6"/></g></svg>
</div>"""


CSS = """
.scene{position:relative;overflow:hidden;background:#c89462}
.wood{position:absolute;inset:0}.light{position:absolute;inset:0;background:radial-gradient(120% 90% at 20% 0%,rgba(255,240,215,.45),transparent 55%),linear-gradient(180deg,rgba(0,0,0,0) 60%,rgba(40,20,5,.25))}
.tablet,.phone{position:absolute;background:linear-gradient(145deg,#2c2c30,#111114);box-shadow:0 2px 0 #444 inset,0 40px 60px -10px rgba(40,20,0,.55),0 12px 20px rgba(40,20,0,.35)}
.tablet img,.phone img{width:100%;height:100%;object-fit:cover;display:block}
.glare{position:absolute;inset:0;border-radius:inherit;background:linear-gradient(120deg,rgba(255,255,255,.18),rgba(255,255,255,0) 38%,rgba(255,255,255,0) 70%,rgba(255,255,255,.07));pointer-events:none}
.sheet{position:absolute;background:#fff;padding:6px;box-shadow:0 18px 30px -8px rgba(40,20,0,.45)}.sheet img{width:100%;display:block}
.pen{position:absolute;height:14px;border-radius:7px;background:linear-gradient(180deg,#e9c46a,#b8892c 60%,#8a6418);box-shadow:0 10px 12px rgba(40,20,0,.4)}
.pen:after{content:"";position:absolute;right:-22px;top:3px;border-left:24px solid #2b2b2b;border-top:4px solid transparent;border-bottom:4px solid transparent}
.cup{position:absolute;border-radius:50%;background:radial-gradient(circle,#fff 55%,#f1ece4 70%,#e7dfd2);box-shadow:0 30px 40px -6px rgba(40,20,0,.5)}
.coffee{position:absolute;inset:22%;border-radius:50%;background:radial-gradient(circle at 45% 40%,#c08a55,#7a4b25 45%,#3d220f 75%);box-shadow:inset 0 0 0 8px #f6f2ea,inset 0 6px 14px rgba(0,0,0,.4)}
.handle{position:absolute;border:14px solid #f3eee6;border-left:none;border-radius:0 30px 30px 0;box-shadow:6px 12px 14px rgba(40,20,0,.3)}
.plant{position:absolute}
.pg{box-sizing:border-box;background:#fffdf8;color:#1f2a27;font-family:Serif;overflow:hidden}
.pg h2{font-family:Fraunces;font-weight:900;color:#113d34;line-height:1.05}
.kick{font-family:Inter;font-weight:700;letter-spacing:.18em;text-transform:uppercase;color:#a8781f}
.tr{display:flex;align-items:baseline;gap:.5em;padding:.62em 0;border-bottom:1px solid #eadfca;font-family:Inter;font-weight:400}
.tr span{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.tr i{flex:1}.tr b{color:#113d34}
.body{line-height:1.55;margin:0}.gh{font-family:Inter;font-weight:700;color:#113d34}
.ck{display:flex;gap:.7em;font-family:Inter;font-weight:400;line-height:1.35;border-bottom:1px dashed #e4d8c2}
.ck u{flex:none;width:.95em;height:.95em;border:2px solid #113d34;border-radius:3px;margin-top:.1em}
.badge{position:absolute;background:#113d34;color:#f0b84a;font:700 22px Inter;letter-spacing:4px;padding:14px 22px;border-radius:40px}
"""


# ---------- zdjęcie AI (Cloudflare Workers AI) ----------

def ai_available():
    return bool(os.environ.get("CF_API_TOKEN") and os.environ.get("CF_ACCOUNT_ID"))


def ai_photo(prompt, seed=0, model=None, w=1024, h=1024):
    """Zdjęcie z Cloudflare Workers AI. FLUX.2 przyjmuje formularz (multipart), pozostałe modele JSON."""
    model = model or CF_MODEL
    acc, tok = os.environ["CF_ACCOUNT_ID"], os.environ["CF_API_TOKEN"]
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}"
    if "flux-2" in model:
        bnd = "----zlotestudio" + str(random.randint(10 ** 8, 10 ** 9))
        fields = {"prompt": prompt, "width": str(w), "height": str(h), "steps": "28" if "dev" in model else "4"}
        body = b"".join(f'--{bnd}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
        body += f"--{bnd}--\r\n".encode()
        ctype = f"multipart/form-data; boundary={bnd}"
    else:
        args = {"prompt": prompt, "steps": 8} if "schnell" in model else {"prompt": prompt, "width": w, "height": h, "steps": 25}
        body, ctype = json.dumps(args).encode(), "application/json"
    req = urllib.request.Request(url, data=body, headers={"Authorization": f"Bearer {tok}", "Content-Type": ctype})
    with urllib.request.urlopen(req, timeout=240) as r:
        raw = r.read()
        kind = r.headers.get("Content-Type", "")
    from PIL import Image
    if kind.startswith("image/"):
        return Image.open(io.BytesIO(raw)).convert("RGB")
    data = json.loads(raw)
    img = data.get("result", data)["image"]
    return Image.open(io.BytesIO(base64.b64decode(img))).convert("RGB")


def find_screen(img):
    """Szuka zielonego ekranu. Zwraca (narożniki TL, TR, BR, BL, maska 0..1) albo None, gdy zdjęcie się nie nadaje."""
    import numpy as np
    a = np.asarray(img).astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mask = (g > 120) & (g - r > 60) & (g - b > 60)
    n = int(mask.sum())
    H, W = mask.shape
    if not (0.05 * H * W < n < 0.7 * H * W):
        return None
    quad = _fit_quad(mask)
    if quad is None:
        return None
    area = 0.5 * abs(sum(quad[i][0] * quad[(i + 1) % 4][1] - quad[(i + 1) % 4][0] * quad[i][1] for i in range(4)))
    if area <= 0 or not (0.78 < n / area < 1.12):  # zielone plamy poza ekranem albo ekran nie jest czworokątem
        return None
    # krawędzie wypukłego czworokąta: znaki iloczynów wektorowych muszą być zgodne
    cross = [(quad[(i + 1) % 4][0] - quad[i][0]) * (quad[(i + 2) % 4][1] - quad[(i + 1) % 4][1])
             - (quad[(i + 1) % 4][1] - quad[i][1]) * (quad[(i + 2) % 4][0] - quad[(i + 1) % 4][0]) for i in range(4)]
    if not (all(c > 0 for c in cross) or all(c < 0 for c in cross)):
        return None
    # zapas 1,5%, żeby przy krawędziach nie został zielony pasek (nadmiar zakrywa maska – liczy się tylko zielony piksel)
    cx, cy = sum(p[0] for p in quad) / 4, sum(p[1] for p in quad) / 4
    quad = [(cx + (x - cx) * 1.015, cy + (y - cy) * 1.015) for x, y in quad]
    # miękka maska: im bardziej zielony piksel, tym bardziej przezroczysty (palce na ekranie zostają)
    soft = np.clip(((g - np.maximum(r, b)) - 12) / 40.0, 0, 1)
    return [tuple(map(float, p)) for p in quad], soft


def _hull(pts):
    pts = sorted(set(map(tuple, pts)))
    if len(pts) < 3:
        return pts

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out
    lo, up = half(pts), half(reversed(pts))
    return lo[:-1] + up[:-1]


def _fit_quad(mask):
    """Narożniki ekranu (także z zaokrąglonymi rogami i pod dowolnym kątem): do każdej z 4 krawędzi
    dopasowujemy prostą, a narożniki to przecięcia sąsiednich prostych. Kolejność: górna krawędź jako pierwsza, zgodnie z zegarem."""
    import numpy as np
    inner = mask[1:-1, 1:-1] & mask[:-2, 1:-1] & mask[2:, 1:-1] & mask[1:-1, :-2] & mask[1:-1, 2:]
    edge = mask.copy()
    edge[1:-1, 1:-1] &= ~inner
    ys, xs = np.nonzero(edge)
    if len(xs) < 50:
        return None
    hull = np.array(_hull(np.stack([xs, ys], 1).tolist()), float)
    if len(hull) < 4:
        return None
    # 4 punkty otoczki o największym polu: najdłuższa przekątna + najdalsze punkty po obu jej stronach
    d = ((hull[:, None, :] - hull[None, :, :]) ** 2).sum(-1)
    i, j = np.unravel_index(np.argmax(d), d.shape)
    A, B = hull[i], hull[j]
    side = (B[0] - A[0]) * (hull[:, 1] - A[1]) - (B[1] - A[1]) * (hull[:, 0] - A[0])
    k, m = int(np.argmax(side)), int(np.argmin(side))
    if side[k] <= 0 or side[m] >= 0:
        return None
    corners = np.array([A, hull[k], B, hull[m]])
    c = corners.mean(0)
    corners = corners[np.argsort(np.arctan2(corners[:, 1] - c[1], corners[:, 0] - c[0]))]  # zgodnie z zegarem (oś y w dół)
    # prosta dla każdej krawędzi: punkty brzegu leżące przy odcinku, bez okolic narożników
    pts = np.stack([xs, ys], 1).astype(float)
    lines = []
    for t in range(4):
        P, Q = corners[t], corners[(t + 1) % 4]
        L = np.linalg.norm(Q - P)
        if L < 10:
            return None
        u = (Q - P) / L
        nrm = np.array([-u[1], u[0]])
        rel = pts - P
        along, off = rel @ u, rel @ nrm
        sel = (along > 0.2 * L) & (along < 0.8 * L) & (np.abs(off) < max(6, 0.06 * L))
        if sel.sum() < 10:
            return None
        S = pts[sel]
        # RANSAC: prosta, na której leży najwięcej punktów brzegu (wcięcia od palców nie przeszkadzają)
        rng = np.random.default_rng(t)
        best = None
        for _ in range(150):
            a1, a2 = S[rng.choice(len(S), 2, replace=False)]
            dv = a2 - a1
            ln = np.linalg.norm(dv)
            if ln < 5:
                continue
            nv = np.array([-dv[1], dv[0]]) / ln
            inl = np.abs((S - a1) @ nv) < 1.5
            if best is None or inl.sum() > best.sum():
                best = inl
        if best is None or best.sum() < 10:
            return None
        S = S[best]
        mu = S.mean(0)
        _, _, vt = np.linalg.svd(S - mu)
        lines.append((mu, vt[0]))
    # krawędź dosuwamy na zewnątrz, jeśli za nią został zielony brzeg (np. „uszka” obok wycięcia w telefonie)
    c = corners.mean(0)
    short = min(np.linalg.norm(corners[(t + 1) % 4] - corners[t]) for t in range(4))
    moved = []
    for mu, dv in lines:
        nv = np.array([-dv[1], dv[0]])
        if (mu - c) @ nv < 0:
            nv = -nv
        dist = (pts - mu) @ nv
        out = dist[(dist > 0) & (dist < 0.12 * short)]
        shift = float(np.percentile(out, 99.5)) if len(out) > 20 else 0.0
        moved.append((mu + nv * shift, dv))
    lines = moved
    quad = []
    for t in range(4):
        (p1, d1), (p2, d2) = lines[t - 1], lines[t]
        M = np.array([d1, -d2]).T
        if abs(np.linalg.det(M)) < 1e-6:
            return None
        a_, _ = np.linalg.solve(M, p2 - p1)
        quad.append(p1 + a_ * d1)
    quad = np.array(quad)
    top = min(range(4), key=lambda t: (quad[t][1] + quad[(t + 1) % 4][1]))
    return [tuple(map(float, quad[(top + t) % 4])) for t in range(4)]


def _coeffs(dst, src):
    """Współczynniki PIL PERSPECTIVE: dla punktu wyniku (dst) zwraca punkt źródła (src)."""
    import numpy as np
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        B += [u, v]
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()


def paste_screen(photo, quad, soft, screen, seed=0):
    """Wkleja stronę w ekran tak, żeby wyglądała na sfotografowaną: światło i kolor otoczenia, odbicie, ostrość jak na zdjęciu."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    rng = random.Random(seed)
    sw, sh = screen.size
    warped = screen.transform(photo.size, Image.PERSPECTIVE, _coeffs(quad, [(0, 0), (sw, 0), (sw, sh), (0, sh)]), Image.BICUBIC)
    inside = Image.new("L", photo.size, 0)
    ImageDraw.Draw(inside).polygon(quad, fill=255, outline=255, width=3)
    near = Image.new("L", photo.size, 0)
    ImageDraw.Draw(near).polygon(quad, fill=255, outline=255, width=30)  # pas wokół ekranu
    wide = Image.new("L", photo.size, 0)
    ImageDraw.Draw(wide).polygon(quad, fill=255, outline=255, width=160)
    alpha = (np.asarray(inside, float) / 255) * soft
    alpha = np.asarray(Image.fromarray((alpha * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.8)), float) / 255
    p = np.asarray(photo, float)
    m = np.asarray(near) > 0  # zielony poblask usuwamy tylko przy ekranie, rośliny dalej zostają zielone
    p[..., 1] = np.where(m, np.minimum(p[..., 1], np.maximum(p[..., 0], p[..., 2]) + 4), p[..., 1])

    # otoczenie ekranu (pierścień wokół urządzenia): kolor światła, jasność i ostrość sceny
    ring = (np.asarray(wide) > 0) & ~m
    amb = p[ring].mean(0) if ring.sum() > 500 else np.array([128.0, 128, 128])
    lum = float(amb @ [0.299, 0.587, 0.114])
    gray = np.asarray(photo.convert("L"), float)
    lap = np.abs(4 * gray[1:-1, 1:-1] - gray[:-2, 1:-1] - gray[2:, 1:-1] - gray[1:-1, :-2] - gray[1:-1, 2:])
    sharp = float(lap[ring[1:-1, 1:-1]].mean()) if ring.sum() > 500 else 8.0
    blur = 1.3 if sharp < 4 else (0.9 if sharp < 8 else 0.6)  # nieostre tło = ekran też trochę miękki

    s = np.asarray(warped.filter(ImageFilter.GaussianBlur(blur)), float)
    tint = amb / max(amb.mean(), 1)
    s = s * (1 + 0.10 * (tint - 1))                      # lekki odcień światła z pokoju
    gain = float(np.clip(0.80 + 0.20 * lum / 170, 0.80, 0.97))
    s = s * gain + 9                                     # ekran na zdjęciu nigdy nie ma idealnej czerni i bieli
    # odbicie światła na szkle: miękki, ukośny pas pod losowym kątem
    H, W = gray.shape
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy = np.mean([q[0] for q in quad]), np.mean([q[1] for q in quad])
    ang = rng.uniform(0.3, 1.2) * rng.choice([-1, 1])
    size = max(_side(quad[0], quad[2]), 1)
    d = ((xx - cx) * np.cos(ang) + (yy - cy) * np.sin(ang)) / size
    glare = np.exp(-((d - rng.uniform(-0.25, 0.1)) / 0.22) ** 2) * rng.uniform(0.07, 0.13) + np.clip(-d, 0, None) * 0.05
    s = s + (255 - s) * glare[..., None]
    out = p * (1 - alpha[..., None]) + s * alpha[..., None]
    return Image.fromarray(out.clip(0, 255).astype("uint8"))


def finish(photo, seed=0):
    """Wspólne „zdjęciowe” wykończenie całego kadru: ziarno matrycy, delikatna winieta i kompresja jak z telefonu."""
    import numpy as np
    from PIL import Image
    rng = np.random.default_rng(seed)
    a = np.asarray(photo, float)
    H, W = a.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
    a = a * (1 - 0.10 * np.clip(r - 0.55, 0, None) ** 1.5)[..., None]
    noise = rng.normal(0, 2.6, (H, W))[..., None] + rng.normal(0, 0.9, (H, W, 3))
    a = a + noise
    out = Image.fromarray(a.clip(0, 255).astype("uint8"))
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=88)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def _side(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def ai_scene(ebook, seed, tmp, log=print):
    """Zdjęcie AI z wklejoną stroną poradnika albo None (wtedy używamy sceny rysowanej)."""
    rng = random.Random(seed)
    mem = _memory()
    for attempt in range(4):
        device, prompt, key = scene_prompt(ebook, rng, mem["used"])
        try:
            model = os.environ.get("MAKIETA_MODEL") or MODEL
            pw, ph = (1024, 1024) if "schnell" in model else (880, 1100)  # 4:5 – zdjęcie na cały post
            log(f"Zdjęcie AI {attempt + 1}: miejsce „{key}”, {device}")
            photo = ai_photo(prompt, seed + attempt, model, pw, ph)
            if os.environ.get("MAKIETA_SUROWE"):
                photo.save(os.path.join(os.environ["MAKIETA_SUROWE"], f"{ebook['id']}-{attempt}.jpg"), quality=92)
        except Exception as e:
            body = e.read().decode("utf-8", "replace")[:400] if hasattr(e, "read") else ""
            log(f"Zdjęcie AI: błąd ({str(e)[:200]}) {body}")
            return None
        found = find_screen(photo)
        if not found:
            log(f"Zdjęcie AI {attempt + 1}: nie widać czystego zielonego ekranu – próbuję inną scenę")
            continue
        quad, soft = found
        w = int((_side(quad[0], quad[1]) + _side(quad[3], quad[2])) / 2)
        h = int((_side(quad[0], quad[3]) + _side(quad[1], quad[2])) / 2)
        k = 1400 / max(w, h)  # ekran renderujemy ostrzej niż zdjęcie
        kind = "cover" if device == "tablet" or rng.random() < 0.7 else "toc"
        from PIL import Image
        scr = Image.open(screen_png(ebook, kind, int(w * k), int(h * k), os.path.join(tmp, "ekran.png"))).convert("RGB")
        log(f"Zdjęcie AI {attempt + 1}: ekran {w}×{h} px, wklejam „{kind}”")
        if not os.environ.get("MAKIETA_SUROWE"):  # podgląd nie zużywa miejsc
            all_keys = {p[0] for p in PLACES} | {p[0] for v in EBOOK_PLACES.values() for p in v}
            mem["used"] = ([] if set(mem["used"]) | {key} >= all_keys else mem["used"]) + [key]
            json.dump(mem, open(MEMORY, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return finish(paste_screen(photo, quad, soft, scr, seed), seed)
    return None


# ---------- układy posta i pina ----------

def _meta_line(ebook):
    ins = _inside(ebook["id"])
    pages = f"{ins['pages']} stron · " if ins.get("pages") else ""
    return f"{pages}poradnik PDF · {ebook['price']}"


def build(ebook, text, outdir, seed=0, log=print):
    """Tworzy post 1080×1350 i pin 1000×1500. Zwraca pliki i informację, czy użyto zdjęcia AI."""
    os.makedirs(outdir, exist_ok=True)
    hook = html.escape(text.get("hook") or ebook["title"])
    pin_title = html.escape(text.get("pin_title") or ebook.get("pin_title") or ebook["title"])
    line = html.escape(_meta_line(ebook))
    with tempfile.TemporaryDirectory() as tmp:
        photo = ai_scene(ebook, seed, tmp, log) if ai_available() else None
        tall = False
        if photo is not None:
            ph = os.path.join(tmp, "foto.jpg")
            photo.save(ph, quality=95)
            img = _b64(ph, "image/jpeg")
            tall = photo.size[1] > photo.size[0] * 1.1
            if tall:  # zdjęcie 4:5 na cały kadr, dyskretny podpis – wygląda jak zwykłe zdjęcie, nie reklama
                top_ig = f'<img src="{img}" style="position:absolute;inset:0;width:1080px;height:1350px;object-fit:cover">'
                top_pin = f'<img src="{img}" style="position:absolute;left:0;top:0;width:1000px;height:1250px;object-fit:cover">'
            else:
                top = lambda size: f'<img src="{img}" style="position:absolute;left:0;top:0;width:{size}px;height:{size}px;object-fit:cover">'
                top_ig, top_pin = top(1080), top(1000)
        else:
            cover = _b64(os.path.join(ROOT, ebook["cover"]))
            toc = _b64(screen_png(ebook, "toc", 500, 1040, os.path.join(tmp, "toc.png")))
            sheet = _b64(shot(page_sheet(ebook, 860), 860, int(860 * 1.41), os.path.join(tmp, "sheet.png")))
            top_ig = scene(1080, 1350, cover, sheet, toc)
            top_pin = f'<div style="position:absolute;left:0;top:0">{scene(1000, 1000, cover, sheet, toc)}</div>'
        full = photo is not None and tall
        if full:
            ig = f"""<div style="position:relative;width:1080px;height:1350px;background:#000">{top_ig}
<div style="position:absolute;left:0;right:0;bottom:0;height:520px;background:linear-gradient(180deg,rgba(0,0,0,0),rgba(0,0,0,.28) 45%,rgba(0,0,0,.62))"></div>
<div style="position:absolute;left:56px;right:56px;bottom:58px;color:#fff;text-shadow:0 2px 18px rgba(0,0,0,.45)">
<div style="font:900 58px/1.08 Fraunces">{hook}</div>
<div style="font:400 25px Inter;margin-top:14px;opacity:.9">{line} · link w bio</div></div></div>"""
            pin = f"""<div style="position:relative;width:1000px;height:1500px;background:{GREEN}">{top_pin}
<div style="position:absolute;left:60px;right:60px;top:1282px;color:{CREAM}">
<div style="font:900 50px/1.08 Fraunces">{pin_title}</div>
<div style="font:400 24px Inter;margin-top:14px;opacity:.9">{line} · <b style="color:{GOLD}">zlotestudio.pl</b></div></div></div>"""
        else:
            ig = pin = None
        ig = ig or f"""<div style="position:relative;width:1080px;height:1350px;background:{GREEN}">{top_ig}
<div class="badge" style="left:48px;top:48px">NOWY TYDZIEŃ · PORADNIK PDF</div>
<div style="position:absolute;left:0;right:0;bottom:0;height:{360 if photo is None else 330}px;background:linear-gradient(180deg,rgba(17,61,52,0),rgba(17,61,52,.94) {55 if photo is None else 22}%)"></div>
<div style="position:absolute;left:52px;right:52px;bottom:56px;color:{CREAM}">
<div style="font:900 60px/1.06 Fraunces">{hook}</div>
<div style="font:400 26px Inter;margin-top:14px;opacity:.92">{line} · link w bio</div></div></div>"""
        pin = pin or f"""<div style="position:relative;width:1000px;height:1500px;background:{GREEN}">{top_pin}
<div style="position:absolute;left:60px;right:60px;top:1050px;color:{CREAM}">
<div style="font:700 22px Inter;letter-spacing:4px;color:{GOLD}">{html.escape(ebook['title']).upper()}</div>
<div style="font:900 68px/1.06 Fraunces;margin-top:14px">{pin_title}</div>
<div style="font:400 28px Inter;margin-top:20px;opacity:.9">{line}</div>
<div style="font:700 24px Inter;margin-top:30px;color:{GOLD}">zlotestudio.pl</div></div></div>"""
        files = {"images": [shot(ig, 1080, 1350, os.path.join(outdir, "post.jpg"))],
                 "pin": shot(pin, 1000, 1500, os.path.join(outdir, "pin.jpg"))}
    return files, photo is not None


AI_TAG = "#grafikaAI"  # krótkie oznaczenie zdjęcia AI wśród hashtagów (bez osobnego zdania pod postem)


def ai_tag(caption):
    """Dopisuje AI_TAG do linii z hashtagami (albo jako ostatnią linię, gdy jej brak)."""
    if AI_TAG in caption:
        return caption
    lines = caption.rstrip().split("\n")
    if lines and lines[-1].lstrip().startswith("#"):
        lines[-1] = lines[-1].rstrip() + " " + AI_TAG
        return "\n".join(lines)
    return caption.rstrip() + "\n\n" + AI_TAG


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "podglad":
        brand = json.load(open(os.path.join(ROOT, "data/ebooks.json"), encoding="utf-8"))
        ids = sys.argv[2:] or [e["id"] for e in brand["ebooks"]]
        for e in brand["ebooks"]:
            if e["id"] in ids:
                t = {"hook": e["tips"][0]["hook"], "pin_title": e.get("pin_title")}
                files, used_ai = build(e, t, os.path.join(ROOT, "docs/makieta-podglad", e["id"]), seed=len(e["id"]))
                print(e["id"], "AI" if used_ai else "scena", files)
    elif len(sys.argv) > 1 and sys.argv[1] == "modele":
        acc, tok = os.environ["CF_ACCOUNT_ID"], os.environ["CF_API_TOKEN"]
        req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/models/search?task=Text-to-Image&per_page=100",
                                     headers={"Authorization": f"Bearer {tok}"})
        for m in json.load(urllib.request.urlopen(req, timeout=60))["result"]:
            props = {p_["property_id"]: p_["value"] for p_ in m.get("properties", [])}
            print("MODEL", m["name"], "|", (m.get("description") or "")[:160].replace("\n", " "), "|", json.dumps(props, ensure_ascii=False)[:300])
    elif len(sys.argv) > 1 and sys.argv[1] == "surowe":
        # porównanie realizmu: te same sceny z różnych modeli, bez wklejania stron
        outdir = os.path.join(ROOT, "docs/makieta-podglad/surowe")
        os.makedirs(outdir, exist_ok=True)
        models = sys.argv[2:] or ["@cf/black-forest-labs/flux-2-klein-9b", "@cf/leonardo/lucid-origin",
                                  "@cf/black-forest-labs/flux-2-dev"]
        for mi, model in enumerate(models):
            for si in (0, 2):
                e_ = json.load(open(os.path.join(ROOT, "data/ebooks.json"), encoding="utf-8"))["ebooks"][si]
                dev, desc, key = scene_prompt(e_, random.Random(si * 7 + 1))
                t0 = __import__("time").time()
                try:
                    img = ai_photo(desc, model=model, w=880, h=1100)
                    img.save(os.path.join(outdir, f"m{mi}-s{si}.jpg"), quality=92)
                    fs = find_screen(img)
                    if fs:
                        import tempfile as _t
                        e0 = json.load(open(os.path.join(ROOT, "data/ebooks.json"), encoding="utf-8"))["ebooks"][si]
                        q = fs[0]
                        w_ = int((_side(q[0], q[1]) + _side(q[3], q[2])) / 2)
                        h_ = int((_side(q[0], q[3]) + _side(q[1], q[2])) / 2)
                        k_ = 1400 / max(w_, h_)
                        from PIL import Image as _I
                        sc = _I.open(screen_png(e0, "cover", int(w_ * k_), int(h_ * k_), _t.mktemp(suffix=".png"))).convert("RGB")
                        finish(paste_screen(img, q, fs[1], sc, si), si).save(os.path.join(outdir, f"m{mi}-s{si}-gotowe.jpg"), quality=92)
                    print("SUROWE", model, si, img.size, f"{__import__('time').time() - t0:.0f}s", "ekran:", bool(find_screen(img)))
                except Exception as e:
                    print("SUROWE", model, si, "błąd", str(e)[:150], e.read().decode()[:300] if hasattr(e, "read") else "")
    elif len(sys.argv) > 1 and sys.argv[1] == "schemat":
        acc, tok = os.environ["CF_ACCOUNT_ID"], os.environ["CF_API_TOKEN"]
        for name in ["@cf/black-forest-labs/flux-2-dev", "@cf/black-forest-labs/flux-2-klein-9b", "@cf/leonardo/lucid-origin"]:
            try:
                req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/models/schema?model={name}",
                                             headers={"Authorization": f"Bearer {tok}"})
                print("SCHEMAT", name, json.dumps(json.load(urllib.request.urlopen(req, timeout=60))["result"], ensure_ascii=False)[:2500])
            except Exception as e:
                print("SCHEMAT", name, "błąd", e, e.read().decode()[:300] if hasattr(e, "read") else "")
    else:
        print(__doc__)
