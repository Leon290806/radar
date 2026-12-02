# -*- coding: utf-8 -*-
"""
Bounty-Löser: Für die besten offenen Programmier-Prämien (GitHub-Bounties) erarbeitet Claude einen Lösungsvorschlag.

Ablauf je Kandidat:
  1. Projekt flach klonen (nur lesen – fremder Code wird nie ausgeführt).
  2. Passende Dateien suchen (Begriffe aus dem Issue: Funktions-/Dateinamen, Fehlermeldungen).
  3. Claude bekommt Issue + Dateien und liefert geänderte Dateien zurück (oder sagt ehrlich „nicht machbar“).
  4. Daraus wird ein Patch erzeugt und geprüft (git apply, Python/JSON/JS-Syntax ohne Ausführen).
  5. Ergebnis verschlüsselt speichern; Leon sieht es im Auftrags-Radar und reicht es selbst ein.
Eingereicht wird nie automatisch – ein Pull Request läuft unter Leons Namen.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

import requests

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
import einstellungen as E  # noqa: E402

LOESER_JOURNAL = os.path.join(E.REPO_WURZEL, "speicher", "loeser.enc")
LOESER_HASH = os.path.join(E.REPO_WURZEL, "speicher", "loeser.hash")
MAX_PRO_LAUF = int(os.environ.get("LOESER_MAX_PRO_LAUF") or 2)
MAX_PRO_TAG = int(os.environ.get("LOESER_MAX_PRO_TAG") or 4)
MIN_WERT_EUR = 40
MAX_REPO_KB = 4_000_000        # Obergrenze; geklont wird ohnehin nur Quelltext (Teil-Klon ohne große Dateien)
KONTEXT_ZEICHEN = 90_000       # so viel Quelltext bekommt Claude höchstens
TEXT_ENDUNGEN = (".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".kt", ".rb", ".php", ".cs", ".c", ".h", ".cpp", ".hpp",
                 ".swift", ".scala", ".vue", ".svelte", ".md", ".json", ".yml", ".yaml", ".toml", ".html", ".css", ".scss", ".sql", ".sh", ".lua", ".dart", ".ex", ".exs")
NTFY = os.environ.get("NTFY_THEMA", "")
URL = os.environ.get("DASHBOARD_URL", "")

SYSTEM = """Du bist ein erfahrener Open-Source-Entwickler. Du löst ein GitHub-Issue, für das eine Prämie ausgeschrieben ist.
Arbeite sorgfältig und minimal: ändere nur, was für das Issue nötig ist, halte dich an den Stil des Projekts,
erfinde keine Funktionen, die es im gezeigten Code nicht gibt. Wenn die gezeigten Dateien nicht reichen oder das Issue
zu groß/unklar ist, sag das ehrlich (machbar=false) statt zu raten. Antworte ausschließlich mit JSON."""

VORLAGE = """Projekt: {repo}
Issue: {titel}
{url}

Issue-Text:
{text}

Dateibaum (Auszug):
{baum}

Relevante Dateien (vollständiger Inhalt):
{dateien}

Gib JSON zurück:
{{"machbar": true/false,
  "sicherheit": 0.0-1.0 (wie sicher, dass die Lösung das Issue vollständig und korrekt löst),
  "zusammenfassung": "2-4 Sätze auf Deutsch: was du geändert hast und warum",
  "risiken": "was ein Mensch vor dem Einreichen prüfen muss (Deutsch)",
  "dateien": [{{"pfad": "relativer/pfad", "inhalt": "VOLLSTÄNDIGER neuer Dateiinhalt"}}],
  "pr_titel": "englischer PR-Titel",
  "pr_text": "englische PR-Beschreibung inkl. 'Fixes #<nr>' und einem ehrlichen Hinweis, dass der Code mit KI-Unterstützung erstellt und manuell geprüft wurde"}}
