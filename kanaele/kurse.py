# -*- coding: utf-8 -*-
"""
Kursdaten für die Nachprüfung, nur öffentliche Quellen:
  - Dukascopy: Minutenkerzen Gold/Forex mit Geld- UND Briefkurs (echter Spread)
  - Binance (data.binance.vision): Minuten- und Stundenkerzen, erst USDⓈ-M-Futures, dann Spot
  - KuCoin (öffentliche API): Minutenkerzen für Pump-Coins, die nur dort gelistet sind
Heruntergeladene Tagesdateien werden im Cache-Ordner abgelegt (abgeschlossene Tage ändern sich nicht).
Eine Reihe ist ein dict aus numpy-Arrays: t (ms), o, h, l, c (Geldkurs), ao, ah, al, ac (Briefkurs), v (Umsatz in USDT).
"""
import io
import lzma
import os
import struct
import time
import zipfile
from datetime import datetime, timedelta, timezone

import numpy as np
import requests

import einstellungen as E

UTC = timezone.utc
TAG_MS = 86_400_000
_S = requests.Session()
_S.headers["User-Agent"] = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36 (privater Backtest)"
ZAEHLER = {"geladen": 0, "cache": 0, "fehlt": 0, "fehler": 0}
FOREX = {"EUR", "GBP", "USD", "JPY", "CHF", "AUD", "CAD", "NZD"}


def _pfad(*teile):
    p = os.path.join(E.CACHE, *teile)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def _holen(url, pfad, fertig, versuche=4, **kw):
    """Datei laden (mit Cache). fertig=False: Tag noch nicht abgeschlossen -> nicht dauerhaft speichern.
    Rückgabe: bytes, b"" wenn es die Datei nicht gibt, None bei Netzfehler."""
    if os.path.exists(pfad):
        ZAEHLER["cache"] += 1
        with open(pfad, "rb") as f:
            return f.read()
    for v in range(versuche):
        try:
            r = _S.get(url, timeout=60, **kw)
            if r.status_code == 404:
                ZAEHLER["fehlt"] += 1
                if fertig:
                    open(pfad, "wb").close()
                return b""
            if r.status_code == 200:
                ZAEHLER["geladen"] += 1
                if fertig:
                    with open(pfad, "wb") as f:
                        f.write(r.content)
                return r.content
        except requests.RequestException:
            pass
        time.sleep(3 + 4 * v)
    ZAEHLER["fehler"] += 1
    return None


def leer():
    z = np.zeros(0)
    return {k: z for k in ("t", "o", "h", "l", "c", "ao", "ah", "al", "ac", "v")}


def verbinden(teile):
    teile = [x for x in teile if x is not None and len(x["t"])]
    if not teile:
        return leer()
    return {k: np.concatenate([x[k] for x in teile]) for k in teile[0]}


def _tag_fertig(tag):
    """Ist der UTC-Tag abgeschlossen (und die Datei damit endgültig)?"""
    ende = datetime(tag.year, tag.month, tag.day, tzinfo=UTC) + timedelta(days=1)
    return ende < datetime.now(UTC) - timedelta(hours=3)


# ---------- Dukascopy ----------
def art_von(sym):
    if sym.startswith("XAU") or sym.startswith("XAG"):
        return "gold"
    if len(sym) == 6 and sym[:3] in FOREX and sym[3:] in FOREX:
        return "forex"
    return "krypto"


def _duka_teiler(sym):
    return 1000 if sym.startswith(("XAU", "XAG")) or sym.endswith("JPY") else 100000


