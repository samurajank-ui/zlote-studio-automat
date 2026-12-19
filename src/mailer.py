"""Opiekun maili – MailerLite.

1. Pomiar zapisów (codziennie): liczba subskrybentów, grupy i statystyki formularzy
   (wyświetlenia → zapisy) → data/maile.json. Z tego korzysta raport (lejek), Ekosystem i Nadzorca.
   Uczciwie: formularz jest jeden i osadzony na wielu stronach, więc MailerLite nie mówi,
   z KTÓREJ strony przyszedł zapis – mierzymy całość i trend w czasie.
2. Cotygodniowy newsletter (piątek): nowe i odświeżone artykuły z tygodnia, porada tygodnia z poradnika,
   darmowe narzędzie i spokojna propozycja poradnika (bez sztucznych rabatów). Linki z UTM utm_source=newsletter.
   Zawsze powstaje podgląd docs/maile/tydzien-RRRR-TT/ (z przyciskiem „Kopiuj HTML”).
   Jeśli jest klucz MAILERLITE_KEY i adres nadawcy MAILER_FROM – bot zakłada w MailerLite SZKIC kampanii.
   Wysyła sam tylko, gdy ustawisz zmienną MAILER_AUTOSEND=1 (domyślnie decydujesz Ty).
3. Sekwencja powitalna: 5 maili do wklejenia w automatyzację MailerLite (docs/maile/powitanie/)
   – API MailerLite nie pozwala zakładać automatyzacji, więc jest instrukcja krok po kroku.
Klucz API tylko w GitHub Secrets (MAILERLITE_KEY), nigdy w kodzie ani na czacie.
"""
import datetime as dt
import glob
import html
import json
import os
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
STORE = os.path.join(ROOT, "data", "maile.json")
SITE = os.environ.get("PAGES_URL", "https://zlotestudio.pl").rstrip("/")
API = "https://connect.mailerlite.com/api"
NEWS_DAY = 4  # piątek
CONTACT = "zlotestudio52@gmail.com"


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


# ------------------------------------------------------------------ API

class ApiError(Exception):
    pass


def api(method, path, body=None):
    key = os.environ.get("MAILERLITE_KEY")
    if not key:
        raise ApiError("brak MAILERLITE_KEY")
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + key, "Accept": "application/json",
                                          "Content-Type": "application/json", "User-Agent": "zlote-studio-automat"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("message", "")
        except Exception:
            msg = ""
        raise ApiError(f"HTTP {e.code} {path.split('?')[0]}: {msg}"[:200])
    except (urllib.error.URLError, TimeoutError) as e:
        raise ApiError(f"brak połączenia: {e}"[:200])


def collect(state, today):
    """Dzienny zrzut: subskrybenci, grupy, formularze."""
    snap = {}
    total = api("GET", "/subscribers?limit=0")
    snap["total"] = total.get("total")
    try:
        snap["groups"] = {g["name"]: g.get("active_count", 0) for g in api("GET", "/groups?limit=50").get("data", [])}
    except ApiError as e:
        state["errors"].append(f"{today}: grupy – {e}")
    forms = {}
    for kind in ("embedded", "popup"):
        try:
            for f in api("GET", f"/forms/{kind}?limit=50").get("data", []):
                forms[f.get("name") or f.get("slug") or str(f.get("id"))] = {
                    "opens": f.get("opens_count", 0), "signups": f.get("conversions_count", 0), "type": kind}
        except ApiError as e:
            if kind == "embedded":  # formularzy popup może po prostu nie być
                state["errors"].append(f"{today}: formularze – {e}")
    snap["forms"] = forms
    state["days"][today.isoformat()] = snap
    for k in sorted(state["days"])[:-400]:
        del state["days"][k]
    return snap


def growth(state, days):
    ks = sorted(k for k, v in state.get("days", {}).items() if isinstance(v.get("total"), int))
    if len(ks) < 2:
        return None
    last = dt.date.fromisoformat(ks[-1])
    old = [k for k in ks if (last - dt.date.fromisoformat(k)).days >= days]
    base = state["days"][old[-1] if old else ks[0]]["total"]
    return state["days"][ks[-1]]["total"] - base


