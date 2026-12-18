"""Kalibracja redaktora postów.

Redaktor (AI) ocenia każdy post przed publikacją: hak, wartość, ocena ogólna.
Ten moduł sprawdza po fakcie, czy te oceny w ogóle przewidują prawdziwe wyniki
(learn.rated → „rel”, 1,0 = przeciętny post z tego okresu) i uczy redaktora:
  * liczy korelację (Spearman) każdej oceny z wynikiem,
  * wskazuje, która ocena najlepiej przewiduje sukces (hak czy wartość) – na nią
    redaktor ma patrzeć najsurowiej i przy niej wymagamy poprawki,
  * zbiera przykłady pomyłek: posty wysoko ocenione, które przepadły, i nisko ocenione,
    które zaskoczyły – trafiają do promptu redaktora jako lekcja.
Działa dopiero od MIN_N ocenionych postów z wynikami – wcześniej tylko zbiera dane.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.join(ROOT, "data", "redaktor.json")
MIN_N = 8


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a, b):
    if len(a) < 3:
        return None
    ra, rb = _ranks(a), _ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = sum((x - ma) ** 2 for x in ra) ** 0.5
    vb = sum((y - mb) ** 2 for y in rb) ** 0.5
    return round(cov / (va * vb), 2) if va and vb else 0.0


def run(today=None):
    import learn
    now = today or learn.today()
    posts = load(learn.POSTS, [])
    rows = [p for p in learn.rated(posts, now) if isinstance(p.get("review"), dict) and isinstance(p["review"].get("score"), int)]
    res = {"updated": now.isoformat(), "n": len(rows), "need": MIN_N}
    if len(rows) < MIN_N:
        res["status"] = "zbiera"
        res["note"] = ""
    else:
        rel = [p["rel"] for p in rows]
        corr = {k: spearman([p["review"].get(k, 0) for p in rows], rel) for k in ("score", "hook", "value")}
        res["corr"] = corr
        best = max(("hook", "value"), key=lambda k: corr[k] if corr[k] is not None else -9)
        res["focus"] = best if (corr[best] or 0) >= 0.2 else None
        hi = [p for p in rows if p["review"]["score"] >= 8]
        lo = [p for p in rows if p["review"]["score"] < 8]
        res["rel_hi"] = round(sum(p["rel"] for p in hi) / len(hi), 2) if hi else None
        res["rel_lo"] = round(sum(p["rel"] for p in lo) / len(lo), 2) if lo else None
        rw = [p for p in rows if p["review"].get("rewritten")]
        res["rel_rewritten"] = round(sum(p["rel"] for p in rw) / len(rw), 2) if rw else None
        flops = sorted((p for p in rows if p["review"]["score"] >= 8 and p["rel"] < 0.75), key=lambda p: p["rel"])[:3]
        hits = sorted((p for p in rows if p["review"]["score"] <= 7 and p["rel"] > 1.3), key=lambda p: -p["rel"])[:3]
        res["flops"] = [{"hook": p.get("hook", ""), "score": p["review"]["score"], "rel": round(p["rel"], 2)} for p in flops]
        res["hits"] = [{"hook": p.get("hook", ""), "score": p["review"]["score"], "rel": round(p["rel"], 2)} for p in hits]
        c = corr["score"] if corr["score"] is not None else 0
        res["status"] = "trafny" if c >= 0.35 else ("słaby" if c >= 0.1 else "nietrafny")
        lines = [f"KALIBRACJA (na {len(rows)} naszych postach z prawdziwymi wynikami): "
                 f"Twoje dotychczasowe oceny {'dobrze' if c >= 0.35 else ('słabo' if c >= 0.1 else 'prawie wcale nie')} przewidywały wyniki (korelacja {c})."]
        if res["focus"] == "hook":
            lines.append("U nas o wyniku decyduje przede wszystkim HAK – oceniaj go najsurowiej; ogólnikowy hak = maks. 6.")
        elif res["focus"] == "value":
            lines.append("U nas o wyniku decyduje przede wszystkim WARTOŚĆ do zapisania – oceniaj ją najsurowiej; brak konkretu = maks. 6.")
        if flops:
            lines.append("Te haki oceniłeś wysoko, a przepadły – nie nagradzaj podobnych: " + " | ".join(f"„{f['hook']}”" for f in res["flops"]))
        if hits:
            lines.append("Te haki oceniłeś nisko, a zadziałały świetnie – doceniaj podobne: " + " | ".join(f"„{h['hook']}”" for h in res["hits"]))
        res["note"] = "\n".join(lines)
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    return res


def note():
    return load(STORE, {}).get("note", "")


def focus():
    return load(STORE, {}).get("focus")


def health_item():
    d = load(STORE, {})
    if not d:
        return None
    if d.get("status") == "zbiera":
        return ("info", "Kalibracja redaktora", f"zbiera dane: {d['n']}/{d['need']} ocenionych postów z wynikami")
    c = d.get("corr", {})
    txt = (f"oceny redaktora vs. wyniki: korelacja {c.get('score')} ({d['status']}); hak {c.get('hook')}, wartość {c.get('value')}"
           + (f"; redaktor skupia się na: {'haku' if d.get('focus') == 'hook' else 'wartości'}" if d.get("focus") else ""))
    return ("ok" if d["status"] != "nietrafny" else "warn", "Kalibracja redaktora", txt)


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
