"""Podłączenie pakietu (dawniej płatnych arkuszy): czyta zgłoszenie „📦 Podłącz pakiet” i wpisuje link do data/arkusze.json.

Uruchamiane przez .github/workflows/arkusz.yml (env ISSUE_BODY, REPORT). Ramkę na stronach narzędzi robi narzedzia._sheet_box.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "arkusze.json")
SHOP = re.compile(r"^https://[a-z0-9.-]*ecomfly\.store/\S+$")


def fields(body):
    out, key = {}, None
    for line in (body or "").splitlines():
        if line.startswith("### "):
            key = line[4:].strip().lower(); out[key] = ""
        elif key and line.strip() and line.strip() != "_No response_":
            out[key] = (out[key] + " " + line.strip()).strip()
    return out


def apply(body):
    f = fields(body)
    sid = ((f.get("który produkt") or f.get("który arkusz", "")).split("–")[0]).strip()
    link = (f.get("link do produktu w ecomfly") or f.get("link do arkusza w ecomfly", "")).strip()
    price = next((v for k, v in f.items() if k.startswith("cena")), "").strip()
    data = json.load(open(PATH, encoding="utf-8"))
    item = next((a for a in data["arkusze"] if a["id"] == sid), None)
    if not item:
        return False, f"Nie rozpoznaję produktu „{sid}”."
    if link.lower() == "usuń" or link.lower() == "usun":
        item["url"] = ""
        msg = f"Zdjęto **{item['name']}** ze strony."
    elif SHOP.match(link):
        item["url"] = link.split("?")[0]
        item.setdefault("since", __import__("datetime").date.today().isoformat())
        if re.match(r"^\d+([,.]\d+)?\s*zł$", price):
            item["price"] = price
        extra = ("\n\nPakiet ma też własną stronę: https://zlotestudio.pl/pakiet-domowe-finanse/ , ramki na stronach poradników z pakietu "
                 "i na stronie głównej oraz 2 piny." if item.get("bundle") else "")
        msg = (f"Gotowe ✅ **{item['name']}** ({item['price']}) ma teraz ramkę na kalkulatorach: "
               + ", ".join(f"https://zlotestudio.pl/narzedzia/{t}/" for t in item["tools"])
               + extra + "\n\nStrona odświeży się w ciągu kilku minut. Wyniki testu zobaczysz w raporcie (zakładka z testami).")
    else:
        return False, "Link musi prowadzić do sklepu EcomFly (https://...ecomfly.store/p/...)."
    json.dump(data, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return True, msg


if __name__ == "__main__":
    ok, msg = apply(os.environ.get("ISSUE_BODY", ""))
    print(msg)
    if os.environ.get("REPORT"):
        open(os.environ["REPORT"], "w", encoding="utf-8").write(msg + "\n")
    sys.exit(0 if ok else 3)