# ------------------------------------------------------------------ treść maili

def _utm(url, campaign, medium="email"):
    return f"{url}{'&' if '?' in url else '?'}utm_source=newsletter&utm_medium={medium}&utm_campaign={campaign}"


def _wrap(title, inner, preheader=""):
    """Prosty, bezpieczny dla skrzynek układ (tabela, style w linii)."""
    return (f'<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(title)}</title></head><body style="margin:0;background:#f6f3ec">'
            f'<div style="display:none;max-height:0;overflow:hidden">{html.escape(preheader)}</div>'
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f6f3ec"><tr><td align="center" style="padding:24px 12px">'
            '<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;background:#ffffff;border-radius:16px;'
            'font-family:Georgia,\'Times New Roman\',serif;color:#1d1d1d;font-size:17px;line-height:1.6">'
            '<tr><td style="background:#113d34;color:#e6c36a;padding:18px 28px;border-radius:16px 16px 0 0;font-size:20px;font-weight:700">Złote Studio</td></tr>'
            f'<tr><td style="padding:24px 28px">{inner}</td></tr>'
            '<tr><td style="padding:16px 28px 24px;font-size:13px;color:#777;font-family:Arial,sans-serif">'
            f'Dostajesz tę wiadomość, bo zapisałaś/zapisałeś się po darmowe checklisty na {SITE.replace("https://", "")}. '
            f'Pytania? Odpisz albo napisz: {CONTACT}.<br><a href="{{$unsubscribe}}" style="color:#777">Wypisz się</a></td></tr>'
            '</table></td></tr></table></body></html>')


def _btn(url, text):
    return (f'<p style="margin:18px 0"><a href="{url}" style="display:inline-block;background:#113d34;color:#f7f1e2;padding:12px 20px;'
            f'border-radius:10px;text-decoration:none;font-family:Arial,sans-serif;font-weight:700">{html.escape(text)}</a></p>')


def _tip_html(tip):
    pts = "".join(f"<li>{html.escape(p)}</li>" for p in tip.get("points", []))
    return (f'<p style="margin:0 0 6px"><strong>{html.escape(tip["hook"])}</strong></p><ul style="margin:0 0 8px;padding-left:20px">{pts}</ul>'
            + (f'<p style="margin:0">{html.escape(tip["insight"])}</p>' if tip.get("insight") else ""))


def _tools():
    import narzedzia
    seen, out = set(), []
    for slug, title, desc, board, _ in narzedzia.PINS:
        if slug in seen or not os.path.exists(os.path.join(DOCS, "narzedzia", slug, "index.html")):
            continue
        seen.add(slug)
        out.append({"slug": slug, "title": title, "desc": desc, "ebook": board, "url": f"{SITE}/narzedzia/{slug}/"})
    return out


def _inside_url(e):
    import blog
    slug = blog.slugify(e["title"])
    return f"{SITE}/poradnik/{slug}/" if os.path.isdir(os.path.join(DOCS, "poradnik", slug)) else None


