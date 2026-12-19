"""Studio Złotka – Reels z maskotką Złotego Studia.

Złotek (assets/zlotek/wzor.png) stoi z boku, obok jest „ekran” z treścią, o której mówi.
Ujęcia: Złotek z lewej · zbliżenie · Złotek z prawej (odbity). Ruch spokojny (bez skakania):
gest ręką i przechylenie głowy na początku każdej kwestii, mruganie, usta w rytm prawdziwego głosu.
Postać animowana „na dwójkach” (15 klatek/s, jak w kreskówkach), film 30 klatek/s.

video(ebook, hook, points, outdir, day_index) -> (reel.mp4, reel_cover.jpg)
Włącznik: data/zlotek.json {"wlaczony": true}. Głos: ZLOTEK_VOICE (Gemini, domyślnie Puck),
zapasowo Piper pl_PL-darkman-medium; podwyższony na kreskówkowy (ZLOTEK_PITCH, domyślnie 1.12).
"""
import glob
import json
import math
import os
import random
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "out", "zlotek_klatki")
SANS = os.path.join(ROOT, "assets/fonts/DejaVuSans-Bold.ttf")
SERIF = os.path.join(ROOT, "assets/fonts/DejaVuSerif-Bold.ttf")
W, H, FPS = 1080, 1920, 30
INK, GOLD, GOLD_D, GREEN, CREAM = (17, 17, 17), (227, 167, 47), (176, 122, 18), (22, 64, 52), (251, 245, 232)


def enabled():
    try:
        with open(os.path.join(ROOT, "data", "zlotek.json"), encoding="utf-8") as f:
            return bool(json.load(f).get("wlaczony"))
    except Exception:
        return False


def F(path, size):
    return ImageFont.truetype(path, size)


# ---------------------------------------------------------------- szkielet postaci
BOX = (236, 0, 1064, 1232)                       # cała postać z zapasem (nic nie ucina)
SIZE = (BOX[2] - BOX[0], BOX[3] - BOX[1])
SH_ = (760 - BOX[0], 552)                        # bark
NECK = (640 - BOX[0], 468)                       # szyja


def _poly(pts):
    return [(x - BOX[0], y) for x, y in pts]


def _mask(pts, blur=1.2):
    m = Image.new("L", SIZE, 0)
    ImageDraw.Draw(m).polygon(_poly(pts), fill=255)
    return m.filter(ImageFilter.GaussianBlur(blur)) if blur else m


HEAD = _mask([(300, -20), (792, -20), (792, 330), (770, 400), (735, 452), (560, 462), (450, 452), (360, 425), (330, 320)])
ARM = _mask([(738, 488), (796, 430), (796, 180), (1040, 170), (1040, 640), (840, 640), (800, 622), (758, 612)])
ARM_CUT = _mask([(752, 494), (796, 430), (796, 180), (1040, 170), (1040, 640), (840, 640), (800, 622), (770, 608)], 0)
HEAD_CUT = _mask([(300, -20), (792, -20), (792, 330), (770, 400), (735, 440), (560, 446), (452, 440), (364, 415), (330, 320)], 0)


def _part(img, m):
    out = img.copy()
    out.putalpha(Image.fromarray(np.minimum(np.array(img.split()[3]), np.array(m))))
    return out


def split(img):
    img = img.crop(BOX)
    body = img.copy()
    ba = np.array(body.split()[3]).astype(int)
    ba = np.minimum(ba, 255 - np.array(ARM_CUT))
    ba = np.minimum(ba, 255 - np.array(HEAD_CUT))
    body.putalpha(Image.fromarray(ba.astype("uint8")))
    return body, _part(img, HEAD), _part(img, ARM)


def pose(parts, arm=0.0, head=0.0):
    body, headp, armp = parts
    out = body.copy()
    out.alpha_composite(armp.rotate(arm, Image.BICUBIC, center=SH_))
    out.alpha_composite(headp.rotate(head, Image.BICUBIC, center=NECK))
    return out


