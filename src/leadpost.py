"""Posty i piny „zapisz się po darmową checklistę”.

Raz w tygodniu (niedziela) post na Instagram i Facebook, dwa razy w tygodniu (środa, niedziela) pin na Pinterest.
- Instagram: „Napisz CHECKLISTA w komentarzu” -> automat odsyła link w wiadomości prywatnej (replies()).
- Facebook: klikalny link w opisie.
- Pinterest: pin prowadzi prosto na stronę zapisu (przez kanał RSS).

python src/main.py lead      -> grafiki na dziś (jeśli to dzień posta/pina), docs/zapisy/<data>/
python src/main.py replies   -> publikuje niedzielny post (od 18:00) i odpowiada na komentarze
"""
import datetime as dt
import json
import os

from PIL import Image, ImageDraw, ImageFilter

import render

ROOT = render.ROOT
DOCS = os.path.join(ROOT, "docs")
STORE = os.path.join(ROOT, "data", "leads.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
GREEN = (17, 61, 52)
GOLD = (230, 195, 106)
CREAM = (247, 241, 226)
INK = (29, 29, 29)
CHECKLISTS = os.path.join(ROOT, "tools", "checklists.json")
ORDER = ["cv", "oszczedzanie", "rozmowa", "budzet", "gotowanie", "przemysliwanie", "nauka", "bieganie", "stewardessa"]
POST_DAY = 6          # niedziela: post na Instagram i Facebook
POST_HOUR = 18        # od tej godziny (czas polski)
PIN_DAYS = (2, 6)     # środa i niedziela: pin
KEYWORD = "CHECKLISTA"

HOOKS = {
    "cv": [["Wysyłasz CV i cisza?", "Sprawdź tę listę, zanim klikniesz „Aplikuj”"],
           ["Twoje CV przepada po kilku sekundach?", "Dopasuj je do ogłoszenia z tą listą"]],
    "budzet": [["Pieniądze znikają przed końcem miesiąca?", "Zacznij od tego pierwszego tygodnia"],
               ["Nie wiesz, gdzie uciekają pieniądze?", "Pierwszy tydzień z budżetem – krok po kroku"]],
    "nauka": [["Uczysz się godzinami i nic nie zostaje?", "Zrób następną sesję według tej listy"],
              ["Czytasz notatki trzeci raz i dalej pustka?", "Ta lista zmienia sposób, w jaki się uczysz"]],
    "bieganie": [["Chcesz zacząć biegać i nie odpuścić?", "Odhacz to przed pierwszym treningiem"],
                 ["Pierwszy trening za Tobą… i ostatni?", "Tym razem przygotuj się z tą listą"]],
    "stewardessa": [["Marzysz o pracy na pokładzie?", "Przygotuj angielski na rekrutację z tą listą"],
                    ["Rekrutacja do linii lotniczych już niedługo?", "Sprawdź, czy Twój angielski jest gotowy"]],
    "oszczedzanie": [["Chcesz w końcu zacząć oszczędzać?", "Pierwszy tydzień krok po kroku – z tą listą"],
                     ["Postanowienie: odkładać co miesiąc?", "Ustaw wszystko w 7 dni z tą checklistą"]],
    "przemysliwanie": [["Myśli nie dają Ci zasnąć?", "Wieczorna lista na spokojniejszą głowę"],
                       ["Wieczorem w głowie startuje maraton?", "Odhacz tę listę przed snem"]],
    "rozmowa": [["Masz rozmowę o pracę za 2 dni?", "Przygotuj się z tą listą krok po kroku"],
                ["Stres przed rozmową kwalifikacyjną?", "Plan na 48 godzin – odhacz punkt po punkcie"]],
    "gotowanie": [["Pieniądze na jedzenie znikają za szybko?", "Ułóż tydzień obiadów z tą listą"],
                  ["Znowu wyrzucasz jedzenie z lodówki?", "Tydzień taniego gotowania – krok po kroku"]],
}
EMOJI = {"cv": "💼", "budzet": "💰", "nauka": "📚", "bieganie": "🏃", "stewardessa": "✈️", "oszczedzanie": "🐷", "przemysliwanie": "🌙", "rozmowa": "🤝", "gotowanie": "🍲"}
import katalog  # noqa: E402 – poradniki dodane przez Katalogowego
ORDER = katalog.order(ORDER)
for _k, _v in katalog.extra("hooks").items():
    HOOKS.setdefault(_k, _v)
for _k, _v in katalog.extra("emoji").items():
    EMOJI.setdefault(_k, _v)


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def save(data):
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def items(cid, n=3, variant=0):
    data = json.load(open(CHECKLISTS, encoding="utf-8"))[cid]
    all_items = [i for _, group in data["groups"] for i in group]
    short = sorted(all_items, key=len)[:max(n * 2, 6)]
    pool = [i for i in all_items if i in short]
    start = (variant * n) % len(pool)
    pick = (pool[start:] + pool[:start])[:n]
    return data["title"], pick


def _rounded(size, r, fill):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], r, fill=255)
    im = Image.new("RGBA", size, fill)
    im.putalpha(m)
    return im