def newsletter(brand, day):
    """Treść cotygodniowego maila: (temat, preheader, html, tekst)."""
    year, week, _ = day.isocalendar()
    camp = f"tydzien-{year}-{week:02d}"
    posts = load(os.path.join(ROOT, "data", "blog.json"), [])
    since = (day - dt.timedelta(days=7)).isoformat()
    fresh = [p for p in posts if p["date"] > since]
    upd = [p for p in posts if p.get("updated", "") > since and p not in fresh]
    books = brand["ebooks"]
    book = books[(year * 53 + week) % len(books)]
    tips = book.get("tips", [])
    tip = tips[week % len(tips)] if tips else None
    tools = _tools()
    tool = tools[week % len(tools)] if tools else None
    lead = (fresh or upd or sorted(posts, key=lambda p: p["date"])[-1:] or [None])[0]
    subject = (f"Nowy poradnik: {lead['title']}" if fresh else f"{tip['hook']} – porada tygodnia" if tip else "Tydzień w Złotym Studiu")[:90]
    pre = (lead["description"] if lead else (tip["hook"] if tip else ""))[:140]
    parts, text = ['<p style="margin:0 0 14px">Cześć!</p>'], ["Cześć!"]
    if fresh or upd:
        parts.append('<p style="margin:0 0 10px">W tym tygodniu na blogu:</p>')
        for p in fresh + upd:
            u = _utm(f"{SITE}/blog/{p['slug']}/", camp)
            tag = "nowy" if p in fresh else "odświeżony"
            parts.append(f'<p style="margin:0 0 14px"><a href="{u}" style="color:#113d34;font-weight:700">{html.escape(p["title"])}</a> '
                         f'<span style="color:#777;font-size:13px">({tag})</span><br>{html.escape(p.get("description", ""))}</p>')
            text.append(f"- {p['title']} ({tag}): {u}")
    import warsztat  # nowe darmowe materiały do druku z tego tygodnia
    druk = [i for i in warsztat.items() if i["date"] > since]
    if druk:
        parts.append('<h3 style="margin:22px 0 8px;color:#113d34">Nowe do druku (za darmo)</h3>')
        for i in druk:
            u = _utm(f"{SITE}/{warsztat.OUT}/{i['slug']}/", camp)
            parts.append(f'<p style="margin:0 0 12px"><a href="{u}" style="color:#113d34;font-weight:700">{html.escape(i["title"])}</a>'
                         f'<br>{html.escape(i.get("description", ""))}</p>')
            text.append(f"- Do druku: {i['title']}: {u}")
        if not fresh:  # bez nowego artykułu temat maila mówi o darmowym PDF
            subject, pre = f"Za darmo do druku: {druk[-1]['title']}"[:90], druk[-1].get("description", pre)[:140]
    if tip:
        parts.append('<h3 style="margin:22px 0 8px;color:#113d34">Porada tygodnia</h3>' + _tip_html(tip))
        text.append(f"\nPorada tygodnia: {tip['hook']}\n" + "\n".join("- " + x for x in tip.get("points", [])))
    if tool:
        u = _utm(tool["url"], camp)
        parts.append(f'<h3 style="margin:22px 0 8px;color:#113d34">Darmowe narzędzie</h3><p style="margin:0">{html.escape(tool["desc"])}</p>'
                     + _btn(u, "Otwórz kalkulator"))
        text.append(f"\nDarmowe narzędzie: {tool['title']} – {u}")
    bu = _utm(book["url"], camp)
    parts.append(f'<h3 style="margin:22px 0 8px;color:#113d34">Jeśli chcesz pójść krok dalej</h3>'
                 f'<p style="margin:0">Porada pochodzi z poradnika <strong>„{html.escape(book["title"])}”</strong> – w środku: '
                 f'{html.escape(book["contents"].strip().rstrip(","))}. PDF od razu po zakupie, {html.escape(book["price"])}.</p>' + _btn(bu, "Zobacz poradnik"))
    text.append(f"\nPoradnik „{book['title']}” ({book['price']}): {bu}")
    import pakiet  # pakiet „Domowe finanse”: przy poradniku z pakietu albo co 3. tydzień
    ph, pt = pakiet.mail_html(camp, _utm)
    b = pakiet.bundle()
    if ph and (book["id"] in b["ebooks"] or week % 3 == 0):
        parts.append(ph)
        text.append(pt)
    parts.append('<p style="margin:18px 0 0">Do przeczytania za tydzień,<br>Złote Studio</p>')
    text.append("\nDo przeczytania za tydzień,\nZłote Studio\n\nWypisz się: {$unsubscribe}")
    return {"campaign": camp, "subject": subject, "preheader": pre,
            "html": _wrap(subject, "".join(parts), pre), "text": "\n".join(text), "articles": [p["slug"] for p in fresh + upd]}


