"""Złotek z obrazka-wzoru (assets/zlotek/wzor.png): złoty krawat, moneta, klatki ust (0..4) i mrugnięcie.
Uruchomienie: python3 src/zlotek_baza.py [katalog_wyjściowy] -> z_m{0-4}_e{o,c}.png (RGBA, przezroczyste tło).
Usta 0–3: od zamkniętego uśmiechu do szeroko otwartych, 4: okrągłe „O”."""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'assets', 'zlotek', 'wzor.png')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'out', 'zlotek_klatki')
GOLD, GOLD_L, INK, SKIN = (227, 167, 47), (246, 205, 104), (12, 10, 9), (250, 225, 199)

im = Image.open(SRC).convert('RGB')
a = np.array(im).astype(int)
W, H = im.size
dark = (a.max(axis=2) < 80)
skin = (abs(a[..., 0] - 250) < 10) & (abs(a[..., 1] - 225) < 14) & (abs(a[..., 2] - 199) < 16)


def flood(mask, seed, box):
    """Wypełnienie z punktu po pikselach mask w prostokącie box."""
    x0, y0, x1, y1 = box
    out = np.zeros_like(mask)
    st = [seed]
    while st:
        x, y = st.pop()
        if x < x0 or x > x1 or y < y0 or y > y1 or out[y, x] or not mask[y, x]:
            continue
        out[y, x] = True
        st += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return out


def erode(m, r):
    img = Image.fromarray((m * 255).astype('uint8')).filter(ImageFilter.MinFilter(2 * r + 1))
    return np.array(img) > 128


# --- złoty krawat: narysowany na czarnym krawacie (węzeł + szeroka część między połami koszuli)
b = a.copy()
base = Image.fromarray(b.astype('uint8'))

# --- moneta w kieszonce + krawat
S = 4
lay = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
d = ImageDraw.Draw(lay)
KNOT = [(643, 479), (669, 473), (681, 495), (661, 506)]
BODY = [(661, 507), (682, 499), (707, 568), (669, 568)]
for poly, col in ((BODY, GOLD), (KNOT, GOLD)):
    d.polygon([(x * S, y * S) for x, y in poly], fill=col + (255,), outline=INK + (255,), width=4 * S)
d.line([(667 * S, 512 * S), (686 * S, 562 * S)], fill=GOLD_L + (255,), width=5 * S)
cx, cy, r = [int(v) for v in os.environ.get('COIN', '734,608,16').split(',')]
d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=GOLD + (255,), outline=INK + (255,), width=4 * S)
d.ellipse([(cx - r + 7) * S, (cy - r + 7) * S, (cx + r - 7) * S, (cy + r - 7) * S], outline=(176, 122, 18, 255), width=2 * S)
base.paste(lay.resize((W, H), Image.LANCZOS), (0, 0), lay.resize((W, H), Image.LANCZOS))

# --- usta i oczy: maska z wypełnienia (wszystko, co nie jest skórą), potem rysujemy własne kształty
sk = np.sqrt(((a - np.array(SKIN)) ** 2).sum(axis=2))
notskin = sk > 22


def dilate(m, r):
    img = Image.fromarray((m * 255).astype('uint8')).filter(ImageFilter.MaxFilter(2 * r + 1))
    return np.array(img) > 128


def patch(mask):
    arr = np.zeros((H, W, 4), 'uint8')
    arr[mask] = SKIN + (255,)
    return Image.fromarray(arr)


MOUTH = dilate(flood(notskin, (622, 400), (528, 318, 722, 446)), 2)
EYE_M = dilate(flood(notskin, (600, 300), (520, 190, 640, 345)) | flood(notskin, (672, 240), (636, 170, 712, 335)), 2)
L, R = (544, 350), (707, 331)


def q(p0, c, p1, n=40):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1]) for t in [i / n for i in range(n + 1)]]


def sc(pts):
    return [(x * S, y * S) for x, y in pts]


def mouth_frame(open_t, shape='A'):
    """open_t: 0 = zamknięty uśmiech, 1 = szeroko jak na wzorze. shape='O' – okrągłe usta."""
    if open_t >= 0.999 and shape == 'A':
        return Image.new('RGBA', (W, H), (0, 0, 0, 0))
    lay = patch(MOUTH)
    big = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    ink = INK + (255,)
    # dołeczki w kącikach (jak na wzorze)
    d.line(sc(q((532, 338), (536, 352), (549, 357), 12)), fill=ink, width=6 * S, joint='curve')
    d.line(sc(q((716, 318), (716, 333), (702, 338), 12)), fill=ink, width=6 * S, joint='curve')
    if shape == 'O':
        cx, cy = 624, 388
        d.ellipse([(cx - 26) * S, (cy - 34) * S, (cx + 26) * S, (cy + 34) * S], fill=(20, 8, 8, 255), outline=ink, width=7 * S)
        d.ellipse([(cx - 15) * S, (cy + 8) * S, (cx + 15) * S, (cy + 28) * S], fill=(225, 147, 107, 255))
    elif open_t <= 0.02:
        d.line(sc(q(L, (624, 392), R)), fill=ink, width=8 * S, joint='curve')
    else:
        top = q(L, (624, 362), R)
        bot = q(R, (626, 362 + 168 * open_t), L)
        d.polygon(sc(top + bot), fill=(20, 8, 8, 255))
        if open_t > 0.35:
            m = Image.new('L', (W * S, H * S), 0)
            ImageDraw.Draw(m).polygon(sc(top + bot), fill=255)
            tg = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
            yb = 349 + 84 * open_t
            ImageDraw.Draw(tg).ellipse([594 * S, (yb - 12 - 18 * open_t) * S, 664 * S, (yb + 12) * S], fill=(225, 147, 107, 255))
            big.paste(tg, (0, 0), Image.fromarray(np.minimum(np.array(m), np.array(tg.split()[3]))))
        d.line(sc(top + bot + [top[0]]), fill=ink, width=8 * S, joint='curve')
    lay.alpha_composite(big.resize((W, H), Image.LANCZOS))
    return lay


def eyes_closed():
    lay = patch(EYE_M)
    big = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    ink = INK + (255,)
    d.line(sc(q((536, 282), (576, 312), (620, 268))), fill=ink, width=9 * S, joint='curve')
    d.line(sc(q((644, 262), (670, 288), (704, 250))), fill=ink, width=9 * S, joint='curve')
    lay.alpha_composite(big.resize((W, H), Image.LANCZOS))
    return lay


def transparent(img):
    """Białe tło -> przezroczyste."""
    arr = np.array(img.convert('RGBA'))
    wb = (arr[..., :3].min(axis=2) > 246)
    bg = flood(wb, (2, 2), (0, 0, W - 1, H - 1)) if wb[2, 2] else wb
    arr[bg, 3] = 0
    return Image.fromarray(arr)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    sys.setrecursionlimit(10000)
    closed = eyes_closed()
    bgmask = None
    for i, (t, sh) in enumerate([(0, 'A'), (.35, 'A'), (.65, 'A'), (1, 'A'), (0, 'O')]):
        f = base.copy().convert('RGBA')
        f.alpha_composite(mouth_frame(t, sh))
        for e in 'oc':
            g = f.copy()
            if e == 'c':
                g.alpha_composite(closed)
            g = g.convert('RGB')
            if bgmask is None:
                bgmask = transparent(g).split()[3]
            g = g.convert('RGBA'); g.putalpha(bgmask)
            g.save(os.path.join(OUT, f'z_m{i}_e{e}.png'))
    print('maska ust px:', int(MOUTH.sum()), 'oczu px:', int(EYE_M.sum()))
