# -*- coding: utf-8 -*-
"""
Preisfehler-Alarm: läuft ~6 Stunden am Stück und schaut jede Minute in den öffentlichen mydealz-Feeds
(Gruppe „Preisfehler“ + neue Deals mit „Preisfehler“ im Titel) nach. Neue Meldungen kommen sofort als Push.
Claude schätzt danach kurz ein: Wiederverkaufswert, Storno-Risiko, worauf achten.
Es wird nie automatisch bestellt.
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
KEY = os.environ.get("ANTHROPIC_API_KEY", "")
MODELL = os.environ.get("AUFTRAG_MODELL") or "claude-sonnet-5-5"
JOURNAL = os.path.join(WURZEL, "speicher", "preisfehler.enc")
HASH = os.path.join(WURZEL, "speicher", "preisfehler.hash")
LAUFZEIT_S = int(os.environ.get("PF_LAUFZEIT_S") or 5 * 3600 + 50 * 60)
TAKT_S = 60
FEEDS = [("https://www.mydealz.de/rss/gruppe/preisfehler", True), ("https://www.mydealz.de/rss/new", False)]
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (Preisfehler-Alarm, privat, 1x pro Minute)"

SYSTEM = "Du bewertest gemeldete Preisfehler in deutschen Online-Shops für einen Studenten. Sachlich, vorsichtig, nur JSON."
VORLAGE = """Gemeldeter Preisfehler (mydealz):
Titel: {titel}
Text: {text}

JSON:
{{"produkt": "kurz", "preis_eur": Zahl oder null, "normalpreis_eur": Zahl oder null,
  "wiederverkauf_eur": Zahl oder null (realistischer Gebraucht/Neu-Verkaufspreis auf Kleinanzeigen/eBay),
  "storno_risiko": "hoch|mittel|niedrig" (wie wahrscheinlich der Shop storniert – offensichtliche Fehler werden fast immer storniert),
  "lohnt": true/false (lohnt sich schnelles Bestellen trotz Storno-Risiko, z. B. weil Kauf auch zum Fehlerpreis noch sinnvoll/bezahlbar ist),
  "hinweis": "ein Satz: worauf achten (z. B. nur per PayPal/Rechnung zahlen, Versandkosten, Mengenlimit)"}}"""


def jetzt_ms():
    return int(time.time() * 1000)


def holen():
    out = []
    for url, alle in FEEDS:
        try:
            r = S.get(url, timeout=20)
        except requests.RequestException:
            continue
        if r.status_code != 200:
            continue
        for item in re.findall(r"<item>(.*?)</item>", r.text, re.S):
            def feld(n):
                m = re.search(rf"<{n}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{n}>", item, re.S)
                return html.unescape(m.group(1).strip()) if m else ""
            titel, link = feld("title"), feld("link")
            if not link or not (alle or re.search(r"preisfehler", titel, re.I)):
                continue
            try:
                ts = int(parsedate_to_datetime(feld("pubDate")).timestamp() * 1000)
            except (TypeError, ValueError):
                ts = jetzt_ms()
            text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", feld("description")))[:1500]
            out.append({"id": hashlib.sha1(link.encode()).hexdigest()[:12], "titel": titel, "link": link, "ts": ts, "text": text})
    return out


def ki(e):
    if not KEY:
        return None
    try:
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=60, headers={
            "x-api-key": KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": MODELL, "max_tokens": 600, "system": SYSTEM,
                  "messages": [{"role": "user", "content": VORLAGE.format(titel=e["titel"], text=e["text"])}]})
        if r.status_code != 200:
            return None
        txt = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
        m = re.search(r"\{.*\}", txt, re.S)
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None


def push(text, titel, link, prio="high"):
    if not NTFY:
        return
    try:
        requests.post(f"https://ntfy.sh/{NTFY}", data=text.encode("utf-8"), timeout=20,
                      headers={"Title": titel.encode("utf-8"), "Click": link, "Priority": prio, "Tags": "rotating_light"})
    except requests.RequestException:
        pass


def main():
    import schutz
    J = schutz.journal_laden(JOURNAL, PASSWORT) if os.path.exists(JOURNAL) and PASSWORT else {}
    J.setdefault("meldungen", [])
    gesehen = set(J.get("gesehen") or [])
    erster = not gesehen
    start = time.time()
    n_neu = 0
    while True:
        for e in sorted(holen(), key=lambda x: x["ts"]):
            if e["id"] in gesehen:
                continue
            gesehen.add(e["id"])
            if erster or jetzt_ms() - e["ts"] > 3 * 3_600_000:
                continue                       # Altbestand beim ersten Start / zu alt: nicht melden
            # sofort melden, Einschätzung folgt
            push(e["titel"][:180] + "\nJetzt schnell prüfen – Shops stornieren oft innerhalb von Minuten.", "🚨 Preisfehler", e["link"])
            e["ki"] = ki(e)
            k = e["ki"] or {}
            if k:
                zeilen = []
                if k.get("preis_eur") is not None:
                    zeilen.append(f"{k['preis_eur']} € statt {k.get('normalpreis_eur') or '?'} €")
                if k.get("wiederverkauf_eur"):
                    zeilen.append(f"Wiederverkauf ca. {k['wiederverkauf_eur']} €")
                zeilen.append(f"Storno-Risiko {k.get('storno_risiko', '?')}")
                push(" · ".join(zeilen) + (f"\n{k['hinweis']}" if k.get("hinweis") else ""),
                     ("👍 " if k.get("lohnt") else "🤷 ") + (k.get("produkt") or e["titel"][:60]), e["link"], "default")
            e["gemeldet"] = jetzt_ms()
            J["meldungen"].insert(0, e)
            n_neu += 1
        erster = False
        J["meldungen"] = J["meldungen"][:200]
        J["gesehen"] = list(gesehen)[-3000:]
        if time.time() - start > LAUFZEIT_S:
            break
        time.sleep(TAKT_S)
    J["stand"] = jetzt_ms()
    print(f"Preisfehler-Alarm: {n_neu} neue Meldungen in {(time.time() - start) / 3600:.1f} Std.")
    if PASSWORT:
        schutz.journal_speichern(J, JOURNAL, PASSWORT)
    open(HASH, "w").write(hashlib.sha256(json.dumps(J.get("meldungen", [])[:50], sort_keys=True, default=str).encode()).hexdigest())


if __name__ == "__main__":
    main()
