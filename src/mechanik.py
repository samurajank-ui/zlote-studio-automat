"""Mechanik – niezależny bot naprawczy (workflow mechanik.yml, co godzinę).

Nadzorca działa wewnątrz codziennego przebiegu; Mechanik patrzy z zewnątrz na WSZYSTKIE zadania w GitHub Actions:
1. Zadania zakończone błędem: czyta log, rozpoznaje przyczynę i – tylko tam, gdzie to bezpieczne – uruchamia je ponownie
   (raz). Codziennego posta nie powtarza: ten sam co 15 minut sprawdza, czy post wyszedł, i sam ponawia (learn.gate),
   więc powtórka mogłaby dać podwójną publikację.
2. Ciche awarie w udanych przebiegach (kroki z continue-on-error): błędy w kodzie, wygasłe tokeny, brak AI.
3. Zawieszone zadania (ponad 4 h) – zatrzymuje je.
4. Strona: nieudana publikacja albo strona nie odpowiada – uruchamia ponownie publikację.
5. Uszkodzone pliki z danymi (data/*.json) – przywraca ostatnią poprawną wersję z historii repozytorium.
6. Limit AI: gdy codzienne boty dostają odmowy modelu, a Wydawca pisze poradnik – Wydawca zwalnia (mniej rozdziałów dziennie).
7. Czego nie da się naprawić automatem (token, błąd w kodzie, powtarzająca się awaria) – jedno zbiorcze zgłoszenie
   „🔧 Mechanik: potrzebna Twoja pomoc” z instrukcją krok po kroku. Zgłoszenie zamyka się samo po 3 spokojnych dniach.
Stan: data/mechanik.json (sekcja w raporcie, robot w Ekosystemie). Nadzorca pilnuje, czy Mechanik działa.
"""
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
STORE = os.path.join(DATA, "mechanik.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "samurajank-ui/zlote-studio-automat")
SITE = "https://zlotestudio.pl/"
WINDOW_H = 26          # ile godzin wstecz przeglądamy zadania
STUCK_H = 4            # zadanie dłuższe niż tyle godzin uznajemy za zawieszone
QUIET_DAYS = 3         # po tylu dniach bez problemów zgłoszenie do właścicielki zamyka się samo
ASK_AGAIN_DAYS = 7     # ten sam problem przypominamy najwcześniej po tylu dniach
ISSUE_TITLE = "🔧 Mechanik: potrzebna Twoja pomoc"

# co wolno robić z nieudanym zadaniem danego workflow
POLICY = {
    "codziennie.yml": {"name": "Codzienny post", "rerun": None,
                       "why": "codzienny post sam ponawia się co 15 minut – powtórka mogłaby opublikować post 2 razy"},
    "odpowiedzi.yml": {"name": "Checklisty i opinie", "rerun": None, "why": "uruchamia się samo co 20 minut"},
    "strona.yml": {"name": "Publikacja strony", "rerun": "any"},
    "testy.yml": {"name": "Testy narzędzi", "rerun": "transient"},
    "wydawca.yml": {"name": "Wydawca", "rerun": "transient"},
    "arkusz.yml": {"name": "Arkusze (podłączenie linku)", "rerun": "setup"},
    "epub.yml": {"name": "EPUB dla Empiku", "rerun": None, "why": "uruchamiana ręcznie"},
    "katalog.yml": {"name": "Katalogowy", "rerun": "setup"},  # sam opisuje swoje błędy w zgłoszeniu; powtarzamy tylko przygotowanie
    "makieta.yml": {"name": "Makieta (podgląd)", "rerun": None, "why": "uruchamiana ręcznie"},
    "klucz.yml": {"name": "Klucz do ebooków", "rerun": None, "why": "jednorazowa, uruchamiana ręcznie"},
}
SKIP = {"mechanik.yml"}

BOTCMD = {"learn": "Statystyki, plan i raport", "generate": "Tworzenie posta", "lead": "Post z checklistą",
          "gsc": "Google podpowiada", "biuro": "Biuro słów kluczowych", "warsztat": "Warsztat", "magnes": "Magnes ruchu",
          "blog": "Blog i strona", "publish": "Publikacja IG/FB/Pinterest", "indexnow": "IndexNow", "strona": "Przebudowa strony"}

TRANSIENT = re.compile(r"ECONNRESET|Connection reset|ETIMEDOUT|timed? ?out|502 Bad Gateway|503 Service Unavailable|"
                       r"500 Internal Server Error|Could not resolve host|Temporary failure in name resolution|"
                       r"lost communication with the server|The runner has received a shutdown|Failed to create deployment|"
                       r"Deployment request failed|failed to push some refs|\[rejected\]|fetch first|cannot lock ref|"
                       r"RemoteDisconnected|IncompleteRead|Unable to download|Response status code does not indicate success|"
                       r"rate limit exceeded|was canceled|Service Unavailable|Bad Gateway", re.I)
TOKEN = re.compile(r"OAuthException|Error validating access token|Session has expired|access token[^\n]{0,40}(expired|invalid)|"
                   r"HTTP Error 401|\b401\b[^\n]{0,30}Unauthorized|invalid_token|Invalid OAuth", re.I)
NO_AI = re.compile(r"Gemini niedostępne|limit modelu|RESOURCE_EXHAUSTED")
TS = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?")


# ------------------------------------------------------------------ pomocnicze

def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default
    except Exception:
        return default


def flag(name):
    """Wartość flagi Mechanika dla innych botów (np. wydawca_rozdzialy) albo None."""
    f = load(STORE, {}).get("flags", {}).get(name)
    if f and f.get("until", "") >= dt.date.today().isoformat():
        return f.get("val")
    return None


def gh(path, method="GET", fields=None, raw=False):
    """Zapytanie do API GitHuba przez `gh api` (token z GH_TOKEN)."""
    if method != "GET" and os.environ.get("MECHANIK_DRY"):  # próba bez działań (testy)
        print(f"Mechanik [próba]: {method} {path} {json.dumps(fields or {}, ensure_ascii=False)[:150]}")
        return {}
    cmd = ["gh", "api", "-X", method, path]
    for k, v in (fields or {}).items():
        cmd += ["-f", f"{k}={v}"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])
    if raw:
        return r.stdout
    return json.loads(r.stdout) if r.stdout.strip() else {}