def load_parts():
    files = glob.glob(os.path.join(CACHE, "z_m*_e*.png"))
    if len(files) < 10:
        os.makedirs(CACHE, exist_ok=True)
        subprocess.run([sys.executable, os.path.join(ROOT, "src", "zlotek_baza.py"), CACHE], check=True)
        files = glob.glob(os.path.join(CACHE, "z_m*_e*.png"))
    return {os.path.basename(f)[2:-4]: split(Image.open(f).convert("RGBA")) for f in files}


# ---------------------------------------------------------------- ruch
def step(u, w=7.0, z=0.9):
    """łagodna sprężyna: płynny ruch bez drgania"""
    if u <= 0:
        return 0.0
    wd = w * math.sqrt(1 - z * z)
    return 1 - math.exp(-z * w * u) * (math.cos(wd * u) + z * w / wd * math.sin(wd * u))


GESTS = [(5, 1.5, 0.6, 0.006), (-5, -2, -0.3, 0), (3, 1, 0, 0), (2, 0.5, 0.3, 0), (-8, 1.5, -0.8, 0.004), (4, -1, 0.2, 0)]


def keyed(keys, t):
    v = list(keys[0][1])
    for i in range(1, len(keys)):
        k = step(t - keys[i][0])
        for j in range(len(v)):
            v[j] += (keys[i][1][j] - keys[i - 1][1][j]) * k
    return v


# ---------------------------------------------------------------- głos
def voice_track(lines, outdir):
    """Nagrywa kwestie głosem Złotka i podwyższa go na kreskówkowy. Zwraca (wav, spany, silnik) albo None."""
    if os.environ.get("VOICE_ENGINE") == "off":
        return None
    import render
    import voice
    old = (voice.VOICE, voice.PIPER_VOICE)
    voice.VOICE = os.environ.get("ZLOTEK_VOICE") or "Puck"
    voice.PIPER_VOICE = os.environ.get("ZLOTEK_PIPER_VOICE") or "pl_PL-darkman-medium"
    try:
        vt = render._voice_track(lines, outdir)
    finally:
        voice.VOICE, voice.PIPER_VOICE = old
    if not vt:
        return None
    path, spans, engine = vt
    p = float(os.environ.get("ZLOTEK_PITCH") or 1.12)
    if abs(p - 1) > 0.01:
        hi = path.replace(".wav", "_z.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-af",
                        f"asetrate=44100*{p},aresample=44100,atempo={1 / p:.4f}", "-ac", "1", hi], check=True)
        os.replace(hi, path)
    return path, spans, engine


def mouth_levels(path, n_frames):
    """Głośność głosu w każdej klatce -> otwarcie ust 0..3."""
    with wave.open(path) as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
    hop = sr / FPS
    rms = np.array([np.sqrt(np.mean(a[int(i * hop):int((i + 1) * hop)] ** 2)) if int(i * hop) < len(a) else 0.0
                    for i in range(n_frames)])
    ref = np.percentile(rms[rms > 0], 92) if (rms > 0).any() else 1.0
    x = rms / max(ref, 1.0)
    lv = np.digitize(x, [0.12, 0.35, 0.65])
    # bez migotania: każde ustawienie trzyma się co najmniej 2 klatki
    for i in range(1, n_frames - 1):
        if lv[i] != lv[i - 1] and lv[i] != lv[i + 1]:
            lv[i] = lv[i - 1]
    return lv


# ---------------------------------------------------------------- grafika
SW, SH = 860, 640


