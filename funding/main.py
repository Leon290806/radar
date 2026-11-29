# -*- coding: utf-8 -*-
"""
Funding-Carry: Coin kaufen (Spot) und gleich viel per Perpetual-Future leerverkaufen. Der Kurs hebt sich auf,
übrig bleibt die Finanzierungsrate (Funding), die Long-Trader alle 8 Std. (Hyperliquid: stündlich) an Short-Trader zahlen,
solange sie positiv ist. Nur Analyse und Papier-Test, keine Orders.

Rückblick: Binance-Funding-Archiv (data.binance.vision) seit 2020, Tageswerte je Coin.
Regeln: Coin halten, solange der Funding-Schnitt der letzten L Tage über einer Schwelle liegt; raus, wenn er unter 0 fällt.
Kosten: 0,2 % je Ein- oder Ausstieg (Spot + Future + Spread). Ergebnis aufs Kapital: 2/3 im Spot, 1/3 als Sicherheit
für den Leerverkauf (2x) -> Faktor 2/3. Kursunterschied zwischen Spot und Future (Basis) ist nicht eingerechnet.
Papier-Test: stündlich Funding von Hyperliquid und OKX (öffentliche Schnittstellen), feste Regel.
"""
import csv
import hashlib
import io
import json
import os
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np
import requests

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, WURZEL)
PASSWORT = os.environ.get("RADAR_PASSWORT", "")
NTFY = os.environ.get("NTFY_THEMA", "")
URL = os.environ.get("DASHBOARD_URL", "")
JOURNAL = os.path.join(WURZEL, "speicher", "funding.enc")
HASH = os.path.join(WURZEL, "speicher", "funding.hash")
CACHE = os.path.join(WURZEL, "cache", "funding")
UTC = timezone.utc
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (privater Backtest, nur lesend)"

COINS = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT", "BNB": "BNBUSDT", "XRP": "XRPUSDT", "DOGE": "DOGEUSDT", "ADA": "ADAUSDT",
         "LINK": "LINKUSDT", "AVAX": "AVAXUSDT", "LTC": "LTCUSDT", "TRX": "TRXUSDT", "DOT": "DOTUSDT", "BCH": "BCHUSDT", "SUI": "SUIUSDT",
         "PEPE": "1000PEPEUSDT", "NEAR": "NEARUSDT", "APT": "APTUSDT", "ARB": "ARBUSDT"}
OKX = {"BTC": "BTC-USDT-SWAP", "ETH": "ETH-USDT-SWAP", "SOL": "SOL-USDT-SWAP", "XRP": "XRP-USDT-SWAP", "DOGE": "DOGE-USDT-SWAP", "BNB": "BNB-USDT-SWAP",
       "ADA": "ADA-USDT-SWAP", "LINK": "LINK-USDT-SWAP", "AVAX": "AVAX-USDT-SWAP", "LTC": "LTC-USDT-SWAP", "SUI": "SUI-USDT-SWAP"}
HL = {"BTC": "BTC", "ETH": "ETH", "SOL": "SOL", "XRP": "XRP", "DOGE": "DOGE", "BNB": "BNB", "ADA": "ADA", "LINK": "LINK", "AVAX": "AVAX",
      "LTC": "LTC", "SUI": "SUI", "PEPE": "kPEPE", "NEAR": "NEAR", "APT": "APT", "ARB": "ARB"}
START = datetime(2020, 1, 1, tzinfo=UTC)
TEST_AB = datetime(2024, 1, 1, tzinfo=UTC)
KOSTEN = 0.002          # je Ein-/Ausstieg, bezogen auf die Positionsgröße
FAKTOR = 2 / 3          # Anteil des Kapitals im Spot (Rest = Sicherheit für den Short)
SCHWELLEN = [0.0, 0.05, 0.10, 0.20, 0.30]   # Funding pro Jahr
FENSTER = [3, 7, 14]
REGEL = {"fenster": 7, "schwelle": 0.10}     # fest für den Papier-Test (vorab gewählt, nicht aus dem Rückblick optimiert)
VERSION = 1


