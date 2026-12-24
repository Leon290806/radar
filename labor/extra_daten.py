# -*- coding: utf-8 -*-
"""Zusatzdaten für die Ideen-Fabrik (Runde 09.12.2026), alle öffentlich und ohne Konto:
  • Binance-Futures-Kerzen (data.binance.vision, wie die Spot-Kerzen) → Basis = Future / Spot
  • Coinbase BTC-USD Stundenkerzen (api.exchange.coinbase.com, öffentliche Marktdaten) → Coinbase-Prämie
  • Stablecoin-Angebot gesamt je Tag (DefiLlama, stablecoins.llama.fi) → Liquiditäts-Filter
Alles wird in cache/krypto zwischengespeichert. Fehlt eine Quelle, bekommen die Ideen NaN und handeln nicht."""
import os
import sys
import time

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import krypto  # noqa: E402

import einstellungen as E  # noqa: E402

UA = {"User-Agent": "strategie-labor (privat, Forschung)"}


def futures_schluss(coin, index, tf):
    """Schlusskurse der USDT-Perpetual-Futures auf dem Raster `index` (gleiche Kerzenlänge wie Spot)."""
    sym = f"{coin}USDT"
    jetzt = pd.Timestamp.utcnow().tz_localize(None)
    teile = []
    for m in pd.period_range(E.START, (jetzt - pd.offsets.MonthBegin(1)).strftime("%Y-%m"), freq="M"):
        try:
            df = krypto._bv_monat(f"{krypto.BV}/futures/um/monthly/klines/{sym}/1h/{sym}-1h-{m}.zip", f"fk_{sym}_1h_{m}.pkl")
        except Exception:
            df = None
        if df is None or df.empty:
            continue
        t = pd.to_numeric(df.iloc[:, 0], errors="coerce").to_numpy()
        t = np.where(t > 1e14, t / 1000, t)
        s = pd.Series(pd.to_numeric(df.iloc[:, 4], errors="coerce").to_numpy(), index=pd.to_datetime(t, unit="ms"))
        teile.append(s.dropna())
    if not teile:
        return np.full(len(index), np.nan)
    s = pd.concat(teile).sort_index()
    s = s[~s.index.duplicated()]
    if tf != "1h":
        s = s.resample(tf, origin="epoch").last()
    return s.reindex(index).to_numpy()


def coinbase_btc(index):
    """Coinbase BTC-USD Stunden-Schlusskurse, monatsweise gecacht (laufender Monat neu)."""
    jetzt = pd.Timestamp.utcnow().tz_localize(None)
    teile = []
    for m in pd.period_range(E.START, jetzt.strftime("%Y-%m"), freq="M"):
        pfad = krypto._c(f"cb_btcusd_1h_{m}.pkl")
        laufend = m == pd.Period(jetzt, "M")
        if os.path.exists(pfad) and not laufend:
            teile.append(pd.read_pickle(pfad))
            continue
        a, ende = m.start_time, min(m.end_time, jetzt)
        stuecke = []
        while a < ende:
            b = min(a + pd.Timedelta(hours=299), ende)
            try:
                r = requests.get("https://api.exchange.coinbase.com/products/BTC-USD/candles",
                                 params={"granularity": 3600, "start": a.isoformat() + "Z", "end": b.isoformat() + "Z"}, headers=UA, timeout=30)
                if r.status_code == 200:
                    for z in r.json():
                        stuecke.append((pd.to_datetime(z[0], unit="s"), float(z[4])))
                elif r.status_code == 429:
                    time.sleep(2)
                    continue
            except Exception:
                pass
            a = b + pd.Timedelta(hours=1)
            time.sleep(0.15)
        if stuecke:
            s = pd.Series(dict(stuecke)).sort_index()
            if not laufend:
                s.to_pickle(pfad)
            teile.append(s)
    if not teile:
        return None
    s = pd.concat(teile).sort_index()
    return s[~s.index.duplicated()]


def stable_angebot():
    """Tägliches Gesamtangebot aller Stablecoins in USD (DefiLlama)."""
    pfad = krypto._c("llama_stable_gesamt.pkl")
    if os.path.exists(pfad) and time.time() - os.path.getmtime(pfad) < 20 * 3600:
        return pd.read_pickle(pfad)
    try:
        r = requests.get("https://stablecoins.llama.fi/stablecoincharts/all", headers=UA, timeout=60)
        r.raise_for_status()
        z = r.json()
        s = pd.Series({pd.to_datetime(int(x["date"]), unit="s"): float((x.get("totalCirculatingUSD") or {}).get("peggedUSD") or np.nan) for x in z}).sort_index()
        s.to_pickle(pfad)
        return s
    except Exception as ex:
        print("  Stablecoin-Angebot: nicht geladen", type(ex).__name__)
        return pd.read_pickle(pfad) if os.path.exists(pfad) else None


def nasdaq_tag():
    """QQQ Tagesschluss (Yahoo). Index = Folgetag 00:00 UTC, weil der Schluss erst abends feststeht."""
    pfad = krypto._c("yahoo_qqq_1d.pkl")
    if os.path.exists(pfad) and time.time() - os.path.getmtime(pfad) < 20 * 3600:
        return pd.read_pickle(pfad)
    try:
        r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/QQQ", params={"range": "10y", "interval": "1d"},
                         headers={"User-Agent": "Mozilla/5.0 (radar, privat)"}, timeout=30).json()["chart"]["result"][0]
        q = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s").normalize() + pd.Timedelta(days=1)).dropna()
        q = q[~q.index.duplicated()]
        q.to_pickle(pfad)
        return q
    except Exception as ex:
        print("  Nasdaq: nicht geladen", type(ex).__name__)
        return pd.read_pickle(pfad) if os.path.exists(pfad) else None


