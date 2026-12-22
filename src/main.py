"""Złote Studio – automat.

python src/main.py generate   -> tworzy dzisiejszy post w docs/media/<data>/ i podgląd docs/index.html
python src/main.py publish    -> publikuje dzisiejszy post na Instagramie i Facebooku
python src/main.py blog       -> artykuł pod Google (pon., śr., pt.), sitemap, piny z artykułów
python src/main.py learn      -> statystyki, plan na 7 dni i raport docs/raport/
python src/main.py lead       -> grafiki posta/pina z darmową checklistą (śr., nd.)
python src/main.py replies    -> niedzielny post z checklistą (od 18:00) + linki w wiadomościach dla komentujących
python src/main.py uprawnienia -> jakie uprawnienia ma token Meta
python src/main.py gsc        -> bot „Google podpowiada” (wtorki): rozbudowa artykułów z 2. strony Google
python src/main.py biuro      -> biuro słów kluczowych: zwiadowca, analityk, strateg, księgowy
python src/main.py magnes     -> magnes ruchu: codziennie świeże piny do darmowych checklist, kalkulatorów i artykułów
python src/main.py wydawca    -> wydawca: co 2 tygodnie propozycja nowego poradnika (research, cena, gotowy PDF)
"""
import datetime as dt
import html
import json
import os
import shutil
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import content  # noqa: E402
import blog  # noqa: E402
import learn  # noqa: E402
import makieta  # noqa: E402
import narzedzia  # noqa: E402
import pages  # noqa: E402
import publish  # noqa: E402
import render  # noqa: E402
import social  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
STATE = os.path.join(ROOT, "data/state.json")
# poniedziałek ... niedziela
WEEK = ["carousel", "reel", "post", "reel", "offer", "carousel", "reel"]
KEEP_DAYS = 21


def today():
    from zoneinfo import ZoneInfo
    return dt.datetime.now(ZoneInfo("Europe/Warsaw")).date()


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def utm(url, source, campaign):
    return f"{url}?utm_source={source}&utm_medium=social&utm_campaign={campaign}"


def site_link(ebook):
    """Link do poradnika na naszej stronie (zlotestudio.pl): strona „Zajrzyj do środka”, a gdy jej nie ma –
    strona tematu albo poradnik na stronie głównej. Tam jest przycisk do sklepu."""
    import inside
    base = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
    if os.path.exists(os.path.join(DOCS, "poradnik", inside.slug(ebook), "index.html")):
        return f"{base}/poradnik/{inside.slug(ebook)}/"
    try:
        import seo
        t = seo.TOPICS.get(ebook["id"])
        if t and os.path.exists(os.path.join(DOCS, t["slug"], "index.html")):
            return f"{base}/{t['slug']}/"
    except Exception:
        pass
    return f"{base}/"