def duka_tag(sym, tag):
    """Minutenkerzen eines UTC-Tages. Dukascopy zählt Monate ab 0."""
    teile = {}
    for seite in ("BID", "ASK"):
        url = f"https://datafeed.dukascopy.com/datafeed/{sym}/{tag.year}/{tag.month - 1:02d}/{tag.day:02d}/{seite}_candles_min_1.bi5"
        roh = _holen(url, _pfad("duka", sym, f"{tag:%Y%m%d}_{seite}.bi5"), _tag_fertig(tag), headers={"Referer": "https://www.dukascopy.com/"})
        if roh is None:
            return None
        if not roh:
            return leer()
        try:
            daten = lzma.decompress(roh)
        except lzma.LZMAError:
            return None
        n = len(daten) // 24
        a = np.frombuffer(daten[: n * 24], dtype=">i4").reshape(n, 6).astype(float)
        teile[seite] = a
    b, a = teile["BID"], teile["ASK"]
    n = min(len(b), len(a))
    b, a = b[:n], a[:n]
    t0 = int(datetime(tag.year, tag.month, tag.day, tzinfo=UTC).timestamp() * 1000)
    q = _duka_teiler(sym)
    gut = (b[:, 1] > 0) & (a[:, 1] > 0)
    # Spalten: Zeit (s ab Tagesbeginn), Eröffnung, Schluss, Tief, Hoch, Volumen (float, hier nicht gebraucht)
    r = {"t": t0 + b[:, 0] * 1000, "o": b[:, 1] / q, "c": b[:, 2] / q, "l": b[:, 3] / q, "h": b[:, 4] / q,
         "ao": a[:, 1] / q, "ac": a[:, 2] / q, "al": a[:, 3] / q, "ah": a[:, 4] / q, "v": np.zeros(n)}
    return {k: v[gut] for k, v in r.items()}


# ---------- Binance ----------
def _binance_zip(url, pfad, fertig):
    roh = _holen(url, pfad, fertig)
    if roh is None:
        return None
    if not roh:
        return leer()
    try:
        z = zipfile.ZipFile(io.BytesIO(roh))
        text = z.read(z.namelist()[0]).decode()
    except (zipfile.BadZipFile, KeyError, IndexError):
        return None
    zeilen = [x.split(",") for x in text.splitlines() if x and x[0].isdigit()]
    if not zeilen:
        return leer()
    a = np.array([[float(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[7])] for x in zeilen])
    t = a[:, 0]
    t = np.where(t > 1e14, t / 1000, t)   # seit 2025 teils Mikrosekunden
    return {"t": t, "o": a[:, 1], "h": a[:, 2], "l": a[:, 3], "c": a[:, 4], "ao": a[:, 1], "ah": a[:, 2], "al": a[:, 3], "ac": a[:, 4], "v": a[:, 5]}


def binance_tag(paar, tag, intervall="1m", maerkte=("futures/um", "spot")):
    """paar z. B. 'CRVUSDT'. Probiert Futures, dann Spot. Rückgabe (reihe, markt) oder (None, None) bei Netzfehler."""
    for m in maerkte:
        url = f"https://data.binance.vision/data/{m}/daily/klines/{paar}/{intervall}/{paar}-{intervall}-{tag:%Y-%m-%d}.zip"
        r = _binance_zip(url, _pfad("binance", m.replace("/", "_"), paar, f"{intervall}_{tag:%Y%m%d}.zip"), _tag_fertig(tag))
        if r is None:
            return None, None
        if len(r["t"]):
            return r, m
    return leer(), None


def binance_monat(paar, jahr, monat, intervall="1h", maerkte=("futures/um", "spot")):
    for m in maerkte:
        url = f"https://data.binance.vision/data/{m}/monthly/klines/{paar}/{intervall}/{paar}-{intervall}-{jahr}-{monat:02d}.zip"
        ende = datetime(jahr + (monat == 12), monat % 12 + 1, 1, tzinfo=UTC)
        r = _binance_zip(url, _pfad("binance", m.replace("/", "_"), paar, f"{intervall}_{jahr}{monat:02d}.zip"), ende < datetime.now(UTC) - timedelta(days=2))
        if r is None:
            return None, None
        if len(r["t"]):
            return r, m
    return leer(), None


