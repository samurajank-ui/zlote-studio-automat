"""Studio Złotka – Reels z maskotką Złotego Studia.

Złotek (assets/zlotek/wzor.png) stoi z boku, obok jest „ekran” z treścią, o której mówi.
Ujęcia: Złotek z lewej · zbliżenie · Złotek z prawej (odbity). Ruch spokojny (bez skakania):
gest ręką i przechylenie głowy na początku każdej kwestii, mruganie, usta w rytm prawdziwego głosu.
Postać animowana „na dwójkach” (15 klatek/s, jak w kreskówkach), film 30 klatek/s.

video(ebook, hook, points, outdir, day_index) -> (reel.mp4, reel_cover.jpg)
Włącznik: data/zlotek.json {"wlaczony": true}. Głos: ZLOTEK_VOICE (Gemini, domyślnie Puck),
zapasowo Piper pl_PL-darkman-medium; podwyższony na kreskówkowy (ZLOTEK_PITCH, domyślnie 1.12).
"""
import glob
import json
import math
import os
import random
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "out", "zlotek_klatki")
SANS = os.path.join(ROOT, "assets/fonts/DejaVuSans-Bold.ttf")
SERIF = os.path.join(ROOT, "assets/fonts/DejaVuSerif-Bold.ttf")
W, H, FPS = 1080, 1920, 30
INK, GOLD, GOLD_D, GREEN, CREAM = (17, 17, 17), (227, 167, 47), (176, 122, 18), (22, 64, 52), (251, 245, 232)


def enabled():
    try:
        with open(os.path.join(ROOT, "data", "zlotek.json"), encoding="utf-8") as f:
            return bool(json.load(f).get("wlaczony"))
    except Exception:
        return False


# ---------------------------------------------------------------- scenarzysta (serie)
# Każdy Reel to odcinek jednej z serii – powtarzalny format, który widz rozpoznaje i na który czeka.
SERIES = {
    "mit": {"label": "MIT CZY PRAWDA?",
            "rule": "Hak to popularne przekonanie odbiorców zadane jako pytanie (np. „Oszczędzanie tylko przy dużej pensji?”). "
                    "Pierwszy punkt zaczyna się od słowa „Mit:” albo „Prawda:” i wyjaśnia dlaczego – tylko na podstawie poradnika."},
    "blad": {"label": "BŁĄD, KTÓRY KOSZTUJE",
             "rule": "Hak nazywa częsty błąd odbiorców, który kosztuje ich pieniądze, czas albo szansę (np. „Ten błąd zjada Ci wypłatę”). "
                     "Punkty: na czym polega błąd, co zrobić zamiast, prosty pierwszy krok."},
    "zgadnij": {"label": "ZGADNIJ!",
                "rule": "Hak to pytanie-zagadka do odbiorcy, na które odpowiedź jest w poradniku (np. „Ile odłożysz w rok po 10 zł dziennie?”). "
                        "Pierwszy punkt to odpowiedź, kolejne – co z tego wynika. Liczby tylko z poradnika albo prostego rachunku."},
    "triki": {"label": "3 SZYBKIE TRIKI",
              "rule": "Hak obiecuje 3 konkretne triki na jeden problem odbiorcy (np. „3 triki na tańsze zakupy”). Punkty to te 3 triki."},
}
ORDER = ["mit", "triki", "zgadnij", "blad"]
NEXT = {}          # main.generate ustawia {"series": ..., "caption": ...} przed renderem
LAST_SCRIPT = {}   # scenariusz ostatniego filmu (pytanie trafia też do opisu posta)


