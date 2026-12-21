"""Grafiki i wideo z okładki ebooka: post, karuzela, pin i Reels – w wielu wariantach wyglądu."""
import itertools
import math
import os
import random
import subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOLD = os.path.join(ROOT, "assets/fonts/DejaVuSans-Bold.ttf")
REG = os.path.join(ROOT, "assets/fonts/DejaVuSans.ttf")
GOLD = (240, 185, 75)
CREAM = (247, 241, 226)
DARK = (24, 24, 24)

LAYOUTS = ["top", "split", "quote", "bottom"]
SCHEMES = ["cover", "light", "accent", "gradient"]
DECOS = ["none", "dots", "stripes", "circles"]
COVERS = ["straight", "tilt", "stack", "tablet"]
ALL_STYLES = [dict(zip(("layout", "scheme", "deco", "cover"), c)) for c in itertools.product(LAYOUTS, SCHEMES, DECOS, COVERS)]
DEFAULT = {"layout": "top", "scheme": "cover", "deco": "none", "cover": "straight", "seed": 0}


def style_key(st):
    return f"{st['layout']}|{st['scheme']}|{st['deco']}|{st['cover']}"


def pick_style(seed, used):
    """Losuje kombinację wyglądu, której ten ebook jeszcze nie miał (pamięta ostatnie użycia)."""
    rng = random.Random(seed)
    options = ALL_STYLES[:]
    rng.shuffle(options)
    used = set(used)
    for st in options:
        if style_key(st) not in used:
            return dict(st, seed=seed)
    return dict(options[0], seed=seed)


def font(path, size):
    return ImageFont.truetype(path, int(size))


def _shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def palette(cover, scheme="cover"):
    base = Image.open(cover).convert("RGB").getpixel((12, 12))
    dark = sum(base) < 380
    if scheme == "light":
        return CREAM, DARK, (base if dark else (150, 95, 10))
    if scheme == "accent":
        return GOLD, DARK, (_shade(base, 0.8) if dark else DARK)
    if scheme == "gradient":
        b = base if dark else _shade(base, 0.45)
        return b, CREAM, GOLD
    return base, (CREAM if dark else DARK), (GOLD if dark else (150, 95, 10))


