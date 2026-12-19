"""Sekcja raportu „🧪 3 testy nowych dróg zarobku” (start 19.12.2026, decyzja po ok. 8 tygodniach).

Test 1 – Empik Selfpublishing (EPUB z workflow epub.yml), test 2 – płatne arkusze (data/arkusze.json, przyciski
na stronach narzędzi), test 3 – angielskie printables (src/english.py, /en/, rss-en.xml).
Ani Empik, ani EcomFly nie dają automatowi danych o sprzedaży – liczby z ich paneli wpisuje się po teście
(symulacja: tools/symulacja_sciezek.py).
"""
import datetime as dt
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = dt.date(2026, 12, 19)
WEEKS = 8


def _load(name, default):
    p = os.path.join(ROOT, "data", name)
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def status(today=None):
    today = today or dt.date.today()
    ark = _load("arkusze.json", {"arkusze": []})["arkusze"]
    live = [a for a in ark if a.get("url", "").startswith("https://")]
    en = _load("en.json", {})
    pins_due = pins_all = 0
    try:
        import english
        due, allp = english.schedule(today)
        pins_due, pins_all = len(due), len(allp)
    except Exception:
        pass
    return {"day": (today - START).days, "decision": START + dt.timedelta(weeks=WEEKS), "ark": ark, "live": live,
            "pins_due": pins_due, "pins_all": pins_all, "ml": bool(en.get("ml_form"))}


def section(today=None):
    s = status(today)
    left = (s["decision"] - (today or dt.date.today())).days
    bar = min(100, max(0, round(100 * s["day"] / (WEEKS * 7))))
    ark_rows = "".join(f'<li>{"✅" if a in s["live"] else "⏳"} {html.escape(a["name"])} ({html.escape(a["price"])})'
                       + ("" if a in s["live"] else " – czeka na link z EcomFly (zgłoszenie „📦 Podłącz pakiet”)") + "</li>" for a in s["ark"])
    card = lambda t, body: f'<div style="flex:1;min-width:240px;background:#fff;border:1px solid #e6dcc3;border-radius:14px;padding:14px 16px"><b>{t}</b>{body}</div>'
    return f"""<section><h2>🧪 3 testy nowych dróg zarobku</h2>
<p class="note">Start 19.12.2026 · dzień {max(0, s['day'])} z {WEEKS * 7} · decyzja ok. {s['decision'].strftime('%d.%m.%Y')}
{f'(za {left} dni)' if left > 0 else '– czas zebrać wyniki i przeliczyć symulację'}.</p>
<div style="background:#eee6d2;border-radius:8px;height:10px;margin:6px 0 14px"><div style="width:{bar}%;height:10px;border-radius:8px;background:#c9a24a"></div></div>
<div style="display:flex;gap:14px;flex-wrap:wrap">
{card('1 · Empik Selfpublishing (EPUB)', '<p class="note">Pliki: Actions → „EPUB dla Empiku (test 1)” → paczka na hasło. Wgrywasz 2–3 tytuły w panelu Empiku.</p>'
      '<p class="note"><b>Co mierzymy:</b> sprzedane sztuki i przychód w panelu Empiku. Automat ich nie widzi – zapisz je po teście.</p>')}
{card('2 · Pakiet „Domowe finanse” (PL)', f'<ul style="margin:6px 0 6px 18px;padding:0;font-size:14px">{ark_rows}</ul>'
      '<p class="note">Osobne płatne arkusze odłożone (trudne na telefonie). <b>Co mierzymy:</b> sprzedaż pakietu w EcomFly (znacznik utm_campaign=pakiet).</p>')}
{card('3 · Angielskie printables', f'<p class="note">Strona zlotestudio.pl/en/ · piny w kanale rss-en.xml: <b>{s["pins_due"]} z {s["pins_all"]}</b>'
      f' · zapis na maila: {"włączony ✅" if s["ml"] else "wyłączony (opcjonalny)"}.</p>'
      '<p class="note"><b>Co mierzymy:</b> w aplikacji Pinterest (Statystyki) wyświetlenia, zapisy i kliknięcia pinów z tablicy po angielsku. '
      'Próg sensu: ok. 100+ kliknięć w 8 tygodni.</p>')}
</div></section>"""
