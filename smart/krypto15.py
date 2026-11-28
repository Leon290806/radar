# -*- coding: utf-8 -*-
"""
Markt-Scanner Krypto 15 Min (PAPIER-Backtest): Polymarket „Bitcoin Up or Down – 15 Minuten“.
Frage: Lohnt es sich, kurz vor Schluss die Seite zu kaufen, die schon fast sicher gewinnt?

Daten: alle abgeschlossenen 15-Minuten-Märkte der letzten K15_TAGE (Gamma-API) und ihr Preisverlauf
(CLOB prices-history, Punkte etwa alle 30–90 s). Für jeden Markt merken wir uns den letzten Kurs der Up-Seite
zu den Prüfzeitpunkten 3 / 2 / 1 / 0,5 Minuten vor Ende (nur wenn dieser Kurs höchstens K15_MAX_ALTER s alt ist)
und das echte Ergebnis. Neue Märkte kommen bei jedem Lauf dazu -> der Backtest wird zum laufenden Vorwärtstest.

Kosten: Sofort-Kauf (Taker) = Kurs + K15_AUFSCHLAG (halber Spread) + Polymarket-Gebühr
         Gebühr je Anteil = Satz × p × (1 − p), Satz aus dem feeSchedule des Marktes (seit Nov. 2026: 0,05)
         Limit-Kauf (Maker) = genau der Kurs, keine Gebühr – bester Fall, unterstellt dass der Auftrag ausgeführt wird.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

import einstellungen as E

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
SERIE = "btc-up-or-down-15m"
_S = requests.Session()
_S.headers["User-Agent"] = "smart-money-radar (privat, Papier-Test, nur lesend)"

ZEITEN = [180, 120, 60, 30]                                  # Sekunden vor Ende
BAENDER = [(0.80, 0.90), (0.90, 0.95), (0.95, 0.98), (0.98, 0.995)]
STANDARD = (60, 0.90, 0.98)                                  # Hauptregel: 1 Min vor Ende, Favorit 90–98 Cent


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ts(s):
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def _markt(e):
    """Gamma-Event -> Datensatz ohne Preise (die kommen aus prices-history)."""
    m = (e.get("markets") or [None])[0]
    try:
        preise = [float(x) for x in json.loads(m["outcomePrices"])]
        ausg = json.loads(m["outcomes"])
        tok = json.loads(m["clobTokenIds"])
        st = _ts(m["eventStartTime"])
    except (KeyError, TypeError, ValueError):
        return {"skip": True}                                  # unbrauchbarer Datensatz -> überspringen
    if ausg[0] != "Up":
        return {"skip": True}
    if sorted(preise) != [0.0, 1.0]:
        return None                                            # noch nicht aufgelöst
    return {"s": st, "ende": st + 900, "u": 1 if preise[0] == 1.0 else 0, "f": (m.get("feeSchedule") or {}).get("rate", 0.0),
            "vol": round(m.get("volumeNum") or 0), "tok": tok[0]}


def _verlauf(rec):
    h = _S.get(CLOB + "/prices-history", params={"market": rec["tok"], "startTs": rec["s"] + 500, "endTs": rec["ende"] + 30, "fidelity": 1},
               timeout=30).json().get("history", [])
    p = []
    for k in ZEITEN:
        t = rec["ende"] - k
        vor = [x for x in h if x["t"] <= t]
        p.append(round(vor[-1]["p"], 4) if vor and t - vor[-1]["t"] <= E.K15_MAX_ALTER else None)
    return p


def laden(K, budget_s):
    """Neue abgeschlossene Märkte ab dem Cursor holen (aufsteigend), Preise parallel nachladen."""
    t0, neu = time.time(), 0
    grenze = int(time.time()) - E.K15_TAGE * 86400
    K["cursor"] = max(K.get("cursor") or grenze, grenze)
    gesehen = {m["s"] for m in K["maerkte"]}
    while time.time() - t0 < budget_s:
        ev = _S.get(GAMMA + "/events", params={"series_slug": SERIE, "closed": "true", "end_date_min": _iso(K["cursor"]),
                                               "order": "endDate", "ascending": "true", "limit": 100}, timeout=40).json()
        recs, offen = [], False
        for e in ev:
            r = _markt(e)
            if r is None:                    # noch nicht aufgelöst -> hier anhalten, nächster Lauf macht weiter
                offen = True
                break
            if not r.get("skip") and r["s"] not in gesehen:
                recs.append(r)
        with ThreadPoolExecutor(6) as pool:
            verl = list(pool.map(lambda r: _try(_verlauf, r), recs))
        for r, p in zip(recs, verl):
            if p is None:                    # Abruf fehlgeschlagen -> ab hier im nächsten Lauf neu versuchen
                offen = True
                break
            r.pop("tok")
            r["p"] = p
            K["maerkte"].append(r)
            gesehen.add(r["s"])
            K["cursor"] = max(K["cursor"], r["ende"])
            neu += 1
        if not recs and not offen and ev:     # Seite nur aus übersprungenen/bekannten Märkten
            K["cursor"] = max(K["cursor"], _ts(ev[-1]["endDate"]))
        if offen or len(ev) < 100:
            break
    K["maerkte"] = sorted([m for m in K["maerkte"] if m["s"] >= grenze], key=lambda m: m["s"])
    return neu


def _try(f, x):
    try:
        return f(x)
    except (requests.RequestException, ValueError):
        return None


def _trade(m, i, lo, hi, taker):
    """Einen Papier-Kauf der Favoriten-Seite auswerten. Rückgabe (einsatz, ergebnis, gewonnen, kurs) je 1 Anteil oder None."""
    p = m["p"][i]
    if p is None:
        return None
    up = p >= 0.5
    q = p if up else 1 - p
    if not (lo <= q < hi):
        return None
    kosten = min(0.999, q + E.K15_AUFSCHLAG) if taker else q
    geb = m["f"] * kosten * (1 - kosten) if taker else 0.0
    gew = (m["u"] == 1) == up
    return kosten + geb, (1.0 if gew else 0.0) - kosten - geb, gew, q


def _zelle(ms, i, lo, hi, taker):
    n = g = 0
    einsatz = erg = qs = 0.0
    for m in ms:
        t = _trade(m, i, lo, hi, taker)
        if t:
            n += 1
            g += t[2]
            einsatz += t[0]
            erg += t[1]
            qs += t[3]
    return {"n": n, "quote": g / n if n else None, "kurs": qs / n if n else None, "roi": erg / einsatz if einsatz else None,
            "je100": round(100 * erg / einsatz, 2) if einsatz else None}


def auswerten(K):
    ms = K["maerkte"]
    halb = len(ms) // 2
    raster = []
    for i, k in enumerate(ZEITEN):
        for lo, hi in BAENDER:
            for taker in (True, False):
                z = _zelle(ms, i, lo, hi, taker)
                z.update({"sek": k, "lo": lo, "hi": hi, "taker": taker,
                          "roi_a": _zelle(ms[:halb], i, lo, hi, taker)["roi"], "roi_b": _zelle(ms[halb:], i, lo, hi, taker)["roi"]})
                raster.append(z)
    # Kalibrierung 1 Minute vor Ende: Was der Markt sagt vs. was passiert
    i60 = ZEITEN.index(60)
    kal = []
    for lo, hi in [(0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 0.95), (0.95, 0.98), (0.98, 1.0001)]:
        z = _zelle(ms, i60, lo, hi, False)
        kal.append({"lo": lo, "hi": min(hi, 1.0), "n": z["n"], "kurs": z["kurs"], "quote": z["quote"]})
    # Verlauf der Hauptregel: 100 $ je Trade, sofort kaufen
    sek, lo, hi = STANDARD
    i = ZEITEN.index(sek)
    summe, verlauf, letzte = 0.0, [], []
    for m in ms:
        t = _trade(m, i, lo, hi, True)
        if t:
            summe += 100 * t[1] / t[0]
            verlauf.append([m["ende"] * 1000, round(summe, 2)])
            letzte.append({"ende": m["ende"] * 1000, "seite": "Up" if (m["p"][i] or 0) >= 0.5 else "Down", "kurs": t[3],
                           "gewonnen": t[2], "erg": round(100 * t[1] / t[0], 2), "gebuehr": m["f"]})
    K["auswertung"] = {"raster": raster, "kalibrierung": kal, "verlauf": verlauf[-1500:], "letzte": letzte[-25:][::-1],
                       "n_maerkte": len(ms), "von": ms[0]["s"] * 1000 if ms else None, "bis": ms[-1]["ende"] * 1000 if ms else None,
                       "mit_preis": sum(1 for m in ms if m["p"][i] is not None), "standard": {"sek": sek, "lo": lo, "hi": hi},
                       "haupt": _zelle(ms, i, lo, hi, True) | {"summe": round(summe, 2)}, "gebuehr_jetzt": ms[-1]["f"] if ms else None}


def lauf(S, protokoll):
    K = S.setdefault("krypto15", {"start": int(time.time()), "maerkte": [], "cursor": None})
    rueckstand = (K.get("cursor") or 0) < time.time() - 3 * 3600      # Erstbefüllung läuft noch -> jeden Lauf weiterladen
    if not rueckstand and time.time() - K.get("letzter_scan", 0) < E.K15_ALLE_MIN * 60:
        return K
    try:
        neu = laden(K, E.K15_BUDGET_S)
        auswerten(K)
        K["fehler"] = None
        K["letzter_scan"] = int(time.time())
        h = K["auswertung"]["haupt"]
        print(f"Krypto 15 Min: {len(K['maerkte'])} Märkte ({neu} neu), Hauptregel {h['n']} Trades, "
              f"Trefferquote {h['quote'] or 0:.3f} bei Ø Kurs {h['kurs'] or 0:.3f}, je 100 $ {h['je100']} $")
    except Exception as ex:
        K["fehler"] = f"{type(ex).__name__}: {str(ex)[:120]}"
        protokoll.append(f"Krypto 15 Min: {K['fehler']}")
    K["n"] = len(K["maerkte"])
    return K


def seiten_daten(S):
    K = S.get("krypto15")
    if not K:
        return None
    return {"start": K.get("start"), "letzter_scan": K.get("letzter_scan"), "fehler": K.get("fehler"), **(K.get("auswertung") or {}),
            "regeln": {"aufschlag": E.K15_AUFSCHLAG, "max_alter": E.K15_MAX_ALTER, "tage": E.K15_TAGE}}
