# -*- coding: utf-8 -*-
"""
Leitstand: ein Blick auf alle Radare – laufen sie, gibt es Fehler, was ist auffällig?
Liest die (verschlüsselten) Journale nur, schreibt nichts daran. Den Live-Zustand der GitHub-Läufe holt die Seite
zusätzlich selbst beim Öffnen, damit er auch zwischen zwei Leitstand-Läufen aktuell ist.
"""
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, WURZEL)
import schutz  # noqa: E402

PW = os.environ.get("RADAR_PASSWORT", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "Leon290806/radar")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
SEITE = os.path.join(WURZEL, "docs", "leitstand", "index.html")
HASH = os.path.join(WURZEL, "speicher", "leitstand.hash")
BASIS_URL = f"https://{REPO.split('/')[0].lower()}.github.io/{REPO.split('/')[1]}/"
TZ = ZoneInfo("Europe/Berlin")

# Workflow-Datei, Name, Link, wann spätestens wieder ein erfolgreicher Lauf da sein sollte (Stunden)
RADARE = [
    {"id": "aktien", "name": "Aktien-Radar", "wf": "radar.yml", "link": "", "max_h": 30, "werktags": True, "journal": "journal.enc",
     "takt": "werktags 23:25"},
    {"id": "auftraege", "name": "Auftrags-Radar", "wf": "auftraege.yml", "link": "auftraege/", "max_h": 3, "tagsueber": True,
     "journal": "auftraege.enc", "takt": "alle 15 Min. (6–23 Uhr)"},
    {"id": "bitcoin", "name": "Bitcoin-Radar", "wf": "bitcoin.yml", "link": "bitcoin/", "max_h": 28, "journal": "bitcoin.enc", "takt": "täglich 7:23"},
    {"id": "smart", "name": "Smart-Money-Radar", "wf": "smart.yml", "link": "smart/", "max_h": 2, "journal": "smart.enc", "takt": "alle 15 Min."},
    {"id": "labor", "name": "Strategie-Labor", "wf": "labor.yml", "link": "labor/", "max_h": 28, "journal": "labor.enc", "takt": "täglich 22:07"},
    {"id": "kanaele", "name": "Signal-Kanäle", "wf": "kanaele.yml", "link": "smart/#kanaele", "max_h": 4, "journal": "kanaele_ergebnis.enc", "takt": "stündlich"},
    {"id": "meme", "name": "Memecoin-Test", "wf": "memecoin.yml", "link": "smart/#meme", "max_h": 8, "journal": "memecoin_ergebnis.enc", "takt": "durchgehend (Läufe à 6 Std.)"},
    {"id": "liq", "name": "Liquidationskarte", "wf": "liqkarte.yml", "link": "smart/#liq", "max_h": 3, "journal": "liqkarte.enc", "takt": "stündlich"},
    {"id": "stable", "name": "Stablecoins", "wf": "stable.yml", "link": "smart/#stable", "max_h": 3, "journal": "stable.enc", "takt": "stündlich"},
    {"id": "preisfehler", "name": "Preisfehler-Alarm", "wf": "preisfehler.yml", "link": "auftraege/", "max_h": 7, "journal": "preisfehler.enc", "takt": "durchgehend, jede Minute"},
    {"id": "praemien", "name": "Prämien-Radar", "wf": "praemien.yml", "link": "auftraege/", "max_h": 3, "journal": "praemien.enc", "takt": "stündlich (6–23 Uhr)"},
    {"id": "bounty", "name": "Bounty-Löser", "wf": "bounty-loeser.yml", "link": "auftraege/", "max_h": 14, "journal": "loeser.enc", "takt": "2× täglich"},
    {"id": "ideen", "name": "Ideen-Prüfstand", "wf": "ideen.yml", "link": "smart/#ideen", "max_h": 3, "journal": "ideen.enc", "takt": "stündlich"},
    {"id": "funding", "name": "Funding-Carry", "wf": "funding.yml", "link": "smart/#funding", "max_h": 3, "journal": "funding.enc", "takt": "stündlich"},
    {"id": "lsob", "name": "LSOB-Studie", "wf": "lsob.yml", "link": "", "max_h": 28, "takt": "täglich 6:47"},
    {"id": "sicherung", "name": "Datensicherung", "wf": "sicherung.yml", "link": "", "max_h": 28, "takt": "täglich 4:17"},
]