def jetzt_ms():
    return int(time.time() * 1000)


def _monat(sym, jahr, mon):
    os.makedirs(CACHE, exist_ok=True)
    pfad = os.path.join(CACHE, f"{sym}-{jahr}-{mon:02d}.csv")
    fertig = datetime(jahr, mon, 1, tzinfo=UTC) + timedelta(days=40) < datetime.now(UTC)
    if os.path.exists(pfad):
        return open(pfad).read()
    url = f"https://data.binance.vision/data/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{jahr}-{mon:02d}.zip"
    for v in range(3):
        try:
            r = S.get(url, timeout=60)
            if r.status_code == 404:
                if fertig:
                    open(pfad, "w").close()
                return ""
            if r.ok:
                z = zipfile.ZipFile(io.BytesIO(r.content))
                txt = z.read(z.namelist()[0]).decode()
                if fertig:
                    open(pfad, "w").write(txt)
                return txt
        except Exception:
            pass
        time.sleep(2 + 3 * v)
    return ""


def tageswerte():
    """{coin: {tag_index: funding_summe}} ab START, Tag = UTC-Tag."""
    jobs = []
    heute = datetime.now(UTC)
    for c, sym in COINS.items():
        d = START
        while d < heute:
            jobs.append((c, sym, d.year, d.month))
            d = (d + timedelta(days=32)).replace(day=1)
    with ThreadPoolExecutor(12) as ex:
        texte = list(ex.map(lambda j: _monat(j[1], j[2], j[3]), jobs))
    T = {}
    t0 = int(START.timestamp() * 1000)
    for (c, *_), txt in zip(jobs, texte):
        if not txt:
            continue
        for zeile in csv.reader(io.StringIO(txt)):
            if not zeile or not zeile[0].isdigit():
                continue
            ms = int(zeile[0])
            if ms > 1e14:
                ms //= 1000
            rate = float(zeile[-1])
            tag = (ms - t0) // 86_400_000
            T.setdefault(c, {})
            T[c][tag] = T[c].get(tag, 0.0) + rate
    return T


def matrix(T):
    n = max(max(v) for v in T.values()) + 1
    namen = list(T)
    M = np.full((n, len(namen)), np.nan)
    for j, c in enumerate(namen):
        for t, r in T[c].items():
            M[t, j] = r
    # letzter Tag evtl. unvollständig
    return namen, M[:-1]


def _analysiert(n):
    try:
        import radar_zaehler
        radar_zaehler.analysiert(n)
    except Exception:
        pass


def simuliere(M, gewichte_fn):
    """M: Tage x Coins (Funding-Summe pro Tag). gewichte_fn(t) -> Gewichtsvektor für Tag t (nur aus Daten bis t-1).
    Liefert Tagesrendite aufs Kapital."""
    n, k = M.shape
    _analysiert(M.size)
    w_alt = np.zeros(k)
    r = np.zeros(n)
    anteil = np.zeros(n)
    wechsel = 0
    for t in range(n):
        w = gewichte_fn(t)
        dreh = np.abs(w - w_alt).sum()
        wechsel += int((np.abs(w - w_alt) > 1e-9).sum())
        f = np.nan_to_num(M[t])
        r[t] = FAKTOR * (float((w * f).sum()) - dreh * KOSTEN)
        anteil[t] = w.sum()
        w_alt = w
    return r, anteil, wechsel