FOOTERS = {
    "ig": (f"Napisz {KEYWORD} w komentarzu ↓", "a wyślę Ci link w wiadomości"),
    "fb": ("Pobierz za darmo ↓", "link w opisie · zlotestudio.pl/checklisty"),
    "pin": ("Pobierz za darmo →", "zlotestudio.pl/checklisty"),
}


def card(cid, size, path, footer, variant=0):
    W, H = size
    s = W / 1080
    im = Image.new("RGBA", size, GREEN + (255,))
    d = ImageDraw.Draw(im)
    d.ellipse([W * 0.62, -W * 0.25, W * 1.3, W * 0.43], fill=(23, 74, 63))
    title, pts = items(cid, 3, variant)
    hook, sub = HOOKS[cid][variant % len(HOOKS[cid])]
    x0 = int(70 * s)
    bf = render.font(render.BOLD, 30 * s)
    label = "DARMOWA CHECKLISTA PDF"
    tw = d.textlength(label, font=bf)
    d.rounded_rectangle([x0, 70 * s, x0 + tw + 44 * s, 70 * s + 58 * s], 29 * s, fill=GOLD)
    d.text((x0 + 22 * s, 70 * s + 29 * s), label, font=bf, fill=GREEN, anchor="lm")
    f, lines = render.fit_text(d, hook, render.BOLD, 78 * s, W - 2 * x0, 3)
    y = render._text_block(d, lines, f, x0, 165 * s, CREAM, lh=1.15)
    f2, lines2 = render.fit_text(d, sub, render.REG, 42 * s, W - 2 * x0, 2)
    y = render._text_block(d, lines2, f2, x0, y + 18 * s, GOLD, lh=1.25)
    top = int(y + 46 * s)
    bottom = int(H - 230 * s)
    pw, ph = W - 2 * x0, bottom - top
    paper = _rounded((pw, ph), int(26 * s), (255, 255, 255, 255))
    pd = ImageDraw.Draw(paper)
    px = int(48 * s)
    tf, tl = render.fit_text(pd, title, render.BOLD, 44 * s, pw - 2 * px, 2)
    py = render._text_block(pd, tl, tf, px, 44 * s, INK, lh=1.15) + 30 * s
    itf = render.font(render.REG, 34 * s)
    box = 40 * s
    for k, txt in enumerate(pts):
        ls = render.wrap(pd, txt, itf, pw - 2 * px - box - 24 * s)[:3]
        if py + len(ls) * 44 * s > ph - 30 * s:
            break
        pd.rounded_rectangle([px, py + 4 * s, px + box, py + 4 * s + box], 8 * s, outline=GREEN, width=max(2, int(4 * s)),
                             fill=(GOLD if k < 2 else (255, 255, 255)))
        if k < 2:
            pd.line([(px + 9 * s, py + 25 * s), (px + 17 * s, py + 34 * s), (px + 32 * s, py + 14 * s)], fill=GREEN, width=max(3, int(6 * s)))
        for j, l in enumerate(ls):
            pd.text((px + box + 24 * s, py + j * 44 * s), l, font=itf, fill=INK)
        py += max(1, len(ls)) * 44 * s + 30 * s
    for k, w in enumerate((0.62, 0.48, 0.7, 0.55, 0.66, 0.5, 0.6)):
        if py + 50 * s > ph - 40 * s:
            break
        pd.rounded_rectangle([px, py + 4 * s, px + box, py + 4 * s + box], 8 * s, outline=(214, 206, 188), width=max(2, int(4 * s)))
        pd.rounded_rectangle([px + box + 24 * s, py + 16 * s, px + box + 24 * s + (pw - 2 * px - box) * w, py + 32 * s], 8 * s, fill=(236, 229, 213))
        py += 74 * s
    fade = Image.new("L", (1, ph), 0)
    for yy in range(ph):
        t = max(0.0, (yy - ph * 0.55) / (ph * 0.45))
        fade.putpixel((0, yy), int(255 * min(1, t) * 0.85))
    white = Image.new("RGBA", (pw, ph), (255, 255, 255, 255))
    white.putalpha(fade.resize((pw, ph)))
    paper.alpha_composite(white)
    m = paper.split()[3]
    shadow = Image.new("RGBA", (pw + 60, ph + 60), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 110), (30, 40), m)
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)), (x0 - 30, top - 30))
    im.alpha_composite(paper, (x0, top))
    d = ImageDraw.Draw(im)
    big, small = FOOTERS[footer]
    cf, _ = render.fit_text(d, big, render.BOLD, 50 * s, W - 2 * x0, 1)
    d.text((W / 2, H - 150 * s), big, font=cf, fill=GOLD, anchor="mm")
    sf = render.font(render.REG, 34 * s)
    d.text((W / 2, H - 85 * s), small, font=sf, fill=CREAM, anchor="mm")
    im.convert("RGB").save(path, quality=92)
    return path