# Was jeder Radar durchforstet (für den Überblick)
BESCHREIBUNG = {
    "aktien": "Kurse und Kennzahlen für die Aktien-Strategie, Abgleich mit dem Papier-Depot",
    "auftraege": "Auftragsplattformen nach Aufträgen durchsuchen, die Claude lösen kann – voller Scan alle 90 Min., dazwischen Schnellscan",
    "bitcoin": "Bitcoin-Tageswerte (On-Chain, Kurs) für das Bitcoin-Radar",
    "smart": "Positionen der Top-Trader auf Hyperliquid, Spiegel-Portfolio, Markt-Scanner, 15-Minuten-Krypto-Test",
    "labor": "Kurs- und Open-Interest-Archive laden, alle Strategie-Ideen mit Zufalls- und Vorwärtstests prüfen",
    "kanaele": "10 Telegram-Signalkanäle lesen und jedes Signal gegen Minutenkurse von bis zu 8 Börsen nachrechnen",
    "meme": "Neue Memecoin-Pools, Sicherheitschecks, 4 Papier-Depots mit Kursprüfung alle 15 Sekunden",
    "liq": "Positionen der 1.200 größten Hyperliquid-Konten → Liquidationskarte, OKX-Liquidationen",
    "stable": "Stablecoin-Kurse gegen ihren Sollwert, Papier-Tests mit Kauf-Orders",
    "preisfehler": "mydealz-Preisfehler jede Minute prüfen und sofort melden",
    "praemien": "Neukunden-Prämien von Banken, Brokern und Kreditkarten finden, Bedingungen von Claude zusammengefasst",
    "bounty": "Für die besten Programmier-Prämien Lösungsvorschläge erarbeiten (Projekte nur lesen)",
    "ideen": "Binance-Listing-Ankündigungen, Rückblick Listings und Uhrzeit-Muster",
    "funding": "Funding-Raten von Hyperliquid und OKX, Rückblick seit 2020",
    "lsob": "LSOB-Studie: tägliche Vorwärts-Simulation",
}
VIERTELSTUNDE = [
    ["Smart-Money-Radar", "alle 15 Min., rund um die Uhr", "smart"],
    ["Auftrags-Radar (Schnellscan)", "alle 15 Min. von 6 bis 23 Uhr", "auftraege"],
    ["Memecoin-Test", "durchgehend, Kurse alle 15 Sek.", "meme"],
]


# Preise Claude-API in USD je Million Token (Eingabe, Ausgabe, Cache schreiben 5 Min., Cache lesen) – Stand Dez. 2026,
# Quelle: platform.claude.com/docs/en/about-claude/pricing
KI_PREISE = {"sonnet-5-5": (2, 10, 2.5, 0.10), "opus-5-5": (4, 20, 5, 0.20), "haiku-5-5": (0.10, 0.50, 0.125, 0.01),
             "fable-5-2": (8, 40, 10, 0.20), "sonnet-5": (2, 10, 2.5, 0.20), "opus-5": (5, 25, 6.25, 0.50), "sonnet-4": (3, 15, 3.75, 0.30),
             "haiku-4": (1, 5, 1.25, 0.10)}
# Feste Kosten pro Monat (EUR). freelancer.com Plus: 9,95 $ monatlich laut freelancer.com – bei Abweichung hier anpassen.
FIXKOSTEN = [["freelancer.com Plus (Probemonat gratis – verlängert sich danach automatisch, vorher entscheiden)", 0.0, "EUR"], ["GitHub Actions (öffentliches Repo)", 0.0, "EUR"],
             ["Daten-Schnittstellen (Binance, Hyperliquid, Open-Meteo, …)", 0.0, "EUR"], ["Push-Nachrichten (ntfy.sh)", 0.0, "EUR"]]


