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
VERSION = 2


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


def kennzahlen(r, anteil, tag0, test_ab=None):
    test_ab = test_ab or TEST_AB
    tage = np.array([tag0 + timedelta(days=i) for i in range(len(r))])
    kum = np.cumsum(r)
    dd = float((kum - np.maximum.accumulate(np.concatenate([[0], kum]))[1:]).min())
    jahre = {}
    for i, d in enumerate(tage):
        jahre.setdefault(d.year, 0.0)
        jahre[d.year] += r[i]
    test = np.array([d >= test_ab for d in tage])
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
    try:
        spread = spread_rueckblick(T)
    except Exception as ex:
        import traceback
        traceback.print_exc()
        spread = None
    return {"spread": spread, "stand": jetzt_ms(), "version": VERSION, "coins": namen, "ergebnisse": erg, "best_train": best_train["name"], "papier_regel": papier["name"],
            "kurve": kurve, "archiv_aktuell": aktuell, "archiv_bis": int(tage[-1].timestamp() * 1000), "kosten": KOSTEN, "faktor": FAKTOR}


# ---------- Börsen-Spread: Hyperliquid gegen Binance ----------
HL_START = datetime(2023, 6, 1, tzinfo=UTC)
SPREAD_SCHWELLEN = [0.05, 0.10, 0.20, 0.30]
SPREAD_FENSTER = [1, 3, 7]
SPREAD_KOSTEN = 0.002     # je Ein-/Ausstieg: 2 Futures-Seiten (Hyperliquid + Binance) inkl. Spread
SPREAD_REGEL = {"fenster": 3, "schwelle": 0.10}   # fest für den Papier-Test


def hl_archiv(coin):
    """Stündliche Funding-Raten von Hyperliquid seit HL_START, monatsweise zwischengespeichert: {tag_index: summe}."""
    os.makedirs(CACHE, exist_ok=True)
    out = {}
    t0 = int(START.timestamp() * 1000)
    d = HL_START
    heute = datetime.now(UTC)
    while d < heute:
        naechster = (d + timedelta(days=32)).replace(day=1)
        pfad = os.path.join(CACHE, f"hl_{coin}_{d:%Y-%m}.json")
        if os.path.exists(pfad):
            rows = json.load(open(pfad))
        else:
            rows, a, ende = [], int(d.timestamp() * 1000), int(min(naechster, heute).timestamp() * 1000)
            ok = True
            while a < ende:
                h = None
                for v in range(4):
                    try:
                        r = S.post("https://api.hyperliquid.xyz/info", json={"type": "fundingHistory", "coin": coin, "startTime": a, "endTime": ende}, timeout=30)
                        if r.status_code == 429:
                            time.sleep(5 + 5 * v)
                            continue
                        h = r.json()
                        break
                    except Exception:
                        time.sleep(3)
                if h is None:
                    ok = False
                    break
                if not h:
                    break
                rows += [[int(x["time"]), float(x["fundingRate"])] for x in h]
                a = int(h[-1]["time"]) + 1
                if len(h) < 400:
                    break
                time.sleep(0.4)
            if ok and naechster <= heute:
                json.dump(rows, open(pfad, "w"))
        for t, rate in rows:
            tag = (t - t0) // 86_400_000
            out[tag] = out.get(tag, 0.0) + rate
        d = naechster
    return out


