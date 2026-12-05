# -*- coding: utf-8 -*-
"""
Ideen-Prüfstand: weitere Krypto-Ideen mit öffentlichen Daten testen. Nur Analyse und Papier-Test, keine Orders.

1) Binance-Listings
   - Ankündigung: Coin auf Gate kaufen, 1 Std. nachdem Binance „Will List …“ meldet; verkaufen, wenn der Handel auf Binance startet.
   - Nach dem Start: Leerverkauf (Short) nach der 1. Stunde bzw. nach dem 1. Tag, 7 oder 30 Tage halten.
   Quellen: Binance-Ankündigungen (öffentliche CMS-Schnittstelle), Binance-Kerzen (data-api.binance.vision), Gate-Kerzen.
2) Uhrzeit-/Wochentag-Muster bei BTC, ETH, SOL (Binance-Stundenkerzen seit 2018):
   beste Stunden/Tage bis Ende 2022 auswählen, ab 2023 prüfen, ob sie weiter funktionieren.
3) Token-Freigaben: keine kostenlose Datenquelle -> nicht testbar (wird auf der Seite so ausgewiesen).
"""
import hashlib
import io
import json
import os
import re
import sys
import time
import zipfile
from datetime import datetime, timedelta, timezone

import numpy as np
import requests

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, WURZEL)
PASSWORT = os.environ.get("RADAR_PASSWORT", "")
NTFY = os.environ.get("NTFY_THEMA", "")
URL = os.environ.get("DASHBOARD_URL", "")
JOURNAL = os.path.join(WURZEL, "speicher", "ideen.enc")
HASH = os.path.join(WURZEL, "speicher", "ideen.hash")
CACHE = os.path.join(WURZEL, "cache", "ideen")
UTC = timezone.utc
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (privater Backtest, nur lesend)"
H = 3_600_000
KOSTEN = 0.002          # je Trade (beide Seiten zusammen), Spot/Perp + Spread
TEST_AB = datetime(2024, 1, 1, tzinfo=UTC)
MUSTER_TEST_AB = datetime(2023, 1, 1, tzinfo=UTC)
VERSION = 4


def jetzt_ms():
    return int(time.time() * 1000)


def _json(url, params=None, versuche=3):
    for v in range(versuche):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 429:
                time.sleep(10)
                continue
            if r.ok:
                return r.json()
            if r.status_code in (400, 404):
                return None
        except Exception:
            pass
        time.sleep(2 + 2 * v)
    return None


def _cache(name, fn):
    os.makedirs(CACHE, exist_ok=True)
    pfad = os.path.join(CACHE, name)
    if os.path.exists(pfad):
        return json.load(open(pfad))
    x = fn()
    if x:          # leere Ergebnisse nicht merken (Coin evtl. noch nicht gelistet)
        json.dump(x, open(pfad, "w"))
    return x


# ---------------- Listings ----------------

def ankuendigungen(seiten=40):
    """Binance-Kategorie 48 „New Cryptocurrency Listing“. Liefert [{id, titel, ts, ticker:[...]}]."""
    alle = {}
    alt_pfad = os.path.join(CACHE, "ankuendigungen.json")
    if os.path.exists(alt_pfad):
        alle = {a["id"]: a for a in json.load(open(alt_pfad))}
    neu_gesehen = 0
    for p in range(1, seiten + 1):
        d = _json("https://www.binance.com/bapi/composite/v1/public/cms/article/list/query", {"type": 1, "catalogId": 48, "pageNo": p, "pageSize": 50})
        arts = (((d or {}).get("data") or {}).get("catalogs") or [{}])[0].get("articles") or []
        if not arts:
            break
        bekannt = 0
        for a in arts:
            if a["id"] in alle:
                bekannt += 1
                continue
            titel = a.get("title") or ""
            ticker = []
            if re.search(r"\bWill List\b|\bLists\b|\bWill Open Trading\b", titel) and not re.search(r"Futures|Margin|Perpetual|Earn|Convert|Pre-Market|Alpha|HODLer|Launchpool|Megadrop", titel):
                ticker = re.findall(r"\(([A-Z0-9]{2,12})\)", titel)
            alle[a["id"]] = {"id": a["id"], "titel": titel, "ts": int(a.get("releaseDate") or 0), "ticker": ticker}
            neu_gesehen += 1
        if bekannt == len(arts) and p > 2:
            break
        time.sleep(1.0)
    liste = sorted(alle.values(), key=lambda a: a["ts"])
    os.makedirs(CACHE, exist_ok=True)
    json.dump(liste, open(alt_pfad, "w"))
    print(f"Ankündigungen: {len(liste)} gesamt, {neu_gesehen} neu")
    return liste