def _preis(modell):
    m = (modell or "").lower()
    for k, v in KI_PREISE.items():
        if k in m:
            return v
    return KI_PREISE["sonnet-5-5"]


def usd_eur():
    try:
        r = requests.get("https://api.frankfurter.app/latest", params={"from": "USD", "to": "EUR"}, timeout=15)
        return float(r.json()["rates"]["EUR"])
    except Exception:
        return 0.9


def kosten_daten(ordner, kurs):
    """KI-Kosten je Tag und Radar aus den Zählerdateien (gezählt seit Einbau), dazu feste Monatskosten."""
    tage = {}
    for f in sorted(os.listdir(ordner)) if os.path.isdir(ordner) else []:
        if not f.endswith(".json"):
            continue
        try:
            Z = json.load(open(os.path.join(ordner, f), encoding="utf-8"))
        except Exception:
            continue
        for t, T in (Z.get("tage") or {}).items():
            for m, (n, i, o, cw, cr) in (T.get("ki") or {}).items():
                p = _preis(m)
                usd = (i * p[0] + o * p[1] + cw * p[2] + cr * p[3]) / 1e6
                x = tage.setdefault(t, {"usd": 0.0, "aufrufe": 0, "radare": {}})
                x["usd"] += usd
                x["aufrufe"] += n
                x["radare"][f[:-5]] = x["radare"].get(f[:-5], 0.0) + usd
    fix_monat = sum(b * (kurs if w == "USD" else 1) for _, b, w in FIXKOSTEN)
    heute = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    fertig = sorted(t for t in tage if t < heute)[-7:]
    schnitt_ki = sum(tage[t]["usd"] for t in fertig) / len(fertig) * kurs if fertig else None
    monat = heute[:7]
    ki_monat = sum(x["usd"] for t, x in tage.items() if t.startswith(monat)) * kurs
    return {"kurs": kurs, "heute": {"ki_eur": round(tage.get(heute, {}).get("usd", 0) * kurs, 3), "aufrufe": tage.get(heute, {}).get("aufrufe", 0),
                                    "radare": {k: round(v * kurs, 3) for k, v in tage.get(heute, {}).get("radare", {}).items()}},
            "gestern": ({"tag": fertig[-1], "ki_eur": round(tage[fertig[-1]]["usd"] * kurs, 3), "aufrufe": tage[fertig[-1]]["aufrufe"]} if fertig else None),
            "schnitt_ki_tag": round(schnitt_ki, 3) if schnitt_ki is not None else None,
            "fix_monat": round(fix_monat, 2), "fix_tag": round(fix_monat / 30.4, 3), "fix": [[n, round(b * (kurs if w == "USD" else 1), 2)] for n, b, w in FIXKOSTEN],
            "ki_monat_bisher": round(ki_monat, 2),
            "monat_hochgerechnet": round(fix_monat + (schnitt_ki if schnitt_ki is not None else tage.get(heute, {}).get("usd", 0) * kurs) * 30.4, 2),
            "seit": min(tage) if tage else None}