def welcome(brand):
    """5 maili sekwencji powitalnej – na podstawie poradników, checklist i narzędzi (bez wymyślonych faktów)."""
    import magnes
    import pakiet
    books = {e["id"]: e for e in brand["ebooks"]}
    cl = magnes.checklists()
    camp = "powitanie"
    pdfs = "".join(f'<li><a href="{_utm(f"{SITE}/free/{cid}.pdf", camp)}" style="color:#113d34">{html.escape(c["title"])}</a></li>'
                   for cid, c in cl.items() if os.path.exists(os.path.join(DOCS, "free", f"{cid}.pdf")))
    m1 = ("Twoje darmowe checklisty są tutaj", f"{pdfs.count('<li>')} checklist do wydruku – zacznij od jednej",
          "<p>Cześć! Dziękujemy za zapis. Oto wszystkie checklisty do pobrania i wydruku:</p>"
          f'<ul style="padding-left:20px">{pdfs}</ul>'
          "<p>Rada na start: wybierz <strong>jedną</strong> checklistę, która dotyczy tego, co jest u Ciebie teraz najpilniejsze, "
          "i przejdź ją w tym tygodniu. Jedna odhaczona lista daje więcej niż kilka zapisanych na później.</p>"
          "<p>Przez najbliższe dni wyślemy Ci jeszcze kilka krótkich maili z konkretami. Zero spamu – możesz wypisać się jednym kliknięciem.</p>")
    tip_parts = []
    for bid in ("budzet", "cv", "oszczedzanie"):
        e = books.get(bid)
        if e and e.get("tips"):
            tip_parts.append(_tip_html(e["tips"][0]) + '<hr style="border:0;border-top:1px solid #eee;margin:16px 0">')
    m2 = ("3 rzeczy, które warto sprawdzić jeszcze w tym tygodniu", "Krótko i konkretnie – z naszych poradników",
          "<p>Obiecane konkrety. Trzy krótkie porady z naszych poradników – każda na 10 minut:</p>" + "".join(tip_parts))
    tl = "".join(f'<li><a href="{_utm(t["url"], camp)}" style="color:#113d34;font-weight:700">{html.escape(t["title"])}</a><br>'
                 f'<span style="font-size:15px">{html.escape(t["desc"])}</span></li>' for t in _tools())
    m3 = ("Darmowe kalkulatory – policz to w 2 minuty", "Bez logowania, bez zapisywania danych",
          "<p>Na stronie są darmowe kalkulatory, które liczą za Ciebie. Działają w przeglądarce – nic nie wysyłasz i nie musisz się logować:</p>"
          f'<ul style="padding-left:20px">{tl}</ul>')
    peek = "".join(f'<li><a href="{_utm(u, camp)}" style="color:#113d34">{html.escape(e["title"])}</a></li>'
                   for e in brand["ebooks"] for u in [_inside_url(e)] if u)
    m4 = ("Zajrzyj do środka naszych poradników", "Zobacz strony, zanim cokolwiek kupisz",
          "<p>Nie lubimy kupowania w ciemno, więc przygotowaliśmy podgląd: spis treści i przykładowe strony każdego poradnika.</p>"
          f'<ul style="padding-left:20px">{peek}</ul><p>Zobacz, czy styl i poziom szczegółów Ci odpowiadają.</p>')
    offer = "".join(f'<li style="margin-bottom:10px"><a href="{_utm(e["url"], camp)}" style="color:#113d34;font-weight:700">{html.escape(e["title"])}</a> – '
                    f'{html.escape(e["price"])}<br><span style="font-size:15px">Dla: {html.escape(e["audience"])}</span></li>' for e in brand["ebooks"])
    m5 = ("Który poradnik jest dla Ciebie?", "Krótka ściąga – każdy PDF od razu po zakupie",
          "<p>Ostatni mail z serii powitalnej. Jeśli któraś checklista się przydała, poradnik rozwija ją krok po kroku – z przykładami i planem działania.</p>"
          f'<ul style="padding-left:20px">{offer}</ul>' + pakiet.mail_html(camp, _utm)[0] +
          "<p>Płacisz raz, PDF dostajesz od razu na maila. Masz pytanie, który wybrać? Odpisz na tę wiadomość.</p>"
          "<p>Od teraz będziemy pisać raz w tygodniu – z nowymi poradnikami z bloga.</p>")
    out = []
    for i, (subj, pre, inner) in enumerate((m1, m2, m3, m4, m5), 1):
        out.append({"n": i, "delay": [0, 2, 4, 7, 10][i - 1], "subject": subj, "preheader": pre,
                    "html": _wrap(subj, inner + '<p style="margin:18px 0 0">Pozdrawiamy,<br>Złote Studio</p>', pre)})
    return out


