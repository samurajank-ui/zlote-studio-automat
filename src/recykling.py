"""Recykling najlepszych postów: temat, który u nas zadziałał, wraca po 3–17 tygodniach w innej formie i z nowym hakiem.

apply(days, posts, today) – wywoływane w learn.plan: wstawia recykling w weekend (najwyżej raz na 7 dni).
source(posts, date)       – oryginalny post do napisania od nowa (w main.generate).
"""
import datetime as dt
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
MIN_AGE, MAX_AGE = 21, 120  # dni od publikacji oryginału
MIN_REL = 1.3               # oryginał musi mieć wynik co najmniej 1,3× przeciętnego posta
EVERY = 7                   # najwyżej jeden recykling na tydzień
NEW_FORMAT = {"carousel": "reel", "reel": "carousel", "post": "carousel"}
DAYS = (5, 6)               # sobota, niedziela


def backfill_points(posts):
    """Punkty starszych postów odczytane z opisu (✅ …), póki pliki posta jeszcze są na stronie."""
    changed = False
    for p in posts:
        if p.get("points"):
            continue
        path = os.path.join(DOCS, "media", p["date"], "meta.json")
        if os.path.exists(path):
            cap = json.load(open(path, encoding="utf-8")).get("caption", "")
            pts = [x.strip() for x in re.findall(r"✅\s*(.+)", cap)][:3]
            if len(pts) == 3:
                p["points"] = pts
                changed = True
    return changed


def candidate(rated, posts, today):
    done = {p.get("recykling") for p in posts if p.get("recykling")}
    best = None
    for p in rated:
        age = (today - dt.date.fromisoformat(p["date"])).days
        if not (MIN_AGE <= age <= MAX_AGE) or p["rel"] < MIN_REL or p["format"] not in NEW_FORMAT:
            continue
        if p["date"] in done or p.get("recykling") or len(p.get("points") or []) < 3 or not p.get("hook"):
            continue
        if not best or p["rel"] > best["rel"]:
            best = p
    return best


def apply(days, rated, posts, today):
    """Zmienia jeden weekendowy dzień planu na recykling hitu. Zwraca datę oryginału albo None."""
    last = max((p["date"] for p in posts if p.get("recykling")), default=None)
    if any(v.get("recykling") for v in days.values()):
        return None
    c = candidate(rated, posts, today)
    if not c:
        return None
    for d, v in days.items():
        day = dt.date.fromisoformat(d)
        if day <= today or day.weekday() not in DAYS or v.get("format") == "offer" or v.get("moment"):
            continue
        if last and (day - dt.date.fromisoformat(last)).days < EVERY:
            continue
        days[d] = dict(v, format=NEW_FORMAT[c["format"]], ebook=c["ebook"], recykling=c["date"],
                       note=f"recykling hitu z {c['date'][8:]}.{c['date'][5:7]}")
        return c["date"]
    return None


def source(posts, date):
    return next((p for p in posts if p["date"] == date), None)


def extra_prompt(orig, fmt):
    return (f"RECYKLING HITU: ten temat zadziałał u nas bardzo dobrze (wcześniejszy hak: „{orig['hook']}”). "
            f"Napisz go od nowa jako {fmt}: zupełnie NOWY hak (inny niż poprzedni), te same fakty, świeże ujęcie "
            "i inny pierwszy akapit. Nie pisz, że to powtórka.")