def regel_fn(M, fenster, schwelle, nur=None):
    n, k = M.shape
    cs = np.vstack([np.zeros(k), np.nancumsum(np.nan_to_num(M), axis=0)])
    da = np.vstack([np.zeros(k), np.cumsum(~np.isnan(M), axis=0)])
    drin = np.zeros(k, bool)

    def fn(t):
        nonlocal drin
        if t < fenster:
            return np.zeros(k)
        a = t - fenster
        cnt = da[t] - da[a]
        schnitt = np.where(cnt >= fenster * 0.8, (cs[t] - cs[a]) / np.maximum(cnt, 1) * 365, np.nan)
        verfuegbar = ~np.isnan(M[t]) & ~np.isnan(schnitt)
        if nur is not None:
            verfuegbar &= nur
        rein = verfuegbar & (schnitt > schwelle)
        raus = ~verfuegbar | (schnitt < 0)
        drin = (drin | rein) & ~raus
        m = drin.sum()
        return drin / m if m else np.zeros(k)
    return fn


def immer_fn(M, nur=None):
    def fn(t):
        v = ~np.isnan(M[t])
        if nur is not None:
            v &= nur
        m = v.sum()
        return v / m if m else np.zeros(M.shape[1])
    return fn


def topk_fn(M, k_top=3, fenster=7):
    n, k = M.shape
    cs = np.vstack([np.zeros(k), np.nancumsum(np.nan_to_num(M), axis=0)])
    w = np.zeros(k)

    def fn(t):
        nonlocal w
        if t < fenster:
            return np.zeros(k)
        if t % 7 == 0:
            s = (cs[t] - cs[t - fenster]) / fenster * 365
            s = np.where(np.isnan(M[t]), -np.inf, s)
            best = [j for j in np.argsort(-s)[:k_top] if s[j] > 0]
            w = np.zeros(k)
            if best:
                w[best] = 1 / len(best)
        return w
    return fn


def kennzahlen(r, anteil, tag0):
    tage = np.array([tag0 + timedelta(days=i) for i in range(len(r))])
    kum = np.cumsum(r)
    dd = float((kum - np.maximum.accumulate(np.concatenate([[0], kum]))[1:]).min())
    jahre = {}
    for i, d in enumerate(tage):
        jahre.setdefault(d.year, 0.0)
        jahre[d.year] += r[i]
    test = np.array([d >= TEST_AB for d in tage])
    monate = {}
    for i, d in enumerate(tage):
        monate[(d.year, d.month)] = monate.get((d.year, d.month), 0.0) + r[i]
    return {"pa": round(float(r.mean() * 365), 4), "train_pa": round(float(r[~test].mean() * 365), 4) if (~test).any() else None,
            "test_pa": round(float(r[test].mean() * 365), 4) if test.any() else None, "maxdd": round(dd, 4),
            "schlechtester_monat": round(min(monate.values()), 4), "negative_monate": sum(1 for v in monate.values() if v < 0), "monate": len(monate),
            "investiert": round(float(anteil.mean()), 3), "jahre": {str(j): round(v, 4) for j, v in sorted(jahre.items())}}