# ------------------------------------------------------------------ podglądy na stronie (noindex)

PAGE_CSS = ("body{margin:0;font-family:system-ui,sans-serif;background:#eef0ec;color:#1d1d1d}main{max-width:900px;margin:0 auto;padding:24px 16px}"
            "h1{color:#113d34}.mail{background:#fff;border-radius:14px;padding:18px;margin:22px 0;box-shadow:0 2px 10px #0001}"
            ".row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:6px 0}code{background:#f3f0e6;padding:2px 6px;border-radius:6px}"
            "button{background:#113d34;color:#f7f1e2;border:0;border-radius:8px;padding:8px 12px;font-weight:700;cursor:pointer}"
            "iframe{width:100%;height:640px;border:1px solid #ddd;border-radius:10px;background:#f6f3ec}ol li{margin:6px 0}")
COPY_JS = ("<script>function cp(id,b){navigator.clipboard.writeText(document.getElementById(id).value).then(()=>{b.textContent='Skopiowano ✓';"
           "setTimeout(()=>b.textContent=b.dataset.t,1500)})}</script>")


def _mail_block(i, m):
    return (f'<div class="mail"><h2>{html.escape(m.get("title", m["subject"]))}</h2>'
            f'<div class="row"><b>Temat:</b> <code>{html.escape(m["subject"])}</code>'
            f'<button data-t="Kopiuj temat" onclick="cp(\'s{i}\',this)">Kopiuj temat</button></div>'
            f'<div class="row"><b>Podgląd w skrzynce:</b> <code>{html.escape(m["preheader"])}</code></div>'
            f'<div class="row"><button data-t="Kopiuj HTML maila" onclick="cp(\'h{i}\',this)">Kopiuj HTML maila</button></div>'
            f'<textarea id="s{i}" hidden>{html.escape(m["subject"])}</textarea><textarea id="h{i}" hidden>{html.escape(m["html"])}</textarea>'
            f'<iframe loading="lazy" srcdoc="{html.escape(m["html"])}" title="Podgląd maila"></iframe></div>')


def _page(title, body):
    return (f'<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="robots" content="noindex,nofollow"><title>{html.escape(title)}</title><style>{PAGE_CSS}</style></head>'
            f'<body><main>{body}</main>{COPY_JS}</body></html>')