# ---------------- plan i treści ----------------

def topic_for(day):
    """Co tydzień inny temat; środowy pin – inny niż niedzielny."""
    y, week, _ = day.isocalendar()
    n = y * 53 + week
    shift = 2 if day.weekday() == 2 else 0
    cid = ORDER[(n + shift) % len(ORDER)]
    variant = (n // len(ORDER)) % 2
    return cid, variant


def link(source, cid, day):
    return f"{SITE}/checklisty/?utm_source={source}&utm_medium=social&utm_campaign=checklista-{cid}&utm_content={day}"


def _tags(cid, brand):
    e = next((e for e in brand["ebooks"] if e["id"] == cid), {})
    tags = [t for t in e.get("hashtags", []) if t not in ("#ebook", "#poradnik")][:5]
    return tags + ["#checklista", "#złotestudio"]


def texts(cid, variant, day, brand):
    title, pts = items(cid, 3, variant)
    hook, sub = HOOKS[cid][variant % len(HOOKS[cid])]
    em = EMOJI.get(cid, "✅")
    lst = "\n".join(f"✅ {p}" for p in pts)
    tags = " ".join(_tags(cid, brand))
    head = f"{hook} {em}\n\n{sub}. Oto 3 punkty z darmowej checklisty „{title}”:\n\n{lst}\n\n"
    ig = (head + "Cała lista do wydruku i odhaczania czeka na Ciebie za darmo 🎁\n\n"
          f"💬 Napisz w komentarzu {KEYWORD}, a wyślę Ci link w wiadomości prywatnej.\n\n{tags}")
    fb = (head + "Cała lista do wydruku i odhaczania jest za darmo 🎁 Wpisz e-mail i potwierdź zapis, "
          "a PDF przyjdzie na Twoją skrzynkę.\n\n"
          f"👉 Pobierz tutaj: {link('facebook', cid, day)}")
    pin_title = f"Darmowa checklista: {title}"[:100]
    pin_desc = (f"{hook} {sub}. Pobierz darmową checklistę PDF „{title}” do wydruku i odhaczania – "
                "wpisz e-mail, a lista przyjdzie na Twoją skrzynkę.")
    return {"ig": ig, "fb": fb, "pin_title": pin_title, "pin_description": pin_desc}


def make(day, brand):
    """Grafiki i teksty na dziś, jeśli to dzień posta lub pina. Zwraca wpis albo None."""
    wd = day.weekday()
    if wd not in PIN_DAYS and wd != POST_DAY:
        return None
    data = load(STORE, {"posts": [], "replied": {}})
    if any(p["date"] == day.isoformat() for p in data["posts"]):
        return None
    cid, variant = topic_for(day)
    folder = os.path.join(DOCS, "zapisy", day.isoformat())
    os.makedirs(folder, exist_ok=True)
    entry = {"date": day.isoformat(), "ebook": cid, "variant": variant, **texts(cid, variant, day.isoformat(), brand),
             "pin": f"zapisy/{day.isoformat()}/pin.jpg", "pin_link": link("pinterest", cid, day.isoformat()), "published": {}}
    card(cid, (1000, 1500), os.path.join(folder, "pin.jpg"), "pin", variant)
    if wd == POST_DAY:
        card(cid, (1080, 1350), os.path.join(folder, "ig.jpg"), "ig", variant)
        card(cid, (1080, 1350), os.path.join(folder, "fb.jpg"), "fb", variant)
        entry["ig_img"] = f"zapisy/{day.isoformat()}/ig.jpg"
        entry["fb_img"] = f"zapisy/{day.isoformat()}/fb.jpg"
    data["posts"].append(entry)
    save(data)
    print(f"Post z checklistą: {day} · {cid} · {'post IG/FB + pin' if wd == POST_DAY else 'pin'}")
    return entry


def pins(base, today):
    """Piny do kanałów RSS (pages.feeds)."""
    out = []
    for p in load(STORE, {"posts": []})["posts"]:
        if p["date"] <= today:
            out.append({"date": p["date"], "ebook": p["ebook"], "pin_title": p["pin_title"], "pin_description": p["pin_description"],
                        "link": p["pin_link"], "img": f"{base}/{p['pin']}", "hashtags": ["#checklista", "#darmowepdf", "#złotestudio"]})
    return out


# ---------------- publikacja i odpowiedzi na komentarze ----------------

DM = ("Cześć! 😊 Dziękuję za komentarz. Oto obiecana darmowa checklista:\n{link}\n\n"
      "Wpisz e-mail i kliknij link potwierdzający, który przyjdzie na skrzynkę (zajrzyj też do Ofert lub Spamu). "
      "Zaraz potem dostaniesz PDF do wydruku.\n\nMiłego odhaczania! – Złote Studio")
PUBLIC = ["Wysłane w wiadomości prywatnej 📩", "Link już czeka w Twoich wiadomościach 📩", "Sprawdź wiadomości – wysłane! 📩"]


def publish_post(now):
    """Niedzielny post z checklistą: zadanie startuje do 80 min wcześniej i czeka na równą godzinę POST_HOUR."""
    import time
    import main
    import publish
    data = load(STORE, {"posts": [], "replied": {}})
    entry = next((p for p in data["posts"] if p["date"] == now.date().isoformat() and p.get("ig_img")), None)
    if not entry or all(entry["published"].get(k) for k in ("instagram", "facebook")):
        return []
    at = now.replace(hour=POST_HOUR, minute=0, second=0, microsecond=0)
    if now < at - dt.timedelta(minutes=80):
        return []
    if now < at:
        print(f"Czekam {(at - now).total_seconds() / 60:.0f} min do {POST_HOUR}:00")
        time.sleep((at - now).total_seconds())
    errors = []
    if not entry["published"].get("instagram") and os.environ.get("META_TOKEN"):
        try:
            missing = {"instagram_manage_comments", "instagram_manage_messages"} - set(publish.permissions())
            if missing:  # bez tego nikt nie dostałby linku po komentarzu – wstrzymujemy post na Instagramie
                raise RuntimeError("post wstrzymany, token nie ma uprawnień: " + ", ".join(sorted(missing)))
            url = f"{SITE}/{entry['ig_img']}"
            main.wait_online(url)
            entry["published"]["instagram"] = publish.instagram("post", {"images": [url]}, entry["ig"])
        except Exception as e:
            errors.append(f"Instagram (checklista): {e}")
    if not entry["published"].get("facebook") and os.environ.get("META_TOKEN") and os.environ.get("FB_PAGE_ID"):
        try:
            url = f"{SITE}/{entry['fb_img']}"
            main.wait_online(url)
            entry["published"]["facebook"] = publish.facebook("post", {"images": [url]}, entry["fb"])
        except Exception as e:
            errors.append(f"Facebook (checklista): {e}")
    save(data)
    return errors


def replies(day):
    """Na komentarze pod postami z checklistą (ostatnie 7 dni) odpowiada wiadomością prywatną z linkiem."""
    import publish
    data = load(STORE, {"posts": [], "replied": {}})
    data.setdefault("replied", {})
    errors, sent = [], 0
    posts = [p for p in data["posts"] if p.get("published", {}).get("instagram")
             and (day - dt.date.fromisoformat(p["date"])).days <= 7]
    if not posts:
        print("Brak świeżych postów z checklistą na Instagramie")
        return []
    me = publish._g("GET", publish.ig_user_id(), fields="username").get("username", "")
    for p in posts:
        media = p["published"]["instagram"]
        try:
            comments = publish._g("GET", f"{media}/comments", fields="id,text,username,timestamp", limit=100).get("data", [])
        except Exception as e:
            errors.append(f"Komentarze: {e}")
            continue
        for c in comments:
            who = c.get("username", "")
            if c["id"] in data["replied"] or who == me:
                continue
            if any(v.get("user") == who and v.get("post") == media and "at" in v for v in data["replied"].values()):
                data["replied"][c["id"]] = {"user": who, "post": media, "skip": "już dostał link"}
                continue
            try:
                publish.instagram_private_reply(c["id"], DM.format(link=link("instagram", p["ebook"], p["date"])))
            except Exception as e:
                errors.append(f"Wiadomość do @{who}: {e}")
                continue
            rec = {"user": who, "post": media, "at": dt.datetime.now().isoformat(timespec="minutes")}
            try:
                publish.instagram_comment_reply(c["id"], PUBLIC[sent % len(PUBLIC)])
            except Exception as e:
                rec["public_error"] = str(e)[:200]
            data["replied"][c["id"]] = rec
            sent += 1
    save(data)
    print("Wysłane linki w wiadomościach:", sent)
    return errors