def zaehler_daten():
    ordner = os.path.join(WURZEL, "speicher", "zaehler")
    heute = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out, hosts_ges, heute_hosts = {}, {}, set()
    if not os.path.isdir(ordner):
        return {"radare": {}, "hosts": [], "heute": heute}
    for f in sorted(os.listdir(ordner)):
        if not f.endswith(".json"):
            continue
        try:
            Z = json.load(open(os.path.join(ordner, f), encoding="utf-8"))
        except Exception:
            continue
        rid = f[:-5]
        tage = Z.get("tage") or {}
        heute_hosts.update(((tage.get(heute) or {}).get("hosts") or {}).keys())
        def summe(t):
            T = tage.get(t) or {}
            H = T.get("hosts") or {}
            return {"laeufe": T.get("laeufe", 0), "anfragen": sum(v[0] for v in H.values()), "bytes": sum(v[1] for v in H.values()),
                    "werte": sum(v[2] for v in H.values()), "hosts": len(H), "analysiert": T.get("analysiert", 0)}
        fertig = sorted(t for t in tage if t < heute)[-7:]
        schnitt = {}
        if fertig:
            for k in ("laeufe", "anfragen", "bytes", "werte", "hosts", "analysiert"):
                schnitt[k] = round(sum(summe(t)[k] for t in fertig) / len(fertig))
        tag = fertig[-1] if fertig else None
        for t in ([tag] if tag else []) + [heute]:
            for h, v in ((tage.get(t) or {}).get("hosts") or {}).items():
                x = hosts_ges.setdefault(h, {"anfragen": 0, "werte": 0, "bytes": 0, "radare": set()})
                if t == (tag or heute):
                    x["anfragen"] += v[0]
                    x["werte"] += v[2]
                    x["bytes"] += v[1]
                x["radare"].add(rid)
        out[rid] = {"heute": summe(heute), "gestern": summe(tag) if tag else None, "gestern_tag": tag, "schnitt7": schnitt, "tage_gezaehlt": len(tage),
                    "letzter_lauf": Z.get("letzter_lauf"), "seit": min(tage) if tage else None}
    H = sorted(({"host": h, **{k: v for k, v in x.items() if k != "radare"}, "radare": sorted(x["radare"])} for h, x in hosts_ges.items()),
               key=lambda x: -x["anfragen"])
    try:
        kosten = kosten_daten(ordner, usd_eur())
    except Exception as ex:
        print("Kosten nicht berechenbar:", type(ex).__name__)
        kosten = None
    return {"radare": out, "hosts": H, "heute": heute, "hosts_heute": len(heute_hosts), "kosten": kosten}


def _zahl(x):
    x = x or 0
    if x >= 1e9:
        return f"{x / 1e9:.1f} Mrd.".replace(".", ",", 1)
    if x >= 1e6:
        return f"{x / 1e6:.1f} Mio.".replace(".", ",", 1)
    return f"{x:,.0f}".replace(",", ".")


def tages_text(ZD, radare, tag):
    """Kurzer Satz: was alle Radare an diesem (UTC-)Tag durchsucht und ausgewertet haben."""
    R = ZD.get("radare") or {}
    hosts = set()
    summe = {"anfragen": 0, "werte": 0, "bytes": 0, "laeufe": 0, "analysiert": 0}
    top = []
    for rid, r in R.items():
        w = r["heute"] if tag == ZD["heute"] else (r.get("gestern") if r.get("gestern_tag") == tag else None)
        if not w:
            continue
        for k in summe:
            summe[k] += w.get(k) or 0
        top.append((w.get("werte", 0) + w.get("analysiert", 0), rid))
    namen = {x["id"]: x["name"] for x in radare}
    fehler = 0
    for x in radare:
        fehler += sum(1 for l in (x.get("laeufe") or []) if l.get("ergebnis") == "failure" and (l.get("ende") or "")[:10] == tag)
    best = namen.get(max(top)[1], max(top)[1]) if top else "–"
    n_hosts = ZD.get("hosts_heute", 0) if tag == ZD["heute"] else len(ZD.get("hosts") or [])
    txt = (f"{n_hosts} Webseiten & Schnittstellen durchsucht · {_zahl(summe['anfragen'])} Abfragen · "
           f"{_zahl(summe['werte'])} Datenpunkte geprüft")
    if summe["analysiert"]:
        txt += f" · {_zahl(summe['analysiert'])} Datenpunkte in Backtests analysiert"
    txt += f" · {_zahl(summe['bytes'] / 1e6)} MB · {summe['laeufe']} Läufe, {fehler} Fehler. Am fleißigsten: {best}."
    return txt