def generate(day):
    brand = load(os.path.join(ROOT, "data/ebooks.json"), None)
    existing = load(os.path.join(DOCS, f"media/{day.isoformat()}/meta.json"), {})
    retry = (existing.get("source") == "zapas" and not existing.get("published")
             and dt.datetime.now(learn.TZ) < learn.planned_time(day) - dt.timedelta(minutes=15))
    if retry:
        print("Dzisiejszy post ma tekst zapasowy – próbuję jeszcze raz napisać go przez AI")
    if existing and not retry and not os.environ.get("FORCE") and not os.environ.get("FORMAT"):
        # dzisiejszy post już jest (przygotowany wcześniej albo opublikowany) – nie podmieniamy go, tylko odświeżamy strony i kanały
        base = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
        pages.feeds(base, brand)
        build_index()
        print("Dzisiejszy post jest już gotowy – bez zmian")
        return
    state = load(STATE, {"tip_index": {}, "history": []})
    planned = learn.for_day(day) or {}
    by_id = {e["id"]: e for e in brand["ebooks"]}
    ebook = by_id.get(planned.get("ebook")) or brand["ebooks"][day.toordinal() % len(brand["ebooks"])]
    fmt = os.environ.get("FORMAT") or planned.get("format") or WEEK[day.weekday()]
    eid = ebook["id"]
    import recykling
    orig = recykling.source(load(os.path.join(ROOT, "data", "posts.json"), []), planned["recykling"]) if planned.get("recykling") else None
    if orig and orig.get("points"):
        tip = {"hook": orig["hook"], "points": orig["points"], "insight": "To jeden z naszych najlepszych tematów."}
        print(f"Recykling hitu z {orig['date']}: „{orig['hook']}” → {fmt}")
    else:
        orig = None
        i = state["tip_index"].get(eid, 0)
        tip = ebook["tips"][i % len(ebook["tips"])]
        state["tip_index"][eid] = i + 1

    # kolejny fragment ebooka (jeśli jest klucz) + lista tematów, których nie powtarzamy
    chunks = None if orig else content.book_chunks(eid)  # recykling: fakty z oryginalnego posta
    fragment = None
    if chunks:
        ci = state.setdefault("chunk_index", {}).get(eid, 0)
        fragment = chunks[ci % len(chunks)]
        state["chunk_index"][eid] = ci + 1
    hooks = state.setdefault("hooks", {}).setdefault(eid, [])
    import biuro
    try:
        sig = biuro.signals()
    except Exception as e:  # biuro nie może zatrzymać posta
        print("Biuro:", e)
        sig = {}
    extra = recykling.extra_prompt(orig, fmt) if orig else None
    z_series = None
    if fmt == "reel":   # Studio Złotka: Reel jako odcinek serii (mit czy prawda, triki, zgadnij, błąd)
        try:
            import zlotek
            if zlotek.enabled():
                z_series = zlotek.series_for(day.toordinal())
                extra = ((extra + "\n") if extra else "") + zlotek.series_prompt(z_series)
        except Exception as e:
            print("Złotek (seria):", e)
    text = content.make(brand, ebook, tip, fmt, fragment, hooks, planned.get("moment"), examples=learn.examples(),
                        extra=extra, keywords=biuro.post_prompt(eid, sig))
    kw_used = biuro.used_phrase(eid, text["pin_title"] + " " + text["pin_description"][:200] + " " + text["caption"][:300], sig)
    if kw_used:
        print(f"Biuro słów kluczowych: post używa hasła „{kw_used}”")
        biuro.record_use("post", kw_used, eid, day)
    hooks.append(text["hook"])
    line = narzedzia.caption_line(eid, day)
    if line:  # zdanie o darmowym narzędziu przed hashtagami
        cap = text["full_caption"]
        cut = cap.rfind("\n\n#")
        text["full_caption"] = (cap[:cut] + line + cap[cut:]) if cut > 0 else cap + line
    try:
        import pakiet  # zdanie o pakiecie „Domowe finanse” (posty z tematów pakietu)
        pline = pakiet.caption_line(eid, day, fmt)
        plink = pakiet.post_link(eid, day, fmt)
    except Exception as e:  # pakiet nie może zatrzymać posta
        print("Pakiet:", e)
        pline, plink = "", None
    if pline:
        cap = text["full_caption"]
        cut = cap.rfind("\n\n#")
        text["full_caption"] = (cap[:cut] + pline + cap[cut:]) if cut > 0 else cap + pline
    state["hooks"][eid] = hooks[-80:]

    # wygląd: kombinacja, której ten ebook jeszcze nie miał
    used = state.setdefault("styles", {}).setdefault(eid, [])
    st = render.pick_style(day.toordinal() * 7 + len(used), used)
    used.append(render.style_key(st))
    state["styles"][eid] = used[-200:]

    rel = f"media/{day.isoformat()}"
    out = os.path.join(DOCS, rel)
    zinfo = None   # Studio Złotka: co zrobił (do zakładki w raporcie)
    previous = load(os.path.join(out, "meta.json"), {}).get("published", {})
    if os.path.exists(out):
        shutil.rmtree(out)
    files = None
    if fmt == "offer":
        # raz w tygodniu: poradnik na tablecie i telefonie (zdjęcie AI, a gdy go brak – scena rysowana)
        try:
            files, used_ai = makieta.build(ebook, text, out, day.toordinal())
            st = dict(st, layout="makieta-ai" if used_ai else "makieta")
            if used_ai:
                text["full_caption"] = makieta.ai_tag(text["full_caption"])
        except Exception as e:
            print(f"Makieta nie wyszła ({str(e)[:200]}) – zwykła grafika")
            files = None
    if not files:
        slug = narzedzia.tool_pick(eid, day)   # Złotek poleca to samo darmowe narzędzie, o którym jest zdanie w opisie
        rtext = dict(text, _tool=narzedzia.tool_info(slug) if slug else None)
        if z_series:
            import zlotek
            zlotek.NEXT.update(series=z_series, caption=text["caption"], tool=rtext["_tool"])
        files = render.render(ebook, fmt, rtext, out, day.toordinal(), st)
        if render.LAST_ZLOTEK:   # maskotka z AI – krótkie oznaczenie hashtagiem
            cap = text["full_caption"]
            zinfo = {"tool": (rtext["_tool"] or {}).get("name")}
            if fmt == "reel":
                import zlotek
                ls = zlotek.LAST_SCRIPT
                zinfo.update(series=ls.get("series"), label=ls.get("label"), question=ls.get("question"),
                             rhyme=ls.get("rhyme"), spoken=ls.get("spoken"))
                q = zlotek.LAST_SCRIPT.get("question")
                cut = cap.rfind("\n\n#")
                if q and q not in cap:   # to samo pytanie, które Złotek zadaje w filmie – zachęta do komentarzy
                    cap = (cap[:cut] + f"\n\n{q} 👇" + cap[cut:]) if cut > 0 else cap + f"\n\n{q} 👇"
            cut = cap.rfind("\n\n#")   # podpis maskotki – ten sam charakter w opisie co w filmie
            try:
                import zlotek
                sign = "\n\n" + zlotek.style()["sign"]
            except Exception:
                sign = "\n\n— Złotek 🪙"
            cap = (cap[:cut] + sign + cap[cut:]) if cut > 0 else cap + sign
            text["full_caption"] = makieta.ai_tag(cap)

    def r(p):
        return f"{rel}/{os.path.basename(p)}"

    meta = {
        "date": day.isoformat(), "format": fmt, "ebook": ebook["id"], "title": ebook["title"], "style": render.style_key(st),
        "hook": text["hook"], "caption": text["full_caption"], "source": text.get("source", "ai"),
        "points": text.get("points"), "review": text.get("review"), "biuro": kw_used, "recykling": orig["date"] if orig else None, "pin_title": text["pin_title"], "pin_description": text["pin_description"],
        "pin_link": utm(plink or site_link(ebook), "pinterest", ebook["id"]),
        "fb_link": utm(plink or site_link(ebook), "facebook", ebook["id"]),
        "shop_link": utm(ebook["url"], "strona", ebook["id"]),
        "files": {k: ([r(x) for x in v] if isinstance(v, list) else r(v)) for k, v in files.items()},
        "published": previous,  # już opublikowane dziś -> nie publikuj drugi raz
        "zlotek": zinfo,
    }
    save(os.path.join(out, "meta.json"), meta)
    base = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
    meta["page_url"] = pages.post_page(meta, base, ebook)
    save(os.path.join(out, "meta.json"), meta)
    pages.feeds(base, brand)
    state["history"] = (state["history"] + [{"date": meta["date"], "format": fmt, "ebook": eid, "hook": text["hook"], "style": meta["style"]}])[-120:]
    save(STATE, state)
    prune(day)
    build_index()
    print(f"Gotowe: {meta['date']} · {fmt} · {ebook['title']} · „{text['hook']}”")