def rueckblick():
    T = tageswerte()
    namen, M = matrix(T)
    print("Coins mit Daten:", {c: len(T[c]) for c in namen})
    bigtwo = np.array([c in ("BTC", "ETH") for c in namen])
    erg = []
    kurven = {}

    def lauf(name, text, fn, gruppe):
        r, anteil, wechsel = simuliere(M, fn)
        k = kennzahlen(r, anteil, START)
        k.update({"name": name, "text": text, "wechsel": wechsel, "gruppe": gruppe})
        erg.append(k)
        kurven[name] = r
    lauf("immer_btc_eth", "immer BTC + ETH halten", immer_fn(M, bigtwo), "einfach")
    lauf("immer_alle", f"immer alle {len(namen)} Coins gleich gewichtet", immer_fn(M), "einfach")
    lauf("top3", "jede Woche die 3 Coins mit dem höchsten Funding (7 Tage)", topk_fn(M, 3, 7), "einfach")
    for L in FENSTER:
        for s in SCHWELLEN:
            lauf(f"regel_{L}_{s}", f"halten, wenn {L}-Tage-Schnitt über {s * 100:.0f} %/Jahr; raus unter 0", regel_fn(M, L, s), "regel")
            lauf(f"regel_bigtwo_{L}_{s}", f"nur BTC + ETH: halten über {s * 100:.0f} %/Jahr ({L} Tage)", regel_fn(M, L, s, bigtwo), "regel_bigtwo")
    regeln = [e for e in erg if e["gruppe"] == "regel"]
    best_train = max(regeln, key=lambda e: e["train_pa"] or -9)
    papier = next(e for e in erg if e["name"] == f"regel_{REGEL['fenster']}_{REGEL['schwelle']}")
    # Wochenkurve für Diagramm
    tage = [START + timedelta(days=i) for i in range(M.shape[0])]
    idx = list(range(0, M.shape[0], 7))
    kurve = {"ts": [int(tage[i].timestamp() * 1000) for i in idx]}
    for nm in ("immer_btc_eth", "immer_alle", papier["name"], best_train["name"]):
        c = np.cumsum(kurven[nm])
        kurve[nm] = [round(float(c[i]), 4) for i in idx]
    # aktuelles Funding je Coin (letzte 7 Tage im Archiv)
    aktuell = {}
    for j, c in enumerate(namen):
        v = M[-7:, j]
        if (~np.isnan(v)).sum() >= 5:
            aktuell[c] = round(float(np.nanmean(v) * 365), 4)
    return {"stand": jetzt_ms(), "version": VERSION, "coins": namen, "ergebnisse": erg, "best_train": best_train["name"], "papier_regel": papier["name"],
            "kurve": kurve, "archiv_aktuell": aktuell, "archiv_bis": int(tage[-1].timestamp() * 1000), "kosten": KOSTEN, "faktor": FAKTOR}


# ---------- Papier-Test (live) ----------

def hl_historie(coin, seit):
    try:
        r = S.post("https://api.hyperliquid.xyz/info", json={"type": "fundingHistory", "coin": coin, "startTime": int(seit)}, timeout=20)
        return [(int(x["time"]), float(x["fundingRate"])) for x in r.json()]
    except Exception:
        return None


def okx_historie(inst):
    try:
        d = S.get("https://www.okx.com/api/v5/public/funding-rate-history", params={"instId": inst, "limit": 100}, timeout=20).json()
        return sorted((int(x["fundingTime"]), float(x.get("realizedRate") or x["fundingRate"])) for x in d.get("data", []))
    except Exception:
        return None


def papier(J, boerse, historien, ts):
    """historien: {coin: [(ms, rate), ...]} inkl. der letzten >= 7 Tage. Regel wie im Rückblick, Abrechnung je Funding-Termin."""
    P = J.setdefault("papier", {}).setdefault(boerse, {"start": ts, "summe": 0.0, "drin": [], "gebucht_bis": ts, "verlauf": [], "ereignisse": [], "zahlungen": 0})
    L, s = REGEL["fenster"], REGEL["schwelle"]
    schnitt = {}
    for c, h in historien.items():
        if h and min(t for t, _ in h) <= ts - (L - 0.5) * 86_400_000:   # genug Historie
            schnitt[c] = sum(r for t, r in h if ts - L * 86_400_000 < t <= ts) / L * 365
    # Funding seit letzter Buchung gutschreiben (mit der alten Zusammensetzung)
    drin = P["drin"]
    if drin:
        gutschrift = 0.0
        for c in drin:
            gutschrift += sum(r for t, r in historien.get(c, []) if P["gebucht_bis"] < t <= ts) / len(drin)
        P["summe"] += FAKTOR * gutschrift
    P["gebucht_bis"] = ts
    neu = sorted({c for c in schnitt if schnitt[c] > s or (c in drin and schnitt[c] >= 0)} | {c for c in drin if c not in historien})
    dazu, weg = sorted(set(neu) - set(drin)), sorted(set(drin) - set(neu))
    if dazu or weg:
        alt_w = {c: 1 / len(drin) for c in drin} if drin else {}
        neu_w = {c: 1 / len(neu) for c in neu} if neu else {}
        dreh = sum(abs(neu_w.get(c, 0) - alt_w.get(c, 0)) for c in set(alt_w) | set(neu_w))
        P["summe"] -= FAKTOR * dreh * KOSTEN
        P["ereignisse"].append({"ts": ts, "dazu": dazu, "weg": weg})
        P["ereignisse"] = P["ereignisse"][-100:]
    P["drin"] = neu
    P["schnitt"] = {c: round(v, 4) for c, v in schnitt.items()}
    P["verlauf"].append([ts, round(P["summe"], 6), len(neu)])
    P["verlauf"] = P["verlauf"][-24 * 365:]
    tage = max((ts - P["start"]) / 86_400_000, 1 / 24)
    P["pa"] = round(P["summe"] / tage * 365, 4) if tage >= 7 else None
    return dazu, weg