def tages_push(ZD, radare):
    thema = os.environ.get("NTFY_THEMA", "")
    jetzt = datetime.now(timezone.utc)
    pfad = os.path.join(WURZEL, "speicher", "leitstand_push.json")
    try:
        P = json.load(open(pfad))
    except Exception:
        P = {}
    berlin = jetzt.astimezone(TZ)
    tag = berlin.strftime("%Y-%m-%d")
    if not thema or not ZD or berlin.hour < 20 or P.get("tag") == tag:
        return
    text = f"Heute bis {berlin:%H:%M} Uhr: " + tages_text(ZD, radare, ZD["heute"])
    K = ZD.get("kosten") or {}
    if K:
        text += f" Kosten heute: {K['heute']['ki_eur'] + K['fix_tag']:.2f} € (KI {K['heute']['ki_eur']:.2f} €), Monat hochgerechnet ca. {K['monat_hochgerechnet']:.0f} €."
    try:
        requests.post(f"https://ntfy.sh/{thema}", data=text.encode("utf-8"), timeout=20,
                      headers={"Title": "Radare heute".encode("utf-8"), "Click": BASIS_URL + "leitstand/", "Tags": "satellite"})
        json.dump({"tag": tag, "text": text}, open(pfad, "w"))
        print("Tages-Push gesendet")
    except Exception as ex:
        print("Tages-Push fehlgeschlagen:", type(ex).__name__)


def laden(datei):
    pfad = os.path.join(WURZEL, "speicher", datei)
    try:
        if datei.endswith(".enc"):
            return schutz.journal_laden(pfad, PW) if PW and os.path.exists(pfad) else None
        return json.load(open(pfad, encoding="utf-8"))
    except Exception as ex:
        print(f"  {datei}: nicht lesbar ({type(ex).__name__})")
        return None


def gh(pfad, **params):
    h = {"Accept": "application/vnd.github+json"}
    if TOKEN:
        h["Authorization"] = f"Bearer {TOKEN}"
    r = requests.get(f"https://api.github.com/repos/{REPO}/{pfad}", params=params, headers=h, timeout=30)
    r.raise_for_status()
    return r.json()


def laeufe(wf):
    try:
        runs = gh(f"actions/workflows/{wf}/runs", per_page=20).get("workflow_runs", [])
    except Exception:
        return None
    return [{"status": r["status"], "ergebnis": r["conclusion"], "start": r["run_started_at"] or r["created_at"], "ende": r["updated_at"],
             "url": r["html_url"], "anlass": r["event"]} for r in runs]


def _ms_zeit(ms):
    return datetime.fromtimestamp(ms / 1000, TZ).strftime("%d.%m. %H:%M") if ms else None


def _pct(x):
    return f"{x * 100:+.1f} %".replace(".", ",") if x is not None else "–"


# ---------------------------------------------------------------------------
# Kennzahlen und Auffälligkeiten je Radar (alles defensiv – Journale ändern sich)
# ---------------------------------------------------------------------------
def aktien(J):
    k, z, a = J.get("kurve") or [], [], []
    offen = [t for t in J.get("trades", []) if t.get("status") == "offen"]
    tag = J.get("letzter_tag")
    neu = [t for t in J.get("trades", []) if t.get("signal_datum") == tag]
    if len(k) >= 2:
        z.append(["Depot heute", _pct(k[-1][1] / k[-2][1] - 1)])
        live = next((x for x in k if x[0] >= (J.get("live_seit") or k[0][0])), k[0])
        z.append(["seit Live-Start", _pct(k[-1][1] / live[1] - 1)])
        trend = "Aufwärtstrend" if k[-1][5] else "Abwärtstrend"
        z.append(["Markt", trend])
        if k[-1][5] != k[-2][5]:
            a.append(["hoch", f"Aktien: Markt wechselt in den {trend}"])
        if k[-1][1] / k[-2][1] - 1 < -0.03:
            a.append(["hoch", f"Aktien: Depot heute {_pct(k[-1][1] / k[-2][1] - 1)}"])
    z.append(["Positionen", str(len(offen))])
    z.append(["Kursstand", tag or "–"])
    if neu:
        a.append(["info", f"Aktien: {len(neu)} neue Kaufsignal(e) – {', '.join(t['ticker'] for t in neu[:5])}"])
    for t in offen:
        e, s = t.get("einstieg_kurs"), t.get("kurs")
        if e and s and s / e - 1 < -0.12:
            a.append(["mittel", f"Aktien: {t['ticker']} liegt {_pct(s / e - 1)} im Minus"])
    hin = J.get("hinweise") or []
    for h in (hin if isinstance(hin, list) else [])[:3]:
        a.append(["mittel", f"Aktien: {h}"])
    return z, a, tag