Nur Dateien aufnehmen, die du änderst oder neu anlegst."""


def log(*a):
    print(*a, flush=True)


def push(text, titel):
    if not NTFY:
        return
    try:
        requests.post(f"https://ntfy.sh/{NTFY}", data=text.encode("utf-8"), timeout=20,
                      headers={"Title": titel.encode("utf-8"), "Click": URL, "Tags": "jigsaw"})
    except requests.RequestException:
        pass


def gh(url):
    h = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    try:
        r = requests.get(url, headers=h, timeout=30)
        return r.json() if r.ok else None
    except (requests.RequestException, ValueError):
        return None


def kandidaten(A, L):
    erledigt = set(L.get("versucht", {}))
    out = []
    for e in (A.get("eintraege") or {}).values():
        if e.get("art") != "bounty" or e["id"] in erledigt or e.get("zugewiesen") or e.get("feedback"):
            continue
        if e.get("repo_ok") is not True or e.get("ki_regel") == "verbietet":
            continue
        if (e.get("wert_eur") or 0) < MIN_WERT_EUR or (e.get("versuche") or 0) > 3:
            continue
        ki = e.get("ki") or {}
        if ki and (ki.get("verboten") or (ki.get("machbar") or 1) < 0.5):
            continue
        if not re.match(r"https://github.com/[^/]+/[^/]+/issues/\d+", e.get("url") or ""):
            continue
        out.append(e)
    # beste zuerst: Wert × Machbarkeit, weniger Konkurrenz besser
    out.sort(key=lambda e: -((e.get("wert_eur") or 0) * ((e.get("ki") or {}).get("machbar") or 0.6) / (1 + (e.get("versuche") or 0))))
    return out


def issue_laden(e):
    m = re.match(r"https://github.com/([^/]+/[^/]+)/issues/(\d+)", e["url"])
    repo, nr = m.group(1), m.group(2)
    it = gh(f"https://api.github.com/repos/{repo}/issues/{nr}") or {}
    if it.get("state") == "closed":
        return None
    kom = gh(f"https://api.github.com/repos/{repo}/issues/{nr}/comments?per_page=30") or []
    text = (it.get("body") or "")[:6000]
    for k in kom[:15]:
        b = (k.get("body") or "").strip()
        if b and not re.search(r"/attempt|algora|bounty", b[:200], re.I):
            text += f"\n\n--- Kommentar von {k.get('user', {}).get('login')}:\n{b[:1500]}"
    info = gh(f"https://api.github.com/repos/{repo}") or {}
    return {"repo": repo, "nr": nr, "titel": it.get("title") or e.get("titel"), "text": text[:12000], "groesse_kb": info.get("size") or 0,
            "zweig": info.get("default_branch") or "main", "sprache": info.get("language")}


def klonen(repo, ziel):
    """Teil-Klon: nur der neueste Stand, nur Dateien unter 300 KB und nur Quelltext-Endungen (keine Bilder, Videos, Builds)."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}
    try:
        r = subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:limit=300k", "--sparse", "--quiet", f"https://github.com/{repo}.git", ziel],
                           capture_output=True, text=True, timeout=300, env=env)
        if r.returncode:
            return False
        muster = ["/*" + e for e in TEXT_ENDUNGEN] + ["*" + e for e in TEXT_ENDUNGEN]
        r = subprocess.run(["git", "sparse-checkout", "set", "--no-cone"] + muster, cwd=ziel, capture_output=True, text=True, timeout=300, env=env)
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        return False


def begriffe(titel, text):
    t = f"{titel}\n{text}"
    kand = set(re.findall(r"`([^`\n]{3,60})`", t))
    kand |= set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*(?:[A-Z][a-z0-9]+|_[a-z0-9]+)+[A-Za-z0-9_]*\b", t))   # camelCase / snake_case
    kand |= set(re.findall(r"[\w./-]+\.(?:py|js|ts|tsx|go|rs|java|rb|php|vue|svelte|md|json|yml|yaml|toml)\b", t))
    stopp = {"bounty", "algora", "attempt", "issue", "github", "https", "http"}
    return [k.strip() for k in kand if k.lower() not in stopp and len(k.strip()) >= 3][:40]


