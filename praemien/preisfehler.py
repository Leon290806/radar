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


# ---------------- Eigener Scanner: Shops mit öffentlicher Produktliste ----------------
import urllib.robotparser  # noqa: E402

KANDIDATEN = os.path.join(HIER, "shop_kandidaten.txt")
SHOPS_PRO_MINUTE = 3
MAX_SEITEN = 30
FALL = 0.35          # Preis unter 35 % des üblichen Preises = Verdacht
MIN_REF = 30         # nur Produkte, die normalerweise mindestens 30 kosten


def _robots(basis):
    rp = urllib.robotparser.RobotFileParser()
    try:
        r = S.get(basis + "/robots.txt", timeout=15)
        rp.parse(r.text.splitlines() if r.ok else [])
    except requests.RequestException:
        rp.parse([])
    return rp


def shops_pruefen(J):
    """Kandidaten einordnen: Shopify-Produktliste öffentlich und laut robots.txt erlaubt? (neu geprüft alle 7 Tage)"""
    SH = J.setdefault("shops", {})
    try:
        kand = [l.strip() for l in open(KANDIDATEN, encoding="utf-8") if l.strip() and not l.startswith("#")]
    except OSError:
        return
    jetzt = time.time()
    for d in kand:
        x = SH.get(d)
        if x and jetzt - x.get("geprueft", 0) < 7 * 86400:
            continue
        info = {"geprueft": jetzt, "ok": False}
        try:
            r = S.get(f"https://{d}/products.json", params={"limit": 1}, timeout=20)
            basis = re.match(r"https?://[^/]+(?:/[a-z]{2}(?:-[a-z]{2})?)?(?=/products\.json)", r.url)
            j = r.json() if r.ok and "json" in r.headers.get("content-type", "") else None
            if isinstance(j, dict) and j.get("products") is not None and basis:
                rp = _robots(re.match(r"https?://[^/]+", r.url).group(0))
                if rp.can_fetch(S.headers["User-Agent"], basis.group(0) + "/products.json"):
                    info.update({"ok": True, "basis": basis.group(0)})
                else:
                    info["grund"] = "robots.txt verbietet"
        except (requests.RequestException, ValueError, AttributeError):
            info["grund"] = "nicht erreichbar"
        SH[d] = info
        time.sleep(0.5)


def shop_scannen(J, d):
    """Alle Produkte eines Shops lesen, mit den bisher gesehenen Preisen vergleichen. Liefert Funde."""
    x = J["shops"][d]
    basis = x["basis"]
    P = J.setdefault("preise", {}).setdefault(d, {})
    erster = not P
    funde, n = [], 0
    for seite in range(1, MAX_SEITEN + 1):
        try:
            r = S.get(basis + "/products.json", params={"limit": 250, "page": seite}, timeout=25)
            j = r.json() if r.ok else {}
            prod = (j.get("products") or []) if isinstance(j, dict) else []
        except (requests.RequestException, ValueError):
            break
        if not prod:
            break
        for p in prod:
            for v in p.get("variants") or []:
                try:
                    preis = float(v.get("price"))
                except (TypeError, ValueError):
                    continue
                n += 1
                vid = str(v.get("id"))
                alt = P.get(vid)
                if alt is None:
                    P[vid] = [preis, preis]
                    continue
                ref, letzt = alt
                if v.get("available") and ref >= MIN_REF and (preis <= ref * FALL) and preis < letzt and not erster:
                    vergleich = v.get("compare_at_price")
                    funde.append({"id": f"{d}|{vid}|{preis}", "titel": f"{p.get('title')} {('– ' + v.get('title')) if v.get('title') not in (None, 'Default Title') else ''}".strip(),
                                  "link": f"{basis}/products/{p.get('handle')}?variant={vid}", "preis": preis, "ref": round(ref, 2),
                                  "vergleich": vergleich, "shop": d, "ts": jetzt_ms(),
                                  "text": f"Shop {d}: {p.get('title')} ({v.get('title')}) kostet jetzt {preis} statt bisher üblich {ref:.2f}. "
                                          f"Streichpreis laut Shop: {vergleich}. Hersteller: {p.get('vendor')}. Typ: {p.get('product_type')}."})
                # üblichen Preis langsam nachführen; Ausreißer nach unten verschieben ihn nicht
                if ref * 0.5 <= preis <= ref * 2:
                    ref = ref * 0.8 + preis * 0.2
                elif preis > ref * 2:
                    ref = preis
                P[vid] = [round(ref, 2), preis]
        if len(prod) < 250:
            break
        time.sleep(1.5)
    x.update({"produkte": n, "gescannt": jetzt_ms()})
    return funde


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
    shops_pruefen(J)
    reihe = [d for d, x in J["shops"].items() if x.get("ok")]
    print(f"Eigener Scanner: {len(reihe)} Shops mit öffentlicher Produktliste")
    pos = 0
    gemeldet_shop = set(J.get("gemeldet_shop") or [])
    while True:
        for _ in range(min(SHOPS_PRO_MINUTE, len(reihe))):
            d = reihe[pos % len(reihe)]
            pos += 1
            try:
                for f in shop_scannen(J, d):
                    if f["id"] in gemeldet_shop:
                        continue
                    gemeldet_shop.add(f["id"])
                    push(f"{f['titel'][:120]}\n{f['preis']:.2f} statt üblich {f['ref']:.2f} – {d}\nSelbst gefunden, noch nicht auf mydealz. Schnell prüfen!",
                         "🔎 Eigener Fund: möglicher Preisfehler", f["link"])
                    f["ki"] = ki(f)
                    f["eigen"] = True
                    f["gemeldet"] = jetzt_ms()
                    J["meldungen"].insert(0, f)
                    n_neu += 1
            except Exception as ex:
                print("Shop", d, type(ex).__name__)
        J["gemeldet_shop"] = list(gemeldet_shop)[-2000:]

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
    J["scanner"] = {"shops": len(reihe), "produkte": sum(x.get("produkte", 0) for x in J["shops"].values() if x.get("ok")),
                    "runde_min": round(len(reihe) / max(1, SHOPS_PRO_MINUTE), 1)}
    print(f"Preisfehler-Alarm: {n_neu} neue Meldungen in {(time.time() - start) / 3600:.1f} Std.; Scanner {J['scanner']}")
    if PASSWORT:
        schutz.journal_speichern(J, JOURNAL, PASSWORT)
    open(HASH, "w").write(hashlib.sha256(json.dumps(J.get("meldungen", [])[:50], sort_keys=True, default=str).encode()).hexdigest())


if __name__ == "__main__":
    main()