def auftraege(J):
    z, a = [], []
    heute, top = J.get("heute") or [], J.get("top") or []
    z.append(["Heute empfohlen", str(len(heute))])
    z.append(["Top-Aufträge", str(len(top))])
    z.append(["Einträge gesamt", str(len(J.get("eintraege") or {}))])
    if heute:
        a.append(["info", f"Aufträge: {len(heute)} passende(r) Auftrag/Aufträge heute"])
    l = (J.get("laeufe") or [{}])[-1]
    return z, a, l.get("zeit")


def bitcoin(J):
    z, a = [], []
    z.append(["Score", str(J.get("score", "–"))])
    z.append(["Zone", str(J.get("zone", "–"))])
    v = J.get("verlauf") or []
    zonen = [x[2] for x in v[-4:]]
    if len(set(zonen)) > 1:
        a.append(["hoch", f"Bitcoin: Zone gewechselt → {zonen[-1]} (Score {v[-1][1]})"])
    if J.get("zone") in ("Strong Buy", "Strong Sell"):
        a.append(["hoch", f"Bitcoin: Zone {J.get('zone')}"])
    return z, a, J.get("stand")


def smart(J):
    z, a = [], []
    z.append(["Trader", str(len(J.get("trader") or []))])
    spg = J.get("spiegel") or {}
    ver = spg.get("verlauf") or []
    if ver and spg.get("kapital"):
        w = ver[-1][1] if isinstance(ver[-1], list) else ver[-1].get("wert")
        if w:
            z.append(["Spiegel-Portfolio", _pct(w / spg["kapital"] - 1)])
    z.append(["Konsens-Positionen", str(len(J.get("konsens") or {}))])
    jetzt = time.time() * 1000
    bew = [b for b in J.get("bewegungen") or [] if isinstance(b, dict) and jetzt - (b.get("zeit") or 0) < 86400_000]
    z.append(["Bewegungen 24 h", str(len(bew))])
    if len(bew) >= 15:
        a.append(["mittel", f"Smart-Money: {len(bew)} Trader-Bewegungen in 24 h"])
    pm = J.get("polymarket") or {}
    if pm:
        best = max(pm.values(), key=lambda t: (t.get("real") or 0) / max(t.get("real_einsatz") or 1, 1))
        z.append(["Tracking bestes Konto", f"{best.get('name')} {_pct((best.get('real') or 0) / max(best.get('real_einsatz') or 1, 1))}"])
    return z, a, J.get("stand")


def labor(J):
    z, a = [], []
    erg = (J.get("pruefung") or {}).get("ergebnisse") or []
    best = [x for x in erg if x.get("stufe") == 4]
    z.append(["Kandidaten", str(len(erg))])
    z.append(["über Stufe 1", str(sum(1 for x in erg if x.get("stufe", 0) >= 1))])
    z.append(["bestanden", str(len(best))])
    for x in best:
        a.append(["hoch", f"Labor: {x.get('idee')} auf {x.get('coin')} hat alle 4 Stufen bestanden"])
    for key, P in (J.get("papier") or {}).items():
        s = ((P.get("live") or {}).get("stat") or {})
        if s.get("rendite") is not None:
            z.append([f"Papier {P.get('coin')}", _pct(s["rendite"])])
    return z, a, J.get("stand")


def lsob(J):
    z, a = [], []
    for v in J.get("verfolgt") or []:
        s = (v.get("live") or {}).get("stat") or {}
        z.append([v.get("name", "?"), f"{s.get('n', 0)} Trades · Ø {s.get('avgR', '–')} R"])
    return z, a, None


def kanaele(J):
    z, a = [], []
    for k in J.get("kanaele") or []:
        if k.get("fehler") and not k.get("zus"):
            a.append(["mittel", f"Signal-Kanäle: {k.get('name')} – {k['fehler']}"])
            continue
        zs = k.get("zus") or {}
        if k.get("art") == "signale":
            st = (zs.get("regeln") or {}).get("staffel") or {}
            z.append([k.get("name"), f"{zs.get('fertig', 0)} Signale · Ø {st.get('mittel', '–')} R"])
    for p in J.get("protokoll") or []:
        if "Sitzung ungültig" in p or "Zugang fehlt" in p:
            a.append(["hoch", "Signal-Kanäle: " + p])
    return z, a, J.get("stand")


