"""Posty i piny „zapisz się po darmową checklistę” – chwytliwe hasło + podgląd kilku punktów + jasne wezwanie do zapisu."""
import json
import os

from PIL import Image, ImageDraw, ImageFilter

import render

ROOT = render.ROOT
GREEN = (17, 61, 52)
GOLD = (230, 195, 106)
CREAM = (247, 241, 226)
INK = (29, 29, 29)
CHECKLISTS = os.path.join(ROOT, "tools", "checklists.json")

HOOKS = {
    "cv": ["Wysyłasz CV i cisza?", "Sprawdź tę listę, zanim klikniesz „Aplikuj”"],
    "budzet": ["Pieniądze znikają przed końcem miesiąca?", "Zacznij od tego pierwszego tygodnia"],
    "nauka": ["Uczysz się godzinami i nic nie zostaje?", "Zrób następną sesję według tej listy"],
    "bieganie": ["Chcesz zacząć biegać i nie odpuścić?", "Odhacz to przed pierwszym treningiem"],
    "stewardessa": ["Marzysz o pracy na pokładzie?", "Przygotuj angielski na rekrutację z tą listą"],
}


def items(cid, n=3):
    data = json.load(open(CHECKLISTS, encoding="utf-8"))[cid]
    all_items = [i for _, group in data["groups"] for i in group]
    short = sorted(all_items, key=len)
    pick = [i for i in all_items if i in short[:max(n, 6)]][:n]
    return data["title"], pick


def _rounded(size, r, fill):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], r, fill=255)
    im = Image.new("RGBA", size, fill)
    im.putalpha(m)
    return im


def card(cid, size, path, footer):
    W, H = size
    s = W / 1080
    im = Image.new("RGBA", size, GREEN + (255,))
    d = ImageDraw.Draw(im)
    # delikatne koło w tle
    d.ellipse([W * 0.62, -W * 0.25, W * 1.3, W * 0.43], fill=(23, 74, 63))
    title, pts = items(cid)
    hook, sub = HOOKS[cid]
    x0 = int(70 * s)
    # plakietka
    bf = render.font(render.BOLD, 30 * s)
    label = "DARMOWA CHECKLISTA PDF"
    tw = d.textlength(label, font=bf)
    d.rounded_rectangle([x0, 70 * s, x0 + tw + 44 * s, 70 * s + 58 * s], 29 * s, fill=GOLD)
    d.text((x0 + 22 * s, 70 * s + 29 * s), label, font=bf, fill=GREEN, anchor="lm")
    # hasło
    f, lines = render.fit_text(d, hook, render.BOLD, 78 * s, W - 2 * x0, 3)
    y = render._text_block(d, lines, f, x0, 165 * s, CREAM, lh=1.15)
    f2, lines2 = render.fit_text(d, sub, render.REG, 42 * s, W - 2 * x0, 2)
    y = render._text_block(d, lines2, f2, x0, y + 18 * s, GOLD, lh=1.25)
    # kartka z checklistą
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
        pd.rounded_rectangle([px, py + 4 * s, px + box, py + 4 * s + box], 8 * s, outline=GREEN, width=max(2, int(4 * s)),
                             fill=(GOLD if k < 2 else (255, 255, 255)))
        if k < 2:
            pd.line([(px + 9 * s, py + 25 * s), (px + 17 * s, py + 34 * s), (px + 32 * s, py + 14 * s)], fill=GREEN, width=max(3, int(6 * s)))
        for j, l in enumerate(ls):
            pd.text((px + box + 24 * s, py + j * 44 * s), l, font=itf, fill=INK)
        py += max(1, len(ls)) * 44 * s + 30 * s
    # zakryte kolejne punkty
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
    # wezwanie
    d = ImageDraw.Draw(im)
    cf = render.font(render.BOLD, 50 * s)
    d.text((W / 2, H - 150 * s), "Pobierz za darmo ↓" if footer == "bio" else "Pobierz za darmo →", font=cf, fill=GOLD, anchor="mm")
    sf = render.font(render.REG, 34 * s)
    d.text((W / 2, H - 85 * s), "link w bio · zlotestudio.pl/checklisty" if footer == "bio" else "zlotestudio.pl/checklisty",
           font=sf, fill=CREAM, anchor="mm")
    im.convert("RGB").save(path, quality=92)
    return path