def background(size, st, cover):
    W, H = size
    bg, ink, acc = palette(cover, st["scheme"])
    im = Image.new("RGB", size, bg)
    if st["scheme"] == "gradient":
        top, bottom = _shade(bg, 1.35), _shade(bg, 0.55)
        grad = Image.new("RGB", (1, H))
        for y in range(H):
            t = y / H
            grad.putpixel((0, y), tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)))
        im = grad.resize(size)
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = random.Random(st.get("seed", 0))
    col = acc + (38,)
    if st["deco"] == "dots":
        step = int(W * 0.045)
        ox, oy = rng.randint(0, step), rng.randint(0, step)
        for y in range(oy, H, step):
            for x in range(ox, W, step):
                d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=col)
    elif st["deco"] == "stripes":
        gap = int(W * 0.06)
        for x in range(-H, W, gap):
            d.line([(x, H), (x + H, 0)], fill=col, width=int(W * 0.012))
    elif st["deco"] == "circles":
        for _ in range(4):
            r = rng.randint(int(W * 0.15), int(W * 0.45))
            cx, cy = rng.randint(-r // 2, W + r // 2), rng.randint(-r // 2, H + r // 2)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=acc + (28,))
    im = Image.alpha_composite(im.convert("RGBA"), layer)
    return im, ink, acc


def wrap(draw, text, f, width):
    lines, line = [], ""
    for word in text.split():
        test = (line + " " + word).strip()
        if draw.textlength(test, font=f) <= width or not line:
            line = test
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def fit_text(draw, text, path, start, width, max_lines):
    size = start
    while size > 30:
        f = font(path, size)
        lines = wrap(draw, text, f, width)
        if len(lines) <= max_lines and all(draw.textlength(l, font=f) <= width for l in lines):
            return f, lines
        size -= 4
    f = font(path, 30)
    return f, wrap(draw, text, f, width)


def cover_image(cover, box_w, box_h, st):
    """Okładka w wybranym ujęciu, jako RGBA z cieniem."""
    c = Image.open(cover).convert("RGB")
    treat = st["cover"]
    k = 0.86 if treat in ("tilt", "stack") else 1.0
    h = int(box_h * k)
    w = int(c.width * h / c.height)
    if w > box_w * k:
        w = int(box_w * k)
        h = int(c.height * w / c.width)
    c = c.resize((w, h), Image.LANCZOS).convert("RGBA")
    if treat == "tablet":
        pad = int(w * 0.05)
        frame = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        ImageDraw.Draw(frame).rounded_rectangle([0, 0, w + 2 * pad - 1, h + 2 * pad - 1], radius=pad * 2, fill=(28, 28, 30, 255))
        frame.paste(c, (pad, pad))
        c = frame
    if treat == "stack":
        back = Image.new("RGBA", (c.width + 40, c.height + 40), (0, 0, 0, 0))
        b2 = c.copy()
        b2.putalpha(150)
        back.paste(b2.rotate(-6, expand=False), (40, 0), b2.rotate(-6, expand=False))
        back.paste(c, (0, 40), c)
        c = back
    angle = {"tilt": random.Random(st.get("seed", 0)).choice([-7, -5, 5, 7])}.get(treat, 0)
    if angle:
        c = c.rotate(angle, expand=True, resample=Image.BICUBIC)
    m = 40
    out = Image.new("RGBA", (c.width + 2 * m, c.height + 2 * m), (0, 0, 0, 0))
    shadow = Image.new("RGBA", out.size, (0, 0, 0, 0))
    alpha = c.split()[-1].point(lambda a: int(a * 0.55))
    shadow.paste((0, 0, 0, 255), (m + 14, m + 22), alpha)
    out = Image.alpha_composite(out, shadow.filter(ImageFilter.GaussianBlur(18)))
    out.paste(c, (m, m), c)
    limit_w, limit_h = box_w + 2 * m, box_h + 2 * m
    if out.width > limit_w or out.height > limit_h:
        k = min(limit_w / out.width, limit_h / out.height)
        out = out.resize((int(out.width * k), int(out.height * k)), Image.LANCZOS)
    return out


def _text_block(d, lines, f, x, y, ink, anchor="la", lh=1.2):
    for l in lines:
        d.text((x, y), l, font=f, fill=ink, anchor=anchor)
        y += int(f.size * lh)
    return y


def cover_card(ebook, hook, footer, size, path, st=None):
    st = st or DEFAULT
    W, H = size
    im, ink, acc = background(size, st, ebook["cover"])
    d = ImageDraw.Draw(im)
    small = font(REG, W * 0.038)
    lay = st["layout"]
    if lay == "split":
        f, lines = fit_text(d, hook, BOLD, W * 0.068, W * 0.44, 6)
        th = len(lines) * int(f.size * 1.2)
        y = _text_block(d, lines, f, W * 0.52, (H - th) / 2 - H * 0.04, ink)
        d.rectangle([W * 0.52, y + 14, W * 0.52 + 110, y + 22], fill=acc)
        cv = cover_image(ebook["cover"], int(W * 0.46), int(H * 0.62), st)
        im.alpha_composite(cv, (int(W * 0.26 - cv.width / 2), int(H * 0.47 - cv.height / 2)))
        d.text((W / 2, H * 0.935), footer, font=small, fill=acc, anchor="mm")
    elif lay == "quote":
        d.text((W * 0.07, H * 0.03), "\u201d", font=font(BOLD, W * 0.24), fill=acc)
        f, lines = fit_text(d, hook, BOLD, W * 0.086, W * 0.84, 4)
        y = _text_block(d, lines, f, W * 0.08, H * 0.22, ink, lh=1.18)
        cv = cover_image(ebook["cover"], int(W * 0.5), int(H * 0.86 - y - 60), st)
        im.alpha_composite(cv, (int(W * 0.97 - cv.width), int(H * 0.89 - cv.height)))
        d.text((W / 2, H * 0.94), footer, font=small, fill=acc, anchor="mm")
    elif lay == "bottom":
        cv = cover_image(ebook["cover"], int(W * 0.78), int(H * 0.56), st)
        im.alpha_composite(cv, (int(W / 2 - cv.width / 2), int(H * 0.03)))
        band_y = int(H * 0.64)
        band = Image.new("RGBA", (W, H - band_y), (0, 0, 0, 70 if ink == CREAM else 0))
        im.alpha_composite(band, (0, band_y))
        d = ImageDraw.Draw(im)
        f, lines = fit_text(d, hook, BOLD, W * 0.075, W * 0.84, 3)
        _text_block(d, lines, f, W / 2, band_y + H * 0.04, ink, anchor="ma")
        d.text((W / 2, H * 0.94), footer, font=small, fill=acc, anchor="mm")
    else:
        f, lines = fit_text(d, hook, BOLD, W * 0.075, W * 0.82, 3)
        y = _text_block(d, lines, f, W * 0.08, H * 0.06, ink)
        d.rectangle([W * 0.08, y + 12, W * 0.08 + 120, y + 20], fill=acc)
        y += 50
        cv = cover_image(ebook["cover"], int(W * 0.84), int(H * 0.88 - y), st)
        im.alpha_composite(cv, (int(W / 2 - cv.width / 2), int(y - 30)))
        d.text((W / 2, H * 0.94), footer, font=small, fill=acc, anchor="mm")
    im.convert("RGB").save(path)
    return path


def text_slide(ebook, number, total, title, size, path, st=None):
    st = st or DEFAULT
    W, H = size
    im, ink, acc = background(size, st, ebook["cover"])
    d = ImageDraw.Draw(im)
    if st["layout"] in ("split", "quote"):
        d.ellipse([W * 0.08, H * 0.08, W * 0.08 + W * 0.2, H * 0.08 + W * 0.2], fill=acc)
        d.text((W * 0.18, H * 0.08 + W * 0.1), str(number), font=font(BOLD, W * 0.11), fill=(CREAM if acc != GOLD else DARK), anchor="mm")
    else:
        d.text((W * 0.08, H * 0.08), f"{number:02d}", font=font(BOLD, W * 0.16), fill=acc)
    f, lines = fit_text(d, title, BOLD, W * 0.085, W * 0.84, 5)
    _text_block(d, lines, f, W * 0.08, H * 0.36, ink, lh=1.25)
    d.text((W * 0.08, H * 0.9), ebook["title"], font=font(REG, W * 0.032), fill=acc)
    d.text((W * 0.92, H * 0.9), f"{number + 1}/{total}", font=font(REG, W * 0.032), fill=ink, anchor="ra")
    im.convert("RGB").save(path)
    return path


def caption_png(text, W, path, color_bg, color_fg):
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    f, lines = fit_text(probe, text, BOLD, 50, W * 0.8, 2)
    lh = int(f.size * 1.25)
    h = lh * len(lines) + 48
    w = int(max(probe.textlength(l, font=f) for l in lines)) + 64
    im = Image.new("RGBA", (w, h), color_bg + (255,))
    d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        d.text((w / 2, 24 + i * lh + lh / 2), l, font=f, fill=color_fg, anchor="mm")
    im.save(path)
    return path


def _music(day_index):
    folder = os.path.join(ROOT, "assets/music")
    tracks = sorted(f for f in os.listdir(folder) if f.lower().endswith((".mp3", ".wav", ".m4a"))) if os.path.isdir(folder) else []
    return os.path.join(folder, tracks[day_index % len(tracks)]) if tracks else None


def _voice_track(lines, outdir, gap=0.45, lead=0.6):
    """Nagrywa każdą linię osobno i skleja z przerwami. Zwraca (plik, [(start, koniec)], silnik) albo None."""
    import wave
    import numpy as np
    import voice
    clips, engine = [], None
    for i, line in enumerate(lines):
        path = os.path.join(outdir, f"v{i}.wav")
        engine = voice.speak(line, path)
        if not engine:
            for c in clips:
                os.remove(c)
            return None
        clips.append(path)
    sr = 44100
    parts, spans, t = [np.zeros(int(sr * lead), dtype=np.int16)], [], lead
    for c in clips:
        with wave.open(c) as w:
            a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        spans.append((t, t + len(a) / sr))
        t += len(a) / sr + gap
        parts += [a, np.zeros(int(sr * gap), dtype=np.int16)]
        os.remove(c)
    out = os.path.join(outdir, "voice.wav")
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.concatenate(parts).tobytes())
    return out, spans, engine