def write_welcome(brand):
    mails = welcome(brand)
    steps = ("<ol><li>MailerLite → <b>Automatyzacje</b> → <b>Utwórz automatyzację</b> → „Od zera”.</li>"
             "<li>Wyzwalacz: <b>Dołącza do grupy</b> → wybierz grupę, do której trafiają zapisy z formularza checklist.</li>"
             "<li>Dodaj krok <b>E-mail</b> → edytor „Custom HTML” (albo „Wklej HTML”) → wklej <b>HTML maila 1</b> i <b>temat</b>.</li>"
             "<li>Dodaj krok <b>Opóźnienie</b> o liczbę dni podaną przy mailu, potem kolejny <b>E-mail</b> – i tak dla maili 2–5.</li>"
             "<li>Jeśli Twoja obecna automatyzacja już wysyła checklisty, pomiń mail 1 i zacznij od maila 2.</li>"
             "<li>Wyślij sobie test (przycisk „Wyślij test”), sprawdź linki i włącz automatyzację.</li></ol>"
             "<p>Jeśli Twój plan MailerLite nie ma edytora HTML, wklej treść w zwykłym edytorze (skopiuj tekst z podglądu).</p>")
    blocks = "".join(_mail_block(m["n"], dict(m, title=f"Mail {m['n']} – dzień {m['delay']}")) for m in mails)
    os.makedirs(os.path.join(DOCS, "maile", "powitanie"), exist_ok=True)
    with open(os.path.join(DOCS, "maile", "powitanie", "index.html"), "w", encoding="utf-8") as f:
        f.write(_page("Sekwencja powitalna – Złote Studio",
                      "<h1>Sekwencja powitalna (5 maili)</h1><p>Strona robocza – niewidoczna dla Google. Maile powstają automatycznie "
                      "z treści poradników, checklist i kalkulatorów.</p><h2>Jak to ustawić w MailerLite (jednorazowo, ok. 15 minut)</h2>"
                      + steps + blocks))
    return len(mails)


def write_news(news):
    folder = os.path.join(DOCS, "maile", news["campaign"])
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(_page(f"Newsletter {news['campaign']}",
                      f"<h1>Newsletter – {news['campaign']}</h1><p>Strona robocza (niewidoczna dla Google). "
                      f"{html.escape(news.get('status', ''))}</p>" + _mail_block(0, dict(news, title="Mail tygodniowy"))))
    with open(os.path.join(folder, "mail.html"), "w", encoding="utf-8") as f:
        f.write(news["html"])
    return f"{SITE}/maile/{news['campaign']}/"


def draft(news, state):
    """Szkic kampanii w MailerLite. Zwraca opis statusu (nigdy nie wysyła bez MAILER_AUTOSEND)."""
    sender = os.environ.get("MAILER_FROM", "").strip()
    if not os.environ.get("MAILERLITE_KEY"):
        return "Brak klucza MailerLite – mail czeka tutaj do skopiowania."
    if not sender:
        return "Brak adresu nadawcy (zmienna MAILER_FROM) – mail czeka tutaj do skopiowania."
    groups = [g["id"] for g in api("GET", "/groups?limit=50").get("data", []) if g.get("active_count", 0) > 0]
    body = {"name": f"Złote Studio – {news['campaign']}", "type": "regular", "groups": groups[:5],
            "emails": [{"subject": news["subject"], "from_name": "Złote Studio", "from": sender, "content": news["html"]}]}
    try:
        c = api("POST", "/campaigns", body).get("data", {})
    except ApiError as e:
        state["errors"].append(f"{dt.date.today()}: szkic kampanii – {e}")
        return f"MailerLite nie przyjął szkicu ({e}). Mail czeka tutaj do skopiowania."
    state["campaigns"][news["campaign"]] = {"id": c.get("id"), "status": "szkic"}
    if os.environ.get("MAILER_AUTOSEND") == "1" and c.get("id"):
        try:
            api("POST", f"/campaigns/{c['id']}/schedule", {"delivery": "instant"})
            state["campaigns"][news["campaign"]]["status"] = "wysłany"
            return "Wysłany automatycznie przez MailerLite."
        except ApiError as e:
            state["errors"].append(f"{dt.date.today()}: wysyłka – {e}")
            return f"Szkic jest w MailerLite, ale wysyłka się nie udała ({e})."
    return "Szkic czeka w MailerLite → Kampanie – sprawdź i kliknij „Wyślij”."


# ------------------------------------------------------------------ przebieg dzienny

