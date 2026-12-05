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


def reel(ebook, hook, points, outdir):
    W, H = 1080, 1920
    bg_path = cover_card(ebook, hook, "Link w bio", (W, H), os.path.join(outdir, "reel_bg.png"))
    bg, ink, acc = palette(ebook["cover"])
    caps = [caption_png(p, W, os.path.join(outdir, f"cap{i}.png"), acc, bg) for i, p in enumerate(points[:3])]
    cta = caption_png(f"Poradnik PDF · {ebook['price']} · link w bio", W, os.path.join(outdir, "cap_cta.png"), CREAM, (20, 20, 20))
    caps.append(cta)
    dur = 3 + 3 * len(caps)
    inputs = ["-loop", "1", "-i", bg_path]
    for c in caps:
        inputs += ["-i", c]
    inputs += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    chain = f"[0:v]zoompan=z='min(zoom+0.0004,1.05)':d={dur * 30}:s={W}x{H}:fps=30[v0]"
    last = "v0"
    for i in range(len(caps)):
        start, end = 2 + i * 3, 2 + i * 3 + 2.8
        if i == len(caps) - 1:
            end = dur
        chain += f";[{last}][{i + 1}:v]overlay=x=(W-w)/2:y=H*0.80:enable='between(t,{start},{end})'[v{i + 1}]"
        last = f"v{i + 1}"
    out = os.path.join(outdir, "reel.mp4")
    audio_idx = len(caps) + 1
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", chain, "-map", f"[{last}]", "-map", f"{audio_idx}:a",
           "-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", "30",
           "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    for p in caps + [bg_path]:
        os.remove(p)
    thumb = cover_card(ebook, hook, "Link w bio", (W, H), os.path.join(outdir, "reel_cover.jpg"))
    return out, thumb


def render(ebook, fmt, text, outdir):
    os.makedirs(outdir, exist_ok=True)
    files = {}
    if fmt == "carousel":
        n = 5
        files["images"] = [cover_card(ebook, text["hook"], "Przesuń →", (1080, 1350), os.path.join(outdir, "slide1.jpg"))]
        for i, p in enumerate(text["points"], start=1):
            files["images"].append(text_slide(ebook, i, n, p, (1080, 1350), os.path.join(outdir, f"slide{i + 1}.jpg")))
        files["images"].append(cover_card(ebook, "Więcej w poradniku", f"{ebook['price']} · link w bio", (1080, 1350), os.path.join(outdir, "slide5.jpg")))
    elif fmt == "reel":
        files["video"], files["thumb"] = reel(ebook, text["hook"], text["points"], outdir)
    else:
        footer = f"Poradnik PDF · {ebook['price']} · link w bio"
        files["images"] = [cover_card(ebook, text["hook"], footer, (1080, 1350), os.path.join(outdir, "post.jpg"))]
    files["pin"] = cover_card(ebook, text["hook"], f"Poradnik PDF · {ebook['price']}", (1000, 1500), os.path.join(outdir, "pin.jpg"))
    return files