def push(text, titel):
    if not NTFY:
        return
    try:
        S.post(f"https://ntfy.sh/{NTFY}", data=text.encode("utf-8"), timeout=20, headers={"Title": titel.encode("utf-8"), "Click": URL + "#funding", "Tags": "moneybag"})
    except Exception:
        pass


def main():
    import schutz
    J = schutz.journal_laden(JOURNAL, PASSWORT) if os.path.exists(JOURNAL) and PASSWORT else {}
    ts = jetzt_ms()
    rb = J.get("rueckblick") or {}
    if "--rueckblick" in sys.argv or ts - rb.get("stand", 0) > 20 * 3_600_000 or rb.get("version") != VERSION:
        t0 = time.time()
        J["rueckblick"] = rueckblick()
        print(f"Rückblick neu gerechnet in {time.time() - t0:.0f} s")
    seit = ts - 9 * 86_400_000
    meldungen = []
    hh = {}
    for c, sym in HL.items():
        h = hl_historie(sym, seit)
        if h:
            hh[c] = h
        time.sleep(0.2)
    if hh:
        dazu, weg = papier(J, "hyperliquid", hh, ts)
        if dazu or weg:
            meldungen.append(f"Hyperliquid: {'rein ' + ', '.join(dazu) if dazu else ''}{' · ' if dazu and weg else ''}{'raus ' + ', '.join(weg) if weg else ''}")
    oh = {}
    for c, inst in OKX.items():
        h = okx_historie(inst)
        if h:
            oh[c] = h
        time.sleep(0.2)
    if oh:
        dazu, weg = papier(J, "okx", oh, ts)
        if dazu or weg:
            meldungen.append(f"OKX: {'rein ' + ', '.join(dazu) if dazu else ''}{' · ' if dazu and weg else ''}{'raus ' + ', '.join(weg) if weg else ''}")
    J["live"] = {"hyperliquid": {c: round(h[-1][1] * 24 * 365, 4) for c, h in hh.items() if h},
                 "okx": {c: round(h[-1][1] * 3 * 365, 4) for c, h in oh.items() if h}}
    J["stand"] = ts
    erster = not J.get("gemeldet_start")
    if meldungen and not erster:
        push("Funding-Papier-Test: " + " | ".join(meldungen) + " (nur Simulation)", "Funding-Carry")
    J["gemeldet_start"] = True
    if PASSWORT:
        schutz.journal_speichern(J, JOURNAL, PASSWORT)
    open(HASH, "w").write(hashlib.sha256(json.dumps({k: v for k, v in J.items() if k != "stand"}, sort_keys=True, default=str).encode()).hexdigest())
    print("Papier:", {b: (round(p["summe"], 5), p["drin"]) for b, p in (J.get("papier") or {}).items()})


if __name__ == "__main__":
    main()