# ---------- KuCoin ----------
def kucoin(paar, von_ms, bis_ms, intervall="1min"):
    """paar z. B. 'IZI-USDT'. Öffentliche API, höchstens 1500 Kerzen je Abfrage."""
    schritt = {"1min": 60, "1hour": 3600}[intervall]
    teile, a = [], von_ms // 1000
    while a < bis_ms // 1000:
        b = min(a + 1500 * schritt, bis_ms // 1000)
        fertig = b < time.time() - 7200
        pfad = _pfad("kucoin", paar, f"{intervall}_{a}_{b}.json")
        roh = None
        if os.path.exists(pfad):
            roh = open(pfad, "rb").read()
            ZAEHLER["cache"] += 1
        else:
            for v in range(3):
                try:
                    r = _S.get("https://api.kucoin.com/api/v1/market/candles", params={"type": intervall, "symbol": paar, "startAt": a, "endAt": b}, timeout=40)
                    if r.ok:
                        roh = r.content
                        ZAEHLER["geladen"] += 1
                        if fertig:
                            open(pfad, "wb").write(roh)
                        break
                except requests.RequestException:
                    pass
                time.sleep(2 + 3 * v)
        if roh is None:
            return None
        try:
            import json
            d = json.loads(roh).get("data") or []
        except ValueError:
            d = []
        if d:
            x = np.array([[float(y) for y in z[:7]] for z in d])[::-1]
            teile.append({"t": x[:, 0] * 1000, "o": x[:, 1], "c": x[:, 2], "h": x[:, 3], "l": x[:, 4], "ao": x[:, 1], "ac": x[:, 2], "ah": x[:, 3], "al": x[:, 4], "v": x[:, 6]})
        a = b
        time.sleep(0.3)
    return verbinden(teile)


# ---------- gemeinsamer Zugang ----------
def tage(von_ms, bis_ms):
    d = datetime.fromtimestamp(von_ms / 1000, UTC).date()
    ende = datetime.fromtimestamp(bis_ms / 1000, UTC).date()
    out = []
    while d <= ende:
        out.append(d)
        d += timedelta(days=1)
    return out


def minuten(quelle, sym, von_ms, bis_ms):
    """Minutenreihe [von, bis]. quelle: duka | binance | kucoin. Rückgabe (reihe, info) – reihe None bei Netzfehler."""
    bis_ms = min(bis_ms, int(time.time() * 1000))
    if quelle == "kucoin":
        r = kucoin(sym, von_ms - 60_000, bis_ms + 60_000)
        info = "KuCoin"
    else:
        teile, info = [], None
        for d in tage(von_ms, bis_ms):
            if quelle == "duka":
                x = duka_tag(sym, d)
                info = "Dukascopy"
            else:
                x, m = binance_tag(sym, d)
                info = info or ("Binance-Futures" if m == "futures/um" else "Binance-Spot" if m else None)
            if x is None:
                return None, None
            teile.append(x)
        r = verbinden(teile)
    if r is None:
        return None, None
    m = (r["t"] >= von_ms - 60_000) & (r["t"] <= bis_ms)
    return {k: v[m] for k, v in r.items()}, info


def stunden(paar, von_ms, bis_ms):
    """Stundenkerzen von Binance (Monatsdateien, laufender Monat aus Tagesdateien)."""
    teile = []
    d = datetime.fromtimestamp(von_ms / 1000, UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    ende = datetime.fromtimestamp(min(bis_ms, time.time() * 1000) / 1000, UTC)
    markt = None
    while d <= ende:
        r, m = binance_monat(paar, d.year, d.month)
        if r is None:
            return None, None
        if not len(r["t"]):
            for tag in tage(int(d.timestamp() * 1000), min(int((d.replace(month=d.month % 12 + 1, year=d.year + (d.month == 12))).timestamp() * 1000) - 1, bis_ms)):
                x, m2 = binance_tag(paar, tag, "1h")
                if x is None:
                    return None, None
                teile.append(x)
                m = m or m2
        else:
            teile.append(r)
        markt = markt or m
        d = d.replace(month=d.month % 12 + 1, year=d.year + (d.month == 12))
    r = verbinden(teile)
    msk = (r["t"] >= von_ms - 3_600_000) & (r["t"] <= bis_ms)
    return {k: v[msk] for k, v in r.items()}, markt


# ---------- Futures (Perpetuals) mehrerer Börsen, für die Leerverkaufs-Simulation ----------
def _json(url, params):
    for v in range(3):
        try:
            r = _S.get(url, params=params, timeout=30)
            if r.status_code == 200:
                ZAEHLER["geladen"] += 1
                return r.json()
            if r.status_code in (400, 404):
                return None
        except (requests.RequestException, ValueError):
            pass
        time.sleep(2 + 2 * v)
    ZAEHLER["fehler"] += 1
    return None


def _reihe(zeilen):
    """zeilen: [t_ms, o, h, l, c, umsatz] -> Reihe (sortiert, ohne Doppelte)."""
    if not zeilen:
        return None
    a = np.array(sorted({int(z[0]): z for z in zeilen}.values(), key=lambda z: z[0]), dtype=float)
    return {"t": a[:, 0], "o": a[:, 1], "h": a[:, 2], "l": a[:, 3], "c": a[:, 4], "ao": a[:, 1], "ah": a[:, 2], "al": a[:, 3], "ac": a[:, 4], "v": a[:, 5]}


def perp_minuten(boerse, coin, von_ms, bis_ms):
    """Minutenkerzen eines USDT-Perpetuals. None = an der Börse nicht vorhanden (oder nicht mehr abrufbar)."""
    c = coin.upper()
    if boerse == "Binance":
        teile = []
        for d in tage(von_ms, bis_ms):
            x, m = binance_tag(c + "USDT", d, maerkte=("futures/um",))
            if x is None or not len(x["t"]):
                return None
            teile.append(x)
        return verbinden(teile)
    zeilen = []
    if boerse == "OKX":
        nach = bis_ms
        for _ in range(30):
            d = _json("https://www.okx.com/api/v5/market/history-candles", {"instId": f"{c}-USDT-SWAP", "bar": "1m", "after": nach, "limit": 100})
            daten = (d or {}).get("data") or []
            if not daten:
                break
            zeilen += [[float(z[0]), float(z[1]), float(z[2]), float(z[3]), float(z[4]), float(z[7]) if len(z) > 7 else 0.0] for z in daten]
            nach = int(daten[-1][0])
            if nach <= von_ms:
                break
            time.sleep(0.15)
    elif boerse == "Gate":
        d = _json("https://api.gateio.ws/api/v4/futures/usdt/candlesticks", {"contract": f"{c}_USDT", "interval": "1m", "from": von_ms // 1000, "to": bis_ms // 1000})
        if isinstance(d, list):
            zeilen = [[z["t"] * 1000.0, float(z["o"]), float(z["h"]), float(z["l"]), float(z["c"]), float(z.get("sum", 0) or 0)] for z in d]
    elif boerse == "MEXC":
        d = _json(f"https://contract.mexc.com/api/v1/contract/kline/{c}_USDT", {"interval": "Min1", "start": von_ms // 1000, "end": bis_ms // 1000})
        x = (d or {}).get("data") or {}
        if x.get("time"):
            zeilen = [[x["time"][i] * 1000.0, x["open"][i], x["high"][i], x["low"][i], x["close"][i], x.get("amount", [0] * len(x["time"]))[i]] for i in range(len(x["time"]))]
    elif boerse == "KuCoin-Futures":
        sym = ("XBT" if c == "BTC" else c) + "USDTM"
        a = von_ms
        while a < bis_ms:
            b = min(a + 200 * 60_000, bis_ms)
            d = _json("https://api-futures.kucoin.com/api/v1/kline/query", {"symbol": sym, "granularity": 1, "from": a, "to": b})
            daten = (d or {}).get("data") or []
            zeilen += [[float(z[0]), float(z[1]), float(z[2]), float(z[3]), float(z[4]), float(z[5]) if len(z) > 5 else 0.0] for z in daten]
            if not daten and a == von_ms:
                break
            a = b
            time.sleep(0.2)
    r = _reihe(zeilen)
    if r is None:
        return None
    m = (r["t"] >= von_ms - 60_000) & (r["t"] <= bis_ms)
    return {k: v[m] for k, v in r.items()} if m.any() else None