def meme(J):
    z = []
    for s, name in (("ohne_whale", "3 Filter"), ("desk", "Night Desk"), ("schwarm", "4 Filter"), ("kontrolle", "ohne Filter")):
        st = ((J.get("strategien") or {}).get(s) or {}).get("stat") or {}
        if st.get("n"):
            z.append([name, f"{st['n']} Trades · {st['pnl']:+.2f} $"])
    zz = J.get("zaehler") or {}
    z.insert(0, ["geprüft", f"{zz.get('gescoutet', 0)} Coins von {zz.get('pools', 0)} neuen Pools"])
    return z, [], J.get("stand")


def liq(J):
    z = []
    for c, K in (J.get("karte") or {}).items():
        n = (K.get("nah") or {}).get("0.06") or {}
        z.append([c, f"{K.get('positionen', 0)} Wal-Positionen · Übergewicht ±6 %: {n.get('imb', 0):+.2f}"])
    a = [] if (J.get("abgefragt") or 0) > 0.5 * (J.get("konten_n") or 1) else [["mittel", "Liquidationskarte: weniger als die Hälfte der Konten abgefragt"]]
    return z, a, J.get("stand")


def stable(J):
    L = J.get("live") or {}
    z = [[n, f"{(v.get('abw') or 0) * 100:+.2f} %"] for n, v in sorted(L.items(), key=lambda x: x[1].get("abw") or 0)[:3]]
    a = [["mittel", f"Stablecoin {n} {(v.get('abw') or 0) * 100:+.2f} % vom Sollwert"] for n, v in L.items() if abs(v.get("abw") or 0) >= 0.01]
    return z, a, J.get("stand")


def funding(J):
    z = []
    for b, p in (J.get("papier") or {}).items():
        z.append([b, f"{(p.get('summe') or 0) * 100:+.2f} % · {len(p.get('drin') or [])} Coins"])
    heiss = [c for c, v in ((J.get("live") or {}).get("okx") or {}).items() if v >= 0.3]
    a = [["mittel", "Funding heiß (≥ 30 %/Jahr bei OKX): " + ", ".join(heiss)]] if heiss else []
    return z, a, J.get("stand")


def ideen(J):
    E = (J.get("papier_listings") or {}).get("ereignisse") or {}
    z = [["Listings im Papier-Test", str(len(E))]]
    return z, [], J.get("stand")


def bounty(J):
    L = J.get("loesungen") or []
    return [["Lösungen bereit", str(sum(1 for x in L if x.get("status") == "bereit"))], ["Prämien angeschaut", str(len(J.get("versucht") or {}))]], [], None


def praemien(J):
    A = (J.get("angebote") or {}).values()
    lohn = [a for a in A if a.get("status") == "neu" and (a.get("ki") or {}).get("lohnt")]
    erh = sum(a.get("erhalten_eur") or 0 for a in A if a.get("status") == "erhalten")
    return [["lohnende Angebote", str(len(lohn))], ["erhalten", f"{erh:.0f} €"]], [], J.get("stand")


def preisfehler(J):
    M = J.get("meldungen") or []
    return [["Meldungen gesamt", str(len(M))]], [], J.get("stand")


def sicherung():
    try:
        rel = gh("releases/tags/datensicherung")
    except Exception:
        return [["Sicherungen", "noch keine"]], [["mittel", "Datensicherung: noch keine Sicherung vorhanden"]], None, []
    assets = sorted(rel.get("assets", []), key=lambda x: x["name"], reverse=True)
    liste = [{"name": x["name"], "groesse": x["size"], "url": x["browser_download_url"], "zeit": x["created_at"]} for x in assets]
    z = [["Sicherungen", str(len(liste))], ["letzte", liste[0]["name"].replace("sicherung-", "").replace(".zip", "") if liste else "–"]]
    return z, [], None, liste[:60]