LAST_ZLOTEK = False  # czy ostatni Reel zrobił Złotek (wtedy podpis dostaje #grafikaAI)


def reel(ebook, hook, points, outdir, day_index=0, st=None):
    global LAST_ZLOTEK
    LAST_ZLOTEK = False
    try:
        import zlotek
        if zlotek.enabled():
            res = zlotek.video(ebook, hook, points, outdir, day_index)
            LAST_ZLOTEK = True
            return res
    except Exception as e:
        print(f"Złotek nie wyszedł ({str(e)[:200]}) – zwykły Reel")
    return _reel_classic(ebook, hook, points, outdir, day_index, st)


def _reel_classic(ebook, hook, points, outdir, day_index=0, st=None):
    W, H = 1080, 1920
    st = dict(st or DEFAULT)
    st["layout"] = {"split": "top", "quote": "bottom"}.get(st["layout"], st["layout"])
    bg_path = cover_card(ebook, hook, "Link w bio", (W, H), os.path.join(outdir, "reel_bg.png"), st)
    bg, ink, acc = palette(ebook["cover"], (st or DEFAULT)["scheme"])
    if (st or DEFAULT)["scheme"] == "accent":
        acc, bg = DARK, GOLD
    cta_text = f"Poradnik PDF · {ebook['price']} · link w bio"
    caps = [caption_png(p, W, os.path.join(outdir, f"cap{i}.png"), acc, bg) for i, p in enumerate(points[:3])]
    caps.append(caption_png(cta_text, W, os.path.join(outdir, "cap_cta.png"), CREAM, (20, 20, 20)))

    spoken = [hook] + list(points[:3]) + [f"Więcej w poradniku {ebook['title']}. Link w bio."]
    vt = None if os.environ.get("VOICE_ENGINE") == "off" else _voice_track(spoken, outdir)
    if vt:
        voice_path, spans, engine = vt
        print("Lektor:", engine)
        windows = [(spans[i + 1][0] - 0.1, spans[i + 1][1] + 0.35) for i in range(len(caps))]
        dur = round(spans[-1][1] + 1.6, 2)
        windows[-1] = (windows[-1][0], dur)
    else:
        print("Reels bez lektora")
        voice_path = None
        windows = [(2 + i * 3, 2 + i * 3 + 2.8) for i in range(len(caps))]
        dur = 3 + 3 * len(caps)
        windows[-1] = (windows[-1][0], dur)

    inputs = ["-loop", "1", "-i", bg_path]
    for c in caps:
        inputs += ["-i", c]
    n = len(caps)
    music = _music(day_index)
    a_idx = n + 1
    if voice_path:
        inputs += ["-i", voice_path]
    if music:
        inputs += ["-stream_loop", "-1", "-i", music]
    if not voice_path and not music:
        inputs += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]

    chain = f"[0:v]zoompan=z='min(zoom+0.0004,1.05)':d={int(dur * 30)}:s={W}x{H}:fps=30[v0]"
    last = "v0"
    for i, (a, b) in enumerate(windows):
        chain += f";[{last}][{i + 1}:v]overlay=x=(W-w)/2:y=H*0.80:enable='between(t,{a:.2f},{b:.2f})'[v{i + 1}]"
        last = f"v{i + 1}"
    fade = f"afade=t=out:st={dur - 1.5:.2f}:d=1.5"
    if voice_path and music:
        chain += (f";[{a_idx + 1}:a]volume=0.12,atrim=0:{dur},{fade}[m]"
                  f";[{a_idx}:a]aformat=channel_layouts=stereo,apad[vo]"
                  f";[vo][m]amix=inputs=2:duration=shortest:normalize=0,atrim=0:{dur}[a]")
    elif voice_path:
        chain += f";[{a_idx}:a]aformat=channel_layouts=stereo,apad,atrim=0:{dur}[a]"
    elif music:
        chain += f";[{a_idx}:a]volume=0.5,atrim=0:{dur},{fade}[a]"
    else:
        chain += f";[{a_idx}:a]atrim=0:{dur}[a]"

    out = os.path.join(outdir, "reel.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", chain, "-map", f"[{last}]", "-map", "[a]",
           "-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", "30",
           "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    for p in caps + [bg_path] + ([voice_path] if voice_path else []):
        os.remove(p)
    thumb = cover_card(ebook, hook, "Link w bio", (W, H), os.path.join(outdir, "reel_cover.jpg"), st)
    return out, thumb


def _zlotek_still(ebook, headline, bubble, path, tool, day_index):
    """Złotek na obrazku posta (gdy studio włączone); przy błędzie None – zostaje zwykła grafika."""
    global LAST_ZLOTEK
    try:
        import zlotek
        if not zlotek.enabled():
            return None
        out = zlotek.still(ebook, headline, bubble, path, tool, seed=day_index)
        LAST_ZLOTEK = True
        return out
    except Exception as e:
        print(f"Złotek na obrazku nie wyszedł ({str(e)[:200]}) – zwykła grafika")
        return None


def render(ebook, fmt, text, outdir, day_index=0, st=None):
    global LAST_ZLOTEK
    LAST_ZLOTEK = False
    st = st or DEFAULT
    os.makedirs(outdir, exist_ok=True)
    files = {}
    tool = text.get("_tool")
    if fmt == "carousel":
        n = 5
        files["images"] = [cover_card(ebook, text["hook"], "Przesuń →", (1080, 1350), os.path.join(outdir, "slide1.jpg"), st)]
        for i, p in enumerate(text["points"], start=1):
            files["images"].append(text_slide(ebook, i, n, p, (1080, 1350), os.path.join(outdir, f"slide{i + 1}.jpg"), st))
        end_st = dict(st, layout="bottom" if st["layout"] != "bottom" else "top")
        try:
            import zlotek
            zs = zlotek.style()
        except Exception:
            zs = {"still_tool": "Policz to za darmo na mojej stronie!", "still_end": "Więcej w poradniku!", "still": ["Zapisz, żeby nie zgubić!"]}
        end = _zlotek_still(ebook, "Zapisz ten post!", zs["still_tool"] if tool else zs["still_end"],
                            os.path.join(outdir, "slide5.jpg"), tool, day_index)
        files["images"].append(end or cover_card(ebook, "Więcej w poradniku", f"{ebook['price']} · link w bio", (1080, 1350), os.path.join(outdir, "slide5.jpg"), end_st))
    elif fmt == "reel":
        files["video"], files["thumb"] = reel(ebook, text["hook"], text["points"], outdir, day_index, st)
    else:
        footer = f"Poradnik PDF · {ebook['price']} · link w bio"
        try:
            import zlotek
            zs = zlotek.style()
        except Exception:
            zs = {"still_tool": "Policz to za darmo na mojej stronie!", "still": ["Zapisz, żeby nie zgubić!"]}
        lines = zs["still"]
        img = _zlotek_still(ebook, text["hook"], zs["still_tool"] if tool else lines[day_index % len(lines)],
                            os.path.join(outdir, "post.jpg"), tool, day_index) if fmt == "post" else None
        files["images"] = [img or cover_card(ebook, text["hook"], footer, (1080, 1350), os.path.join(outdir, "post.jpg"), st)]
    pin_st = dict(st, layout={"top": "bottom", "bottom": "top", "split": "quote", "quote": "split"}[st["layout"]])
    files["pin"] = cover_card(ebook, text.get("pin_title") or text["hook"], f"Poradnik PDF · {ebook['price']}", (1000, 1500), os.path.join(outdir, "pin.jpg"), pin_st)
    return files
