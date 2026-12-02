# -*- coding: utf-8 -*-
"""
Prämien-Radar: Neukunden-Prämien von Banken, Brokern, Kreditkarten und Cashback-Aktionen finden und bewerten.

Quelle: öffentliche RSS-Feeds von mydealz (Gruppen, in robots.txt erlaubt). Für jedes neue Angebot mit Prämie
fasst Claude die Bedingungen zusammen (Geldeingang, Fristen, Kosten, Aufwand) und schätzt, ob es sich lohnt.
Leon erledigt das Angebot selbst (Konto eröffnen etc.) und hakt es im Auftrags-Radar ab – der Radar zählt dann mit,
wie viel schon verdient wurde. Es wird nichts automatisch beantragt.
"""
import hashlib
import html
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, WURZEL)
PASSWORT = os.environ.get("RADAR_PASSWORT", "")
NTFY = os.environ.get("NTFY_THEMA", "")
URL = os.environ.get("DASHBOARD_URL", "")
KEY = os.environ.get("ANTHROPIC_API_KEY", "")
MODELL = os.environ.get("AUFTRAG_MODELL") or "claude-sonnet-5-5"
REPO = os.environ.get("GITHUB_REPOSITORY", "Leon290806/radar")
JOURNAL = os.path.join(WURZEL, "speicher", "praemien.enc")
HASH = os.path.join(WURZEL, "speicher", "praemien.hash")
GRUPPEN = ["konto", "depot", "kreditkarten", "kreditkarte", "tagesgeld", "broker", "cashback", "trading", "versicherung", "strom"]
MIN_BETRAG = 40          # € – kleinere Prämien lohnen den Aufwand selten
PUSH_AB = 75
KI_PRO_LAUF = 12
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (Praemien-Radar, privat, stuendlich)"

SYSTEM = "Du prüfst Neukunden-Prämien deutscher Banken/Broker für einen 20-jährigen Studenten in Deutschland. Antworte nur mit JSON, sachlich und vorsichtig."
VORLAGE = """Angebot (von mydealz):
Titel: {titel}
Text: {text}

Gib JSON zurück:
{{"praemie_eur": Zahl (realistisch erreichbare Prämie in €, ohne Zinsen),
  "anbieter": "Name",
  "art": "Girokonto|Depot|Kreditkarte|Tagesgeld|Cashback|Strom|Sonstiges",
  "bedingungen": ["kurze Stichpunkte: Geldeingang, Mindestbetrag, Trades, Fristen, Laufzeit"],
  "kosten_eur": Zahl (Kontoführung/Gebühren bis die Prämie da ist, geschätzt),
  "aufwand_min": Zahl (Minuten für Leon: Antrag, Video-Ident, Bedingungen erfüllen, ggf. kündigen),
  "neukunde_noetig": true/false,
  "u30_oder_student": true/false (Angebot nur für junge Leute/Studenten),
  "schufa": "ja|nein|unklar" (Schufa-Anfrage/Eintrag),
  "frist": "bis wann (TT.MM.JJJJ oder unbekannt)",
  "lohnt": true/false,
  "warnung": "Haken in einem Satz oder leer"}}"""


def jetzt_ms():
    return int(time.time() * 1000)


def feeds():
    out = {}
    for g in GRUPPEN:
        try:
            r = S.get(f"https://www.mydealz.de/rss/gruppe/{g}", timeout=30)
        except requests.RequestException:
            continue
        if r.status_code != 200:
            continue
        for item in re.findall(r"<item>(.*?)</item>", r.text, re.S):
            def feld(n):
                m = re.search(rf"<{n}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{n}>", item, re.S)
                return html.unescape(m.group(1).strip()) if m else ""
            link = feld("link")
            if not link:
                continue
            text = re.sub(r"<[^>]+>", " ", feld("description"))
            text = re.sub(r"\s+", " ", text)[:2500]
            try:
                ts = int(parsedate_to_datetime(feld("pubDate")).timestamp() * 1000)
            except (TypeError, ValueError):
                ts = jetzt_ms()
            pid = hashlib.sha1(link.encode()).hexdigest()[:12]
            out[pid] = {"id": pid, "titel": feld("title"), "link": link, "text": text, "ts": ts, "gruppe": g}
        time.sleep(1.5)
    return out


def betrag(titel, text):
    """Größter plausibler €-Betrag, der nach Prämie/Bonus aussieht."""
    werte = []
    for m in re.finditer(r"(\d{2,4})(?:[.,]\d{2})?\s*(?:€|EUR|Euro)", f"{titel} {text[:600]}"):
        v = float(m.group(1))
        umfeld = (titel + " " + text[:600])[max(0, m.start() - 60): m.end() + 60].lower()
        if 20 <= v <= 1500 and re.search(r"prämie|praemie|bonus|cashback|startguthaben|kwk|gutschrift|geschenkt|guthaben|belohnung", umfeld):
            werte.append(v)
    return max(werte) if werte else None


def ki(e):
    if not KEY:
        return None
    try:
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=90, headers={
            "x-api-key": KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": MODELL, "max_tokens": 2000, "system": SYSTEM,
                  "messages": [{"role": "user", "content": VORLAGE.format(titel=e["titel"], text=e["text"][:2000])}]})
        if r.status_code != 200:
            print("KI:", r.status_code, r.text[:120])
            return None
        txt = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
        m = re.search(r"\{.*\}", txt, re.S)
        if not m:
            print("KI ohne JSON:", txt[:150].replace("\n", " "))
            return None
        return json.loads(m.group(0))
    except Exception as ex:
        print("KI-Fehler:", type(ex).__name__)
        return None