AUSWERTER = {"aktien": aktien, "auftraege": auftraege, "bitcoin": bitcoin, "smart": smart, "labor": labor, "kanaele": kanaele, "meme": meme, "liq": liq, "stable": stable, "funding": funding, "ideen": ideen, "bounty": bounty, "praemien": praemien, "preisfehler": preisfehler}


def main():
    t0 = time.time()
    jetzt = datetime.now(timezone.utc)
    out, alle_a = [], []
    for R in RADARE:
        e = {k: R.get(k) for k in ("id", "name", "wf", "max_h", "takt", "werktags", "tagsueber")}
        e["link"] = BASIS_URL + R["link"] if R.get("link") is not None and (R["link"] or R["id"] == "aktien") else None
        e["laeufe"] = laeufe(R["wf"])
        try:                                    # per „Radar-Schalter“ ausgeschaltet? → grau statt Fehler
            e["aus"] = gh(f"actions/workflows/{R['wf']}").get("state") != "active"
        except Exception:
            e["aus"] = False
        try:
            if R["id"] == "sicherung":
                e["kennzahlen"], a, e["stand"], e["dateien"] = sicherung()
            elif R["id"] == "lsob":
                J = laden("lsob.json") or {}
                e["kennzahlen"], a, e["stand"] = lsob(J)
                e["stand"] = J.get("stand")
            else:
                J = laden(R["journal"])
                if J is None:
                    e["kennzahlen"], a, e["stand"] = [], [["mittel", f"{R['name']}: Journal nicht lesbar"]], None
                else:
                    e["kennzahlen"], a, st = AUSWERTER[R["id"]](J)
                    e["stand"] = _ms_zeit(st) if isinstance(st, (int, float)) else st
                    e["meldungen"] = [p.get("text") if isinstance(p, dict) else str(p) for p in (J.get("protokoll") or [])[:4]]
        except Exception as ex:
            e["kennzahlen"], a = [], [["mittel", f"{R['name']}: Auswertung fehlgeschlagen ({type(ex).__name__})"]]
        if e.get("aus"):
            a = []
        e["auffaellig"] = a
        alle_a += a
        out.append(e)
        print(f"  {R['name']}: {len(e.get('kennzahlen') or [])} Kennzahlen, {len(a)} Auffälligkeiten")
    la = laden("labor_aktien.json")
    try:
        ZD = zaehler_daten()
    except Exception as ex:
        print("Zähler nicht lesbar:", type(ex).__name__)
        ZD = None
    D = {"radare": out, "auffaellig": alle_a, "repo": REPO, "basis": BASIS_URL, "erzeugt": jetzt.isoformat(),
         "labor_aktien": {k: la.get(k) for k in ("stufe", "grund", "datum")} if la else None,
         "zaehler": ZD, "zaehler_text": tages_text(ZD, out, ZD["heute"]) if ZD and ZD.get("radare") else None, "beschreibung": BESCHREIBUNG, "viertelstunde": VIERTELSTUNDE,
         "release_url": f"https://github.com/{REPO}/releases/tag/datensicherung", "actions_url": f"https://github.com/{REPO}/actions"}
    tages_push(ZD, out)
    roh = json.dumps({k: v for k, v in D.items() if k != "erzeugt"}, sort_keys=True, default=str)
    neu_hash = hashlib.sha256(roh.encode()).hexdigest()
    alt_hash = open(HASH).read().strip() if os.path.exists(HASH) else ""
    alt_zeit = os.path.getmtime(SEITE) if os.path.exists(SEITE) else 0
    if neu_hash == alt_hash and time.time() - alt_zeit < 6 * 3600 and "--immer" not in sys.argv:
        print("Leitstand unverändert – kein neuer Stand.")
        return
    import seite
    html = seite.erstelle(D)
    if PW:
        html = schutz.dashboard_sperren(html, PW)
    os.makedirs(os.path.dirname(SEITE), exist_ok=True)
    open(SEITE, "w", encoding="utf-8").write(html)
    open(HASH, "w").write(neu_hash)
    print(f"Leitstand geschrieben ({len(html) // 1024} KB, {len(alle_a)} Auffälligkeiten) in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