def wrap(d, text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def fit(d, text, path, size, maxw, max_lines):
    while size > 26:
        f = F(path, size)
        lines = wrap(d, text, f, maxw)
        if len(lines) <= max_lines:
            return f, lines
        size -= 4
    f = F(path, size)
    return f, wrap(d, text, f, maxw)[:max_lines]


def card_hook(text):
    im = Image.new("RGB", (SW, SH), GREEN)
    d = ImageDraw.Draw(im)
    d.text((SW / 2, 80), "ZŁOTA MYŚL", font=F(SANS, 34), fill=GOLD, anchor="mm")
    f, lines = fit(d, text, SERIF, 64, SW - 120, 4)
    lh = int(f.size * 1.25)
    y = 330 - lh * (len(lines) - 1) / 2
    for l in lines:
        d.text((SW / 2, y), l, font=f, fill=CREAM, anchor="mm")
        y += lh
    return im


def card_point(n, text):
    im = Image.new("RGB", (SW, SH), CREAM)
    d = ImageDraw.Draw(im)
    d.ellipse([SW / 2 - 56, 46, SW / 2 + 56, 158], fill=GREEN)
    d.text((SW / 2, 102), str(n), font=F(SERIF, 72), fill=GOLD, anchor="mm")
    f, lines = fit(d, text, SERIF, 58, SW - 120, 4)
    lh = int(f.size * 1.25)
    y = 360 - lh * (len(lines) - 1) / 2
    for l in lines:
        d.text((SW / 2, y), l, font=f, fill=INK, anchor="mm")
        y += lh
    return im


def card_cta(ebook):
    im = Image.new("RGB", (SW, SH), GREEN)
    d = ImageDraw.Draw(im)
    try:
        c = Image.open(os.path.join(ROOT, ebook["cover"])).convert("RGB")
        c.thumbnail((360, 520))
        im.paste(c, (50, (SH - c.height) // 2))
        x0 = 50 + c.width + 40
    except Exception:
        x0 = 60
    f, lines = fit(d, ebook["title"], SERIF, 46, SW - x0 - 40, 4)
    y = 120
    for l in lines:
        d.text((x0, y), l, font=f, fill=CREAM)
        y += int(f.size * 1.25)
    d.text((x0, y + 20), f"Poradnik PDF · {ebook['price']}", font=F(SANS, 32), fill=GOLD)
    d.rounded_rectangle([x0, y + 90, SW - 40, y + 160], 35, fill=GOLD)
    d.text(((x0 + SW - 40) / 2, y + 125), "link w bio", font=F(SANS, 34), fill=INK, anchor="mm")
    return im


def background():
    bg = Image.new("RGBA", (W, H), CREAM + (255,))
    d = ImageDraw.Draw(bg)
    d.rectangle([0, 1640, W, H], fill=(240, 226, 196, 255))
    d.rectangle([0, H - 130, W, H], fill=(29, 43, 37, 255))
    d.text((W / 2, H - 65), "zlotestudio.pl", font=F(SANS, 40), fill=(240, 194, 90), anchor="mm")
    d.text((W / 2, 120), "ZŁOTEK RADZI", font=F(SANS, 40), fill=GOLD_D, anchor="mm")
    return bg


def draw_screen(canvas, img, x, y, k=1.0, prev=None):
    fr = Image.new("RGBA", (SW + 40, SH + 40), (0, 0, 0, 0))
    ImageDraw.Draw(fr).rounded_rectangle([0, 0, SW + 39, SH + 39], 40, fill=INK)
    canvas.alpha_composite(fr, (x - 20, y - 20))
    if prev is not None and k < 1:   # przesunięcie slajdu
        both = Image.new("RGB", (SW, SH))
        e = 1 - (1 - k) ** 3
        both.paste(prev, (int(-SW * e), 0))
        both.paste(img, (int(SW * (1 - e)), 0))
        img = both
    m = Image.new("L", (SW, SH), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, SW - 1, SH - 1], 26, fill=255)
    canvas.paste(img, (x, y), m)


def place(canvas, img, feet, height, lean=0.0, st=0.0, mirror=False):
    if mirror:
        img = ImageOps.mirror(img)
    s = height / img.height
    img = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lay.alpha_composite(img, (int(feet[0] - img.width / 2), int(feet[1] - img.height)))
    px, py = feet
    sy, sx = 1 + st, 1 - 0.8 * st
    r = math.radians(-lean if mirror else lean)
    c, sn = math.cos(r), math.sin(r)
    a_, b_, d_, e_ = c / sx, sn / sx, -sn / sy, c / sy
    lay = lay.transform((W, H), Image.AFFINE, (a_, b_, px - a_ * px - b_ * py, d_, e_, py - d_ * px - e_ * py), Image.BICUBIC)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([px - height * 0.2, py - 22, px + height * 0.2, py + 18], fill=(0, 0, 0, 55))
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    canvas.alpha_composite(lay)


def closeup(ch, t, text):
    bg = Image.new("RGBA", (W, H), (240, 210, 145, 255))
    d = ImageDraw.Draw(bg)
    for i in range(24):
        a0 = i * 15 + t * 4
        p = [(W / 2, 980)] + [(W / 2 + 1600 * math.cos(math.radians(a)), 980 + 1600 * math.sin(math.radians(a))) for a in (a0, a0 + 7.5)]
        d.polygon(p, fill=(246, 225, 170, 255))
    face = ch.crop((330 - BOX[0], 0, 1000 - BOX[0], 1100))
    s = (1450 / face.width) * (1.0 + 0.04 * min(1, t / 1.6))
    face = face.resize((int(face.width * s), int(face.height * s)), Image.LANCZOS)
    bg.alpha_composite(face, ((W - face.width) // 2, 330))
    f, lines = fit(d, text, SANS, 58, W - 200, 4)
    lh = int(f.size * 1.25)
    h = lh * len(lines) + 56
    d.rounded_rectangle([70, 90, W - 70, 90 + h], 36, fill=(255, 255, 255, 245), outline=INK, width=7)
    for i, l in enumerate(lines):
        d.text((W / 2, 90 + 28 + lh / 2 + i * lh), l, font=f, fill=INK, anchor="mm")
    return bg


# ---------------------------------------------------------------- film
def video(ebook, hook, points, outdir, day_index=0):
    import render
    os.makedirs(outdir, exist_ok=True)
    parts = load_parts()
    points = list(points[:3])
    spoken = [hook] + points + [f"Więcej w poradniku {ebook['title']}. Link w bio."]
    vt = voice_track(spoken, outdir)
    if vt:
        voice_path, spans, engine = vt
        print("Złotek – lektor:", engine)
    else:
        print("Złotek bez lektora")
        voice_path, spans, t = None, [], 0.6
        for line in spoken:
            d = max(2.2, min(5.0, len(line) / 14))
            spans.append((t, t + d))
            t += d + 0.45
    dur = round(spans[-1][1] + 1.6, 2)
    n = int(dur * FPS)
    lv = mouth_levels(voice_path, n) if voice_path else None
    rnd = random.Random(day_index)

    starts = [max(0.0, s - 0.3) for s, _ in spans]
    starts[0] = 0.0
    seg_of = lambda t: max(i for i, s in enumerate(starts) if s <= t)
    shots = ["L", "L", "C", "R", "L"]
    cards = [card_hook(hook)] + [card_point(i + 1, p) for i, p in enumerate(points)] + [card_cta(ebook)]
    keys = [(0.0, (0, 0, 0, 0))] + [(starts[i] + 0.05, GESTS[i % len(GESTS)]) for i in range(len(starts))] + [(dur - 1.0, (2, 0, 0, 0))]
    blinks, b = [], 1.2
    while b < dur:
        blinks.append(b)
        b += rnd.uniform(2.4, 4.4)
    talk_rand = [3, 1, 2, 0, 3, 2, 1, 3, 0, 2]
    bg = background()

    out = os.path.join(outdir, "reel.mp4")
    silent = os.path.join(outdir, "reel_v.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high",
                           "-crf", "20", silent], stdin=subprocess.PIPE)
    ch_cache, thumb = None, None
    for fi in range(n):
        t = fi / FPS
        if fi % 2 == 0 or ch_cache is None:      # postać „na dwójkach”
            arm, head, lean, st = keyed(keys, t)
            talking = any(a < t < z for a, z in spans)
            if talking:
                head += 0.6 * math.sin(2 * math.pi * 1.1 * t)
            if lv is not None:
                m = int(lv[fi])
            else:
                m = talk_rand[(fi // 4) % len(talk_rand)] if talking else 0
            e = "c" if any(x <= t < x + 0.13 for x in blinks) else "o"
            ch_cache = (pose(parts[f"m{m}_e{e}"], arm, head), lean, st)
        ch, lean, st = ch_cache
        si = seg_of(t)
        shot = shots[si] if si < len(shots) else "L"
        k = min(1, (t - starts[si]) / 0.3) if si > 0 else 1
        prev = cards[si - 1] if si > 0 and shots[si - 1] != "C" else None
        if shot == "C":
            img = closeup(ch, t - starts[si], points[1] if len(points) > 1 else hook)
        else:
            img = bg.copy()
            if shot == "R":
                draw_screen(img, cards[si], 40, 230, k, prev)
                place(img, ch, (800, 1690), 900, lean, st, mirror=True)
            else:
                draw_screen(img, cards[si], 180, 230, k, prev)
                place(img, ch, (290, 1690), 900, lean, st)
        rgb = img.convert("RGB")
        if thumb is None and t >= min(1.5, spans[0][1]):
            thumb = rgb.copy()
        ff.stdin.write(rgb.tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg (obraz) nie zadziałał")

    music = render._music(day_index)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", silent]
    fade = f"afade=t=out:st={dur - 1.5:.2f}:d=1.5"
    if voice_path and music:
        cmd += ["-i", voice_path, "-stream_loop", "-1", "-i", music, "-filter_complex",
                f"[2:a]volume=0.10,atrim=0:{dur},{fade}[m];[1:a]aformat=channel_layouts=stereo,apad[vo];"
                f"[vo][m]amix=inputs=2:duration=shortest:normalize=0,atrim=0:{dur}[a]", "-map", "0:v", "-map", "[a]"]
    elif voice_path:
        cmd += ["-i", voice_path, "-filter_complex", f"[1:a]aformat=channel_layouts=stereo,apad,atrim=0:{dur}[a]",
                "-map", "0:v", "-map", "[a]"]
    elif music:
        cmd += ["-stream_loop", "-1", "-i", music, "-filter_complex", f"[1:a]volume=0.5,atrim=0:{dur},{fade}[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100", "-map", "0:v", "-map", "1:a"]
    cmd += ["-t", str(dur), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    os.remove(silent)
    if voice_path:
        os.remove(voice_path)
    cover = os.path.join(outdir, "reel_cover.jpg")
    (thumb or rgb).save(cover, quality=90)
    return out, cover


if __name__ == "__main__":
    # próbka: python3 src/zlotek.py <id_poradnika> <katalog>
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(ROOT, "data", "ebooks.json"), encoding="utf-8") as f:
        books = json.load(f)["ebooks"]
    eb = next(b for b in books if b["id"] == (sys.argv[1] if len(sys.argv) > 1 else "oszczedzanie"))
    hook = os.environ.get("ZLOTEK_HOOK") or "Oszczędzanie ma sens tylko przy dużej pensji? Mit!"
    pts = (os.environ.get("ZLOTEK_POINTS") or "Odkładaj od razu po wypłacie, nie to, co zostanie.|"
           "Nawet 50 zł miesięcznie to 600 zł po roku.|Ustaw automatyczny przelew i zapomnij o nim.").split("|")
    print(video(eb, hook, pts, sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "out", "zlotek_probka"), 0))