def job_log(job_id):
    """Log zadania. `gh api` odmawia wypisania logów z kodami kolorów, więc pobieramy je curlem
    (curl przy przekierowaniu do magazynu logów nie przesyła dalej tokenu)."""
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not tok:
        return gh(f"repos/{REPO}/actions/jobs/{job_id}/logs", raw=True)
    r = subprocess.run(["curl", "-sSfL", "--max-time", "90", "-H", f"Authorization: Bearer {tok}",
                        "-H", "Accept: application/vnd.github+json", f"https://api.github.com/repos/{REPO}/actions/jobs/{job_id}/logs"],
                       capture_output=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[:200])
    return re.sub(r"\x1b\[[0-9;]*m", "", r.stdout.decode("utf-8", "replace"))


def _t(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def _clean(line):
    return TS.sub("", line).strip()


def sections(log):
    """Log zadania podzielony na kroki: [(polecenie z nagłówka „Run …”, linie)]."""
    out, cur, lines = [], "start", []
    for ln in log.splitlines():
        c = _clean(ln)
        if c.startswith("##[group]Run "):
            out.append((cur, lines))
            cur, lines = c[len("##[group]Run "):], []
        else:
            lines.append(c)
    out.append((cur, lines))
    return out


def bot_of(cmd):
    m = re.search(r"src/main\.py (\w[\w-]*)", cmd) or re.search(r"src/(\w+)\.py", cmd)
    if m:
        return BOTCMD.get(m.group(1), m.group(1))
    return cmd[:40]


def classify(lines):
    """(rodzaj, linia) – rodzaj: kod / token / ai / chwilowe / None."""
    text = "\n".join(lines)
    if "Traceback (most recent call last)" in text:
        i = max(i for i, l in enumerate(lines) if l.startswith("Traceback (most recent call last)"))
        exc = next((l for l in lines[i + 1:] if re.match(r"^[\w.]+(Error|Exception|Exit|Interrupt)\b", l)), "")
        if exc and not TRANSIENT.search(exc):
            return "kod", exc[:220]
        if exc:
            return "chwilowe", exc[:220]
    m = TOKEN.search(text)
    if m:
        return "token", next((l for l in lines if TOKEN.search(l)), m.group(0))[:220]
    m = NO_AI.search(text)
    if m:
        return "ai", next((l for l in lines if NO_AI.search(l)), m.group(0))[:220]
    m = TRANSIENT.search(text)
    if m:
        return "chwilowe", next((l for l in lines if TRANSIENT.search(l)), m.group(0))[:220]
    err = next((l for l in reversed(lines) if l.startswith("##[error]")), "")
    return None, err[9:][:220]


def token_name(line, bot):
    s = (line + " " + bot).lower()
    if "pinterest" in s:
        return "PINTEREST_TOKEN"
    if "mailerlite" in s:
        return "MAILERLITE_KEY"
    if any(x in s for x in ("oauth", "facebook", "instagram", "graph", "meta", "ig/fb", "statystyki")):
        return "META_TOKEN"
    return "token"


HOW = {
    "PINTEREST_TOKEN": "Wygasł token Pinteresta. Wejdź na developers.pinterest.com → My apps → Twoja aplikacja → wygeneruj nowy token, "
                       "potem na GitHubie: Settings → Secrets and variables → Actions → PINTEREST_TOKEN → Update i wklej (tylko tam, nie w czacie).",
    "META_TOKEN": "Wygasł token Meta (Instagram/Facebook). Wygeneruj nowy w Meta for Developers (Graph API Explorer → token strony, "
                  "najlepiej „never expires”), potem GitHub: Settings → Secrets and variables → Actions → META_TOKEN → Update.",
    "MAILERLITE_KEY": "Klucz MailerLite nie działa. MailerLite → Integracje → API → wygeneruj nowy token, potem GitHub: "
                      "Settings → Secrets and variables → Actions → MAILERLITE_KEY → Update.",
    "token": "Któryś klucz/token został odrzucony. Sprawdź w GitHub: Settings → Secrets and variables → Actions, który wygasł.",
    "kod": "To błąd w kodzie bota – automat go nie poprawi. Pozostałe boty działają dalej. Otwórz nową rozmowę z Claude, wklej "
           "tools/PROMPT-NOWA-ROZMOWA.txt i napisz: „Mechanik zgłasza błąd:” + treść z tego komentarza.",
    "powtórka": "Zadanie nie udało się także po ponownym uruchomieniu. Jeśli powtórzy się jutro – przekaż ten komentarz Claude'owi.",
    "strona": "Strona zlotestudio.pl nie odpowiada mimo ponownej publikacji. Sprawdź, czy domena jest opłacona i czy w GitHub: "
              "Settings → Pages nie ma ostrzeżenia. Jeśli nie wiesz – przekaż ten komentarz Claude'owi.",
    "testy": "Testy darmowych narzędzi nie przechodzą – któreś narzędzie na stronie może liczyć źle. Przekaż ten komentarz Claude'owi.",
}


# ------------------------------------------------------------------ główny przebieg

class Mechanik:
    def __init__(self, now=None):
        self.now = now or dt.datetime.now(dt.timezone.utc)
        self.today = self.now.date().isoformat()
        self.st = load(STORE, {})
        self.st.setdefault("incidents", [])
        self.st.setdefault("seen", [])
        self.st.setdefault("asked", {})
        self.st.setdefault("flags", {})
        self.st["flags"] = {k: v for k, v in self.st["flags"].items() if v.get("until", "") >= self.today}
        self.before = json.dumps({k: v for k, v in self.st.items() if k not in ("checked_at",)}, sort_keys=True, ensure_ascii=False)
        self.human = []     # (klucz, tytuł, treść) – do zgłoszenia
        self.notes = []

    # --- dziennik
    def seen(self, key):
        return key in self.st["seen"]

    def mark(self, key):
        self.st["seen"] = (self.st["seen"] + [key])[-400:]

    def incident(self, key, wf, bot, kind, msg, action, status, run_url=""):
        self.st["incidents"] = (self.st["incidents"] + [{"key": key, "date": self.today, "time": self.now.strftime("%H:%M"),
                                                         "workflow": wf, "bot": bot, "kind": kind, "msg": msg[:220],
                                                         "action": action, "status": status, "run": run_url}])[-80:]
        print(f"Mechanik: [{status}] {wf} / {bot}: {kind} – {msg[:120]} → {action}")

    def ask(self, key, title, body):
        last = self.st["asked"].get(key)
        if last and (dt.date.fromisoformat(self.today) - dt.date.fromisoformat(last)).days < ASK_AGAIN_DAYS:
            return
        self.human.append((key, title, body))

    # --- 1. nieudane zadania
    def runs(self):
        since = (self.now - dt.timedelta(hours=WINDOW_H)).strftime("%Y-%m-%dT%H:%M:%SZ")
        out = []
        for page in (1, 2, 3):
            d = gh(f"repos/{REPO}/actions/runs?per_page=100&page={page}&created=>={since}")
            out += d.get("workflow_runs", [])
            if len(d.get("workflow_runs", [])) < 100:
                break
        return out

    def check_failed(self, runs):
        by_wf = {}
        for r in runs:
            by_wf.setdefault(os.path.basename(r.get("path", "")), []).append(r)
        for r in runs:
            wf = os.path.basename(r.get("path", ""))
            if wf in SKIP or r.get("status") != "completed" or r.get("conclusion") not in ("failure", "timed_out", "startup_failure"):
                continue
            key = f"run:{r['id']}:{r.get('run_attempt', 1)}"
            if self.seen(key):
                continue
            self.mark(key)
            pol = POLICY.get(wf, {"name": r.get("name", wf), "rerun": "transient"})
            later_ok = any(x["id"] != r["id"] and x.get("conclusion") == "success" and x["created_at"] > r["created_at"]
                           for x in by_wf.get(wf, []))
            kind, line, bot, failed_step = None, "", pol["name"], ""
            try:
                jobs = gh(f"repos/{REPO}/actions/runs/{r['id']}/jobs").get("jobs", [])
                for j in jobs:
                    if j.get("conclusion") not in ("failure", "timed_out"):
                        continue
                    failed_step = next((s["name"] for s in j.get("steps", []) if s.get("conclusion") == "failure"), "")
                    log = job_log(j["id"])
                    for cmd, lines in sections(log):
                        if any(l.startswith("##[error]") or "Traceback" in l for l in lines):
                            kind, line = classify(lines)
                            bot = bot_of(cmd) if cmd != "start" else pol["name"]
                            break
                    if not kind and r.get("conclusion") == "timed_out":
                        kind, line = "chwilowe", "przekroczony czas zadania"
                    break
            except Exception as e:
                line = f"nie udało się odczytać logu ({e})"
            url = r.get("html_url", "")
            kind = kind or ("chwilowe" if r.get("conclusion") == "startup_failure" else "nieznane")
            if later_ok:
                self.incident(key, pol["name"], bot, kind, line or failed_step, "kolejne uruchomienie się udało", "naprawione", url)
                continue
            rr = pol.get("rerun")
            setup = failed_step.startswith(("Set up", "Run actions/", "Narzędzia", "Przeglądarka"))
            if rr == "setup":  # tylko awaria przygotowania, zanim bot cokolwiek zrobił
                rr = "any" if setup else None
            if kind == "token":
                name = token_name(line, bot)
                self.incident(key, pol["name"], bot, "token", line, "zgłoszenie do Ciebie", "czeka na Ciebie", url)
                self.ask(f"token:{name}", f"{name} nie działa", HOW[name] + f"\n\nGdzie: {pol['name']} → {bot}\nBłąd: `{line}`\n{url}")
            elif rr and r.get("run_attempt", 1) < 2 and (rr == "any" or kind == "chwilowe" or (kind == "nieznane" and setup)):
                try:
                    gh(f"repos/{REPO}/actions/runs/{r['id']}/rerun-failed-jobs", "POST")
                    self.incident(key, pol["name"], bot, kind, line or failed_step, "uruchomione ponownie", "naprawiam", url)
                    self.st.setdefault("pending", {})[str(r["id"])] = {"key": key, "wf": pol["name"], "bot": bot, "msg": line[:200]}
                except Exception as e:
                    self.incident(key, pol["name"], bot, kind, line, f"ponowne uruchomienie nie wyszło ({e})", "czeka na Ciebie", url)
                    self.ask(f"rerun:{wf}", f"{pol['name']} – awaria", HOW["powtórka"] + f"\nBłąd: `{line}`\n{url}")
            elif kind == "kod" or wf == "testy.yml":
                k = "testy" if wf == "testy.yml" else "kod"
                self.incident(key, pol["name"], bot, k, line or failed_step, "zgłoszenie do Ciebie", "czeka na Ciebie", url)
                self.ask(f"{k}:{wf}:{line[:60]}", f"{pol['name']} – błąd w kodzie ({bot})", HOW[k] + f"\n\nBłąd: `{line}`\n{url}")
            elif r.get("run_attempt", 1) >= 2:
                self.incident(key, pol["name"], bot, kind, line or failed_step, "nie udało się także po powtórce", "czeka na Ciebie", url)
                self.ask(f"rerun:{wf}", f"{pol['name']} – awaria mimo powtórki", HOW["powtórka"] + f"\n\nBłąd: `{line}`\n{url}")
            else:
                why = pol.get("why", "")
                self.incident(key, pol["name"], bot, kind, line or failed_step, "obserwuję" + (f" ({why})" if why else ""), "obserwuję", url)

    def check_pending(self):
        """Zadania uruchomione ponownie godzinę temu: udało się?"""
        for rid, p in list(self.st.get("pending", {}).items()):
            try:
                r = gh(f"repos/{REPO}/actions/runs/{rid}")
            except Exception:
                continue
            if r.get("status") != "completed":
                continue
            ok = r.get("conclusion") == "success"
            for inc in reversed(self.st["incidents"]):
                if inc["key"] == p["key"]:
                    inc["status"] = "naprawione" if ok else "czeka na Ciebie"
                    inc["action"] += " → udało się" if ok else " → znów błąd"
                    break
            if ok:
                self.notes.append(f"{p['wf']}: naprawione ponownym uruchomieniem")
            else:
                self.mark(f"run:{rid}:{r.get('run_attempt', 2)}")  # drugiej powtórki nie robimy
                self.ask(f"rerun:{p['wf']}", f"{p['wf']} – awaria mimo powtórki", HOW["powtórka"] + f"\n\nBłąd: `{p['msg']}`\n{r.get('html_url', '')}")
            del self.st["pending"][rid]

    # --- 2. ciche awarie w udanym codziennym przebiegu
    def check_silent(self, runs):
        for r in runs:
            if os.path.basename(r.get("path", "")) != "codziennie.yml" or r.get("conclusion") != "success":
                continue
            try:
                jobs = gh(f"repos/{REPO}/actions/runs/{r['id']}/jobs").get("jobs", [])
            except Exception:
                continue
            for j in jobs:
                if j.get("name") != "post" or j.get("conclusion") != "success":
                    continue
                key = f"job:{j['id']}"
                if self.seen(key):
                    continue
                try:
                    log = job_log(j["id"])
                except Exception as e:
                    print("Mechanik: log niedostępny:", e)
                    continue
                self.mark(key)
                url = r.get("html_url", "")
                for cmd, lines in sections(log):
                    if not cmd.startswith("python"):
                        continue
                    kind, line = classify(lines)
                    bot = bot_of(cmd)
                    if kind == "kod":
                        self.incident(key + ":" + bot, "Codzienny post", bot, "kod", line, "pozostałe boty działały dalej; zgłoszenie", "czeka na Ciebie", url)
                        self.ask(f"kod:{bot}:{line[:60]}", f"{bot} – błąd w kodzie", HOW["kod"] + f"\n\nBot: {bot}\nBłąd: `{line}`\n{url}")
                    elif kind == "token":
                        name = token_name(line, bot)
                        self.incident(key + ":" + bot, "Codzienny post", bot, "token", line, "zgłoszenie do Ciebie", "czeka na Ciebie", url)
                        self.ask(f"token:{name}", f"{name} nie działa", HOW[name] + f"\n\nGdzie: {bot}\nBłąd: `{line}`\n{url}")
                    elif kind == "ai":
                        self.incident(key + ":" + bot, "Codzienny post", bot, "ai", line, "tekst zapasowy; Wydawca zwalnia", "obserwuję", url)
                        self.st["flags"]["wydawca_rozdzialy"] = {"val": 2, "until": (self.now.date() + dt.timedelta(days=7)).isoformat(),
                                                                 "why": f"{bot}: brak AI (limit modelu) {self.today}"}

    # --- 3. zawieszone zadania
    def check_stuck(self, runs):
        for r in runs:
            if r.get("status") not in ("in_progress", "queued") or os.path.basename(r.get("path", "")) in SKIP:
                continue
            start = _t(r.get("run_started_at") or r.get("created_at"))
            if start and self.now - start > dt.timedelta(hours=STUCK_H):
                key = f"stuck:{r['id']}"
                if self.seen(key):
                    continue
                self.mark(key)
                name = POLICY.get(os.path.basename(r.get("path", "")), {}).get("name", r.get("name", ""))
                try:
                    gh(f"repos/{REPO}/actions/runs/{r['id']}/cancel", "POST")
                    self.incident(key, name, name, "zawieszone", f"trwało ponad {STUCK_H} h", "zatrzymane (zwolniło kolejkę)", "naprawione", r.get("html_url", ""))
                except Exception as e:
                    self.incident(key, name, name, "zawieszone", f"trwało ponad {STUCK_H} h", f"nie udało się zatrzymać ({e})", "obserwuję")

    # --- 4. strona
    def check_site(self):
        code = None
        try:
            req = urllib.request.Request(SITE, headers={"User-Agent": "ZloteStudio-Mechanik/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                code = r.status
        except urllib.error.HTTPError as e:
            code = e.code
        except Exception as e:
            code = str(e)[:80]
        dep_bad = False
        try:
            deps = gh(f"repos/{REPO}/deployments?environment=github-pages&per_page=1")
            if deps:
                stt = gh(f"repos/{REPO}/deployments/{deps[0]['id']}/statuses?per_page=1")
                dep_bad = bool(stt) and stt[0].get("state") in ("failure", "error")
        except Exception as e:
            print("Mechanik: publikacje strony niedostępne:", e)
        bad = code != 200 or dep_bad
        site = self.st.setdefault("site", {})
        if not bad:
            if site.get("bad_since"):
                self.notes.append("Strona znów działa")
            self.st["site"] = {"ok": self.today}
            return
        site.setdefault("bad_since", self.now.isoformat(timespec="minutes"))
        what = f"odpowiedź {code}" if code != 200 else "ostatnia publikacja nieudana"
        if site.get("fix") != self.today:
            site["fix"] = self.today
            try:
                gh(f"repos/{REPO}/actions/workflows/strona.yml/dispatches", "POST", {"ref": "main"})
                self.incident(f"site:{self.today}", "Strona zlotestudio.pl", "Publikacja strony", "strona", what, "ponowna publikacja strony", "naprawiam")
            except Exception as e:
                self.incident(f"site:{self.today}", "Strona zlotestudio.pl", "Publikacja strony", "strona", what, f"nie udało się ({e})", "czeka na Ciebie")
        elif self.now - _t(site["bad_since"]) > dt.timedelta(hours=3):
            self.ask("strona", "Strona zlotestudio.pl nie działa", HOW["strona"] + f"\n\nStan: {what}, od {site['bad_since']} UTC.")

    # --- 5. pliki z danymi
    def check_data(self):
        for path in sorted(glob.glob(os.path.join(DATA, "*.json"))):
            try:
                json.load(open(path, encoding="utf-8"))
                continue
            except Exception as e:
                err = str(e)[:120]
            rel = os.path.relpath(path, ROOT)
            fixed = None
            try:
                hs = subprocess.run(["git", "log", "--format=%H", "-n", "30", "--", rel], cwd=ROOT, capture_output=True, text=True).stdout.split()
                for h in hs:
                    old = subprocess.run(["git", "show", f"{h}:{rel}"], cwd=ROOT, capture_output=True, text=True)
                    try:
                        json.loads(old.stdout)
                    except Exception:
                        continue
                    open(path, "w", encoding="utf-8").write(old.stdout)
                    fixed = h[:7]
                    break
            except Exception as e:
                err += f"; {e}"
            key = f"data:{rel}:{self.today}"
            if fixed:
                self.incident(key, "Dane", rel, "dane", err, f"przywrócona wersja {fixed}", "naprawione")
            else:
                self.incident(key, "Dane", rel, "dane", err, "brak poprawnej wersji w historii", "czeka na Ciebie")
                self.ask(f"dane:{rel}", f"Uszkodzony plik {rel}", HOW["kod"] + f"\n\nPlik: {rel}\nBłąd: `{err}`")

    # --- 7. zgłoszenie do właścicielki
    def issue(self):
        try:
            found = gh(f"repos/{REPO}/issues?state=open&labels=mechanik&per_page=5")
        except Exception as e:
            print("Mechanik: zgłoszenia niedostępne:", e)
            return
        num = found[0]["number"] if found else None
        if self.human:
            body = "\n\n---\n\n".join(f"### {t}\n\n{b}" for _, t, b in self.human)
            try:
                if num:
                    gh(f"repos/{REPO}/issues/{num}/comments", "POST", {"body": body})
                else:
                    try:
                        gh(f"repos/{REPO}/labels", "POST", {"name": "mechanik", "color": "c2416b", "description": "Mechanik: wymaga działania"})
                    except Exception:
                        pass
                    intro = ("Mechanik naprawia sam awarie chwilowe (sieć, publikacja strony, zawieszone zadania, uszkodzone dane). "
                             "Tu są tylko rzeczy, których automat nie może zrobić za Ciebie. Gdy wszystko będzie spokojne przez "
                             f"{QUIET_DAYS} dni, to zgłoszenie zamknie się samo.\n\n")
                    if os.environ.get("MECHANIK_DRY"):
                        print("Mechanik [próba]: nowe zgłoszenie:\n" + intro + body)
                        return
                    d = subprocess.run(["gh", "api", "-X", "POST", f"repos/{REPO}/issues", "-f", f"title={ISSUE_TITLE}",
                                        "-f", f"body={intro}{body}", "-f", "labels[]=mechanik"], capture_output=True, text=True)
                    if d.returncode != 0:
                        raise RuntimeError(d.stderr[:200])
                for k, _, _ in self.human:
                    self.st["asked"][k] = self.today
                self.st["last_ask"] = self.today
            except Exception as e:
                print("Mechanik: nie udało się dodać zgłoszenia:", e)
        elif num:
            last = self.st.get("last_ask") or self.today
            if (dt.date.fromisoformat(self.today) - dt.date.fromisoformat(last)).days >= QUIET_DAYS:
                try:
                    gh(f"repos/{REPO}/issues/{num}/comments", "POST", {"body": f"Od {QUIET_DAYS} dni nie ma nowych problemów – zamykam. 🙂"})
                    gh(f"repos/{REPO}/issues/{num}", "PATCH", {"state": "closed"})
                except Exception as e:
                    print("Mechanik: nie udało się zamknąć zgłoszenia:", e)

    def run(self):
        runs = []
        try:
            runs = self.runs()
        except Exception as e:
            print("Mechanik: lista zadań niedostępna:", e)
        for name, fn in (("ponowione", self.check_pending), ("nieudane", lambda: self.check_failed(runs)),
                         ("ciche", lambda: self.check_silent(runs)), ("zawieszone", lambda: self.check_stuck(runs)),
                         ("strona", self.check_site), ("dane", self.check_data)):
            try:
                fn()
            except Exception as e:  # jedna kontrola nie zatrzymuje pozostałych
                print(f"Mechanik: kontrola „{name}” – błąd:", e)
        self.issue()
        self.st["date"] = self.today
        self.st["checked_at"] = self.now.isoformat(timespec="minutes")
        self.st["checked_runs"] = len(runs)
        after = json.dumps({k: v for k, v in self.st.items() if k not in ("checked_at",)}, sort_keys=True, ensure_ascii=False)
        changed = after != self.before
        if changed:
            json.dump(self.st, open(STORE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"Mechanik: sprawdzone zadania {len(runs)}, nowe zdarzenia: "
              f"{sum(1 for i in self.st['incidents'] if i['date'] == self.today)}, zapis: {'tak' if changed else 'nie'}")
        return changed


# ------------------------------------------------------------------ raport

def summary(days=7):
    st = load(STORE, {})
    if not st:
        return None
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    inc = [i for i in st.get("incidents", []) if i["date"] >= since]
    return {"date": st.get("date"), "checked_at": st.get("checked_at"), "n": len(inc),
            "fixed": sum(1 for i in inc if i["status"] == "naprawione"),
            "waiting": [i for i in inc if i["status"] == "czeka na Ciebie"], "inc": inc, "flags": st.get("flags", {})}


def section():
    import html
    s = summary()
    if s is None:
        return ('<section><h2>🔧 Mechanik – usterki i naprawy</h2><p class="note">Mechanik co godzinę sprawdza wszystkie zadania '
                'automatu. Pierwsza kontrola w ciągu godziny.</p></section>')
    col = {"naprawione": "#1b7a52", "naprawiam": "#2f5fb8", "obserwuję": "#b5651d", "czeka na Ciebie": "#c2416b"}
    rows = "".join(f'<tr><td>{i["date"][8:]}.{i["date"][5:7]} {i.get("time", "")}</td><td>{html.escape(i["workflow"])} · {html.escape(i["bot"])}</td>'
                   f'<td>{html.escape(i["msg"][:110])}</td><td>{html.escape(i["action"])}</td>'
                   f'<td style="color:{col.get(i["status"], "#555")};font-weight:600">{html.escape(i["status"])}</td></tr>'
                   for i in reversed(s["inc"][-12:]))
    head = (f'W ostatnich 7 dniach: {s["n"]} zdarzeń, naprawione samodzielnie: {s["fixed"]}, '
            f'czeka na Ciebie: {len(s["waiting"])}' + (' (szczegóły w zgłoszeniu „🔧 Mechanik” na GitHubie)' if s["waiting"] else "") + ".")
    fl = "".join(f'<p class="note">Ustawienie naprawcze: {html.escape(k)} = {html.escape(str(v.get("val")))} do {v.get("until")} – {html.escape(v.get("why", ""))}</p>'
                 for k, v in s["flags"].items())
    return (f'<section><h2>🔧 Mechanik – usterki i naprawy</h2><p class="note">Co godzinę sprawdza wszystkie zadania automatu '
            f'(ostatnio {html.escape(str(s["checked_at"] or "")[:16]).replace("T", " ")} UTC). {head}</p>{fl}'
            + f'<table><tr><th>Kiedy</th><th>Gdzie</th><th>Co się stało</th><th>Co zrobił</th><th>Stan</th></tr>'
            + (rows or f'<tr><td>{html.escape(str(s["checked_at"] or "")[:16]).replace("T", " ")}</td><td>Wszystkie zadania</td>'
                       f'<td>Brak usterek w ostatnich 7 dniach</td><td>–</td><td style="color:#1b7a52;font-weight:600">wszystko działa ✅</td></tr>')
            + "</table></section>")


if __name__ == "__main__":
    changed = Mechanik().run()
    if os.environ.get("GITHUB_OUTPUT"):
        open(os.environ["GITHUB_OUTPUT"], "a").write(f"changed={'true' if changed else 'false'}\n")