def prune(day):
    base = os.path.join(DOCS, "media")
    for name in sorted(os.listdir(base)) if os.path.exists(base) else []:
        try:
            if (day - dt.date.fromisoformat(name)).days > KEEP_DAYS:
                shutil.rmtree(os.path.join(base, name))
        except ValueError:
            pass


def build_index():
    base = os.path.join(DOCS, "media")
    cards = []
    for name in sorted(os.listdir(base), reverse=True):
        m = load(os.path.join(base, name, "meta.json"), None)
        if not m:
            continue
        f = m["files"]
        media = "".join(f'<img src="{x}" loading="lazy">' for x in f.get("images", []))
        if "video" in f:
            media = f'<video src="{f["video"]}" controls playsinline preload="none" poster="{f["thumb"]}"></video>'
        media += f'<img src="{f["pin"]}" loading="lazy" class="pin">'
        status = "✅ opublikowano" if m.get("published") else "📝 szkic"
        cards.append(f'<section><h2>{m["date"]} · {m["format"]} · {html.escape(m["title"])} <small>{status}</small></h2>'
                     f'<div class="media">{media}</div><pre>{html.escape(m["caption"])}</pre></section>')
    page = f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Złote Studio – podgląd postów</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1100px;margin:auto;padding:16px;background:#f6f3ec;color:#1d1d1d}}