def dateien_waehlen(wurzel, titel, text):
    alle = subprocess.run(["git", "ls-files"], cwd=wurzel, capture_output=True, text=True, timeout=60).stdout.splitlines()
    alle = [p for p in alle if p.endswith(TEXT_ENDUNGEN) and not re.search(r"(^|/)(node_modules|vendor|dist|build|\.min\.|lock)", p)]
    punkte = {}
    for b in begriffe(titel, text):
        if "/" in b or "." in b:
            for p in alle:
                if p.endswith(b) or b in p:
                    punkte[p] = punkte.get(p, 0) + 5
        try:
            treffer = subprocess.run(["git", "grep", "-l", "-F", "--", b], cwd=wurzel, capture_output=True, text=True, timeout=30).stdout.splitlines()
        except subprocess.TimeoutExpired:
            continue
        for p in treffer[:30]:
            if p in alle:
                punkte[p] = punkte.get(p, 0) + (3 if len(treffer) < 5 else 1)
    gewaehlt, summe = [], 0
    for p, _ in sorted(punkte.items(), key=lambda x: -x[1]):
        try:
            inhalt = open(os.path.join(wurzel, p), encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        if len(inhalt) > 40_000 or summe + len(inhalt) > KONTEXT_ZEICHEN:
            continue
        gewaehlt.append((p, inhalt))
        summe += len(inhalt)
        if len(gewaehlt) >= 12:
            break
    baum = "\n".join(alle[:400])
    return gewaehlt, baum


def claude(prompt):
    r = requests.post("https://api.anthropic.com/v1/messages", timeout=300, headers={
        "x-api-key": E.ANTHROPIC_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        json={"model": E.KI_MODELL, "max_tokens": 16000, "system": SYSTEM, "messages": [{"role": "user", "content": prompt}]})
    if r.status_code != 200:
        return None, f"API HTTP {r.status_code}: {r.text[:200]}"
    d = r.json()
    txt = "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None, "Antwort ohne JSON"
    try:
        return json.loads(m.group(0)), None
    except json.JSONDecodeError as ex:
        return None, f"JSON nicht lesbar: {ex}"


def pruefen(wurzel, geaendert):
    """Nur statische Prüfungen – nichts aus dem fremden Projekt wird ausgeführt."""
    fehler = []
    for p in geaendert:
        voll = os.path.join(wurzel, p)
        if p.endswith(".py"):
            r = subprocess.run([sys.executable, "-c", "import ast,sys; ast.parse(open(sys.argv[1]).read())", voll], capture_output=True, text=True, timeout=30)
            if r.returncode:
                fehler.append(f"{p}: Python-Syntaxfehler")
        elif p.endswith(".json"):
            try:
                json.load(open(voll, encoding="utf-8"))
            except (ValueError, OSError):
                fehler.append(f"{p}: kein gültiges JSON")
        elif p.endswith(".js") and shutil.which("node"):
            r = subprocess.run(["node", "--check", voll], capture_output=True, text=True, timeout=30)
            if r.returncode:
                fehler.append(f"{p}: JavaScript-Syntaxfehler")
    return fehler


def loesen(e):
    info = issue_laden(e)
    if not info:
        return {"status": "geschlossen"}
    if info["groesse_kb"] > MAX_REPO_KB:
        return {"status": "zu groß", "repo": info["repo"]}
    tmp = tempfile.mkdtemp(prefix="bounty-")
    try:
        wurzel = os.path.join(tmp, "repo")
        if not klonen(info["repo"], wurzel):
            return {"status": "Klonen fehlgeschlagen", "repo": info["repo"]}
        dateien, baum = dateien_waehlen(wurzel, info["titel"], info["text"])
        if not dateien:
            return {"status": "keine passenden Dateien gefunden", "repo": info["repo"]}
        prompt = VORLAGE.format(repo=info["repo"], titel=info["titel"], url=e["url"], text=info["text"], baum=baum[:12000],
                                dateien="\n\n".join(f"=== {p} ===\n{inh}" for p, inh in dateien))
        try:
            import radar_zaehler
            radar_zaehler.analysiert(len(prompt))
        except Exception:
            pass
        antwort, fehler = claude(prompt)
        if not antwort:
            return {"status": "KI-Fehler", "fehler": fehler, "repo": info["repo"]}
        if not antwort.get("machbar") or not antwort.get("dateien"):
            return {"status": "nicht machbar", "grund": antwort.get("zusammenfassung") or antwort.get("risiken"), "repo": info["repo"]}
        geaendert = []
        for d in antwort["dateien"][:15]:
            p = os.path.normpath(d.get("pfad") or "")
            if not p or p.startswith("..") or os.path.isabs(p) or p.startswith(".git"):
                continue
            voll = os.path.join(wurzel, p)
            os.makedirs(os.path.dirname(voll) or wurzel, exist_ok=True)
            with open(voll, "w", encoding="utf-8") as f:
                f.write(d.get("inhalt") or "")
            geaendert.append(p)
        subprocess.run(["git", "add", "-A", "--"] + geaendert, cwd=wurzel, capture_output=True, timeout=60)
        patch = subprocess.run(["git", "diff", "--cached"], cwd=wurzel, capture_output=True, text=True, timeout=60).stdout
        if not patch.strip():
            return {"status": "keine Änderung erzeugt", "repo": info["repo"]}
        statisch = pruefen(wurzel, geaendert)
        zeilen = sum(1 for z in patch.splitlines() if z[:1] in "+-" and z[:3] not in ("+++", "---"))
        return {"status": "bereit" if not statisch else "Prüfung fehlgeschlagen", "repo": info["repo"], "nr": info["nr"], "titel": info["titel"],
                "url": e["url"], "betrag": e.get("betrag"), "waehrung": e.get("waehrung"), "wert_eur": e.get("wert_eur"), "quelle": e.get("quelle"),
                "patch": patch[:200_000], "zeilen": zeilen, "dateien": geaendert, "zweig": info["zweig"], "sprache": info["sprache"],
                "sicherheit": antwort.get("sicherheit"), "zusammenfassung": antwort.get("zusammenfassung"), "risiken": antwort.get("risiken"),
                "pr_titel": antwort.get("pr_titel"), "pr_text": antwort.get("pr_text"), "pruef_fehler": statisch,
                "kontext": [p for p, _ in dateien], "algora": "algora" in (e.get("quelle") or "").lower() or "💎" in " ".join(e.get("tags") or []),
                "expensify": info["repo"].lower().startswith("expensify/")}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    import schutz
    if not (E.PASSWORT and E.ANTHROPIC_KEY and os.path.exists(E.JOURNAL)):
        log("Bounty-Löser: Passwort, API-Schlüssel oder Auftrags-Journal fehlt.")
        return
    A = schutz.journal_laden(E.JOURNAL, E.PASSWORT)
    L = schutz.journal_laden(LOESER_JOURNAL, E.PASSWORT) if os.path.exists(LOESER_JOURNAL) else {}
    L.setdefault("versucht", {})
    for k in [k for k, v in L["versucht"].items() if v.get("status") in ("zu groß", "Klonen fehlgeschlagen")]:
        del L["versucht"][k]          # nach Umstellung auf Teil-Klon nochmal versuchen
    L.setdefault("loesungen", [])
    tag = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    heute = sum(1 for v in L["versucht"].values() if str(v.get("zeit", ""))[:10] == tag)
    frei = max(0, min(MAX_PRO_LAUF, MAX_PRO_TAG - heute))
    K = kandidaten(A, L)
    log(f"Bounty-Löser: {len(K)} Kandidaten, heute schon {heute}, jetzt {frei}")
    n = 0
    for e in K:
        if n >= frei:
            break
        t0 = time.time()
        try:
            erg = loesen(e)
        except Exception as ex:
            erg = {"status": f"Fehler {type(ex).__name__}"}
        jetzt = datetime.now(timezone.utc).isoformat(timespec="seconds")
        L["versucht"][e["id"]] = {"zeit": jetzt, "status": erg["status"], "titel": e.get("titel", "")[:120], "url": e.get("url")}
        log(f"  {e.get('titel', '')[:70]} -> {erg['status']} ({time.time() - t0:.0f} s)")
        if erg["status"] in ("geschlossen", "zu groß", "Klonen fehlgeschlagen", "keine passenden Dateien gefunden"):
            continue          # kostet keine KI – nächsten Kandidaten nehmen
        n += 1
        if erg["status"] in ("bereit", "Prüfung fehlgeschlagen", "nicht machbar"):
            L["loesungen"].insert(0, {"id": e["id"], "zeit": jetzt, **erg})
            if erg["status"] == "bereit":
                push(f"{erg['titel'][:90]}\n{erg.get('betrag') or '?'} {erg.get('waehrung') or ''} · {erg['zeilen']} geänderte Zeilen · Sicherheit {int((erg.get('sicherheit') or 0) * 100)} %\n"
                     "Lösung liegt im Auftrags-Radar – prüfen und einreichen.", "🧩 Bounty-Lösung bereit")
    L["loesungen"] = L["loesungen"][:60]
    L["stand"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    schutz.journal_speichern(L, LOESER_JOURNAL, E.PASSWORT)
    open(LOESER_HASH, "w").write(str(len(L["versucht"])) + "|" + (L["loesungen"][0]["zeit"] if L["loesungen"] else ""))


if __name__ == "__main__":
    main()