def spread_rueckblick(T_binance):
    """Spread = Funding Hyperliquid − Funding Binance je Tag. Regel: ist der Schnitt der letzten L Tage betragsmäßig über der Schwelle,
    auf der teureren Börse short und auf der billigeren long (beides Futures, Kurs hebt sich auf); raus, wenn das Vorzeichen kippt."""
    namen = [c for c in HL if c in T_binance]
    hl = {}
    for c in namen:
        try:
            hl[c] = hl_archiv(HL[c])
        except Exception as ex:
            print("HL-Archiv", c, type(ex).__name__)
    namen = [c for c in namen if hl.get(c)]
    if not namen:
        return None
    t_hl0 = (int(HL_START.timestamp() * 1000) - int(START.timestamp() * 1000)) // 86_400_000
    n = max(max(T_binance[c]) for c in namen) + 1
    M = np.full((n, len(namen)), np.nan)
    for j, c in enumerate(namen):
        for t, r in hl[c].items():
            if t in T_binance[c] and t >= t_hl0:
                M[t, j] = r - T_binance[c][t]
    M = M[t_hl0:-1]
    tag0 = START + timedelta(days=int(t_hl0))
    k = len(namen)
    erg, kurven = [], {}

    def regel(L, schw):
        cs = np.vstack([np.zeros(k), np.nancumsum(np.nan_to_num(M), axis=0)])
        da = np.vstack([np.zeros(k), np.cumsum(~np.isnan(M), axis=0)])
        seite = np.zeros(k)

        def fn(t):
            nonlocal seite
            if t < L:
                return np.zeros(k)
            cnt = da[t] - da[t - L]
            sch = np.where(cnt >= L * 0.8, (cs[t] - cs[t - L]) / np.maximum(cnt, 1) * 365, np.nan)
            ok = ~np.isnan(M[t]) & ~np.isnan(sch)
            neu = np.where(ok & (np.abs(sch) > schw), -np.sign(sch), 0.0)   # HL teurer (Spread > 0) -> HL short = Gewicht −1
            bleib = (seite != 0) & ok & (np.sign(sch) == -seite)            # Vorzeichen noch gleich -> halten
            seite = np.where(neu != 0, neu, np.where(bleib, seite, 0.0))
            m = np.abs(seite).sum()
            return seite / m if m else np.zeros(k)
        return fn

    def lauf(name, text, fn):
        global FAKTOR
        alt = FAKTOR
        FAKTOR = 1.0              # je Seite die halbe Summe als Sicherheit bei 2x -> Ertrag aufs ganze Kapital = Spread
        r, anteil, w = simuliere(-M, fn)    # Gewicht −1 auf HL-short verdient +Spread
        FAKTOR = alt
        kz = kennzahlen(r, anteil, tag0, datetime(2025, 1, 1, tzinfo=UTC))
        kz.update({"name": name, "text": text, "wechsel": w})
        erg.append(kz)
        kurven[name] = r
    global KOSTEN
    k_alt = KOSTEN
    KOSTEN = SPREAD_KOSTEN
    for L in SPREAD_FENSTER:
        for schw in SPREAD_SCHWELLEN:
            lauf(f"spread_{L}_{schw}", f"Spread im {L}-Tage-Schnitt über {schw * 100:.0f} %/Jahr", regel(L, schw))
    KOSTEN = k_alt
    papier = next(e for e in erg if e["name"] == f"spread_{SPREAD_REGEL['fenster']}_{SPREAD_REGEL['schwelle']}")
    best = max(erg, key=lambda e: e["train_pa"] if e["train_pa"] is not None else -9)
    idx = list(range(0, M.shape[0], 7))
    kurve = {"ts": [int((tag0 + timedelta(days=i)).timestamp() * 1000) for i in idx]}
    for nm in {papier["name"], best["name"]}:
        c = np.cumsum(kurven[nm])
        kurve[nm] = [round(float(c[i]), 4) for i in idx]
    schnitt = {c: round(float(np.nanmean(M[-30:, j]) * 365), 4) for j, c in enumerate(namen) if (~np.isnan(M[-30:, j])).sum() > 20}
    absch = {c: round(float(np.nanmean(np.abs(M[:, j])) * 365), 4) for j, c in enumerate(namen)}
    return {"coins": namen, "ergebnisse": erg, "papier_regel": papier["name"], "best_train": best["name"], "kurve": kurve,
            "spread_30t": schnitt, "spread_abs_schnitt": absch, "von": int(tag0.timestamp() * 1000), "kosten": SPREAD_KOSTEN}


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