def series_for(day_index):
    return ORDER[(day_index // 2) % len(ORDER)]


def series_prompt(series):
    x = SERIES[series]
    return (f"FORMAT: to scenariusz Reelsa z serii „{x['label']}” z maskotką marki – Złotkiem (wesoły, rysunkowy doradca w garniturze). "
            f"{x['rule']} Hak ma zatrzymać przewijanie w pierwszej sekundzie: konkretny, ciekawy, bez reklamy. "
            "Opis zakończ pytaniem do komentarzy i zachętą do zapisania Reelsa.")


# Charakter Złotka – jego styl mówienia, stały w każdym odcinku (jak u postaci z kreskówki).
CHARACTER = """KIM JEST ZŁOTEK: rysunkowy chłopak w czarnym garniturze ze złotym krawatem i złotą monetą w klapie – kumpel od pieniędzy, nie nauczyciel.
Optymista z lekkim cwaniackim błyskiem w oku, trochę dumny, że „zna się na złotówkach”. Nigdy nie poucza z góry i nie zawstydza –
sam przyznaje się do wpadek („też tak kiedyś miałem!”). Mówi krótko, energicznie, obrazowo, jak do kumpla.
JEGO POWIEDZONKA (użyj 1, najwyżej 2 na odcinek, naturalnie, nie zawsze te same):
- do widza czasem mówi „Złotko” (np. „Słuchaj, Złotko…”) – ciepło, najwyżej raz na odcinek,
- „Każda złotówka się liczy!”, „Grosz do grosza!”, „Złota zasada:”, „Zero ściemy.”, „Konkret, nie gadanie.”,
- „Uwaga, uwaga!”, „No dobra, konkret!”, „Serio, serio!”,
- zabawne porównania pieniędzy do życia codziennego (np. pensja jak lody w upał – znika, zanim się obejrzysz).
OTWARCIA SERII (intro zaczyna się od takiego otwarcia albo podobnego w tym stylu, potem hak):
- MIT CZY PRAWDA?: „Mit czy prawda, Złotko?”, „Czas na mit czy prawdę!”
- 3 SZYBKIE TRIKI: „Trzy triki, zero ściemy!”, „Złotek ma trzy triki!”
- ZGADNIJ!: „Zagadka od Złotka!”, „Uwaga, zagadka!”
- BŁĄD, KTÓRY KOSZTUJE: „Stop! Ten błąd kosztuje!”, „Uwaga, kosztowny błąd!”
CZEGO ZŁOTEK NIE ROBI: nie krzyczy, nie przesadza z wykrzyknikami, nie używa slangu z internetu ani angielskich wtrąceń,
nie żartuje z biedy ani z ludzi, nie obiecuje bogactwa."""
SIGNOFFS = ["Brzdęk!", "Złotek się kłania!", "Grosz do grosza – do następnego!", "Złota zasada: zapisz i wróć! Brzdęk!"]


# Drugi styl: „Skarbnik koronny” – dostojna staropolszczyzna mówiona śmiertelnie poważnie o przyziemnych sprawach.
# Śmieszy kontrast: rysunkowa postać + powaga kronikarza. Wybór: data/zlotek.json "styl" (kumpel | szlachcic), w próbce ZLOTEK_STYL.
NOBLE_CHARACTER = """KIM JEST ZŁOTEK: rysunkowy jegomość w czarnym garniturze ze złotą monetą w klapie, z urzędu Skarbnik Koronny Domowych Finansów.
Mówi DOSTOJNĄ STAROPOLSZCZYZNĄ, jak kronikarz albo herold na dworze – śmiertelnie poważnie, a mówi o sprawach przyziemnych
(paragon, lodówka, wypłata, rachunek za prąd). Śmieszy KONTRAST: wzniosły, poważny język o zwykłych sprawach. Złotek nigdy nie mruga do widza,
nie tłumaczy żartu i sam się z niego nie śmieje.
JĘZYK (z wyczuciem, 1–3 archaizmy na kwestię, reszta zrozumiała od razu):
- zwroty do widza bez wskazywania płci: „Mości Państwo”, „Szanowni Domownicy”, „dobrodzieje”; bez „Waćpan/Waćpanna”,
- słowa: zaiste, azaliż, wszelako, onegdaj, jeno, tedy, przeto, rzekłem, powiadam, mieszek (portfel), skarbiec (konto),
  dukaty/talary (pieniądze – zamiennie ze złotówkami), kram (sklep), spiżarnia, rachmistrz, fortel (trik), kronika, edykt, rada skarbnika,
- składnia podniosła, czasem szyk przestawny („Rzecz to wielce zdradliwa…”), pełne zdania, bez slangu, bez anglicyzmów, bez wykrzykników co zdanie.
ZASADA ZROZUMIAŁOŚCI: każda porada i liczba ma być jasna dla dzisiejszego widza – archaizm zdobi zdanie, nie zaciemnia faktu.
Nie wymyślaj fałszywej starej polszczyzny ani „rycerskiego” bełkotu. Żadnej przesady w stylu przebieranki – elegancja i powaga.
OTWARCIA SERII (intro zaczyna się od takiego otwarcia albo podobnego w tym stylu, potem hak):
- MIT CZY PRAWDA?: „Rozsądźmy rzecz, Mości Państwo: mit to czy prawda?”, „Przed trybunał skarbca staje dziś pogłoska…”
- 3 SZYBKIE TRIKI: „Trzy fortele godne królewskiego skarbnika.”, „Oto trzy fortele, spisane ku przestrodze.”
- ZGADNIJ!: „Zagadka z kronik skarbca.”, „Azaliż zgadniecie, Mości Państwo?”
- BŁĄD, KTÓRY KOSZTUJE: „Ostrzegam: błąd ten niejeden mieszek opróżnił.”, „Kronika odnotowuje błąd wielce kosztowny.”
CZEGO ZŁOTEK NIE ROBI: nie żartuje z biedy ani z ludzi, nie obiecuje bogactwa, nie poucza z wyższością – jest uprzejmy i życzliwy."""
NOBLE_HUMOR = """HUMOR (obowiązkowo, w tym stylu): jedno poważnie wygłoszone zdanie, które śmieszy kontrastem albo powagą wobec drobiazgu,
np. (nie kopiuj, wymyśl nowe): „Kronika odnotowuje: jogurt w głębi lodówki przeżył trzech królów.”,
„Rachunek za prąd przybył nieproszony, jako najeźdźca ze wschodu.”, „Wyprawa do kramu bez listy – czyn odważny, lecz nierozumny.”
Bez wulgaryzmów, polityki, żartów z biedy, wyglądu ani konkretnych osób."""
NOBLE_RHYME = """DZIŚ ODCINEK RYMOWANY: Złotek mówi jak w staropolskiej fraszce albo przysłowiu – parami rymów, z rytmem, poważnie
(np. „Kto kram bez listy nawiedza, z pustym mieszkiem wraca do siedzib.” – tylko lepiej i rymy dokładne).
Intro, każda kwestia i "bye" się rymują. Rymy nie mogą zmieniać faktów. Lepiej prosty, zgrabny rym niż na siłę."""

STYLES = {
    "kumpel": {"character": CHARACTER, "humor": None, "rhyme": None, "signoffs": SIGNOFFS,
               "voice": "Puck", "pitch": 1.12,
               "voice_style": "z energią i uśmiechem, jak wesoła postać z kreskówki, w żywym tempie, z naturalną intonacją",
               "end_q": "{q} Napisz w komentarzu! A po więcej – link w bio. {bye}",
               "end_tool": "{q} Napisz w komentarzu! A na zlotestudio.pl masz za darmo: {tool}. Link w bio! {bye}",
               "end_plain": "Więcej w poradniku {title}. Link w bio. {bye}",
               "bye_hint": "Brzdęk! Złotek się kłania!", "q_hint": "A Ty od czego zaczynasz?",
               "still": ["Słuchaj, Złotko – to się przyda!", "Kto zapisuje, ten nie żałuje!", "Konkret, nie gadanie. Zapisz!",
                         "Mój portfel jest jak cebula – otwieram i płaczę!", "Grosz do grosza, Złotko!",
                         "Pensja jak kot: przyjdzie, mrugnie i znika!"],
               "still_tool": "Złotko, policz to za darmo na mojej stronie!",
               "still_end": "Konkret, nie gadanie – więcej w poradniku!",
               "sign": "— Złotek 🪙 (każda złotówka się liczy!)"},
    "szlachcic": {"character": NOBLE_CHARACTER, "humor": NOBLE_HUMOR, "rhyme": NOBLE_RHYME,
                  "signoffs": ["Rzekłem.", "Kłaniam się nisko. Brzdęk.", "Tako rzecze Złotek.", "Niech mieszek Wasz pęcznieje. Rzekłem."],
                  "voice": "Charon", "pitch": 1.0, "tempo": 1.15,
                  "voice_style": "żwawo i płynnie, w tempie spikera radiowego, ale z absolutną powagą, niskim, dostojnym głosem, "
                                 "jak lektor starej kroniki filmowej albo herold na dworze królewskim; bez uśmiechu w głosie, bez długich pauz",
                  "end_q": "{q} Odpowiedzi oczekuję w komentarzach. Więcej mądrości – link w bio. {bye}",
                  "end_tool": "{q} Odpowiedzi oczekuję w komentarzach. Darmowy rachmistrz – {tool} – czeka na zlotestudio.pl. {bye}",
                  "end_plain": "Więcej mądrości w księdze {title}. Link w bio. {bye}",
                  "bye_hint": "Rzekłem. Brzdęk.", "q_hint": "Jakiż fortel Wy stosujecie, Mości Państwo?",
                  "still": ["Mości Państwo, zapiszcie to w kronikach.", "Mieszek pełny – duch spokojny. Rzekłem.",
                            "Zaiste, każdy grosz się liczy.", "Rada skarbnika: zapisz i wróć.",
                            "Kto liczy, ten nie żałuje. Rzekłem.", "Rachunek przybył nieproszony, jako najeźdźca."],
                  "still_tool": "Darmowy rachmistrz czeka na mej stronie, Mości Państwo.",
                  "still_end": "Więcej mądrości w księdze skarbnika.",
                  "sign": "— Złotek, Skarbnik Koronny 🪙"},
}


def style_name():
    env = os.environ.get("ZLOTEK_STYL")
    if env in STYLES:
        return env
    try:
        with open(os.path.join(ROOT, "data", "zlotek.json"), encoding="utf-8") as f:
            v = json.load(f).get("styl")
        return v if v in STYLES else "kumpel"
    except Exception:
        return "kumpel"


def style():
    return STYLES[style_name()]


SCRIPT_SCHEMA = {
    "type": "OBJECT",
    "properties": {"intro": {"type": "STRING"}, "lines": {"type": "ARRAY", "items": {"type": "STRING"}},
                   "verdict": {"type": "STRING"}, "question": {"type": "STRING"}, "bye": {"type": "STRING"}},
    "required": ["intro", "lines", "verdict", "question"],
}


def rhymes_today(day_index):
    """co trzeci odcinek Złotek mówi wierszykiem (ZLOTEK_RYMY=1/0 wymusza w próbce)"""
    env = os.environ.get("ZLOTEK_RYMY")
    if env in ("0", "1"):
        return env == "1"
    return (day_index // 2) % 3 == 1


HUMOR = """HUMOR ZŁOTKA (obowiązkowo): w odcinku musi paść jeden prawdziwy, krótki dowcip albo suchar związany z tematem
(gra słów, przekomarzanie się z widzem, śmieszne porównanie, autoironia Złotka) – taki, że widz się uśmiechnie i wyśle Reelsa znajomym.
Przykłady w jego stylu (nie kopiuj, wymyśl nowy): „Mój portfel jest jak cebula – jak go otwieram, to płaczę.”,
„Pensja przychodzi jak kot – na chwilę, i znowu jej nie ma.”, „Lista zakupów? Ja mam listę marzeń. Tylko konto o niej nie wie.”
Dowcip jest lekki i życzliwy: bez wulgaryzmów, polityki, żartów z biedy, wyglądu ani konkretnych osób."""
RHYME = """DZIŚ ODCINEK RYMOWANY: Złotek mówi wierszykiem, jak rymowanka z kreskówki. Intro, każda kwestia i "bye" mają się rymować
(pary rymów, rytm do czytania na głos, rymy dokładne po polsku, np. „wypłata – zapłata”, „grosz – kosz”, „plan – stan”).
Rymy nie mogą zmieniać faktów z napisów. Lepiej prosty, zgrabny rym niż długi i na siłę."""


def script(ebook, hook, points, series, caption="", rhyme=False):
    """Kwestie mówione przez Złotka (luźniej i zabawniej niż napisy na ekranie). Bez klucza – proste kwestie z punktów."""
    base = {"intro": hook, "lines": list(points), "verdict": "", "question": ""}
    S = style()
    try:
        import content
        out = content.from_gemini(f"""Jesteś scenarzystą krótkich, zabawnych Reelsów. Mówi Złotek – rysunkowa maskotka marki „Złote Studio”. Trzymaj się jego charakteru:
{S["character"]}

Seria: „{SERIES[series]['label']}”. Poradnik: „{ebook['title']}”.
Napis z hakiem na ekranie: {hook}
Napisy z punktami (po kolei): {' | '.join(points)}
Opis posta (dodatkowy kontekst): {caption[:900]}

Napisz, co Złotek MÓWI:
- "intro": pierwsza kwestia, max 85 znaków: krótkie otwarcie serii w stylu Złotka + hak (ten sam sens co napis, mówiony naturalnie); ma wciągnąć w 2 sekundy; w serii „ZGADNIJ!” zakończ pytaniem typu „Zgadniesz?”,
- "lines": dokładnie {len(points)} kwestie, każda max 85 znaków (jedno, dwa krótkie zdania), każda do jednego napisu po kolei; w jednej z nich krótki żart albo porównanie z życia w stylu Złotka,
- "verdict": w serii „MIT CZY PRAWDA?” dokładnie „MIT” albo „PRAWDA”, w innych seriach pusty tekst,
- "question": krótkie pytanie do widza do komentarzy, max 60 znaków, w stylu Złotka (np. „{S["q_hint"]}”),
- "bye": krótkie pożegnanie Złotka, max 50 znaków, w jego stylu{' i rymowane' if rhyme else ''} (np. „{S["bye_hint"]}”).
{S["humor"] or HUMOR}
{(S["rhyme"] or RHYME) if rhyme else ''}
Fakty, liczby i porady WYŁĄCZNIE z napisów i opisu powyżej – nic nie dopisuj od siebie. Bez nazw banków i produktów, bez obietnic.
Kwestie mają brzmieć dobrze czytane na głos: krótkie zdania, bez emoji, bez nawiasów, bez skrótów typu „np.”.""",
            schema=SCRIPT_SCHEMA, temperature=0.8,
            check=lambda o: isinstance(o.get("lines"), list) and len(o["lines"]) == len(points) and len(o.get("intro", "")) <= 130
            and all(len(x) <= 125 for x in o["lines"]))
        if out:
            out["verdict"] = out.get("verdict", "").strip().upper() if series == "mit" else ""
            if out["verdict"] not in ("MIT", "PRAWDA"):
                out["verdict"] = ""
            out["question"] = out.get("question", "").strip()[:80]
            return out
    except Exception as e:
        print("Scenarzysta Złotka:", e)
    if series == "mit":
        p0 = points[0].strip().lower() if points else ""
        base["verdict"] = "MIT" if p0.startswith("mit") else ("PRAWDA" if p0.startswith("prawda") else "")
    return base


def F(path, size):
    return ImageFont.truetype(path, size)


# ---------------------------------------------------------------- szkielet postaci
BOX = (236, 0, 1064, 1232)                       # cała postać z zapasem (nic nie ucina)
SIZE = (BOX[2] - BOX[0], BOX[3] - BOX[1])
SH_ = (760 - BOX[0], 552)                        # bark
NECK = (640 - BOX[0], 468)                       # szyja


def _poly(pts):
    return [(x - BOX[0], y) for x, y in pts]


def _mask(pts, blur=1.2):
    m = Image.new("L", SIZE, 0)
    ImageDraw.Draw(m).polygon(_poly(pts), fill=255)
    return m.filter(ImageFilter.GaussianBlur(blur)) if blur else m


HEAD = _mask([(300, -20), (792, -20), (792, 330), (770, 400), (735, 452), (560, 462), (450, 452), (360, 425), (330, 320)])
ARM = _mask([(738, 488), (796, 430), (796, 180), (1040, 170), (1040, 640), (840, 640), (800, 622), (758, 612)])
ARM_CUT = _mask([(752, 494), (796, 430), (796, 180), (1040, 170), (1040, 640), (840, 640), (800, 622), (770, 608)], 0)
HEAD_CUT = _mask([(300, -20), (792, -20), (792, 330), (770, 400), (735, 440), (560, 446), (452, 440), (364, 415), (330, 320)], 0)


def _part(img, m):
    out = img.copy()
    out.putalpha(Image.fromarray(np.minimum(np.array(img.split()[3]), np.array(m))))
    return out


def split(img):
    img = img.crop(BOX)
    body = img.copy()
    ba = np.array(body.split()[3]).astype(int)
    ba = np.minimum(ba, 255 - np.array(ARM_CUT))
    ba = np.minimum(ba, 255 - np.array(HEAD_CUT))
    body.putalpha(Image.fromarray(ba.astype("uint8")))
    return body, _part(img, HEAD), _part(img, ARM)


def pose(parts, arm=0.0, head=0.0):
    body, headp, armp = parts
    out = body.copy()
    out.alpha_composite(armp.rotate(arm, Image.BICUBIC, center=SH_))
    out.alpha_composite(headp.rotate(head, Image.BICUBIC, center=NECK))
    return out


def load_parts():
    files = glob.glob(os.path.join(CACHE, "z_m*_e*.png"))
    if len(files) < 10:
        os.makedirs(CACHE, exist_ok=True)
        subprocess.run([sys.executable, os.path.join(ROOT, "src", "zlotek_baza.py"), CACHE], check=True)
        files = glob.glob(os.path.join(CACHE, "z_m*_e*.png"))
    return {os.path.basename(f)[2:-4]: split(Image.open(f).convert("RGBA")) for f in files}


# ---------------------------------------------------------------- ruch
def step(u, w=7.0, z=0.9):
    """łagodna sprężyna: płynny ruch bez drgania"""
    if u <= 0:
        return 0.0
    wd = w * math.sqrt(1 - z * z)
    return 1 - math.exp(-z * w * u) * (math.cos(wd * u) + z * w / wd * math.sin(wd * u))


GESTS = [(5, 1.5, 0.6, 0.006), (-5, -2, -0.3, 0), (3, 1, 0, 0), (2, 0.5, 0.3, 0), (-8, 1.5, -0.8, 0.004), (4, -1, 0.2, 0)]


def keyed(keys, t):
    v = list(keys[0][1])
    for i in range(1, len(keys)):
        k = step(t - keys[i][0])
        for j in range(len(v)):
            v[j] += (keys[i][1][j] - keys[i - 1][1][j]) * k
    return v


# ---------------------------------------------------------------- głos
def voice_track(lines, outdir):
    """Nagrywa kwestie głosem Złotka i podwyższa go na kreskówkowy. Zwraca (wav, spany, silnik) albo None."""
    if os.environ.get("VOICE_ENGINE") == "off":
        return None
    import render
    import voice
    old = (voice.VOICE, voice.PIPER_VOICE)
    S = style()
    voice.VOICE = os.environ.get("ZLOTEK_VOICE") or S["voice"]
    voice.PIPER_VOICE = os.environ.get("ZLOTEK_PIPER_VOICE") or "pl_PL-darkman-medium"
    old_style = voice.STYLE
    voice.STYLE = S["voice_style"]
    try:
        vt = render._voice_track(lines, outdir, gap=0.3, lead=0.2)
    finally:
        voice.VOICE, voice.PIPER_VOICE, voice.STYLE = old[0], old[1], old_style
    if not vt:
        return None
    path, spans, engine = vt
    p = float(os.environ.get("ZLOTEK_PITCH") or S["pitch"])
    if abs(p - 1) > 0.01:
        hi = path.replace(".wav", "_z.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-af",
                        f"asetrate=44100*{p},aresample=44100,atempo={1 / p:.4f}", "-ac", "1", hi], check=True)
        os.replace(hi, path)
    tempo = float(os.environ.get("ZLOTEK_TEMPO") or S.get("tempo", 1.0))
    if abs(tempo - 1) > 0.01:  # szybciej bez zmiany wysokości głosu; czasy kwestii skracają się tak samo
        fast = path.replace(".wav", "_t.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-af", f"atempo={tempo:.4f}",
                        "-ar", "44100", "-ac", "1", fast], check=True)
        os.replace(fast, path)
        spans = [(a / tempo, b / tempo) for a, b in spans]
    return path, spans, engine


def mouth_levels(path, n_frames):
    """Głośność głosu w każdej klatce -> otwarcie ust 0..3."""
    with wave.open(path) as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
    hop = sr / FPS
    rms = np.array([np.sqrt(np.mean(a[int(i * hop):int((i + 1) * hop)] ** 2)) if int(i * hop) < len(a) else 0.0
                    for i in range(n_frames)])
    ref = np.percentile(rms[rms > 0], 92) if (rms > 0).any() else 1.0
    x = rms / max(ref, 1.0)
    lv = np.digitize(x, [0.12, 0.35, 0.65])
    # bez migotania: każde ustawienie trzyma się co najmniej 2 klatki
    for i in range(1, n_frames - 1):
        if lv[i] != lv[i - 1] and lv[i] != lv[i + 1]:
            lv[i] = lv[i - 1]
    return lv


# ---------------------------------------------------------------- grafika
SW, SH = 860, 640


def wrap(d, text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def fit(d, text, path, size, maxw, max_lines):
    while size > 26:
        f = F(path, size)
        lines = wrap(d, text, f, maxw)
        if len(lines) <= max_lines:
            return f, lines
        size -= 4
    f = F(path, size)
    return f, wrap(d, text, f, maxw)[:max_lines]


def pill(d, cx, cy, text, font, fill, ink, pad=26):
    w = d.textlength(text, font=font)
    h = font.size * 1.5
    d.rounded_rectangle([cx - w / 2 - pad, cy - h / 2, cx + w / 2 + pad, cy + h / 2], int(h / 2), fill=fill)
    d.text((cx, cy), text, font=font, fill=ink, anchor="mm")


def card_hook(text, label="ZŁOTA MYŚL"):
    im = Image.new("RGB", (SW, SH), GREEN)
    d = ImageDraw.Draw(im)
    if "ZGADNIJ" in label:
        d.text((SW - 120, SH - 140), "?", font=F(SERIF, 420), fill=(32, 84, 69), anchor="mm")
    pill(d, SW / 2, 86, label, F(SANS, 36), GOLD, INK)
    f, lines = fit(d, text, SERIF, 72, SW - 110, 4)
    lh = int(f.size * 1.22)
    y = 360 - lh * (len(lines) - 1) / 2
    for l in lines:
        d.text((SW / 2, y), l, font=f, fill=CREAM, anchor="mm")
        y += lh
    return im


def card_point(n, text):
    im = Image.new("RGB", (SW, SH), CREAM)
    d = ImageDraw.Draw(im)
    d.ellipse([SW / 2 - 56, 46, SW / 2 + 56, 158], fill=GREEN)
    d.text((SW / 2, 102), str(n), font=F(SERIF, 72), fill=GOLD, anchor="mm")
    f, lines = fit(d, text, SERIF, 62, SW - 110, 4)
    lh = int(f.size * 1.22)
    y = 370 - lh * (len(lines) - 1) / 2
    for l in lines:
        d.text((SW / 2, y), l, font=f, fill=INK, anchor="mm")
        y += lh
    return im


def card_cta(ebook, question=""):
    im = Image.new("RGB", (SW, SH), GREEN)
    d = ImageDraw.Draw(im)
    top = 40
    if question:
        f, lines = fit(d, question, SERIF, 50, SW - 90, 2)
        for l in lines:
            d.text((SW / 2, top + f.size * 0.6), l, font=f, fill=GOLD, anchor="mm")
            top += int(f.size * 1.2)
        d.text((SW / 2, top + 26), "↓ napisz w komentarzu ↓", font=F(SANS, 30), fill=CREAM, anchor="mm")
        top += 70
    try:
        c = Image.open(os.path.join(ROOT, ebook["cover"])).convert("RGB")
        c.thumbnail((300, SH - top - 30))
        im.paste(c, (50, top + (SH - top - c.height) // 2))
        x0 = 50 + c.width + 36
    except Exception:
        x0 = 60
    f, lines = fit(d, ebook["title"], SERIF, 42, SW - x0 - 40, 3)
    y = top + 30
    for l in lines:
        d.text((x0, y), l, font=f, fill=CREAM)
        y += int(f.size * 1.22)
    d.text((x0, y + 14), f"Poradnik PDF · {ebook['price']}", font=F(SANS, 30), fill=GOLD)
    d.rounded_rectangle([x0, y + 70, SW - 40, y + 136], 33, fill=GOLD)
    d.text(((x0 + SW - 40) / 2, y + 103), "link w bio", font=F(SANS, 32), fill=INK, anchor="mm")
    return im


def card_tool(tool, question=""):
    """plansza końcowa z darmowym narzędziem ze strony"""
    im = Image.new("RGB", (SW, SH), GREEN)
    d = ImageDraw.Draw(im)
    top = 36
    if question:
        f, lines = fit(d, question, SERIF, 46, SW - 90, 2)
        for l in lines:
            d.text((SW / 2, top + f.size * 0.6), l, font=f, fill=GOLD, anchor="mm")
            top += int(f.size * 1.2)
        d.text((SW / 2, top + 22), "↓ napisz w komentarzu ↓", font=F(SANS, 28), fill=CREAM, anchor="mm")
        top += 66
    pill(d, SW / 2, top + 40, "DARMOWE NARZĘDZIE", F(SANS, 32), GOLD, INK)
    f, lines = fit(d, tool["name"], SERIF, 56, SW - 100, 2)
    y = top + 110
    for l in lines:
        d.text((SW / 2, y + f.size * 0.6), l, font=f, fill=CREAM, anchor="mm")
        y += int(f.size * 1.2)
    f2, lines = fit(d, tool["card"], SANS, 30, SW - 120, 3)
    y += 10
    for l in lines:
        d.text((SW / 2, y + 18), l, font=f2, fill=(214, 226, 218), anchor="mm")
        y += int(f2.size * 1.3)
    d.rounded_rectangle([SW / 2 - 300, SH - 96, SW / 2 + 300, SH - 30], 33, fill=GOLD)
    d.text((SW / 2, SH - 63), "zlotestudio.pl · link w bio", font=F(SANS, 32), fill=INK, anchor="mm")
    return im


def background(label="ZŁOTEK RADZI"):
    bg = Image.new("RGBA", (W, H), CREAM + (255,))
    d = ImageDraw.Draw(bg)
    d.rectangle([0, 1640, W, H], fill=(240, 226, 196, 255))
    d.rectangle([0, H - 130, W, H], fill=(29, 43, 37, 255))
    d.text((W / 2, H - 65), "zlotestudio.pl", font=F(SANS, 40), fill=(240, 194, 90), anchor="mm")
    pill(d, W / 2, 128, label, F(SANS, 40), GREEN, (240, 194, 90), 34)
    return bg


def progress(canvas, k):
    """pasek postępu na górze – widz widzi, że to krótkie i dogląda do końca"""
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([60, 52, W - 60, 64], 6, fill=(225, 212, 182, 255))
    d.rounded_rectangle([60, 52, 60 + max(12, (W - 120) * k), 64], 6, fill=GOLD + (255,))


def word_times(line, span):
    """czas każdego słowa w kwestii (proporcjonalnie do długości słowa)"""
    words = line.split()
    wts = [len(w) + 2 for w in words]
    tot, a, (s, e) = sum(wts), 0, span
    out = []
    for w, x in zip(words, wts):
        out.append((w, s + (e - s) * a / tot))
        a += x
    return out


def chunks(wt, most=7):
    """kwestia podzielona na równe kawałki do dymka (max 7 słów)"""
    if not wt:
        return []
    k = math.ceil(len(wt) / most)
    size = math.ceil(len(wt) / k)
    return [wt[i:i + size] for i in range(0, len(wt), size)]


def bubble(canvas, words, t, box, tail, appear):
    """dymek jak w komiksie z napisami (aktualne słowo na złoto) – większość ludzi ogląda bez dźwięku"""
    x0, y0, x1 = box
    d = ImageDraw.Draw(canvas)
    f = F(SANS, 46)
    tw = x1 - x0 - 50
    lines, cur = [], []
    for w, wt in words:
        if cur and d.textlength(" ".join(c[0] for c in cur + [(w, wt)]), font=f) > tw:
            lines.append(cur)
            cur = []
        cur.append((w, wt))
    lines += [cur] if cur else []
    lh = 58
    h = lh * len(lines) + 46
    k = step(appear, 14, 0.6) if appear < 1 else 1.0
    cx, cy = (x0 + x1) / 2, y0 + h / 2
    sc = 0.6 + 0.4 * k
    bx0, by0, bx1, by1 = cx - (x1 - x0) / 2 * sc, cy - h / 2 * sc, cx + (x1 - x0) / 2 * sc, cy + h / 2 * sc
    if tail is None:
        d.rounded_rectangle([bx0, by0, bx1, by1], 44, fill=(255, 255, 255, 255), outline=INK, width=7)
    else:
        _tail(d, tail, x0, bx0, bx1, by0, by1, cy)
    if k < 0.6:
        return
    _bubble_text(d, lines, t, f, lh, cx, y0)


def _tail(d, tail, x0, bx0, bx1, by0, by1, cy):
    tx = (bx0 + 20, cy + 10) if tail[0] < x0 else (bx1 - 20, cy + 10)
    d.polygon([(tx[0], tx[1] - 34), (tx[0], tx[1] + 30), tail], fill=(255, 255, 255, 255), outline=INK)
    d.line([(tx[0], tx[1] - 34), tail, (tx[0], tx[1] + 30)], fill=INK, width=7)
    d.rounded_rectangle([bx0, by0, bx1, by1], 44, fill=(255, 255, 255, 255), outline=INK, width=7)
    d.polygon([(tx[0] + (6 if tail[0] < x0 else -6), tx[1] - 26), (tx[0] + (6 if tail[0] < x0 else -6), tx[1] + 22),
               (tx[0] + (2 if tail[0] < x0 else -2), tx[1])], fill=(255, 255, 255, 255))


def _bubble_text(d, lines, t, f, lh, cx, y0):
    y = y0 + 23 + lh / 2
    for ln in lines:
        full = " ".join(c[0] for c in ln)
        x = cx - d.textlength(full, font=f) / 2
        for w, wt in ln:
            col = GOLD_D if wt <= t < wt + 0.38 else (INK if wt <= t else (150, 140, 120))
            d.text((x, y), w, font=f, fill=col, anchor="lm")
            x += d.textlength(w + " ", font=f)
        y += lh


def stamp(canvas, verdict, cx, cy, u):
    """pieczątka MIT! / PRAWDA! wbijana na ekran"""
    if u <= 0:
        return
    col = (196, 48, 40) if verdict == "MIT" else (30, 128, 70)
    f = F(SANS, 120)
    txt = verdict + "!"
    im = Image.new("RGBA", (760, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([20, 20, 740, 240], 30, outline=col + (255,), width=16, fill=(255, 255, 255, 215))
    d.text((380, 132), txt, font=f, fill=col + (255,), anchor="mm")
    sc = max(0.05, 1.8 - 0.8 * step(u, 16, 0.55))
    im = im.resize((int(760 * sc * 0.5), int(260 * sc * 0.5)), Image.LANCZOS).rotate(-9, Image.BICUBIC, expand=True)
    canvas.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


# ---------------------------------------------------------------- efekty dźwiękowe (syntezowane, bez licencji)
SR = 44100


def _env(n, a=0.004, r=None):
    t = np.arange(n) / SR
    e = np.minimum(1, t / a)
    return e * (np.exp(-t / r) if r else 1)


def sfx_track(dur, events, path):
    out = np.zeros(int(SR * (dur + 1)))
    rng = np.random.default_rng(7)
    for kind, t0 in events:
        if kind == "whoosh":
            n = int(SR * 0.32)
            x = rng.standard_normal(n)
            x = np.convolve(x, np.ones(9) / 9, mode="same") * np.sin(np.linspace(0, np.pi, n)) ** 2 * 0.22
        elif kind == "pop":
            n = int(SR * 0.09)
            tt = np.arange(n) / SR
            x = np.sin(2 * np.pi * (700 - 3500 * tt) * tt) * _env(n, 0.002, 0.03) * 0.35
        elif kind == "ding":
            n = int(SR * 0.9)
            tt = np.arange(n) / SR
            x = (np.sin(2 * np.pi * 1318 * tt) + 0.5 * np.sin(2 * np.pi * 1976 * tt)) * _env(n, 0.003, 0.28) * 0.22
        else:  # thump – pieczątka
            n = int(SR * 0.25)
            tt = np.arange(n) / SR
            x = np.sin(2 * np.pi * (140 - 200 * tt) * tt) * _env(n, 0.002, 0.07) * 0.6
            x[:400] += rng.standard_normal(400) * 0.25 * np.linspace(1, 0, 400)
        i = int(t0 * SR)
        out[i:i + len(x)] += x[:len(out) - i]
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(out, -1, 1) * 32000).astype(np.int16).tobytes())
    return path


def draw_screen(canvas, img, x, y, k=1.0, prev=None):
    fr = Image.new("RGBA", (SW + 40, SH + 40), (0, 0, 0, 0))
    ImageDraw.Draw(fr).rounded_rectangle([0, 0, SW + 39, SH + 39], 40, fill=INK)
    canvas.alpha_composite(fr, (x - 20, y - 20))
    if prev is not None and k < 1:   # przesunięcie slajdu
        both = Image.new("RGB", (SW, SH))
        e = 1 - (1 - k) ** 3
        both.paste(prev, (int(-SW * e), 0))
        both.paste(img, (int(SW * (1 - e)), 0))
        img = both
    m = Image.new("L", (SW, SH), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, SW - 1, SH - 1], 26, fill=255)
    canvas.paste(img, (x, y), m)


def place(canvas, img, feet, height, lean=0.0, st=0.0, mirror=False):
    if mirror:
        img = ImageOps.mirror(img)
    s = height / img.height
    img = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lay.alpha_composite(img, (int(feet[0] - img.width / 2), int(feet[1] - img.height)))
    px, py = feet
    sy, sx = 1 + st, 1 - 0.8 * st
    r = math.radians(-lean if mirror else lean)
    c, sn = math.cos(r), math.sin(r)
    a_, b_, d_, e_ = c / sx, sn / sx, -sn / sy, c / sy
    lay = lay.transform((W, H), Image.AFFINE, (a_, b_, px - a_ * px - b_ * py, d_, e_, py - d_ * px - e_ * py), Image.BICUBIC)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([px - height * 0.2, py - 22, px + height * 0.2, py + 18], fill=(0, 0, 0, 55))
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    canvas.alpha_composite(lay)


def closeup(ch, t, text):
    bg = Image.new("RGBA", (W, H), (240, 210, 145, 255))
    d = ImageDraw.Draw(bg)
    for i in range(24):
        a0 = i * 15 + t * 4
        p = [(W / 2, 980)] + [(W / 2 + 1600 * math.cos(math.radians(a)), 980 + 1600 * math.sin(math.radians(a))) for a in (a0, a0 + 7.5)]
        d.polygon(p, fill=(246, 225, 170, 255))
    face = ch.crop((330 - BOX[0], 0, 1000 - BOX[0], 1100))
    s = (1450 / face.width) * (1.0 + 0.04 * min(1, t / 1.6))
    face = face.resize((int(face.width * s), int(face.height * s)), Image.LANCZOS)
    bg.alpha_composite(face, ((W - face.width) // 2, 330))
    f, lines = fit(d, text, SANS, 58, W - 200, 4)
    lh = int(f.size * 1.25)
    h = lh * len(lines) + 56
    d.rounded_rectangle([70, 90, W - 70, 90 + h], 36, fill=(255, 255, 255, 245), outline=INK, width=7)
    for i, l in enumerate(lines):
        d.text((W / 2, 90 + 28 + lh / 2 + i * lh), l, font=f, fill=INK, anchor="mm")
    return bg


# ---------------------------------------------------------------- Złotek w postach (obrazki)
STILL_LINES = STYLES["kumpel"]["still"]   # aktualne dymki: style()["still"]


def still(ebook, headline, bubble_text, path, tool=None, size=(1080, 1350), seed=0):
    """Obrazek z Złotkiem: duży napis u góry, Złotek z dymkiem, obok okładka poradnika albo darmowe narzędzie."""
    Wd, Hd = size
    parts = load_parts()
    rnd = random.Random(seed)
    g = GESTS[rnd.randrange(len(GESTS))]
    ch = pose(parts["m1_eo" if rnd.random() < 0.5 else "m0_eo"], g[0], g[1])
    im = Image.new("RGBA", size, CREAM + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, Hd - 120, Wd, Hd], fill=(240, 226, 196, 255))
    pill(d, Wd / 2, 62, "ZŁOTEK RADZI", F(SANS, 34), GREEN, (240, 194, 90), 30)
    f, lines = fit(d, headline, SERIF, 78, Wd - 120, 4)
    lh = int(f.size * 1.18)
    y = 120
    for l in lines:
        d.text((Wd / 2, y + lh / 2), l, font=f, fill=INK, anchor="mm")
        y += lh
    top = y + 30
    hch = Hd - 40 - top
    s_ = hch / ch.height
    c2 = ch.resize((int(ch.width * s_), int(ch.height * s_)), Image.LANCZOS)
    feet_x = int(Wd * 0.27)
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([feet_x - hch * 0.2, Hd - 62, feet_x + hch * 0.2, Hd - 22], fill=(0, 0, 0, 55))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    im.alpha_composite(c2, (int(feet_x - c2.width / 2), Hd - 40 - c2.height))
    # dymek
    x0, x1 = int(Wd * 0.53), Wd - 40
    by = top + 10
    bw = x1 - x0
    fb, bl = fit(d, bubble_text, SANS, 44, bw - 50, 3)
    bh = int(fb.size * 1.25) * len(bl) + 44
    tail = (int(Wd * 0.47), by + bh + 40)
    _tail(d, tail, x0 + 1, x0, x1, by, by + bh, by + bh / 2)
    yy = by + 22
    for l in bl:
        d.text(((x0 + x1) / 2, yy + fb.size * 0.62), l, font=fb, fill=INK, anchor="mm")
        yy += int(fb.size * 1.25)
    # karta: narzędzie albo okładka
    cy0 = by + bh + 40
    if tool:
        card = card_tool(tool)
    else:
        card = card_cta(ebook)
    cw = bw
    chh = int(card.height * cw / card.width)
    room = Hd - 60 - cy0
    if chh > room:
        cw, chh = int(cw * room / chh), room
    card = card.resize((cw, chh), Image.LANCZOS)
    m = Image.new("L", card.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, cw - 1, chh - 1], 22, fill=255)
    d.rounded_rectangle([x1 - cw - 8, cy0 - 8, x1 + 8, cy0 + chh + 8], 28, fill=INK)
    im.paste(card, (x1 - cw, cy0), m)
    im.convert("RGB").save(path, quality=92)
    return path


# ---------------------------------------------------------------- film
def video(ebook, hook, points, outdir, day_index=0):
    import render
    global LAST_SCRIPT
    os.makedirs(outdir, exist_ok=True)
    plan = dict(NEXT)
    NEXT.clear()
    series = plan.get("series") if plan.get("series") in SERIES else series_for(day_index)
    label = SERIES[series]["label"]
    parts = load_parts()
    points = list(points[:3])
    rhyme = rhymes_today(day_index)
    sc = script(ebook, hook, points, series, plan.get("caption", ""), rhyme)
    q = sc.get("question", "")
    S = style()
    bye = (sc.get("bye") or "").strip()[:70] or S["signoffs"][(day_index // 2) % len(S["signoffs"])]
    tool = plan.get("tool")
    if tool:   # reklama darmowego narzędzia ze strony zamiast poradnika
        end_line = S["end_tool"].format(q=q, tool=tool["name"], bye=bye)
    elif q:
        end_line = S["end_q"].format(q=q, bye=bye)
    else:
        end_line = S["end_plain"].format(title=ebook["title"], bye=bye)
    end_line = " ".join(end_line.split())
    spoken = [sc["intro"]] + sc["lines"] + [end_line]
    LAST_SCRIPT = {"rhyme": rhyme, "tool": (tool or {}).get("name"), "series": series, "label": label, "question": q, "verdict": sc.get("verdict", ""), "spoken": spoken}
    print(f"Złotek – seria „{label}”, kwestie: {spoken}")
    vt = voice_track(spoken, outdir)
    if vt:
        voice_path, spans, engine = vt
        print("Złotek – lektor:", engine)
    else:
        print("Złotek bez lektora")
        voice_path, spans, t = None, [], 0.2
        for line in spoken:
            d = max(2.0, min(5.5, len(line) / 15))
            spans.append((t, t + d))
            t += d + 0.3
    dur = round(spans[-1][1] + 1.4, 2)
    n = int(dur * FPS)
    lv = mouth_levels(voice_path, n) if voice_path else None
    rnd = random.Random(day_index)

    starts = [max(0.0, s - 0.2) for s, _ in spans]
    starts[0] = 0.0
    seg_of = lambda t: max(i for i, s in enumerate(starts) if s <= t)
    shots = ["L", "L", "C", "R", "L"]
    cards = [card_hook(hook, label)] + [card_point(i + 1, p) for i, p in enumerate(points)] + [card_tool(tool, q) if tool else card_cta(ebook, q)]
    keys = [(0.0, (0, 0, 0, 0))] + [(starts[i] + 0.05, GESTS[i % len(GESTS)]) for i in range(len(starts))] + [(dur - 1.0, (2, 0, 0, 0))]
    blinks, b = [], 1.2
    while b < dur:
        blinks.append(b)
        b += rnd.uniform(2.4, 4.4)
    talk_rand = [3, 1, 2, 0, 3, 2, 1, 3, 0, 2]
    bg = background()
    words = [chunks(word_times(line, span)) for line, span in zip(spoken, spans)]
    verdict = sc.get("verdict", "")
    v_at = starts[1] + 0.35 if verdict and len(starts) > 1 else None
    events = [("pop", 0.02)] + [("whoosh", starts[i]) for i in range(1, len(starts))]
    if v_at is not None:
        events.append(("thump", v_at))
    events.append(("ding", starts[-1] + 0.25))
    sfx = sfx_track(dur, events, os.path.join(outdir, "sfx.wav"))

    out = os.path.join(outdir, "reel.mp4")
    silent = os.path.join(outdir, "reel_v.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high",
                           "-crf", "20", silent], stdin=subprocess.PIPE)
    ch_cache, thumb = None, None
    for fi in range(n):
        t = fi / FPS
        if fi % 2 == 0 or ch_cache is None:      # postać „na dwójkach”
            arm, head, lean, st = keyed(keys, t)
            talking = any(a < t < z for a, z in spans)
            if talking:
                head += 0.6 * math.sin(2 * math.pi * 1.1 * t)
            if lv is not None:
                m = int(lv[fi])
            else:
                m = talk_rand[(fi // 4) % len(talk_rand)] if talking else 0
            e = "c" if any(x <= t < x + 0.13 for x in blinks) else "o"
            ch_cache = (pose(parts[f"m{m}_e{e}"], arm, head), lean, st)
        ch, lean, st = ch_cache
        si = seg_of(t)
        shot = shots[si] if si < len(shots) else "L"
        k = min(1, (t - starts[si]) / 0.3) if si > 0 else 1
        prev = cards[si - 1] if si > 0 and shots[si - 1] != "C" else None
        if shot == "C":
            img = closeup(ch, t - starts[si], points[1] if len(points) > 1 else hook)
        else:
            img = bg.copy()
            if shot == "R":
                draw_screen(img, cards[si], 40, 230, k, prev)
                place(img, ch, (800, 1690), 900, lean, st, mirror=True)
            else:
                draw_screen(img, cards[si], 180, 230, k, prev)
                place(img, ch, (290, 1690), 900, lean, st)
            if v_at is not None and si == 1:
                stamp(img, verdict, 800, 775, t - v_at)
        # dymek z napisami: bieżący kawałek kwestii
        cks = words[si] if si < len(words) else []
        if cks and t < spans[si][1] + 0.5:
            cur = [c for c in cks if c[0][1] <= t + 0.05]
            ck = cur[-1] if cur else cks[0]
            appear = (t - starts[si]) if si else 1.0   # hak od pierwszej klatki
            if shot == "C":
                bubble(img, ck, t, (90, 1400, W - 90), None, appear)
            elif shot == "R":
                bubble(img, ck, t, (35, 930, 505), (560, 1180), appear)
            else:
                bubble(img, ck, t, (575, 930, 1045), (540, 1180), appear)
        progress(img, t / dur)
        rgb = img.convert("RGB")
        if thumb is None and t >= min(1.2, spans[0][1]):
            thumb = rgb.copy()
        ff.stdin.write(rgb.tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg (obraz) nie zadziałał")

    music = render._music(day_index)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", silent]
    fade = f"afade=t=out:st={dur - 1.5:.2f}:d=1.5"
    ins, fl = [], []
    if voice_path:
        cmd += ["-i", voice_path]
        ins.append("vo")
        fl.append(f"[{len(ins)}:a]aformat=channel_layouts=stereo,apad,atrim=0:{dur}[vo]")
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
        ins.append("mu")
        fl.append(f"[{len(ins)}:a]volume={0.10 if voice_path else 0.45},atrim=0:{dur},{fade},aformat=channel_layouts=stereo[mu]")
    cmd += ["-i", sfx]
    ins.append("fx")
    fl.append(f"[{len(ins)}:a]volume=0.8,aformat=channel_layouts=stereo,apad,atrim=0:{dur}[fx]")
    fl.append("".join(f"[{x}]" for x in ins) + f"amix=inputs={len(ins)}:duration=longest:normalize=0,atrim=0:{dur}[a]")
    cmd += ["-filter_complex", ";".join(fl), "-map", "0:v", "-map", "[a]"]
    cmd += ["-t", str(dur), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    os.remove(sfx)
    os.remove(silent)
    if voice_path:
        os.remove(voice_path)
    cover = os.path.join(outdir, "reel_cover.jpg")
    (thumb or rgb).save(cover, quality=90)
    return out, cover


if __name__ == "__main__":
    # próbka: python3 src/zlotek.py <id_poradnika> <katalog>  (ZLOTEK_SERIA=mit|triki|zgadnij|blad)
    # Z kluczem Gemini tekst powstaje tak jak w automacie (content.make + scenarzysta), bez klucza – przykładowy.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(ROOT, "data", "ebooks.json"), encoding="utf-8") as f:
        brand = json.load(f)
    eb = next(b for b in brand["ebooks"] if b["id"] == (sys.argv[1] if len(sys.argv) > 1 else "oszczedzanie"))
    seria = os.environ.get("ZLOTEK_SERIA") or "mit"
    hook = "Oszczędzanie ma sens tylko przy dużej pensji?"
    pts = ["Mit: liczy się nawyk, nie wielkość pensji.", "Nawet 50 zł miesięcznie to 600 zł po roku.",
           "Ustaw automatyczny przelew w dniu wypłaty."]
    cap = ""
    if os.environ.get("GEMINI_API_KEY"):
        import content
        ch = content.book_chunks(eb["id"])
        frag = random.choice(ch) if ch else None
        tx = content.make(brand, eb, eb["tips"][random.randrange(len(eb["tips"]))], "reel", frag, extra=series_prompt(seria))
        hook, pts, cap = tx["hook"], tx["points"], tx["caption"]
    NEXT.update(series=seria, caption=cap)
    print(video(eb, hook, pts, sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "out", "zlotek_probka"), 0))
    print("Pytanie do opisu:", LAST_SCRIPT.get("question"))
