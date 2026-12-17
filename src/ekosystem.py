"""Zakładka „🤖 Ekosystem” w raporcie: animowane biuro robotów (każdy robot = prawdziwy bot automatu),
karty działów ze stanem i liczbami oraz dziennik dnia. Dane są czytane z plików data/ i docs/ – nic nie jest zmyślone.
Gdy jakiegoś pliku brakuje, robot pokazuje „czeka na dane”.
"""
import datetime as dt
import glob
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")

DEPTS = [  # id, nazwa, emoji, kolor, zakładka ze szczegółami
    ("social", "Studio Social", "📱", "#d9467a", "t1"),
    ("biuro", "Biuro słów kluczowych", "🏢", "#c9a227", "t4"),
    ("google", "Dział Google i Blog", "🔎", "#2f6fd6", "t4"),
    ("pinterest", "Dział Pinterest", "📌", "#d8232a", "t2"),
    ("raporty", "Sala raportów", "📊", "#6b4fbb", "t1"),
    ("lejek", "Lejek i sklep", "🛒", "#1b8a5a", "t1"),
]


def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default
    except Exception:
        return default


def _d(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def _ago(day, today):
    if not day:
        return "brak"
    n = (today - day).days
    return "dziś" if n == 0 else "wczoraj" if n == 1 else f"{n} dni temu" if n > 0 else day.strftime("%d.%m")


def _num(v):
    if v is None:
        return "—"
    return f"{v:,}".replace(",", " ") if isinstance(v, int) else str(v)


def _health(brand, today):
    try:
        import analiza
        items, _ = analiza.health(analiza.gather(brand, today))
        return {t: (s, txt) for s, t, txt in items}
    except Exception as e:
        print("Ekosystem – stan automatu:", e)
        return {}


def _h(h, key, default=("info", "")):
    for k, v in h.items():
        if key.lower() in k.lower():
            return v
    return default


def collect(brand, today):
    """Lista robotów z ich stanem i liczbami (wszystko z prawdziwych plików)."""
    titles = {e["id"]: e["title"] for e in brand["ebooks"]}
    h = _health(brand, today)
    posts = load(os.path.join(DATA, "posts.json"), [])
    plan = load(os.path.join(DATA, "plan.json"), {"days": {}})
    blog = load(os.path.join(DATA, "blog.json"), [])
    queue = load(os.path.join(DATA, "blog_kolejka.json"), [])
    gsc = load(os.path.join(DATA, "gsc.json"), {})
    biuro = load(os.path.join(DATA, "biuro.json"), {})
    magnes = load(os.path.join(DATA, "magnes.json"), {"pins": []})
    leads = load(os.path.join(DATA, "leads.json"), {})
    strz = load(os.path.join(DATA, "straznik.json"), {})
    acc = load(os.path.join(DATA, "account.json"), {"days": {}})
    pin = load(os.path.join(DATA, "pinterest.json"), {})
    fb = load(os.path.join(DATA, "facebook.json"), {})
    t = today.isoformat()
    week = (today - dt.timedelta(days=7)).isoformat()
    meta = load(os.path.join(DOCS, "media", t, "meta.json"), {})
    metas = [load(f, {}) for f in sorted(glob.glob(os.path.join(DOCS, "media", "*", "meta.json")))[-7:]]
    bots = []

    def bot(id_, dept, name, emoji, role, status, lines, stats, last=None):
        bots.append({"id": id_, "dept": dept, "name": name, "emoji": emoji, "role": role, "status": status,
                     "lines": [l for l in lines if l], "stats": stats, "last": last or ""})

    # ---------------- Studio Social
    fmt_pl = {"carousel": "karuzela", "reel": "rolka", "post": "post", "offer": "oferta"}
    s, txt = _h(h, "Teksty napisane przez AI", ("info", ""))
    bot("tworca", "social", "Twórca postów", "🎨", "Codziennie pisze post z treści poradnika i robi grafiki, wideo i lektora.",
        "ok" if meta else "info",
        [f"Dziś: {fmt_pl.get(meta.get('format'), meta.get('format', ''))} – „{meta.get('hook', '')[:40]}”" if meta else "Dzisiejszy post jeszcze w przygotowaniu",
         txt], [("Postów razem", len(posts)), ("W 7 dni", sum(1 for p in posts if p["date"] > week))],
        _ago(_d(meta.get("date")) if meta else _d(posts[-1]["date"]) if posts else None, today))
    scores = [m["review"]["score"] for m in metas if (m.get("review") or {}).get("score")]
    bot("redaktor", "social", "Redaktor postów", "✍️", "Ocenia każdy post przed publikacją (hak, wartość) i poprawia słabe poniżej 7/10.",
        "ok" if scores else "wait",
        [f"Średnia ocena: {sum(scores) / len(scores):.1f}/10" if scores else "Czeka na pierwsze oceny",
         f"Dzisiejszy post: {meta['review']['score']}/10" if (meta.get("review") or {}).get("score") else ""],
        [("Ocenionych (7 dni)", len(scores)), ("Poprawionych", sum(1 for m in metas if (m.get("review") or {}).get("rewritten")))])
    s1, t1 = _h(h, "Dzisiejszy post", ("info", ""))
    s2, t2 = _h(h, "Punktualność", ("info", ""))
    bad = "bad" in (s1, s2)
    bot("publikator", "social", "Publikator", "🚀", "Publikuje posty na Instagramie i Facebooku o zaplanowanej godzinie.",
        "bad" if bad else "warn" if "warn" in (s1, s2) else "ok", [t1, t2],
        [("Opublikowane", sum(1 for p in posts if p.get("published_at"))), ("Dziś", "✅" if any(p["date"] == t for p in posts) else "⏳")],
        _ago(_d(posts[-1].get("published_at")) if posts else None, today))
    rec = [d for d, v in plan.get("days", {}).items() if v.get("recykling")]
    bot("recykling", "social", "Recykling hitów", "♻️", "Najlepszy post sprzed 3–17 tygodni wraca w weekend w nowej formie.",
        "ok" if rec else "wait", [f"Zaplanowany na {rec[0][8:]}.{rec[0][5:7]}" if rec else "Czeka na hity (potrzebne ~3 tygodnie danych)"],
        [("W planie", len(rec))])
    days = plan.get("days", {})
    nxt = days.get((today + dt.timedelta(days=1)).isoformat(), {})
    bot("planista", "social", "Planista", "🗓️", "Układa plan na 7 dni: poradnik, format i godzinę. Uczy się na wynikach postów i popycie z biura.",
        "ok" if days else "wait",
        [f"Jutro: {fmt_pl.get(nxt.get('format'), nxt.get('format', ''))} · {titles.get(nxt.get('ebook'), '')[:28]} · {nxt.get('hour', '')}:30" if nxt else "",
         f"Uczy się na {plan.get('rated_posts', 0)} ocenionych postach"],
        [("Dni w planie", len(days)), ("Ocenione posty", plan.get("rated_posts", 0))], _ago(_d(plan.get("updated")), today))

    # ---------------- Biuro słów kluczowych
    P = biuro.get("phrases", {})
    good = [p for p in P.values() if p.get("rel", 0) >= 0.6]
    log = biuro.get("log", [])
    last_b = _d(log[-1]["date"]) if log else None
    bot("zwiadowca", "biuro", "Zwiadowca", "🕵️", "Codziennie rozpytuje podpowiedzi wyszukiwarki i zbiera hasła z Google.",
        "ok" if P else "wait", [f"Mam {len(P)} haseł w banku" if P else "Rusza przy najbliższym przebiegu",
                                f"Nowe w tym tygodniu: {sum(1 for p in P.values() if p.get('first', '') > week)}" if P else ""],
        [("Hasła", len(P)), ("Sprawdzone tematy", len(biuro.get("scouted", {})))], _ago(last_b, today))
    bot("analityk", "biuro", "Analityk", "🔬", "Sprawdza, czy poradnik ma treść na hasło, jaki jest popyt, intencja i sezon. Odrzuca ryzykowne hasła.",
        "ok" if good else "wait", [f"{len(good)} haseł pasuje do poradników" if P else "Czeka na hasła"],
        [("Dobre hasła", len(good)), ("Pytania", sum(1 for p in good if p.get("intent") == "pytanie"))])
    asg = biuro.get("assigned", [])
    st = biuro.get("strategies", {})
    best_s = max(st.items(), key=lambda kv: kv[1]["a"] / (kv[1]["a"] + kv[1]["b"]), default=(None, None))[0] if any(v.get("n") for v in st.values()) else None
    bot("strateg", "biuro", "Strateg", "♟️", "Żongluje 6 strategiami i rozdaje hasła do bloga, postów, pinów i planu.",
        "ok" if asg else "wait", [f"Ostatnio: „{asg[-1]['phrase'][:38]}”" if asg else "Wybierze pierwsze hasło, gdy bank się zapełni",
                                  f"Najskuteczniejsza strategia: {best_s}" if best_s else ""],
        [("Przydzielone", len(asg)), ("Strategie", len(st) or 6)])
    rated = [a for a in asg if a.get("reward") is not None]
    bot("ksiegowy", "biuro", "Księgowy", "📒", "Po czasie sprawdza wyniki haseł (posty, Google, Pinterest) i uczy strategie.",
        "ok" if rated else "wait", [f"Ocenił {len(rated)} haseł" if rated else "Pierwsze oceny po kilku dniach (posty) i 28 dniach (Google)"],
        [("Ocenione", len(rated))])

    # ---------------- Google i Blog
    s, txt = _h(h, "Blog", ("info", ""))
    pend = [q for q in queue if not q.get("done")]
    bot("autor", "google", "Autor bloga", "📝", "Pisze artykuły pod Google na podstawie treści poradników.",
        s, [txt, f"W kolejce: „{pend[0].get('phrase') or pend[0]['keyword']}”" if pend else ""],
        [("Artykuły", len(blog)), ("W kolejce", len(pend))], _ago(_d(max((p["date"] for p in blog), default=None)), today))
    last = gsc.get("last", {})
    bot("podpowiada", "google", "Google podpowiada", "💡", "We wtorki rozbudowuje artykuły z 2. strony Google i szuka nowych tematów.",
        "ok" if last else "wait", [f"Google: {last.get('impressions', 0)} wyświetleń, {last.get('clicks', 0)} kliknięć (28 dni)" if last else "",
                                   f"Średnia pozycja {last.get('position')}" if last.get("position") else ""],
        [("Wyświetlenia", last.get("impressions")), ("Kliknięcia", last.get("clicks"))], _ago(_d(last.get("date")), today))
    tests = gsc.get("titles", {})
    bot("tytuly", "google", "Tester tytułów", "🏷️", "Testuje nowe tytuły stron z wyświetleniami bez kliknięć; gorsze cofa po 4 tygodniach.",
        "ok" if tests else "wait", [f"Testy tytułów: {len(tests)}" if tests else "Czeka na strony z ≥30 wyświetleniami"], [("Testy", len(tests))])
    idx = gsc.get("index", {})
    bot("indeks", "google", "Strażnik indeksowania", "🗂️", "Sprawdza, które strony Google już ma w indeksie.",
        "ok" if idx else "wait", [f"Sprawdzone strony: {len(idx)}" if idx else "Pierwszy przegląd we wtorek"], [("Sprawdzone", len(idx))])

    # ---------------- Pinterest
    s, txt = _h(h, "Kanały Pinteresta", ("info", ""))
    feed = 0
    for f in glob.glob(os.path.join(DOCS, "rss-*.xml")):
        feed += open(f, encoding="utf-8").read().count("<item>")
    bot("piny", "pinterest", "Pinownik", "📌", "Z każdego posta, artykułu, checklisty i kalkulatora robi pin w kanałach RSS.",
        s if s != "info" else "ok", [txt, "Statystyki czekają na zatwierdzenie aplikacji" if pin.get("errors") else ""],
        [("Piny w kanałach", feed)])
    mp = magnes.get("pins", [])
    bot("magnes", "pinterest", "Magnes ruchu", "🧲", "Codziennie 3 świeże piny do darmowych checklist, kalkulatorów i artykułów.",
        "ok" if mp else "wait", [f"Dziś: {sum(1 for p in mp if p['date'] == t)} nowe piny" if mp else "Rusza przy najbliższym przebiegu",
                                 f"Ostatnie hasło: „{mp[-1]['phrase'][:36]}”" if mp else ""],
        [("Piny", len(mp)), ("W 7 dni", sum(1 for p in mp if p["date"] > week))], _ago(_d(mp[-1]["date"]) if mp else None, today))

    # ---------------- Raporty
    ad = acc.get("days", {})
    cur = ad[max(ad)] if ad else {}
    bot("statystyki", "raporty", "Zbieracz statystyk", "📡", "Codziennie zbiera dane z Instagrama, Facebooka, Google i Pinteresta.",
        "ok" if ad else "wait", [f"Instagram: {cur.get('ig_followers', '—')} obserwujących" if cur else "",
                                 f"Zasięg 7 dni: {cur.get('ig_reach_7d', '—')}" if cur else ""],
        [("Obserwujący IG", cur.get("ig_followers")), ("Zasięg 7 dni", cur.get("ig_reach_7d"))], _ago(_d(max(ad)) if ad else None, today))
    bot("raport", "raporty", "Reporter", "📰", "Składa ten raport i listę rzeczy do zrobienia.", "ok",
        [f"Raport z {today.strftime('%d.%m')} gotowy"], [("Zakładki", 5)], "dziś")

    # ---------------- Lejek i sklep
    bot("checklisty", "lejek", "Opiekun checklist", "✉️", "Posty „napisz CHECKLISTA”, odpowiedzi z linkiem i ramki zapisu na maila.",
        "warn" if leads.get("errors") else "ok",
        [f"Postów z checklistą: {len(leads.get('posts', []))}", f"Odpowiedzi wysłane: {leads.get('replied', 0) if isinstance(leads.get('replied'), int) else len(leads.get('replied', []))}"],
        [("Posty", len(leads.get("posts", []))), ("Darmowe checklisty", 7)])
    probs = []
    try:
        import straznik
        probs = straznik.problems(strz) if strz else []
    except Exception:
        pass
    inner = len((strz.get("internal") or {}).get("broken", [])) if isinstance(strz.get("internal"), dict) else None
    bot("straznik", "lejek", "Strażnik sklepu", "🛡️", "Codziennie sprawdza linki, ceny w sklepie, link w bio i najważniejsze strony.",
        ("bad" if any(l == "bad" for l, _ in probs) else "warn" if probs else "ok") if strz else "wait",
        [probs[0][1][:70] if probs else ("Wszystko działa ✅" if strz else "Pierwszy obchód przy najbliższym przebiegu"),
         f"Zepsute linki: {inner}" if inner is not None else ""],
        [("Problemy", len(probs))], _ago(_d(strz.get("date")), today))
    return bots


def journal(bots, today):
    order = ["planista", "tworca", "redaktor", "publikator", "zwiadowca", "strateg", "magnes", "autor", "straznik", "statystyki"]
    by = {b["id"]: b for b in bots}
    return [(by[i]["emoji"], by[i]["name"], by[i]["lines"][0]) for i in order if i in by and by[i]["lines"]]


STATUS_PL = {"ok": "działa", "warn": "do sprawdzenia", "bad": "problem", "info": "w toku", "wait": "czeka na dane"}


def tab(brand, today):
    bots = collect(brand, today)
    st = {b["id"]: dict(b["stats"]) for b in bots}
    kpis = [("Obserwujący IG", st["statystyki"].get("Obserwujący IG")), ("Zasięg IG (7 dni)", st["statystyki"].get("Zasięg 7 dni")),
            ("Google (28 dni)", st["podpowiada"].get("Wyświetlenia")), ("Artykuły", st["autor"].get("Artykuły")),
            ("Piny", st["piny"].get("Piny w kanałach")), ("Hasła w biurze", st["zwiadowca"].get("Hasła"))]
    depts = [{"id": d, "name": n, "emoji": e, "color": c, "tab": tb} for d, n, e, c, tb in DEPTS]
    data = json.dumps({"bots": bots, "depts": depts, "status": STATUS_PL}, ensure_ascii=False).replace("</", "<\\/")
    worst = {}
    for d in depts:
        ss = {b["status"] for b in bots if b["dept"] == d["id"]}
        worst[d["id"]] = "bad" if "bad" in ss else "warn" if "warn" in ss else "ok" if "ok" in ss else "wait"
    cards = ""
    for d in depts:
        members = [b for b in bots if b["dept"] == d["id"]]
        rows = "".join(f'<li class="s-{b["status"]}"><i></i><b>{b["emoji"]} {html.escape(b["name"])}</b>'
                       f'<span>{html.escape((b["lines"] or [STATUS_PL[b["status"]]])[0])}</span></li>' for b in members)
        stats = "".join(f'<div><strong>{_num(v)}</strong><small>{html.escape(k)}</small></div>' for b in members[:3] for k, v in b["stats"][:1])
        cards += (f'<article class="dept" id="dept-{d["id"]}" style="--dc:{d["color"]}"><header><span>{d["emoji"]}</span>'
                  f'<h3>{html.escape(d["name"])}</h3><em class="s-{worst.get(d["id"], "ok")}">{STATUS_PL[worst.get(d["id"], "ok")]}</em></header>'
                  f'<div class="kpis">{stats}</div><ul>{rows}</ul>'
                  f'<label class="more" for="{d["tab"]}">Szczegóły →</label></article>')
    tiles = "".join(f'<div class="kpi"><small>{html.escape(k)}</small><strong>{_num(v)}</strong></div>' for k, v in kpis)
    jr = "".join(f'<li><span>{e}</span><b>{html.escape(n)}</b><p>{html.escape(l)}</p></li>' for e, n, l in journal(bots, today))
    ok = sum(1 for b in bots if b["status"] == "ok")
    return (f'<div class="eco"><div class="hero"><div><h2>Centrum dowodzenia</h2><p>{len(bots)} robotów w 6 działach · '
            f'{ok} działa, {sum(1 for b in bots if b["status"] in ("warn", "bad"))} do sprawdzenia, '
            f'{sum(1 for b in bots if b["status"] in ("wait", "info"))} czeka na dane</p></div><div class="kpirow">{tiles}</div></div>'
            '<div class="stage"><svg id="office" viewBox="0 0 1200 720" role="img" aria-label="Animowane biuro robotów Złote Studio"></svg>'
            '<div id="botcard" class="botcard"><p class="hint">👆 Kliknij robota albo dział, żeby zobaczyć, co robi.</p></div></div>'
            f'<h2 class="eh">Działy</h2><div class="depts">{cards}</div>'
            f'<div class="journal"><h2 class="eh">Dziennik dnia</h2><ul>{jr}</ul></div>'
            f'<script>window.ECO={data};</script><script>{JS}</script></div>')


CSS = """
.eco{--ink:#14332c;--gold:#e6c36a}
.eco .hero{display:flex;flex-wrap:wrap;gap:18px;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#113d34,#1d5a4b);
color:#f7f1e2;border-radius:18px;padding:20px 24px;margin:14px 0}
.eco .hero h2{margin:0;font-size:26px;color:var(--gold)}.eco .hero p{margin:6px 0 0;opacity:.9}
.kpirow{display:flex;flex-wrap:wrap;gap:10px}.kpi{background:rgba(255,255,255,.1);border-radius:12px;padding:10px 14px;min-width:110px}
.kpi small{display:block;font-size:12px;color:#e9dfc7}.kpi strong{font-size:24px}
.stage{position:relative;background:#fff;border-radius:18px;padding:10px;box-shadow:0 6px 24px #0001}
#office{width:100%;height:auto;display:block;border-radius:12px}
#office .bot{cursor:pointer}#office .bot:hover .lbl{font-weight:700}
#office .room{cursor:pointer}
.botcard{margin:10px 4px 4px;padding:14px 16px;border-radius:14px;background:#faf8f3;min-height:64px;font-size:15px}
.botcard .hint{margin:0;color:#777}.botcard h3{margin:0 0 4px;font-size:19px}.botcard .role{margin:4px 0 8px;color:#444}
.botcard .chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}.botcard .chips div{background:#fff;border-radius:10px;padding:6px 10px}
.botcard .chips strong{display:block;font-size:18px}.botcard .chips small{color:#666}
.eh{margin:22px 0 10px}
.depts{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:14px}
.dept{background:#fff;border-radius:16px;padding:16px;border-top:6px solid var(--dc);box-shadow:0 4px 16px #0000000d}
.dept header{display:flex;align-items:center;gap:10px}.dept header span{font-size:26px}.dept h3{margin:0;font-size:17px;flex:1}
.dept em{font-style:normal;font-size:12px;font-weight:700;padding:4px 8px;border-radius:20px;text-transform:uppercase}
.kpis{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}.kpis div{background:#faf8f3;border-radius:10px;padding:6px 10px}
.kpis strong{display:block;font-size:20px}.kpis small{color:#666;font-size:12px}
.dept ul{list-style:none;margin:0;padding:0}.dept li{display:grid;grid-template-columns:12px 1fr;column-gap:8px;padding:7px 0;border-bottom:1px solid #f0ece2}
.dept li i{width:10px;height:10px;border-radius:50%;margin-top:5px;grid-row:span 2}.dept li b{font-size:14px}.dept li span{font-size:13px;color:#555}
.dept .more{display:inline-block;margin-top:10px;color:var(--dc);font-weight:700;cursor:pointer}
.s-ok i,em.s-ok{background:#1b8a5a}em.s-ok{background:#e3f4ea;color:#1b6b45}
.s-warn i{background:#e0a100}em.s-warn{background:#fff3cf;color:#8a6200}
.s-bad i{background:#c62828}em.s-bad{background:#fde4e4;color:#a11}
.s-wait i,.s-info i{background:#9aa5b1}em.s-wait,em.s-info{background:#eef1f4;color:#556}
.journal ul{list-style:none;padding:0;margin:0;background:#fff;border-radius:16px;padding:8px 16px}
.journal li{display:grid;grid-template-columns:34px 170px 1fr;gap:8px;align-items:center;padding:9px 0;border-bottom:1px solid #f0ece2}
.journal li span{font-size:22px}.journal li p{margin:0;color:#444;font-size:14px}
@media(max-width:700px){.stage{overflow-x:auto}#office{min-width:820px}}
@media(max-width:640px){.journal li{grid-template-columns:30px 1fr}.journal li p{grid-column:2}.eco .hero h2{font-size:22px}}
"""

JS = r"""
(function(){
var D=window.ECO,svg=document.getElementById('office'),NS='http://www.w3.org/2000/svg';
var reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
function el(t,a,p){var e=document.createElementNS(NS,t);for(var k in a)e.setAttribute(k,a[k]);(p||svg).appendChild(e);return e}
var LAMP={ok:'#2ecc71',warn:'#f5b301',bad:'#e53935',info:'#5b8def',wait:'#9aa5b1'};
var R={social:[20,20],biuro:[415,20],google:[810,20],pinterest:[20,470],raporty:[415,470],lejek:[810,470]},W=370,H=230;
var defs=el('defs',{});
var g=el('pattern',{id:'fl',width:40,height:40,patternUnits:'userSpaceOnUse'},defs);
el('rect',{width:40,height:40,fill:'#f4efe4'},g);el('path',{d:'M40 0H0V40',fill:'none',stroke:'#e9e1cf','stroke-width':1},g);
var sh=el('filter',{id:'sh',x:'-20%',y:'-20%',width:'140%',height:'140%'},defs);el('feDropShadow',{dx:0,dy:3,stdDeviation:3,'flood-opacity':.18},sh);
el('rect',{x:0,y:0,width:1200,height:720,fill:'url(#fl)'});
// korytarz i stół narad
el('rect',{x:0,y:262,width:1200,height:196,fill:'#efe7d6'});
el('ellipse',{cx:600,cy:372,rx:190,ry:58,fill:'#8a5a35',filter:'url(#sh)'});
el('ellipse',{cx:600,cy:366,rx:182,ry:52,fill:'#a8723f'});
el('ellipse',{cx:600,cy:366,rx:150,ry:36,fill:'none',stroke:'#c28a52','stroke-width':2});
var tt=el('text',{x:600,y:372,'text-anchor':'middle','font-size':16,'font-weight':700,fill:'#fff3dc'});tt.textContent='Stół narad · plan i decyzje';
// papiery na stole
[[452,352],[735,345],[470,384],[722,386]].forEach(function(p,i){el('rect',{x:p[0],y:p[1],width:26,height:18,rx:2,fill:'#fffaf0',transform:'rotate('+(i*17-20)+' '+p[0]+' '+p[1]+')'})});
var deptBy={};D.depts.forEach(function(d){deptBy[d.id]=d});
// pokoje
D.depts.forEach(function(d){var o=R[d.id],x=o[0],y=o[1],top=y<200;
 var room=el('g',{'class':'room'});
 el('rect',{x:x,y:y,width:W,height:H,rx:18,fill:'#fffdf8',stroke:d.color,'stroke-width':3,filter:'url(#sh)'},room);
 el('rect',{x:x,y:y,width:W,height:34,rx:18,fill:d.color},room);el('rect',{x:x,y:y+18,width:W,height:16,fill:d.color},room);
 var t=el('text',{x:x+16,y:y+23,'font-size':16,'font-weight':700,fill:'#fff'},room);t.textContent=d.emoji+'  '+d.name;
 // drzwi
 el('rect',{x:x+W/2-34,y:top?y+H-4:y-2,width:68,height:8,rx:3,fill:'#efe7d6'},room);
 room.addEventListener('click',function(){var c=document.getElementById('dept-'+d.id);if(c)c.scrollIntoView({behavior:'smooth',block:'center'})});
});
// roboty
var bots=[],byId={};
D.bots.forEach(function(b){(byId[b.id]=b)});
D.depts.forEach(function(d){var m=D.bots.filter(function(b){return b.dept===d.id}),o=R[d.id],n=m.length;
 m.forEach(function(b,i){var x=o[0]+W*(i+1)/(n+1),y=o[1]+150;
  // biurko z laptopem
  el('rect',{x:x-34,y:y-62,width:68,height:30,rx:6,fill:'#d8c7a5'});
  el('rect',{x:x-14,y:y-76,width:28,height:18,rx:3,fill:'#2b3440'});
  var scr=el('rect',{x:x-11,y:y-73,width:22,height:12,rx:2,fill:d.color,opacity:.75});
  b.home=[x,y];b.pos=[x,y];b.scr=scr;b.color=d.color;b.busy=false;b.path=null;draw(b);bots.push(b)})});
function draw(b){
 var gg=el('g',{'class':'bot',transform:'translate('+b.pos[0]+','+b.pos[1]+')'});
 var body=el('g',{},gg);b.body=body;
 el('ellipse',{cx:0,cy:30,rx:18,ry:5,fill:'#0002'},gg);
 b.legL=el('rect',{x:-10,y:14,width:7,height:14,rx:3,fill:'#56606b'},body);b.legR=el('rect',{x:3,y:14,width:7,height:14,rx:3,fill:'#56606b'},body);
 el('rect',{x:-16,y:-10,width:32,height:28,rx:9,fill:b.color},body);
 el('rect',{x:-9,y:-2,width:18,height:9,rx:3,fill:'#ffffff55'},body);
 b.armL=el('rect',{x:-22,y:-6,width:7,height:18,rx:3,fill:b.color,transform:'rotate(10 -18 -6)'},body);
 b.armR=el('rect',{x:15,y:-6,width:7,height:18,rx:3,fill:b.color,transform:'rotate(-10 18 -6)'},body);
 el('rect',{x:-15,y:-38,width:30,height:26,rx:10,fill:'#eef1f4',stroke:b.color,'stroke-width':2},body);
 el('rect',{x:-11,y:-32,width:22,height:12,rx:6,fill:'#1d2733'},body);
 b.eyes=[el('circle',{cx:-5,cy:-26,r:2.6,fill:'#7ff3ff'},body),el('circle',{cx:5,cy:-26,r:2.6,fill:'#7ff3ff'},body)];
 el('line',{x1:0,y1:-38,x2:0,y2:-48,stroke:'#56606b','stroke-width':2},body);
 b.lamp=el('circle',{cx:0,cy:-50,r:4.5,fill:LAMP[b.status]||'#999'},body);
 var e=el('text',{x:0,y:-58,'text-anchor':'middle','font-size':15},body);e.textContent=b.emoji;
 b.lbl=el('text',{'class':'lbl',x:0,y:46,'text-anchor':'middle','font-size':12,fill:'#2d2d2d'},gg);b.lbl.textContent=b.name.split(' ')[0];
 b.pk=el('g',{opacity:0},gg);el('rect',{x:-13,y:-2,width:26,height:20,rx:4,fill:'#fff',stroke:'#c9b88f'},b.pk);
 b.pkt=el('text',{x:0,y:13,'text-anchor':'middle','font-size':12},b.pk);
 b.bub=el('g',{opacity:0},gg);b.bubr=el('rect',{x:-90,y:-104,width:180,height:34,rx:12,fill:'#fff',stroke:'#d9cfb8'},b.bub);
 el('path',{d:'M-6 -71 L0 -62 L6 -71 Z',fill:'#fff',stroke:'#d9cfb8'},b.bub);
 b.bubt=el('text',{x:0,y:-82,'text-anchor':'middle','font-size':12,fill:'#222'},b.bub);
 if(b.status==='warn'||b.status==='bad'){var ex=el('g',{},gg);el('circle',{cx:20,cy:-40,r:9,fill:LAMP[b.status]},ex);var x=el('text',{x:20,y:-35.5,'text-anchor':'middle','font-size':13,'font-weight':700,fill:'#fff'},ex);x.textContent='!'}
 b.g=gg;gg.addEventListener('click',function(ev){ev.stopPropagation();show(b)});
}
function say(b,txt,ms){if(!txt)return;txt=txt.length>34?txt.slice(0,33)+'…':txt;b.bubt.textContent=txt;
 var w=Math.max(80,txt.length*6.4+20),sx=Math.max(8-(b.pos[0]-w/2),Math.min(0,1192-(b.pos[0]+w/2)));
 b.bubr.setAttribute('x',-w/2+sx);b.bubr.setAttribute('width',w);b.bubt.setAttribute('x',sx);b.bub.setAttribute('opacity',1);
 clearTimeout(b.bt);b.bt=setTimeout(function(){b.bub.setAttribute('opacity',0)},ms||3200)}
function door(id){var o=R[id];return [o[0]+W/2,o[1]<200?o[1]+H+18:o[1]-18]}
function lane(id){return R[id][1]<200?300:420}
function route(b,target){var a=door(b.dept),ly=lane(b.dept);
 if(target==='table'){var seat=[600+(Math.random()*300-150),ly<360?306:436];return [a,[a[0],ly],[seat[0],ly],seat,2600,[seat[0],ly],[a[0],ly],a,b.home]}
 if(target.dept===b.dept){var dd=[target.home[0]+(b.home[0]<=target.home[0]?-46:46),target.home[1]+8];return [[b.home[0],b.home[1]+8],dd,'drop',[b.home[0],b.home[1]+8],b.home]}
 var td=door(target.dept),tl=lane(target.dept),dest=[target.home[0]+(b.home[0]<=target.home[0]?-46:46),target.home[1]],go=[a,[a[0],ly]];
 if(tl!==ly){var cx=Math.abs(a[0]-600)>220?a[0]:Math.abs(td[0]-600)>220?td[0]:350;go.push([cx,ly],[cx,tl])}
 go.push([td[0],tl],td);var back=go.slice().reverse();return go.concat([dest,'drop'],back,[b.home])}
var FLOWS=[['zwiadowca','analityk','🔑','hasła'],['analityk','strateg','📋','ocenione hasła'],['strateg','autor','📝','temat artykułu'],
 ['strateg','tworca','🔑','hasła do posta'],['strateg','magnes','🔑','hasła do pinów'],['statystyki','planista','📊','wyniki postów'],
 ['statystyki','ksiegowy','📊','wyniki'],['ksiegowy','strateg','📒','skuteczność strategii'],['tworca','redaktor','📄','szkic posta'],
 ['redaktor','publikator','✅','gotowy post'],['autor','piny','📰','nowy artykuł'],['magnes','checklisty','🧲','ruch do zapisu'],
 ['straznik','raport','🛡️','wynik obchodu'],['podpowiada','autor','💡','rozbudowa'],['planista','tworca','🗓️','plan na jutro'],
 ['publikator','statystyki','🚀','nowy post'],['indeks','raport','🗂️','stan indeksu'],['tytuly','podpowiada','🏷️','nowy tytuł']];
FLOWS=FLOWS.filter(function(f){return byId[f[0]]&&byId[f[1]]});
function send(f){var b=byId[f[0]],t=byId[f[1]];if(!b||b.busy)return;b.busy=true;b.path=route(b,t);b.step=0;b.pkt.textContent=f[2];b.pk.setAttribute('opacity',1);
 b.onDrop=function(){b.pk.setAttribute('opacity',0);say(t,'📥 '+f[3],2600);say(b,'Przekazuję: '+f[3],2200)};say(b,'Niosę: '+f[3],2000)}
function meeting(){var free=bots.filter(function(b){return !b.busy});if(free.length<2)return;
 for(var i=0;i<2;i++){var b=free.splice(Math.floor(Math.random()*free.length),1)[0];b.busy=true;b.path=route(b,'table');b.step=0;b.pk.setAttribute('opacity',0);b.onDrop=null;say(b,'Na naradę!',1800)}}
var last=performance.now(),fi=0,tFlow=0,tTalk=0,tMeet=0;
function tick(now){var dt=Math.min(50,now-last);last=now;tFlow+=dt;tTalk+=dt;tMeet+=dt;
 if(tFlow>1700){tFlow=0;send(FLOWS[fi++%FLOWS.length])}
 if(tTalk>2600){tTalk=0;var b=bots[Math.floor(Math.random()*bots.length)];if(!b.busy&&b.lines.length)say(b,b.lines[Math.floor(Math.random()*b.lines.length)])}
 if(tMeet>15000){tMeet=0;meeting()}
 bots.forEach(function(b){var walking=false;
  if(b.path){var p=b.path[b.step];
   if(b.wait>0){b.wait-=dt}
   else if(p==='drop'){if(b.onDrop)b.onDrop();b.step++;b.wait=700}
   else if(typeof p==='number'){b.wait=p;b.step++}
   else{var dx=p[0]-b.pos[0],dy=p[1]-b.pos[1],d=Math.hypot(dx,dy),s=0.11*dt;walking=true;
    if(d<=s){b.pos=[p[0],p[1]];b.step++}else{b.pos=[b.pos[0]+dx/d*s,b.pos[1]+dy/d*s]}}
   if(b.step>=b.path.length){b.path=null;b.busy=false;b.pos=b.home.slice()}}
  var ph=now/120+b.home[0];
  b.g.setAttribute('transform','translate('+b.pos[0].toFixed(1)+','+(b.pos[1]+(walking?Math.abs(Math.sin(ph))*-3:0)).toFixed(1)+')');
  if(walking){b.legL.setAttribute('transform','translate(0,'+(Math.sin(ph)*3).toFixed(1)+')');b.legR.setAttribute('transform','translate(0,'+(-Math.sin(ph)*3).toFixed(1)+')');
   b.armL.setAttribute('transform','rotate('+(Math.sin(ph)*25).toFixed(0)+' -18 -6)');b.armR.setAttribute('transform','rotate('+(-Math.sin(ph)*25).toFixed(0)+' 18 -6)')}
  else{var ty=Math.sin(now/90+b.home[0])*8;b.armL.setAttribute('transform','rotate('+(150+ty).toFixed(0)+' -18 -6)');b.armR.setAttribute('transform','rotate('+(-150-ty).toFixed(0)+' 18 -6)');
   b.legL.removeAttribute('transform');b.legR.removeAttribute('transform');b.scr.setAttribute('opacity',(0.55+0.35*Math.abs(Math.sin(now/400+b.home[0]))).toFixed(2))}
  var blink=((now+b.home[0]*37)%3800)<130;b.eyes.forEach(function(e){e.setAttribute('r',blink?0.6:2.6)});
  if(b.status!=='ok')b.lamp.setAttribute('opacity',(0.4+0.6*Math.abs(Math.sin(now/300))).toFixed(2))});
 requestAnimationFrame(tick)}
if(!reduce)requestAnimationFrame(tick);else bots.forEach(function(b){b.armL.setAttribute('transform','rotate(150 -18 -6)');b.armR.setAttribute('transform','rotate(-150 18 -6)')});
var card=document.getElementById('botcard');
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function show(b){var d=deptBy[b.dept];say(b,b.lines[0]||D.status[b.status],3500);
 card.innerHTML='<h3>'+b.emoji+' '+esc(b.name)+' <small style="color:'+d.color+'">· '+esc(d.name)+'</small></h3>'+
 '<div class="role">'+esc(b.role)+'</div><div><b style="color:'+(LAMP[b.status])+'">● '+esc(D.status[b.status])+'</b>'+(b.last?' · ostatnio: '+esc(b.last):'')+'</div>'+
 (b.lines.length?'<ul>'+b.lines.map(function(l){return '<li>'+esc(l)+'</li>'}).join('')+'</ul>':'')+
 '<div class="chips">'+b.stats.map(function(s){return '<div><strong>'+esc(s[1]===null?'—':s[1])+'</strong><small>'+esc(s[0])+'</small></div>'}).join('')+'</div>'+
 '<p style="margin:10px 0 0"><label for="'+d.tab+'" style="color:'+d.color+';font-weight:700;cursor:pointer">Szczegóły w zakładce →</label></p>'}
})();
"""