def rueckmeldungen(J):
    """GitHub-Issues „[Prämie] erledigt|erhalten|uninteressant <id> [Betrag]“ übernehmen und schließen."""
    tok = os.environ.get("GITHUB_TOKEN")
    if not tok:
        return
    h = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}
    try:
        r = requests.get(f"https://api.github.com/repos/{REPO}/issues", params={"state": "open", "per_page": 50}, headers=h, timeout=30)
        issues = r.json() if r.ok else []
    except requests.RequestException:
        return
    for it in issues:
        m = re.match(r"\[Prämie\]\s+(erledigt|erhalten|uninteressant)\s+([0-9a-f]{12})(?:\s+(\d+(?:[.,]\d+)?))?", it.get("title") or "", re.I)
        if not m:
            continue
        aktion, pid, b = m.group(1).lower(), m.group(2), m.group(3)
        e = J["angebote"].get(pid)
        if e:
            e["status"] = aktion
            e["status_zeit"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            if aktion == "erhalten":
                e["erhalten_eur"] = float(b.replace(",", ".")) if b else (e.get("ki") or {}).get("praemie_eur") or e.get("betrag") or 0
        try:
            requests.post(f"https://api.github.com/repos/{REPO}/issues/{it['number']}/comments", headers=h, timeout=20,
                          json={"body": f"Übernommen: {aktion}."})
            requests.patch(f"https://api.github.com/repos/{REPO}/issues/{it['number']}", headers=h, timeout=20, json={"state": "closed"})
        except requests.RequestException:
            pass


def push(text, titel, link):
    if not NTFY:
        return
    try:
        requests.post(f"https://ntfy.sh/{NTFY}", data=text.encode("utf-8"), timeout=20,
                      headers={"Title": titel.encode("utf-8"), "Click": link or URL, "Tags": "moneybag"})
    except requests.RequestException:
        pass


def main():
    import schutz
    J = schutz.journal_laden(JOURNAL, PASSWORT) if os.path.exists(JOURNAL) and PASSWORT else {}
    J.setdefault("angebote", {})
    J.setdefault("start", jetzt_ms())
    erster = not J["angebote"]
    rueckmeldungen(J)
    neu = feeds()
    n_ki = 0
    meldungen = []
    for pid, e in sorted(neu.items(), key=lambda x: -x[1]["ts"]):
        alt = J["angebote"].get(pid)
        if alt:
            alt["zuletzt_gesehen"] = jetzt_ms()
            continue
        e["betrag"] = betrag(e["titel"], e["text"])
        e["status"] = "neu"
        e["gefunden"] = jetzt_ms()
        if e["betrag"] and e["betrag"] >= MIN_BETRAG and n_ki < KI_PRO_LAUF:
            e["ki"] = ki(e)
            n_ki += 1
        J["angebote"][pid] = e
        k = e.get("ki") or {}
        wert = (k.get("praemie_eur") or e["betrag"] or 0) - (k.get("kosten_eur") or 0)
        if not erster and k.get("lohnt") and wert >= PUSH_AB:
            meldungen.append((wert, e))
    # Nachholen: gespeicherte Angebote mit Prämie, aber ohne KI-Prüfung (z. B. nach Fehlern)
    for e in sorted(J["angebote"].values(), key=lambda x: -x.get("ts", 0)):
        if n_ki >= KI_PRO_LAUF:
            break
        if e.get("ki") or e.get("status") != "neu" or not e.get("betrag") or e["betrag"] < MIN_BETRAG or e.get("ki_versuche", 0) >= 2:
            continue
        e["ki"] = ki(e)
        e["ki_versuche"] = e.get("ki_versuche", 0) + 1
        n_ki += 1
    for wert, e in sorted(meldungen, key=lambda x: -x[0])[:3]:
        k = e["ki"]
        push(f"{k.get('anbieter') or ''}: ca. {wert:.0f} € netto · {k.get('aufwand_min', '?')} Min. Aufwand\n" + "; ".join((k.get("bedingungen") or [])[:3])
             + (f"\nHaken: {k['warnung']}" if k.get("warnung") else ""), "💶 Neue Prämie", e["link"])
    # alte, nicht mehr gelistete Angebote nach 60 Tagen entfernen (erledigte bleiben für die Summe)
    grenze = jetzt_ms() - 60 * 86_400_000
    J["angebote"] = {k: v for k, v in J["angebote"].items() if v.get("status") in ("erledigt", "erhalten") or v.get("gefunden", 0) > grenze}
    J["stand"] = jetzt_ms()
    print(f"Prämien: {len(neu)} im Feed, {len(J['angebote'])} gespeichert, {n_ki} neu von der KI geprüft, {len(meldungen)} Meldungen")
    if PASSWORT:
        schutz.journal_speichern(J, JOURNAL, PASSWORT)
    open(HASH, "w").write(hashlib.sha256(json.dumps({k: v for k, v in J.items() if k != "stand"}, sort_keys=True, default=str).encode()).hexdigest())


if __name__ == "__main__":
    main()
