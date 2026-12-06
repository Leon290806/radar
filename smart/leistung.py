# -*- coding: utf-8 -*-
"""
Leistungs-Übersicht: alle laufenden Papier-Tests auf einer gemeinsamen Zeitachse, jeweils mit Bitcoin und Nasdaq 100
im selben Zeitraum. Reines Python (der Smart-Workflow hat kein numpy).

Jede Strategie liefert Punkte [Zeit in ms, Rendite seit Start als Anteil]. Daraus wird ein Raster von höchstens
PUNKTE Zeitpunkten zwischen Start und jetzt gebaut (letzter bekannter Wert gilt), dazu BTC und Nasdaq relativ zum Start.
"""
import bisect
import json
import os
import time
from datetime import datetime, timezone

import requests

import einstellungen as E

PUNKTE = 120
TAG = 86_400_000


# ------------------------------------------------------------------ Vergleichskurse (Yahoo, einmal täglich)
def _yahoo(ticker, tage=400):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
    r = requests.get(url, params={"range": f"{tage}d" if tage < 365 else "2y", "interval": "1d"}, timeout=30,
                     headers={"User-Agent": "Mozilla/5.0 (radar, privat)"})
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    ts, cl = res["timestamp"], res["indicators"]["quote"][0]["close"]
    return [[int(t) * 1000, float(c)] for t, c in zip(ts, cl) if c is not None]


def vergleichskurse(S):
    B = S.setdefault("benchmarks", {})
    if time.time() * 1000 - B.get("stand", 0) > 6 * 3600_000 or not B.get("btc"):
        for k, t in (("btc", "BTC-USD"), ("ndx", "QQQ")):
            try:
                B[k] = _yahoo(t)
            except Exception as ex:
                print("Vergleichskurs", t, type(ex).__name__, str(ex)[:80])
        B["stand"] = int(time.time() * 1000)
    # aktueller BTC-Kurs aus dem Radar (Hyperliquid) anhängen, damit die Linie bis jetzt reicht
    px = (S.get("preise") or {}).get("BTC")
    btc = list(B.get("btc") or [])
    if px and btc:
        btc.append([int(S.get("stand") or time.time() * 1000), float(px)])
    return {"btc": btc, "ndx": B.get("ndx") or []}


# ------------------------------------------------------------------ Hilfen
def _wert_bei(reihe, t):
    """Letzter Wert mit Zeit <= t (reihe sortiert nach Zeit)."""
    if not reihe:
        return None
    i = bisect.bisect_right([p[0] for p in reihe], t) - 1
    return reihe[i][1] if i >= 0 else None


def _rel(reihe, start, t):
    a, b = _wert_bei(reihe, start), _wert_bei(reihe, t)
    if a is None:
        a = reihe[0][1] if reihe and reihe[0][0] - start < 5 * TAG else None
    return (b / a - 1) if a and b else None


def _stufen(ereignisse, start):
    """Ereignisse [Zeit, Rendite] → kumulierte Kurve, beginnend bei 0."""
    pkt, s = [[start, 0.0]], 0.0
    for t, r in sorted(ereignisse):
        s += r
        pkt.append([int(t), s])
    return pkt


def _ms(x):
    if isinstance(x, str):
        return int(datetime.fromisoformat(x[:10]).replace(tzinfo=timezone.utc).timestamp() * 1000)
    return int(x) if x and x > 1e11 else int(x * 1000) if x else None


def _laden(name):
    pfad = os.path.join(E.REPO_WURZEL, "speicher", name)
    if not os.path.exists(pfad):
        return {}
    try:
        import schutz
        return schutz.journal_laden(pfad, E.PASSWORT) if E.PASSWORT else json.load(open(pfad, encoding="utf-8"))
    except Exception as ex:
        print("Leistung: nicht lesbar", name, type(ex).__name__)
        return {}


