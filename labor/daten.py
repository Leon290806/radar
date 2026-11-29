# -*- coding: utf-8 -*-
"""Kursdaten: Binance-Archiv (1h, Monats- + Tagesdateien) zu 4h-Kerzen, Funding aus dem Futures-Archiv;
aktuelle Kerzen von Hyperliquid für die Signale „jetzt“."""
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import krypto  # noqa: E402

import einstellungen as E  # noqa: E402


def _kl(df):
    t = pd.to_numeric(df.iloc[:, 0], errors="coerce").to_numpy()
    t = np.where(t > 1e14, t / 1000, t)
    out = pd.DataFrame({"o": pd.to_numeric(df.iloc[:, 1]), "h": pd.to_numeric(df.iloc[:, 2]), "l": pd.to_numeric(df.iloc[:, 3]),
                        "c": pd.to_numeric(df.iloc[:, 4])})
    out.index = pd.to_datetime(t, unit="ms")
    return out


def kerzen(coin, tf=None):
    """1h-Kerzen seit START bis gestern → tf (Standard 4h). Monatsdateien für volle Monate, Tagesdateien für den laufenden Monat."""
    sym = f"{coin}USDT"
    jetzt = pd.Timestamp.utcnow().tz_localize(None)
    teile = []
    for m in pd.period_range(E.START, (jetzt - pd.offsets.MonthBegin(1)).strftime("%Y-%m"), freq="M"):
        df = krypto._bv_monat(f"{krypto.BV}/spot/monthly/klines/{sym}/1h/{sym}-1h-{m}.zip", f"kl_{sym}_1h_{m}.pkl")
        if df is not None and not df.empty:
            teile.append(_kl(df))
    erster = jetzt.normalize().replace(day=1)
    for d in pd.date_range(erster, jetzt.normalize() - pd.Timedelta(days=1), freq="D"):
        tag = d.strftime("%Y-%m-%d")
        try:
            df = krypto._bv_monat(f"{krypto.BV}/spot/daily/klines/{sym}/1h/{sym}-1h-{tag}.zip", f"kld_{sym}_1h_{tag}.pkl")
        except Exception:
            df = None
        if df is not None and not df.empty:
            teile.append(_kl(df))
    df = pd.concat(teile).sort_index()
    df = df[~df.index.duplicated()]
    if (tf or E.TF) != "1h":
        df = df.resample(tf or E.TF, origin="epoch").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    return df


def funding(coin, index, tf=None):
    """Binance-Funding (alle 8 h) je 4h-Kerze: Summe der Raten, die in die Kerze fallen."""
    sym = f"{coin}USDT"
    jetzt = pd.Timestamp.utcnow().tz_localize(None)
    teile = []
    for m in pd.period_range(E.START, (jetzt - pd.offsets.MonthBegin(1)).strftime("%Y-%m"), freq="M"):
        try:
            f = krypto._bv_monat(f"{krypto.BV}/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{m}.zip", f"bn_f_{sym}_{m}.pkl")
        except Exception:
            f = None
        if f is not None and not f.empty:
            ts = pd.to_numeric(f.iloc[:, 0], errors="coerce")
            teile.append(pd.Series(pd.to_numeric(f.iloc[:, -1], errors="coerce").to_numpy(), index=pd.to_datetime(ts, unit="ms")))
    if not teile:
        return np.zeros(len(index))
    s = pd.concat(teile).dropna().sort_index()
    s = s[~s.index.duplicated()]
    s = s.resample(tf or E.TF, origin="epoch").sum()
    return s.reindex(index).fillna(0.0).to_numpy()


def alles(tfs=("4h",)):
    """{tf: {coin: {df, f}}}"""
    D = {}
    for tf in tfs:
        D[tf] = {}
        for c in E.COINS:
            k = kerzen(c, tf)
            D[tf][c] = {"df": k, "f": funding(c, k.index, tf) if E.FUNDING else np.zeros(len(k))}
            print(f"  {c} {tf}: {len(k)} Kerzen {k.index[0]:%Y-%m-%d} bis {k.index[-1]:%Y-%m-%d %H:%M}, Funding-Summe {D[tf][c]['f'].sum() * 100:.1f} %")
    return D


def hyperliquid(coin, n=1500, tf=None):
    """Aktuelle 4h-Kerzen und Funding von Hyperliquid (wo man handeln würde) – für das Signal „jetzt“."""
    ende = int(time.time() * 1000)
    std = {"1h": 1, "4h": 4}[tf or E.TF]
    roh = krypto._hl({"type": "candleSnapshot", "req": {"coin": coin, "interval": tf or E.TF, "startTime": ende - n * std * 3_600_000, "endTime": ende}}) or []
    roh = [k for k in roh if int(k["T"]) < ende]
    df = pd.DataFrame({"o": [float(k["o"]) for k in roh], "h": [float(k["h"]) for k in roh], "l": [float(k["l"]) for k in roh],
                       "c": [float(k["c"]) for k in roh]}, index=pd.to_datetime([int(k["t"]) for k in roh], unit="ms"))
    return df