section{{background:#fff;border-radius:12px;padding:16px;margin:16px 0}}h2{{font-size:17px}}small{{color:#666;font-weight:400}}
.media{{display:flex;gap:8px;overflow-x:auto}}.media img,.media video{{height:340px;border-radius:8px}}
pre{{white-space:pre-wrap;font-family:inherit;font-size:14px;background:#faf8f3;padding:12px;border-radius:8px}}</style></head>
<body><h1>Złote Studio – podgląd postów</h1><p><a href="../raport/">📊 Raport i plan na 7 dni</a> · <a href="../blog/">📝 Artykuły</a></p>{''.join(cards)}</body></html>"""
    os.makedirs(os.path.join(DOCS, "podglad"), exist_ok=True)
    with open(os.path.join(DOCS, "podglad", "index.html"), "w", encoding="utf-8") as fh:
        fh.write(page)
    open(os.path.join(DOCS, ".nojekyll"), "w").close()


def wait_online(url):
    for _ in range(30):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20) as r:
                if r.status == 200:
                    return
        except Exception:
            pass
        time.sleep(10)
    raise RuntimeError(f"Plik nie jest dostępny publicznie: {url}")


def do_publish(day):
    path = os.path.join(DOCS, f"media/{day.isoformat()}/meta.json")
    m = load(path, None)
    if not m:
        sys.exit("Brak dzisiejszego posta – najpierw generate")
    base = os.environ["PAGES_URL"].rstrip("/")
    urls = {k: ([f"{base}/{x}" for x in v] if isinstance(v, list) else f"{base}/{v}") for k, v in m["files"].items()}
    for u in [urls["pin"]] + urls.get("images", []) + [urls.get("video")]:
        if u:
            wait_online(u)
    errors = []
    if (os.environ.get("META_TOKEN") or os.environ.get("IG_ACCESS_TOKEN")) and not m["published"].get("instagram"):
        try:
            m["published"]["instagram"] = publish.instagram("reel" if m["format"] == "reel" else ("carousel" if m["format"] == "carousel" else "post"), urls, m["caption"])
        except Exception as e:
            errors.append(f"Instagram: {e}")
    if (os.environ.get("META_TOKEN") or os.environ.get("FB_PAGE_TOKEN")) and os.environ.get("FB_PAGE_ID") and not m["published"].get("facebook"):
        try:
            fb_caption = m["caption"].replace("link w bio", "link poniżej") + "\n\n👉 " + m.get("fb_link", "")
            m["published"]["facebook"] = publish.facebook(m["format"] if m["format"] in ("reel", "carousel") else "post", urls, fb_caption)
        except Exception as e:
            errors.append(f"Facebook: {e}")
    if not m["published"].get("pinterest"):
        try:
            pid = publish.pinterest(m["ebook"], urls["pin"], m["pin_title"], m["pin_description"], m["pin_link"])
            if pid:
                m["published"]["pinterest"] = pid
        except Exception as e:
            errors.append(f"Pinterest: {e}")
    # dzisiejszy artykuł z bloga -> wpis z linkiem na Facebooku
    arts = load(blog.STORE, [])
    art = next((a for a in arts if a["date"] == day.isoformat()), None)
    if art and not art.get("fb") and os.environ.get("FB_PAGE_ID") and (os.environ.get("META_TOKEN") or os.environ.get("FB_PAGE_TOKEN")):
        try:
            link = f"{base}/blog/{art['slug']}/"
            wait_online(link)
            msg = f"📝 Nowy poradnik na blogu: {art['title']}\n\n{art['description']}\n\nCzytaj za darmo 👇"
            art["fb"] = publish.facebook_link(msg, link)
            save(blog.STORE, arts)
        except Exception as e:
            errors.append(f"Facebook (artykuł): {e}")
    save(path, m)
    if m["published"].get("instagram") or m["published"].get("facebook"):
        learn.record(m, dt.datetime.now(learn.TZ).hour)
    build_index()
    if errors:
        sys.exit("Błędy publikacji:\n" + "\n".join(errors))


def do_blog(day, article=True):
    brand = load(os.path.join(ROOT, "data/ebooks.json"), None)
    base = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
    blog.run(day, brand, base, force=bool(os.environ.get("FORCE_BLOG")), article=article)
    import odswiezacz
    try:
        if article:  # przy samej przebudowie stron (Katalogowy) nie odświeżamy artykułów
            odswiezacz.run(day, force=bool(os.environ.get("FORCE_REFRESH")))
    except Exception as e:  # odświeżanie nie może zatrzymać bloga
        print("Odświeżacz: błąd", e)
    pages.feeds(base, brand)
    import strona
    try:  # strona główna składana z aktualnych danych (poradniki, narzędzia, najnowsze artykuły)
        strona.build(brand)
    except Exception as e:
        print("Strona główna: błąd", e)
    print("Strony z przyciskami „Obserwuj”:", social.refresh())
    import magnes
    print("Ramki z checklistą na stronach:", magnes.boxes())
    import linkownik
    try:
        st = linkownik.run(day, brand)
        print("Linkownik: linki w treści", st["total"], "· artykuły bez linków przychodzących:", len(st["orphans"]))
    except Exception as e:  # linki nie mogą zatrzymać bloga
        print("Linkownik: błąd", e)
    import reviews
    reviews.landing(brand)
    import szybkosc
    try:  # na końcu – obrabia wszystkie strony, także te zbudowane wyżej
        st = szybkosc.run()
        print(f"Ninja szybkości: {st['webp']} obrazków w WebP (nowe {st['new_webp']}), lżej o {st['saved_mb']} MB")
    except Exception as e:  # przyspieszanie nie może zatrzymać bloga
        print("Ninja szybkości: błąd", e)


def do_learn():
    brand = load(os.path.join(ROOT, "data/ebooks.json"), None)
    if os.environ.get("META_TOKEN"):
        learn.collect()
    import zasiegi
    zasiegi.collect(learn.today())
    import straznik
    try:
        straznik.run(learn.today())
    except Exception as e:  # strażnik nie może zatrzymać raportu
        print("Strażnik:", e)
    import mailer
    try:  # zapisy z MailerLite, maile powitalne, newsletter w piątek
        mailer.run(learn.today(), brand, force=bool(os.environ.get("FORCE_NEWS")))
    except Exception as e:  # maile nie mogą zatrzymać raportu
        print("Opiekun maili:", e)
    import nadzorca
    try:
        nadzorca.run(learn.today())
    except Exception as e:  # nadzorca nie może zatrzymać raportu
        print("Nadzorca:", e)
    import kalibracja
    try:
        k = kalibracja.run(learn.today())
        print("Kalibracja redaktora:", k["status"], f"({k['n']} postów)")
    except Exception as e:
        print("Kalibracja:", e)
    learn.plan(brand)
    learn.report(brand)
    print("Raport i plan gotowe")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "generate"
    day = dt.date.fromisoformat(os.environ["DAY"]) if os.environ.get("DAY") else today()
    if cmd == "generate":
        generate(day)
    elif cmd == "publish":
        do_publish(day)
    elif cmd == "blog":
        do_blog(day)
    elif cmd == "blog_nadrob":  # ponowienie artykułu po południu, gdy rano się nie udał
        import blog
        if blog.missing_today(day):
            do_blog(day)
        else:
            print("Artykuł na dziś jest albo dziś nie ma artykułu – nic do nadrobienia")
    elif cmd == "strona":  # Katalogowy: przebudowa stron po dodaniu poradnika, bez nowego artykułu
        do_blog(day, article=False)
    elif cmd == "indexnow":
        import seo
        seo.indexnow()
    elif cmd == "learn":
        do_learn()
    elif cmd == "lead":
        import leadpost
        brand = load(os.path.join(ROOT, "data/ebooks.json"), None)
        leadpost.make(day, brand)
        pages.feeds(os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/"), brand)
    elif cmd == "maile":
        import mailer
        mailer.run(day, load(os.path.join(ROOT, "data/ebooks.json"), None), force=bool(os.environ.get("FORCE_NEWS")))
    elif cmd == "szybkosc":
        import szybkosc
        print(szybkosc.run())
    elif cmd == "linki":
        import linkownik
        print(linkownik.run(day)["total"], "linków w treści")
    elif cmd == "odswiez":
        import odswiezacz
        odswiezacz.run(day, force=True)
    elif cmd == "biuro":
        import biuro
        biuro.run(day, load(os.path.join(ROOT, "data/ebooks.json"), None))
    elif cmd == "warsztat":
        import warsztat
        warsztat.run(day, load(os.path.join(ROOT, "data/ebooks.json"), None), force=bool(os.environ.get("FORCE_DRUK")))
    elif cmd == "wydawca":
        import wydawca
        wydawca.run(load(os.path.join(ROOT, "data/ebooks.json"), None), day, force=bool(os.environ.get("FORCE_WYDAWCA")))
    elif cmd == "magnes":
        import magnes
        brand = load(os.path.join(ROOT, "data/ebooks.json"), None)
        magnes.run(day, brand)
        pages.feeds(os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/"), brand)
    elif cmd == "replies":
        import leadpost
        now = dt.datetime.now(learn.TZ)
        errs = leadpost.publish_post(now)
        if os.environ.get("META_TOKEN"):
            try:
                errs += leadpost.replies(now.date())
            except Exception as e:
                errs.append(f"Odpowiedzi: {e}")
        data = leadpost.load(leadpost.STORE, {"posts": [], "replied": {}})
        data["errors"] = [{"at": now.isoformat(timespec="minutes"), "msg": m[:300]} for m in errs]
        leadpost.save(data)
        print("\n".join(errs) or "OK")
    elif cmd == "reviews":
        import reviews
        brand = load(os.path.join(ROOT, "data/ebooks.json"), None)
        try:
            changed = reviews.fetch(brand)
        except Exception as e:
            print("Opinie: nie udało się pobrać arkusza:", e)
            changed = False
        if changed or os.environ.get("FORCE"):
            reviews.refresh(brand)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"changed={'true' if changed else 'false'}\n")
    elif cmd == "gsc":
        import gsc
        gsc.run(day, force=bool(os.environ.get("FORCE_GSC")))
    elif cmd == "gsc-test":
        import gsc
        if not os.environ.get("GSC_KEY"):
            print("Bot Google: brak sekretu GSC_KEY")
        else:
            rows = gsc.query(gsc._token(), dims=("date",))
            print(f"Bot Google: połączenie działa. Dni z danymi: {len(rows)}, wyświetlenia: {sum(r['impressions'] for r in rows)}")
    elif cmd == "ig-check":
        uid = publish.ig_user_id()
        acc = publish._g("GET", uid, fields="username,media_count")
        print("Konto:", acc)
        for m in publish._g("GET", f"{uid}/media", fields="id,timestamp,media_type,permalink", limit=6).get("data", []):
            print("Instagram:", m.get("timestamp"), m.get("media_type"), m.get("permalink"), m.get("id"))
    elif cmd == "uprawnienia":
        print(publish.permissions())
    elif cmd == "ksiazki":
        brand = load(os.path.join(ROOT, "data/ebooks.json"), None)
        for e in brand["ebooks"]:
            print(f"Ebook {e['id']}: {len(content.book_chunks(e['id']))} fragmentów")

    else:
        sys.exit(__doc__)