def run(day, brand, force=False):
    state = load(STORE, {})
    for k, v in (("days", {}), ("errors", []), ("campaigns", {}), ("news", [])):
        state.setdefault(k, v)
    state["errors"] = state["errors"][-10:]
    if os.environ.get("MAILERLITE_KEY"):
        try:
            snap = collect(state, day)
            print(f"MailerLite: {snap.get('total')} subskrybentów, formularze: "
                  + ", ".join(f"{n} {f['signups']}/{f['opens']}" for n, f in snap.get("forms", {}).items()))
        except ApiError as e:
            state["errors"].append(f"{day}: {e}")
            print("MailerLite:", e)
    else:
        print("Opiekun maili: brak MAILERLITE_KEY – tylko maile do skopiowania")
    state["key"] = bool(os.environ.get("MAILERLITE_KEY"))
    n = write_welcome(brand)
    state["welcome"] = {"date": day.isoformat(), "mails": n, "url": f"{SITE}/maile/powitanie/"}
    news = newsletter(brand, day)
    done = any(x["campaign"] == news["campaign"] for x in state["news"])
    if (day.weekday() == NEWS_DAY or force) and not done:
        try:
            news["status"] = draft(news, state)
        except ApiError as e:
            state["errors"].append(f"{day}: {e}")
            news["status"] = f"Błąd MailerLite ({e}) – mail czeka tutaj do skopiowania."
        url = write_news(news)
        state["news"] = (state["news"] + [{"date": day.isoformat(), "campaign": news["campaign"], "subject": news["subject"],
                                           "articles": news["articles"], "status": news["status"], "url": url}])[-20:]
        print(f"Newsletter {news['campaign']}: „{news['subject']}” – {news['status']}")
    # stare podglądy newslettera (strona robocza) – trzymamy 12 tygodni
    keep = {x["campaign"] for x in state["news"][-12:]}
    for d in glob.glob(os.path.join(DOCS, "maile", "tydzien-*")):
        if os.path.basename(d) not in keep:
            import shutil
            shutil.rmtree(d, ignore_errors=True)
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    return state


def summary():
    """Dla raportu i Ekosystemu."""
    d = load(STORE, {})
    days = d.get("days", {})
    ks = sorted(k for k in days if isinstance(days[k].get("total"), int))
    last = days[ks[-1]] if ks else {}
    forms = last.get("forms", {})
    opens = sum(f.get("opens", 0) for f in forms.values())
    sign = sum(f.get("signups", 0) for f in forms.values())
    return {"key": d.get("key", False), "total": last.get("total"), "d7": growth(d, 7), "d30": growth(d, 30),
            "form_opens": opens, "form_signups": sign, "rate": round(100 * sign / opens, 1) if opens else None,
            "news": d.get("news", [])[-1:] and d["news"][-1], "welcome": d.get("welcome"), "errors": d.get("errors", [])[-1:],
            "series": [(k, days[k]["total"]) for k in ks[-60:]]}


def health_item():
    d = load(STORE, {})
    if not d:
        return None
    s = summary()
    if not s["key"]:
        return ("info", "Listonosz (opiekun maili)", "brak klucza MAILERLITE_KEY – zapisy nie są liczone; maile powitalne i newsletter są gotowe do skopiowania "
                f"na {SITE.replace('https://', '')}/maile/")
    if s["errors"] and s["total"] is None:
        return ("warn", "Listonosz (opiekun maili)", "MailerLite: " + s["errors"][0][:120])
    txt = f"{s['total']} subskrybentów" + (f", +{s['d7']} w 7 dni" if s["d7"] is not None else "")
    if s["rate"] is not None:
        txt += f"; formularz: {s['form_signups']} zapisów z {s['form_opens']} wyświetleń ({s['rate']}%)"
    if s["news"]:
        txt += f"; ostatni newsletter: {s['news']['campaign']} – {s['news']['status']}"
    return ("ok", "Listonosz (opiekun maili)", txt)


if __name__ == "__main__":
    import sys
    brand = load(os.path.join(ROOT, "data", "ebooks.json"), None)
    st = run(dt.date.today(), brand, force="--force" in sys.argv)
    print(json.dumps(summary(), ensure_ascii=False)[:600])