def _archiv_monat(sym, d):
    pfad = os.path.join(CACHE, f"{sym}-1h-{d:%Y-%m}.json")
    if os.path.exists(pfad):
        return json.load(open(pfad))
    rows = []
    try:
        r = S.get(f"https://data.binance.vision/data/spot/monthly/klines/{sym}/1h/{sym}-1h-{d:%Y-%m}.zip", timeout=60)
        if r.ok:
            z = zipfile.ZipFile(io.BytesIO(r.content))
            for line in z.read(z.namelist()[0]).decode().splitlines():
                f = line.split(",")
                if f[0].isdigit():
                    t = int(f[0])
                    rows.append([t // 1000 if t > 1e14 else t, f[1], f[2], f[3], f[4]])
        elif r.status_code != 404:
            return None
    except Exception:
        return None
    if (d + timedelta(days=40)) < datetime.now(UTC):
        json.dump(rows, open(pfad, "w"))
    return rows


def binance_start(ticker, ank=None):
    """Erste 1000 Stundenkerzen von TICKERUSDT auf Binance-Spot. Für inzwischen entfernte Coins aus dem Monatsarchiv."""
    def holen():
        d = _json("https://data-api.binance.vision/api/v3/klines", {"symbol": ticker + "USDT", "interval": "1h", "startTime": 0, "limit": 1000})
        if d:
            return d
        if ank is None:
            return []
        out = []
        m = datetime.fromtimestamp(ank / 1000, UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        for _ in range(3):
            rows = _archiv_monat(ticker + "USDT", m)
            if rows:
                out += rows
            m = (m + timedelta(days=32)).replace(day=1)
        return out[:1000]
    k = _cache(f"bn_{ticker}.json", holen)
    if k is not None and len(k) < 1000 and k and (jetzt_ms() - k[-1][0]) < 2 * H:
        # Listing noch jung -> Cache nicht endgültig
        try:
            os.remove(os.path.join(CACHE, f"bn_{ticker}.json"))
        except OSError:
            pass
    return [(int(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4])) for x in (k or [])]


def gate_stunden(ticker, von, bis):
    """Gate-Stundenkerzen (t, o, h, l, c) zwischen von und bis (ms)."""
    def holen():
        out = []
        a = von
        while a < bis:
            b = min(bis, a + 900 * H)
            d = _json("https://api.gateio.ws/api/v4/spot/candlesticks", {"currency_pair": ticker + "_USDT", "interval": "1h", "from": a // 1000, "to": b // 1000})
            if d is None:
                return out if out else []
            if isinstance(d, list):
                out += [[int(x[0]) * 1000, float(x[5]), float(x[3]), float(x[4]), float(x[2])] for x in d]
            a = b
            time.sleep(0.15)
        return out
    fertig = bis < jetzt_ms() - 2 * H
    k = _cache(f"gate_{ticker}_{von // H}_{bis // H}.json", holen) if fertig else holen()
    return [tuple(x) for x in (k or [])]


def kucoin_stunden(ticker, von, bis):
    def holen():
        out = []
        a = von
        while a < bis:
            b = min(bis, a + 1400 * H)
            d = _json("https://api.kucoin.com/api/v1/market/candles", {"type": "1hour", "symbol": ticker + "-USDT", "startAt": a // 1000, "endAt": b // 1000})
            rows = (d or {}).get("data") or []
            out += [[int(x[0]) * 1000, float(x[1]), float(x[3]), float(x[4]), float(x[2])] for x in rows]
            a = b
            time.sleep(0.2)
        return sorted(out)
    fertig = bis < jetzt_ms() - 2 * H
    k = _cache(f"kc_{ticker}_{von // H}_{bis // H}.json", holen) if fertig else holen()
    return [tuple(x) for x in (k or [])]


def funding_perp(ticker, von, bis):
    """Binance-Perp-Funding (Archiv) für TICKERUSDT bzw. 1000TICKERUSDT: [(ms, rate)] oder None, wenn es keinen Perp gab."""
    for sym in (ticker + "USDT", "1000" + ticker + "USDT"):
        out = []
        d = datetime.fromtimestamp(von / 1000, UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        ende = datetime.fromtimestamp(bis / 1000, UTC)
        gefunden = False
        while d <= ende:
            pfad = os.path.join(CACHE, f"fr_{sym}_{d:%Y-%m}.json")
            fertig = (d + timedelta(days=40)) < datetime.now(UTC)
            if os.path.exists(pfad):
                rows = json.load(open(pfad))
            else:
                rows = None
                try:
                    r = S.get(f"https://data.binance.vision/data/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{d:%Y-%m}.zip", timeout=60)
                    if r.status_code == 404:
                        rows = []
                    elif r.ok:
                        z = zipfile.ZipFile(io.BytesIO(r.content))
                        rows = []
                        for line in z.read(z.namelist()[0]).decode().splitlines():
                            f = line.split(",")
                            if f[0].isdigit():
                                t = int(f[0])
                                rows.append([t // 1000 if t > 1e14 else t, float(f[-1])])
                except Exception:
                    rows = None
                if rows is not None and fertig:
                    json.dump(rows, open(pfad, "w"))
            if rows:
                gefunden = True
                out += rows
            d = (d + timedelta(days=32)).replace(day=1)
        if gefunden:
            return [(t, r) for t, r in out if von <= t <= bis]
    return None


BTC_H = {}


def btc_stunden():
    """BTCUSDT-Stundenkerzen seit 2018 aus dem Binance-Archiv: {ts: close}."""
    if BTC_H:
        return BTC_H
    for t, o, h, l, c in archiv_stunden("BTCUSDT"):
        BTC_H[t] = c
    return BTC_H


def archiv_stunden(sym, ab=datetime(2018, 1, 1, tzinfo=UTC)):
    out = []
    d = ab
    heute = datetime.now(UTC)
    os.makedirs(CACHE, exist_ok=True)
    while d < heute:
        monat_fertig = (d + timedelta(days=32)).replace(day=1) <= heute.replace(day=1)
        pfad = os.path.join(CACHE, f"{sym}-1h-{d:%Y-%m}.json")
        if os.path.exists(pfad):
            out += json.load(open(pfad))
        elif monat_fertig:
            url = f"https://data.binance.vision/data/spot/monthly/klines/{sym}/1h/{sym}-1h-{d:%Y-%m}.zip"
            rows = []
            try:
                r = S.get(url, timeout=60)
                if r.ok:
                    z = zipfile.ZipFile(io.BytesIO(r.content))
                    for line in z.read(z.namelist()[0]).decode().splitlines():
                        f = line.split(",")
                        if not f[0].isdigit():
                            continue
                        t = int(f[0])
                        if t > 1e14:
                            t //= 1000
                        rows.append([t, float(f[1]), float(f[2]), float(f[3]), float(f[4])])
            except Exception:
                rows = None
            if rows is not None:
                json.dump(rows, open(pfad, "w"))
                out += rows
        else:   # laufender Monat über die Schnittstelle
            a = int(d.timestamp() * 1000)
            while a < jetzt_ms() - H:
                k = _json("https://data-api.binance.vision/api/v3/klines", {"symbol": sym, "interval": "1h", "startTime": a, "limit": 1000})
                if not k:
                    break
                out += [[int(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4])] for x in k]
                a = int(k[-1][0]) + H
                if len(k) < 1000:
                    break
        d = (d + timedelta(days=32)).replace(day=1)
    seen = {}
    for r in out:
        seen[r[0]] = r
    return [tuple(seen[t]) for t in sorted(seen)]


def btc_rendite(t0, t1):
    B = btc_stunden()
    a, b = B.get(t0 - t0 % H), B.get(t1 - t1 % H)
    return (b / a - 1) if a and b else 0.0


def listing_ereignisse(A):
    ev = []
    gesehen = set()
    for a in A:
        for tk in a["ticker"]:
            if tk in gesehen or tk in ("USDT", "USDC", "FDUSD", "BTC", "ETH", "BNB"):
                continue
            k = binance_start(tk, a["ts"])
            if not k:
                continue
            start = k[0][0]
            if not (0 <= start - a["ts"] <= 14 * 86_400_000):
                continue          # Kerzen passen nicht zu dieser Ankündigung (alter Coin, umbenannt, …)
            gesehen.add(tk)
            ev.append({"ticker": tk, "ank": a["ts"], "start": start, "k": k, "titel": a["titel"]})
    return ev


def _analysiert(n):
    try:
        import radar_zaehler
        radar_zaehler.analysiert(n)
    except Exception:
        pass


def listing_auswerten(ev):
    zeilen = []
    for e in ev:
        k = e["k"]
        _analysiert(len(k) * 5)
        z = {"ticker": e["ticker"], "ank": e["ank"], "start": e["start"], "vorlauf_h": round((e["start"] - e["ank"]) / H, 1)}
        c = [x[4] for x in k]
        t = [x[0] for x in k]
        # Short nach 1. Stunde / 1. Tag
        for name, ein_i in (("h1", 0), ("d1", 23)):
            for tage in (7, 30):
                aus_i = ein_i + tage * 24
                if aus_i < len(c):
                    r = -(c[aus_i] / c[ein_i] - 1) - KOSTEN
                    z[f"short_{name}_{tage}"] = round(r, 4)
                    z[f"short_{name}_{tage}_rel"] = round(r + btc_rendite(t[ein_i], t[aus_i]), 4)   # Short gegen BTC abgesichert
        z["erste_stunde"] = round(c[0] / k[0][1] - 1, 4)
        hi = [x[2] for x in k]
        if len(c) > 23 + 30 * 24:
            ein_i, aus_i = 23, 23 + 30 * 24
            fr = funding_perp(e["ticker"], t[ein_i] - 8 * H, t[aus_i])
            z["perp"] = bool(fr) and min(x[0] for x in fr) <= t[ein_i] + 8 * H
            if fr:
                z["funding_30"] = round(sum(r for tt, r in fr if t[ein_i] < tt <= t[aus_i]), 4)
            # mit Stop: raus, wenn Kurs 50 % bzw. 100 % über dem Einstieg
            for stop in (0.5, 1.0):
                r = None
                for j in range(ein_i + 1, aus_i + 1):
                    if hi[j] >= c[ein_i] * (1 + stop):
                        r = -stop - KOSTEN - 0.02      # Stop + etwas Schlupf
                        break
                if r is None:
                    r = -(c[aus_i] / c[ein_i] - 1) - KOSTEN
                z[f"short_d1_30_stop{int(stop * 100)}"] = round(r, 4)
            if z.get("perp"):
                z["short_d1_30_perp"] = round(z["short_d1_30"] + z.get("funding_30", 0), 4)
                z["short_d1_30_stop50_perp"] = round(z["short_d1_30_stop50"] + z.get("funding_30", 0), 4)
        # Ankündigung: Gate kaufen 1 Std. nach Meldung, verkaufen zum Ende der ersten Binance-Handelsstunde
        ein_t = e["ank"] - e["ank"] % H + 2 * H
        if e["start"] - ein_t >= 2 * H:
            g = gate_stunden(e["ticker"], e["ank"] - e["ank"] % H - 24 * H, e["start"] + 2 * H)
            if not g:
                g = kucoin_stunden(e["ticker"], e["ank"] - e["ank"] % H - 24 * H, e["start"] + 2 * H)
                z["quelle"] = "KuCoin"
            gm = {x[0]: x for x in g}
            vor = [x for x in g if x[0] < e["ank"] - e["ank"] % H]
            if gm.get(ein_t) and gm.get(e["start"]) and vor:
                ein = gm[ein_t][1]                   # Eröffnung der Stunde = 1–2 Std. nach Meldung
                aus = gm[e["start"]][4]              # Schluss der ersten Binance-Stunde, auf Gate
                z["gate_sprung"] = round(gm[ein_t][1] / vor[-1][4] - 1, 4)    # schon in der ersten Stunde nach Meldung gestiegen
                z["ank_kauf"] = round(aus / ein - 1 - KOSTEN, 4)
        zeilen.append(z)
    return zeilen


def stat(werte):
    w = np.array([x for x in werte if x is not None], float)
    if len(w) == 0:
        return {"n": 0}
    t = float(w.mean() / (w.std(ddof=1) / np.sqrt(len(w)))) if len(w) > 2 and w.std() > 0 else None
    return {"n": int(len(w)), "mittel": round(float(w.mean()), 4), "median": round(float(np.median(w)), 4), "quote": round(float((w > 0).mean()), 3),
            "t": round(t, 2) if t is not None else None, "schlechtester": round(float(w.min()), 4), "bester": round(float(w.max()), 4)}


def listing_zusammenfassung(Z):
    testms = int(TEST_AB.timestamp() * 1000)
    out = {}
    for key in ("ank_kauf", "gate_sprung", "erste_stunde", "short_h1_7", "short_h1_30", "short_d1_7", "short_d1_30", "short_d1_30_rel", "short_h1_30_rel",
                "short_d1_30_stop50", "short_d1_30_stop100", "funding_30", "short_d1_30_perp", "short_d1_30_stop50_perp"):
        out[key] = {"alle": stat([z.get(key) for z in Z]), "bis2023": stat([z.get(key) for z in Z if z["ank"] < testms]),
                    "ab2024": stat([z.get(key) for z in Z if z["ank"] >= testms])}
    return out


# ---------------- Uhrzeit-/Wochentag-Muster ----------------

def muster():
    erg = {}
    gesamt = {"stunde": [], "tag": []}
    for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):
        k = archiv_stunden(sym)
        if len(k) < 5000:
            continue
        t = np.array([x[0] for x in k])
        o = np.array([x[1] for x in k])
        c = np.array([x[4] for x in k])
        r = np.log(c / o)
        _analysiert(len(k) * 5 * 6)
        dt = [datetime.fromtimestamp(x / 1000, UTC) for x in t]
        std = np.array([d.hour for d in dt])
        wt = np.array([d.weekday() for d in dt])
        test = np.array([d >= MUSTER_TEST_AB for d in dt])
        res = {}
        for name, gruppe, anzahl in (("stunde", std, 24), ("tag", wt, 7)):
            tr = np.array([r[(gruppe == g) & ~test].mean() for g in range(anzahl)])
            te = np.array([r[(gruppe == g) & test].mean() for g in range(anzahl)])
            te_t = np.array([r[(gruppe == g) & test].mean() / (r[(gruppe == g) & test].std() / np.sqrt(((gruppe == g) & test).sum())) for g in range(anzahl)])
            korr = float(np.corrcoef(tr, te)[0, 1])
            # Regel: nur in den Gruppen long, die bis 2022 im Schnitt positiv waren (Stunden: die besten 6, Tage: die besten 3)
            best = np.argsort(-tr)[: (6 if name == "stunde" else 3)]
            drin = np.isin(gruppe, best)
            # Kosten: je zusammenhängendem Block ein Ein- und Ausstieg
            wechsel = np.diff(np.concatenate([[0], drin.astype(int)])) == 1
            netto = np.where(drin, r, 0.0) - np.where(wechsel, KOSTEN, 0.0)
            jahre_test = test.sum() / (24 * 365)
            jahre_train = (~test).sum() / (24 * 365)
            res[name] = {"train": [round(float(x) * 1e4, 2) for x in tr], "test": [round(float(x) * 1e4, 2) for x in te], "test_t": [round(float(x), 2) for x in te_t],
                         "korr": round(korr, 3), "beste": [int(x) for x in best],
                         "regel_train_pa": round(float(netto[~test].sum() / jahre_train), 4), "regel_test_pa": round(float(netto[test].sum() / jahre_test), 4),
                         "regel_test_brutto_pa": round(float(np.where(drin, r, 0)[test].sum() / jahre_test), 4),
                         "halten_test_pa": round(float(r[test].sum() / jahre_test), 4), "anteil": round(float(drin.mean()), 3)}
            gesamt[name].append(korr)
        # Wochenende vs. Woche
        we = (wt >= 5)
        res["wochenende"] = {"train_we": round(float(r[we & ~test].mean() * 1e4), 2), "train_wo": round(float(r[~we & ~test].mean() * 1e4), 2),
                             "test_we": round(float(r[we & test].mean() * 1e4), 2), "test_wo": round(float(r[~we & test].mean() * 1e4), 2)}
        # Monatswechsel: letzte 2 + erste 3 Tage
        mw = np.array([(d.day <= 3) or (d + timedelta(days=2)).month != d.month for d in dt])
        res["monatswechsel"] = {"train": round(float(r[mw & ~test].mean() * 1e4), 2), "train_rest": round(float(r[~mw & ~test].mean() * 1e4), 2),
                                "test": round(float(r[mw & test].mean() * 1e4), 2), "test_rest": round(float(r[~mw & test].mean() * 1e4), 2)}
        res["von"] = int(t[0])
        erg[sym.replace("USDT", "")] = res
    return erg


# ---------------- Optionsprämie (Volatilitäts-Risikoprämie) ----------------

def dvol(waehrung):
    """Deribit-Volatilitätsindex (erwartete Schwankung der nächsten 30 Tage, % p. a.), Tageswerte seit 2021: {tag_ms: wert}."""
    out = {}
    ende = jetzt_ms()
    for v in range(60):
        d = _json("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                  {"currency": waehrung, "start_timestamp": int(datetime(2021, 1, 1, tzinfo=UTC).timestamp() * 1000), "end_timestamp": ende, "resolution": "1D"})
        rows = ((d or {}).get("result") or {}).get("data") or []
        if not rows:
            break
        for t, o, h, l, c in rows:
            out[int(t) - int(t) % 86_400_000] = float(c)
        weiter = ((d or {}).get("result") or {}).get("continuation")
        if not weiter or weiter >= ende:
            break
        ende = int(weiter)
        time.sleep(0.3)
    return out


def optionspraemie():
    """Short-Straddle-Test: jede Woche eine Kauf- und eine Verkaufsoption am Geld verkaufen (7 Tage Laufzeit).
    Prämie ≈ 0,8 · DVOL · √(7/365) · Kurs (Näherung für Optionen am Geld), Auszahlung = |Kurs nach 7 Tagen − Kurs heute|.
    Kosten: Deribit-Gebühr 0,03 % des Basiswerts je Option beim Verkauf + 0,015 % bei Fälligkeit + 3 % der Prämie Spread.
    Ergebnis in % des Basiswerts (1 Straddle je eingesetztem Kapital = ohne Hebel)."""
    erg = {}
    for w, sym in (("BTC", "BTCUSDT"), ("ETH", "ETHUSDT")):
        V = dvol(w)
        if len(V) < 200:
            erg[w] = {"fehler": "keine DVOL-Daten"}
            continue
        k = archiv_stunden(sym, ab=datetime(2021, 1, 1, tzinfo=UTC))
        tag = {}
        for t, o, h, l, c in k:
            if t % 86_400_000 == 23 * H:          # Tagesschluss 23–24 Uhr UTC
                tag[t - 23 * H] = c
        tage = sorted(t for t in V if t in tag)
        _analysiert(len(tage) * 10)
        # Implizit vs. danach tatsächlich: Jahresschwankung der folgenden 30 Tage
        impl, real = [], []
        for i, t in enumerate(tage):
            fol = [tag.get(t + j * 86_400_000) for j in range(0, 31)]
            if None in fol:
                continue
            r = np.diff(np.log(np.array(fol)))
            impl.append(V[t] / 100)
            real.append(float(r.std() * np.sqrt(365)))
        # Wöchentliche Straddles, Varianten nach Einstiegsfilter
        varianten = {"immer": lambda t: True}
        varianten["dvol_ueber_real"] = None   # Platzhalter, unten befüllt
        def real30(t):
            vor = [tag.get(t - j * 86_400_000) for j in range(30, -1, -1)]
            if None in vor:
                return None
            return float(np.diff(np.log(np.array(vor))).std() * np.sqrt(365))
        res = {}
        for name in ("immer", "dvol_ueber_real", "dvol_hoch"):
            wochen = []
            t = tage[0]
            while t + 7 * 86_400_000 <= tage[-1]:
                if t in V and t in tag and (t + 7 * 86_400_000) in tag:
                    s0, s7, sig = tag[t], tag[t + 7 * 86_400_000], V[t] / 100
                    rv = real30(t)
                    ok = True
                    if name == "dvol_ueber_real":
                        ok = rv is not None and sig > rv * 1.1
                    elif name == "dvol_hoch":
                        ok = rv is not None and sig > rv * 1.25
                    if ok:
                        praemie = 0.8 * sig * np.sqrt(7 / 365)
                        auszahlung = abs(s7 / s0 - 1)
                        kosten = 2 * 0.0003 + 2 * 0.00015 * (1 if auszahlung > 0 else 0) + 0.03 * praemie
                        wochen.append((t, praemie - auszahlung - kosten))
                t += 7 * 86_400_000
            if not wochen:
                continue
            r = np.array([x[1] for x in wochen])
            kum = np.cumsum(r)
            dd = float((kum - np.maximum.accumulate(np.concatenate([[0], kum]))[1:]).min())
            jahre = {}
            for t, x in wochen:
                j = datetime.fromtimestamp(t / 1000, UTC).year
                jahre[str(j)] = round(jahre.get(str(j), 0) + x, 4)
            test = np.array([datetime.fromtimestamp(t / 1000, UTC) >= TEST_AB for t, _ in wochen])
            n_jahre = (wochen[-1][0] - wochen[0][0]) / (365 * 86_400_000)
            res[name] = {"wochen": len(wochen), "pa": round(float(r.sum() / max(n_jahre, 0.1)), 4), "quote": round(float((r > 0).mean()), 3),
                         "schlechteste": round(float(r.min()), 4), "beste": round(float(r.max()), 4), "maxdd": round(dd, 4), "jahre": jahre,
                         "test_schnitt_woche": round(float(r[test].mean()), 5) if test.any() else None,
                         "train_schnitt_woche": round(float(r[~test].mean()), 5) if (~test).any() else None,
                         "anteil_wochen": round(len(wochen) / max(1, (tage[-1] - tage[0]) / (7 * 86_400_000)), 3)}
        erg[w] = {"impl_schnitt": round(float(np.mean(impl)), 4) if impl else None, "real_schnitt": round(float(np.mean(real)), 4) if real else None,
                  "impl_ueber_real": round(float(np.mean(np.array(impl) > np.array(real))), 3) if impl else None,
                  "von": tage[0], "varianten": res, "dvol_jetzt": V[max(V)], "real30_jetzt": real30(max(t for t in tage))}
    return erg


# ---------------- Papier-Test Listings ----------------

def papier_listings(J, A, ts):
    """Neue Ankündigungen seit Start: Gate-Kurs bei Entdeckung merken (Papier-Kauf), beim Binance-Start abrechnen;
    danach Papier-Short nach dem 1. Tag, 30 Tage."""
    P = J.setdefault("papier_listings", {"start": ts, "ereignisse": {}})
    meldungen = []
    for a in A:
        if a["ts"] < P["start"] - 6 * H or not a["ticker"]:
            continue
        for tk in a["ticker"]:
            key = f"{a['id']}|{tk}"
            e = P["ereignisse"].get(key)
            if e is None:
                g = _json("https://api.gateio.ws/api/v4/spot/tickers", {"currency_pair": tk + "_USDT"})
                preis = float(g[0]["last"]) if isinstance(g, list) and g else None
                e = P["ereignisse"][key] = {"ticker": tk, "ank": a["ts"], "entdeckt": ts, "gate_kauf": preis, "titel": a["titel"][:120]}
                meldungen.append(f"{tk}" + (f" (Gate {preis:g})" if preis else " (nicht auf Gate)"))
            if e.get("start") is None:
                k = binance_start(tk)
                if k and k[0][0] >= a["ts"] - H:
                    e["start"] = k[0][0]
                    e["erste_stunde"] = round(k[0][4] / k[0][1] - 1, 4)
                    if e.get("gate_kauf"):
                        g = gate_stunden(tk, k[0][0] - H, k[0][0] + 2 * H)
                        gm = {x[0]: x for x in g}
                        if gm.get(k[0][0]):
                            e["gate_verkauf"] = gm[k[0][0]][4]
                            e["ank_kauf"] = round(e["gate_verkauf"] / e["gate_kauf"] - 1 - KOSTEN, 4)
            if e.get("start") and e.get("short_d1_30") is None:
                k = binance_start(tk)
                if len(k) > 23 + 30 * 24:
                    e["short_d1_30"] = round(-(k[23 + 30 * 24][4] / k[23][4] - 1) - KOSTEN, 4)
                elif len(k) > 23:
                    e["short_d1_offen"] = round(-(k[-1][4] / k[23][4] - 1), 4)
    return meldungen


def deribit(pfad, **prm):
    d = _json("https://www.deribit.com/api/v2/public/" + pfad, prm)
    return (d or {}).get("result")


def papier_optionen(J, ts):
    """Papier-Test mit echten Deribit-Kursen: jeden Freitag nach 8 Uhr UTC (Verfall der Wochenoptionen) für BTC und ETH
    je eine Kauf- und Verkaufsoption am Geld mit Verfall in 7 Tagen verkaufen – zum aktuellen Geldkurs (bid).
    Abrechnung beim Verfall mit dem offiziellen Deribit-Lieferpreis. Ergebnis in % des Basiswerts."""
    P = J.setdefault("papier_optionen", {"start": ts, "offen": {}, "trades": []})
    meldungen = []
    jetzt = datetime.fromtimestamp(ts / 1000, UTC)
    for w in ("BTC", "ETH"):
        o = P["offen"].get(w)
        if o and ts > o["verfall"] + 15 * 60_000:
            lp = deribit("get_delivery_prices", index_name=f"{w.lower()}_usd", count=10) or {}
            tag = datetime.fromtimestamp(o["verfall"] / 1000, UTC).strftime("%Y-%m-%d")
            preis = next((x["delivery_price"] for x in lp.get("data") or [] if x.get("date") == tag), None)
            if preis:
                auszahlung = abs(preis - o["strike"]) / o["index"]
                gebuehr = 2 * 0.0003 + 2 * 0.00015
                r = o["praemie"] - auszahlung - gebuehr
                P["trades"].append({**o, "lieferpreis": preis, "auszahlung": round(auszahlung, 5), "r": round(r, 5), "abgerechnet": ts})
                del P["offen"][w]
                meldungen.append(f"{w}: Straddle verfallen bei {preis:,.0f} $ → {r * 100:+.2f} % des Basiswerts")
        if w in P["offen"] or jetzt.weekday() != 4 or jetzt.hour < 8:
            continue
        index = (deribit("get_index_price", index_name=f"{w.lower()}_usd") or {}).get("index_price")
        buch = deribit("get_book_summary_by_currency", currency=w, kind="option") or []
        if not index or not buch:
            continue
        ziel = ts + 7 * 86_400_000
        # Wochenoptionen mit Verfall in 6,5–7,5 Tagen
        kand = {}
        for b in buch:
            n = b.get("instrument_name", "")
            teile = n.split("-")
            if len(teile) != 4:
                continue
            try:
                verf = datetime.strptime(teile[1], "%d%b%y").replace(hour=8, tzinfo=UTC)
            except ValueError:
                continue
            vms = int(verf.timestamp() * 1000)
            if abs(vms - ziel) > 0.6 * 86_400_000:
                continue
            kand.setdefault(float(teile[2]), {})[teile[3]] = (b, vms)
        paare = [(k, v) for k, v in kand.items() if "C" in v and "P" in v and v["C"][0].get("bid_price") and v["P"][0].get("bid_price")]
        if not paare:
            continue
        strike, v = min(paare, key=lambda x: abs(x[0] - index))
        praemie = float(v["C"][0]["bid_price"]) + float(v["P"][0]["bid_price"])     # in Einheiten des Basiswerts = Anteil
        P["offen"][w] = {"w": w, "eroeffnet": ts, "verfall": v["C"][1], "strike": strike, "index": index, "praemie": round(praemie, 5),
                         "iv": v["C"][0].get("mark_iv"), "call": v["C"][0]["instrument_name"], "put": v["P"][0]["instrument_name"]}
        meldungen.append(f"{w}: Straddle {strike:,.0f} verkauft (Papier), Prämie {praemie * 100:.2f} % des Basiswerts, Verfall {datetime.fromtimestamp(v['C'][1] / 1000, UTC):%d.%m.}")
    P["trades"] = P["trades"][-300:]
    for w in ("BTC", "ETH"):
        tr = [t for t in P["trades"] if t["w"] == w]
        P.setdefault("summe", {})[w] = round(sum(t["r"] for t in tr), 5)
    return meldungen


def _sicher(fn):
    try:
        return fn()
    except Exception as ex:
        import traceback
        traceback.print_exc()
        return {"fehler": type(ex).__name__}


def push(text, titel):
    if not NTFY:
        return
    try:
        S.post(f"https://ntfy.sh/{NTFY}", data=text.encode("utf-8"), timeout=20, headers={"Title": titel.encode("utf-8"), "Click": URL + "#ideen", "Tags": "bulb"})
    except Exception:
        pass


def main():
    import schutz
    J = schutz.journal_laden(JOURNAL, PASSWORT) if os.path.exists(JOURNAL) and PASSWORT else {}
    ts = jetzt_ms()
    A = ankuendigungen()
    rb = J.get("rueckblick") or {}
    if "--rueckblick" in sys.argv or ts - rb.get("stand", 0) > 20 * H or rb.get("version") != VERSION:
        t0 = time.time()
        ev = listing_ereignisse(A)
        Z = listing_auswerten(ev)
        print(f"Listings mit Binance-Start: {len(Z)}, mit Gate-Daten vor Start: {sum(1 for z in Z if 'ank_kauf' in z)}")
        J["rueckblick"] = {"stand": ts, "version": VERSION, "listings": Z[-400:], "listing_stat": listing_zusammenfassung(Z), "muster": muster(), "optionen": _sicher(optionspraemie),
                           "kosten": KOSTEN, "ankuendigungen": len(A)}
        print(f"Rückblick in {time.time() - t0:.0f} s")
    try:
        import orderflow
        if not (J.get("orderflow") or {}).get("fertig") or (J.get("orderflow") or {}).get("version") != orderflow.VERSION:
            orderflow.schritt(J, budget_s=22 * 60)
    except Exception as ex:
        print("Orderflow-Test:", type(ex).__name__, str(ex)[:150])
    try:
        mo = papier_optionen(J, ts)
        if mo:
            push("Options-Papier-Test: " + " | ".join(mo) + " (nur Simulation)", "Optionsprämie")
    except Exception as ex:
        print("Options-Papier-Test:", type(ex).__name__)
    erster = "papier_listings" not in J
    m = papier_listings(J, A, ts)
    if m and not erster:
        push("Binance kündigt Listing an: " + ", ".join(m) + ". Papier-Test merkt sich den Kurs (keine Order).", "Neues Binance-Listing")
    J["stand"] = ts
    if PASSWORT:
        schutz.journal_speichern(J, JOURNAL, PASSWORT)
    open(HASH, "w").write(hashlib.sha256(json.dumps({k: v for k, v in J.items() if k != "stand"}, sort_keys=True, default=str).encode()).hexdigest())
    ls = (J["rueckblick"].get("listing_stat") or {})
    print("Kurz:", {k: v["alle"] for k, v in ls.items()})


if __name__ == "__main__":
    main()