# ------------------------------------------------------------------ Strategien einsammeln
def strategien(S):
    out = []

    def neu(id_, name, gruppe, tab, start, pkt, info, einheit=""):
        if start and pkt:
            out.append({"id": "".join(ch if ch.isalnum() else "_" for ch in id_), "name": name, "gruppe": gruppe, "tab": tab, "start": _ms(start), "pkt": sorted(pkt), "info": info, "einheit": einheit})

    SP = S.get("spiegel") or {}
    k = SP.get("kapital") or E.SPIEGEL_KAPITAL
    neu("spiegel", "Spiegel-Portfolio", "Hyperliquid", "spiegel", SP.get("start"),
        [[v[0], v[1] / k - 1] for v in SP.get("verlauf") or [] if v[1]], "kopiert alle Top-Trader anteilig nach Note")
    P = S.get("portfolio") or {}
    neu("konsens", "Konsens-Portfolio", "Hyperliquid", "konsens", P.get("start"),
        [[v[0], v[1] / E.START_KAPITAL - 1] for v in P.get("verlauf") or [] if v[1]], "kauft nur, wenn mehrere Top-Trader einig sind")

    PM = S.get("polymarket") or {}
    if PM:
        zeiten = sorted({v[0] for T in PM.values() for v in T.get("verlauf") or []})
        pkt = []
        for t in zeiten[::max(1, len(zeiten) // 400)] + zeiten[-1:]:
            werte = [_wert_bei(T["verlauf"], t) for T in PM.values() if T.get("verlauf")]
            werte = [w for w in werte if w is not None]
            if werte:
                pkt.append([t, sum(w - E.PM_KAPITAL for w in werte) / (E.PM_KAPITAL * len(werte))])
        neu("polymarket", "Polymarket-Kopien (alle Konten)", "Polymarket", "tracking", min(T.get("start") or 0 for T in PM.values()), pkt,
            f"{len(PM)} Konten realistisch kopiert (30 s später, mit Gebühren), je {E.PM_KAPITAL:,.0f} $".replace(",", "."))
    W = S.get("wetter") or {}
    if W.get("verlauf"):
        neu("wetter", "Polymarket-Wetter (eigenes Modell)", "Polymarket", "scanner", W.get("start") or W["verlauf"][0][0],
            [[v[0], v[1] / E.WX_KAPITAL - 1] for v in W["verlauf"]], "Temperatur-Märkte gegen Wettermodelle")

    M = _laden("memecoin_ergebnis.enc")
    kv = ((M.get("strategien") or {}).get("kontrolle") or {}).get("kurve") or []
    if kv:
        neu("meme", "Memecoins (Kontrolle)", "Krypto-Tests", "meme", M.get("start"), [[t, v / 1000.0] for t, v in kv],
            "je 25 $ pro neuem Coin · in % von 1.000 $ Testkapital")

    K = _laden("liqkarte.enc")
    varianten = [X for R_ in (K.get("papier") or {}).values() for X in R_.values() if X.get("kurve")]
    if varianten:
        zeiten = sorted({p[0] for X in varianten for p in X["kurve"]})
        pkt = [[t, sum(_wert_bei(X["kurve"], t) or 0.0 for X in varianten) / len(varianten)] for t in zeiten]
        neu("liq", "Liquidations-Magnet", "Krypto-Tests", "liq", min(X.get("start") or zeiten[0] for X in varianten), pkt,
            f"Ø aus {len(varianten)} Varianten (BTC, ETH, SOL)")

    St = _laden("stable.enc")
    PL = St.get("papier_limit") or {}
    if PL.get("start"):
        n_stufen = max(1, len(PL.get("summe") or {}) or 1)
        ev = [[x.get("aus_ts") or x.get("ts"), (x.get("r") or 0) / n_stufen] for x in PL.get("trades") or [] if x.get("aus_ts") or x.get("ts")]
        neu("stable_limit", "Stablecoins: Kaufgebote unter 1 $", "Krypto-Tests", "stable", PL["start"], _stufen(ev, PL["start"]),
            "Limit-Gebote bei 0,99 und 0,98 $ für große Stablecoins")
    PS = St.get("papier") or {}
    if PS.get("start"):
        neu("stable_depeg", "Stablecoins: Depeg-Käufe", "Krypto-Tests", "stable", PS["start"],
            _stufen([[x["aus_ts"], x["r"]] for x in PS.get("trades") or [] if x.get("aus_ts")], PS["start"]), "kaufen, wenn ein Stablecoin unter 1 $ fällt")

    F = _laden("funding.enc")
    FH = (F.get("papier") or {}).get("hyperliquid") or {}
    if FH.get("start"):
        neu("funding", "Funding-Carry (Hyperliquid)", "Krypto-Tests", "funding", FH["start"], [[v[0], v[1]] for v in FH.get("verlauf") or []],
            "Spot kaufen + Future shorten, Funding kassieren")

    I = _laden("ideen.enc")
    PO = I.get("papier_optionen") or {}
    if PO.get("start"):
        neu("optionen", "Optionsprämie (Wochen-Straddle)", "Krypto-Tests", "ideen", PO["start"],
            _stufen([[x.get("verfall") or x.get("abgerechnet"), (x.get("r") or 0) / 2] for x in PO.get("trades") or []], PO["start"]),
            "jeden Freitag BTC- und ETH-Straddle verkaufen · in % des Basiswerts")

    V = _laden("vorlauf_live.enc")
    if V.get("start"):
        n = max(1, len(V.get("strategien") or {}) or 3)
        neu("vorlauf", "BTC-Vorlauf (Live-Papier)", "Strategie-Labor", "ideen", V["start"],
            _stufen([[x["aus_zeit"], x["ren"] / n] for x in V.get("trades") or []], V["start"]),
            "erste Strategie mit allen 4 Labor-Stufen · ETH, DOGE, AVAX je ein Drittel")

    V9 = _laden("v9_live.enc")
    if V9.get("start"):
        n9 = max(1, len(V9.get("strategien") or {}) or 1)
        ev = [[x["aus_zeit"], x["ren"] / n9] for x in V9.get("trades") or []]
        offen = sum((o.get("ren") or 0) for o in (V9.get("offen") or {}).values()) / n9
        pkt = _stufen(ev, V9["start"])
        if V9.get("stand"):
            pkt.append([V9["stand"], pkt[-1][1] + offen])
        neu("v9", "Pivot-Ausbruch v9 (Live-Papier)", "Strategie-Labor", "ideen", V9["start"], pkt,
            f"deine Strategie, verbessert · {', '.join(V9.get('strategien') or {})} · Stand inkl. offener Position")

    L = _laden("labor.enc")
    for key, Pp in (L.get("papier") or {}).items():
        kv = (Pp.get("live") or {}).get("kurve") or []
        if Pp.get("idee") in ("vorlauf", "pivot_v9"):
            continue                                   # läuft oben mit echten Hyperliquid-Kursen
        name = {"momentum": "Labor: Momentum", "pivot_v9": "Labor: Pivot-Ausbruch v9"}.get(Pp.get("idee"), "Labor: " + str(Pp.get("idee")))
        neu("labor_" + key, f"{name} ({Pp.get('coin')})", "Strategie-Labor", "ideen", Pp.get("start"),
            [[_ms(z[0]), z[1]] for z in kv], "Beobachtung (nicht alle Stufen bestanden)" if Pp.get("beobachtung") else "alle 4 Stufen bestanden")
    return out


def daten(S):
    B = vergleichskurse(S)
    jetzt = int(S.get("stand") or time.time() * 1000)
    liste = []
    for x in strategien(S):
        start = x["start"]
        if jetzt - start < 3600_000:
            continue
        schritt = (jetzt - start) / (PUNKTE - 1)
        ts = [int(start + i * schritt) for i in range(PUNKTE)]
        reihe = [[start, 0.0]] + [p for p in x["pkt"] if p[0] > start]
        s = [_wert_bei(reihe, t) for t in ts]
        btc = [_rel(B["btc"], start, t) for t in ts]
        ndx = [_rel(B["ndx"], start, t) for t in ts]
        letzte = next((v for v in reversed(s) if v is not None), None)
        liste.append({k: x[k] for k in ("id", "name", "gruppe", "tab", "start", "info", "einheit")} |
                     {"ts": ts, "s": [round(v, 5) if v is not None else None for v in s],
                      "btc": [round(v, 5) if v is not None else None for v in btc], "ndx": [round(v, 5) if v is not None else None for v in ndx],
                      "rendite": letzte, "btc_r": next((v for v in reversed(btc) if v is not None), None),
                      "ndx_r": next((v for v in reversed(ndx) if v is not None), None), "tage": round((jetzt - start) / TAG, 1)})
    return {"liste": liste, "stand": jetzt}
