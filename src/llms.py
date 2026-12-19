"""docs/llms.txt – krótka „wizytówka” strony dla wyszukiwarek i asystentów AI (ChatGPT, Perplexity, Gemini, Claude).

Format: https://llmstxt.org – Markdown z opisem strony i najważniejszymi linkami.
Odświeżany przy każdym uruchomieniu bloga (python src/main.py blog), więc zawiera nowe artykuły.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
MAX_ARTICLES = 60


def text(brand, posts):
    import inside
    import narzedzia
    import seo
    books = {e["id"]: e for e in brand["ebooks"]}
    out = [
        "# Złote Studio",
        "",
        "> Polskie praktyczne poradniki PDF (oszczędzanie, budżet domowy, CV i praca, skuteczna nauka, bieganie od zera, "
        "rekrutacja na stewardessę, spokojna głowa) oraz darmowe narzędzia do oszczędzania działające w przeglądarce.",
        "",
        "Treści są edukacyjne. Narzędzia są darmowe, bez logowania; obliczenia odbywają się w przeglądarce użytkownika i nie są nigdzie wysyłane. "
        "Strona nie poleca konkretnych banków ani produktów finansowych.",
        "",
        "## Darmowe narzędzia",
        "",
    ]
    for slug, t in narzedzia.TOOLS.items():
        out.append(f"- [{t['name']}]({SITE}/narzedzia/{slug}/): {t['desc']}")
    out += ["", "## Poradniki PDF", ""]
    for e in brand["ebooks"]:
        out.append(f"- [{e['title']}]({inside.url(e)}) ({e['price']}): dla kogo – {e['audience']}. W środku: {e['contents']}")
    try:
        import pakiet
        out += pakiet.llms_lines()
    except Exception as e:  # llms.txt nie może zatrzymać bloga
        print("llms.txt – pakiet:", e)
    out += ["", "## Tematy", ""]
    for eid, t in seo.TOPICS.items():
        if eid in books:
            out.append(f"- [{t['name']}]({SITE}/{t['slug']}/)")
    arts = [p for p in reversed(posts) if p.get("slug")][:MAX_ARTICLES]
    if arts:
        out += ["", "## Artykuły", ""]
        for p in arts:
            out.append(f"- [{p['title']}]({SITE}/blog/{p['slug']}/): {p.get('description', '')}")
    out += ["", "## Optional", "",
            f"- [Wszystkie artykuły]({SITE}/blog/)",
            f"- [Darmowe checklisty PDF]({SITE}/checklisty/)",
            f"- [Mapa strony]({SITE}/sitemap.xml)", ""]
    return "\n".join(out)


def build(brand, posts):
    body = text(brand, posts)
    path = os.path.join(DOCS, "llms.txt")
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if body != old:
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
    print(f"llms.txt: {body.count(chr(10) + '- ')} linków")
    return path


if __name__ == "__main__":
    import json
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    brand = json.load(open(os.path.join(ROOT, "data", "ebooks.json"), encoding="utf-8"))
    posts = json.load(open(os.path.join(ROOT, "data", "blog.json"), encoding="utf-8"))
    build(brand, posts)