def _ruhe(D):
    h, l, c = (np.asarray(D[k], float) for k in ("h", "l", "c"))
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.r_[c[0], c[:-1]]), np.abs(l - np.r_[c[0], c[:-1]])))
    s = pd.Series(tr)
    return (s.rolling(14).mean() / s.rolling(100).mean()).to_numpy()


def anreichern(DS, brauche):
    """Hängt die Zusatzreihen an jede Kerzen-Tabelle D (dict tf → coin → D), je nachdem was die Ideen brauchen."""
    if "basis" in brauche:
        for tf, X in DS.items():
            for c, D in X.items():
                fut = futures_schluss(c, pd.DatetimeIndex(D["t"]), tf)
                with np.errstate(invalid="ignore", divide="ignore"):
                    D["basis"] = np.log(fut / D["c"])
                print(f"  Basis {c} {tf}: {np.isfinite(D['basis']).mean():.0%} der Kerzen")
    if "coinbase" in brauche:
        cb = coinbase_btc(None)
        for tf, X in DS.items():
            if "BTC" not in X:
                continue
            B = X["BTC"]
            if cb is None:
                p = np.full(len(B["c"]), np.nan)
            else:
                s = cb.resample(tf, origin="epoch").last() if tf != "1h" else cb
                with np.errstate(invalid="ignore", divide="ignore"):
                    p = np.log(s.reindex(pd.DatetimeIndex(B["t"])).to_numpy() / B["c"])
            praem = pd.Series(p, index=pd.DatetimeIndex(B["t"]))
            for c, D in X.items():
                D["cb_praemie"] = praem.reindex(pd.DatetimeIndex(D["t"])).to_numpy()
            print(f"  Coinbase-Prämie {tf}: {np.isfinite(praem).mean():.0%} der Kerzen")
    if "markt" in brauche:                      # marktweite Ruhe: Median über die Haupt-Coins von ATR14/ATR100
        for tf, X in DS.items():
            R = pd.DataFrame({c: pd.Series(_ruhe(D), index=pd.DatetimeIndex(D["t"])) for c, D in X.items() if c in E.COINS})
            med = R.median(axis=1, skipna=True)
            for c, D in X.items():
                D["markt_ruhe"] = med.reindex(pd.DatetimeIndex(D["t"])).to_numpy()
        print("  Marktweite Ruhe: ok")
    if "rang" in brauche:                       # Rang der n-Tage-Rendite unter allen geladenen Coins (1 = stärkster)
        for tf, X in DS.items():
            C = pd.DataFrame({c: pd.Series(np.asarray(D["c"], float), index=pd.DatetimeIndex(D["t"])) for c, D in X.items()})
            bt = next(iter(X.values()))["bars_tag"]
            for n in (7, 14, 28):
                rg = (C / C.shift(n * bt) - 1).rank(axis=1, ascending=False)
                for c, D in X.items():
                    D[f"rang_{n}"] = rg[c].reindex(pd.DatetimeIndex(D["t"])).to_numpy()
        print("  Rangliste: ok")
    if "dominanz" in brauche:                   # Alt-Index (gleich gewichtet, ohne BTC) geteilt durch BTC – Spiegel der BTC-Dominanz
        for tf, X in DS.items():
            C = pd.DataFrame({c: pd.Series(np.log(np.asarray(D["c"], float)), index=pd.DatetimeIndex(D["t"])).diff()
                              for c, D in X.items() if c in E.COINS and c != "BTC"})
            alt = C.mean(axis=1, skipna=True).cumsum()
            b = pd.Series(np.log(np.asarray(X["BTC"]["c"], float)), index=pd.DatetimeIndex(X["BTC"]["t"]))
            verh = (alt - b.reindex(alt.index)).ffill()
            for c, D in X.items():
                D["alt_btc"] = verh.reindex(pd.DatetimeIndex(D["t"])).to_numpy()
        print("  Alt/BTC-Verhältnis: ok")
    if "nasdaq" in brauche:
        q = nasdaq_tag()
        for tf, X in DS.items():
            for c, D in X.items():
                D["qqq"] = q.reindex(pd.DatetimeIndex(D["t"]), method="ffill").to_numpy() if q is not None else np.full(len(D["c"]), np.nan)
        print(f"  Nasdaq: {'ok' if q is not None else 'fehlt'}")
    if "stable" in brauche:
        st = stable_angebot()
        for tf, X in DS.items():
            for c, D in X.items():
                if st is None:
                    D["stable"] = np.full(len(D["c"]), np.nan)
                    continue
                verz = st.copy()
                verz.index = verz.index + pd.Timedelta(days=1)        # Tageswert erst am Folgetag bekannt
                D["stable"] = verz.reindex(pd.DatetimeIndex(D["t"]), method="ffill").to_numpy()
        print(f"  Stablecoin-Angebot: {'ok' if st is not None else 'fehlt'}")
