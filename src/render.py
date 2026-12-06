"""Grafiki i wideo z okładki ebooka: post, karuzela, pin i Reels."""
import os
import subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOLD = os.path.join(ROOT, "assets/fonts/DejaVuSans-Bold.ttf")
REG = os.path.join(ROOT, "assets/fonts/DejaVuSans.ttf")
GOLD = (240, 185, 75)
CREAM = (247, 241, 226)


def font(path, size):
    return ImageFont.truetype(path, int(size))


def palette(cover):
    im = Image.open(cover).convert("RGB")
    bg = im.getpixel((12, 12))
    dark = sum(bg) < 380
    return bg, (CREAM if dark else (25, 25, 25)), (GOLD if dark else (150, 95, 10))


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


def paste_cover(im, cover, box_h, y, max_w=None):
    c = Image.open(cover).convert("RGB")
    h = box_h
    w = int(c.width * h / c.height)
    if max_w and w > max_w:
        w = max_w
        h = int(c.height * w / c.width)
    c = c.resize((w, h), Image.LANCZOS)
    x = (im.width - w) // 2
    sh = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([40, 40, w + 40, h + 40], fill=(0, 0, 0, 150))
    sh = sh.filter(ImageFilter.GaussianBlur(20))
    im.paste(sh, (x - 25, y - 15), sh)
    im.paste(c, (x, y))
    return y + h


def cover_card(ebook, hook, footer, size, path):
    W, H = size
    bg, ink, acc = palette(ebook["cover"])
    im = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(im)
    f, lines = fit_text(d, hook, BOLD, W * 0.075, W * 0.82, 3)
    y = int(H * 0.06)
    for l in lines:
        d.text((W * 0.08, y), l, font=f, fill=ink)
        y += int(f.size * 1.2)
    d.rectangle([W * 0.08, y + 12, W * 0.08 + 120, y + 20], fill=acc)
    y += 60
    paste_cover(im, ebook["cover"], int(H - y - H * 0.13), y, max_w=int(W * 0.8))
    d.text((W / 2, H * 0.935), footer, font=font(REG, W * 0.04), fill=acc, anchor="mm")
    im.save(path)
    return path


def text_slide(ebook, number, total, title, size, path):
    W, H = size
    bg, ink, acc = palette(ebook["cover"])
    im = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(im)
    d.text((W * 0.08, H * 0.08), f"{number:02d}", font=font(BOLD, W * 0.16), fill=acc)
    f, lines = fit_text(d, title, BOLD, W * 0.085, W * 0.84, 5)
    y = H * 0.34
    for l in lines:
        d.text((W * 0.08, y), l, font=f, fill=ink)
        y += f.size * 1.25
    d.text((W * 0.08, H * 0.9), ebook["title"], font=font(REG, W * 0.032), fill=acc)
    d.text((W * 0.92, H * 0.9), f"{number + 1}/{total}", font=font(REG, W * 0.032), fill=ink, anchor="ra")
    im.save(path)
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


def reel(ebook, hook, points, outdir, day_index=0):
    W, H = 1080, 1920
    bg_path = cover_card(ebook, hook, "Link w bio", (W, H), os.path.join(outdir, "reel_bg.png"))
    bg, ink, acc = palette(ebook["cover"])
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
    thumb = cover_card(ebook, hook, "Link w bio", (W, H), os.path.join(outdir, "reel_cover.jpg"))
    return out, thumb


def render(ebook, fmt, text, outdir, day_index=0):
    os.makedirs(outdir, exist_ok=True)
    files = {}
    if fmt == "carousel":
        n = 5
        files["images"] = [cover_card(ebook, text["hook"], "Przesuń →", (1080, 1350), os.path.join(outdir, "slide1.jpg"))]
        for i, p in enumerate(text["points"], start=1):
            files["images"].append(text_slide(ebook, i, n, p, (1080, 1350), os.path.join(outdir, f"slide{i + 1}.jpg")))
        files["images"].append(cover_card(ebook, "Więcej w poradniku", f"{ebook['price']} · link w bio", (1080, 1350), os.path.join(outdir, "slide5.jpg")))
    elif fmt == "reel":
        files["video"], files["thumb"] = reel(ebook, text["hook"], text["points"], outdir, day_index)
    else:
        footer = f"Poradnik PDF · {ebook['price']} · link w bio"
        files["images"] = [cover_card(ebook, text["hook"], footer, (1080, 1350), os.path.join(outdir, "post.jpg"))]
    files["pin"] = cover_card(ebook, text["hook"], f"Poradnik PDF · {ebook['price']}", (1000, 1500), os.path.join(outdir, "pin.jpg"))
    return files
