# -*- coding: utf-8 -*-
"""
Weitere Ideen-Familien für das Strategie-Labor (alle Regeln vor dem ersten Test festgelegt, kleine Raster).

  struktur      Marktstruktur: Swing-Hochs/-Tiefs, Break of Structure (Ausbruch über das letzte Swing-Hoch bei steigender
                Struktur) rein, Change of Character (Bruch des letzten Swing-Tiefs) raus.
  relstaerke    Relative Stärke: Coin nur halten, wenn er gegen BTC (BTC: gegen ETH) über seinem Durchschnitt steht
                UND selbst im Aufwärtstrend ist.
  voltrend      Trendfolge mit Volatilitäts-Steuerung: Positionsgröße = Zielschwankung / aktuelle Schwankung (max. 1).
  trend_funding Trend nur, solange die eigene Seite nicht überfüllt ist (Funding nicht extrem).
  kaskade       Nach einer Liquidations-Kaskade (riesige Kerze mit Volumenspitze) auf Gegenbewegung setzen.
  oi_div        Open-Interest-Divergenz: Kursbewegung mit steigendem OI = echte neue Positionen (mitgehen),
                mit fallendem OI = nur Eindeckungen (dagegen).
  vorlauf       BTC läuft vor: starke BTC-Bewegung, der Coin hat noch nicht nachgezogen → in BTC-Richtung.
Alle Positions-Ideen: pos[i] nutzt nur Daten bis zum Schluss von Kerze i.
"""
import numpy as np
import pandas as pd

try:
    from numba import njit
except Exception:
    def njit(*a, **k):
        def deko(f):
            return f
        return deko(a[0]) if a and callable(a[0]) else deko


def _ema(c, n):
    return pd.Series(c).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()


def _atr(D, n=14):
    h, l, c = D["h"], D["l"], D["c"]
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return pd.Series(tr).rolling(n, min_periods=n).mean().to_numpy()


def _halten_n(sig, n):
    if n <= 1:
        return np.asarray(sig, float)
    return pd.Series(np.where(sig != 0, sig, np.nan)).ffill(limit=max(0, n - 1)).fillna(0.0).to_numpy()


# ------------------------------------------------------------------ Marktstruktur
@njit(cache=True)
def _struktur(h, l, c, L, R, ls):
    n = len(c)
    pos = np.zeros(n)
    sh1 = np.nan   # letztes Swing-Hoch
    sh2 = np.nan   # davor
    sl1 = np.nan
    sl2 = np.nan
    p = 0.0
    for i in range(L + R + 1, n):
        j = i - R
        hoch = True
        tief = True
        for q in range(j - L, j + R + 1):
            if q == j:
                continue
            if (q < j and h[q] >= h[j]) or (q > j and h[q] > h[j]):
                hoch = False
            if (q < j and l[q] <= l[j]) or (q > j and l[q] < l[j]):
                tief = False
            if not hoch and not tief:
                break
        if hoch:
            sh2 = sh1
            sh1 = h[j]
        if tief:
            sl2 = sl1
            sl1 = l[j]
        if np.isnan(sh2) or np.isnan(sl2):
            continue
        steigend = sh1 > sh2 and sl1 > sl2
        fallend = sh1 < sh2 and sl1 < sl2
        if p > 0 and c[i] < sl1:          # Change of Character
            p = 0.0
        if p < 0 and c[i] > sh1:
            p = 0.0
        if p <= 0 and c[i] > sh1 and not fallend:      # Break of Structure nach oben
            p = 1.0
        elif ls == 1 and p >= 0 and c[i] < sl1 and not steigend:
            p = -1.0
        pos[i] = p
    return pos


def struktur(D, p):
    return _struktur(D["h"], D["l"], D["c"], int(p["L"]), int(p["R"]), 1 if p["modus"] == "ls" else 0)


# ------------------------------------------------------------------ Relative Stärke
def relstaerke(D, p):
    ref = D.get("ref_c")
    if ref is None:
        return np.zeros(len(D["c"]))
    c = D["c"]
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio = c / ref
    er, ec = _ema(ratio, p["n"]), _ema(c, p["m"])
    with np.errstate(invalid="ignore"):
        lang = (ratio > er) & (c > ec)
        kurz = (ratio < er) & (c < ec)
    pos = np.where(lang, 1.0, np.where(kurz & (p["modus"] == "ls"), -1.0, 0.0))
    pos[np.isnan(er) | np.isnan(ec)] = 0.0
    return pos


# ------------------------------------------------------------------ Volatilitäts-gesteuerter Trend
def voltrend(D, p):
    c = D["c"]
    bt = D.get("bars_tag", 6)
    e = _ema(c, p["n"])
    lr = np.r_[0.0, np.diff(np.log(c))]
    vol = pd.Series(lr).rolling(30 * bt, min_periods=10 * bt).std().to_numpy() * np.sqrt(365 * bt)
    with np.errstate(invalid="ignore", divide="ignore"):
        groesse = np.minimum(1.0, p["ziel"] / vol)
        sig = np.where(c > e, 1.0, -1.0 if p["modus"] == "ls" else 0.0)
    pos = np.round(sig * groesse * 4) / 4                    # in Vierteln, damit nicht jede Kerze umgeschichtet wird
    pos[np.isnan(e) | ~np.isfinite(groesse)] = 0.0
    return pos


# ------------------------------------------------------------------ Trend ohne überfüllte Seite
def trend_funding(D, p):
    c = D["c"]
    bt = D.get("bars_tag", 6)
    e = _ema(c, p["n"])
    f3 = pd.Series(D["f"]).rolling(3 * bt, min_periods=3 * bt).sum().to_numpy() / 9.0     # Ø je 8 h
    with np.errstate(invalid="ignore"):
        lang = (c > e) & ~(f3 > p["schwelle"])
        kurz = (c < e) & ~(f3 < -p["schwelle"] / 3)
    pos = np.where(lang, 1.0, np.where(kurz & (p["modus"] == "ls"), -1.0, 0.0))
    pos[np.isnan(e)] = 0.0
    return pos


# ------------------------------------------------------------------ Liquidations-Kaskade → Gegenbewegung
def kaskade(D, p):
    o, c, v = D["o"], D["c"], D.get("v", np.ones(len(D["c"])))
    a = _atr(D)
    vma = pd.Series(v).rolling(20, min_periods=20).mean().shift(1).to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        k = (c - o) / a
        vol_ok = (v > p["vmult"] * vma) if p["vmult"] > 0 else np.ones(len(c), bool)
        sig = np.where((k < -p["k"]) & vol_ok, 1.0, 0.0)
        if p["seite"] == "beide":
            sig = np.where((k > p["k"]) & vol_ok, -1.0, sig)
    sig[np.isnan(a)] = 0.0
    return _halten_n(sig, p["h"])


# ------------------------------------------------------------------ Open-Interest-Divergenz
def oi_div(D, p):
    c = D["c"]
    oi = D.get("oi")
    if oi is None:
        return np.zeros(len(c))
    k = p["k"]
    a = _atr(D)
    dp = np.full(len(c), np.nan)
    doi = np.full(len(c), np.nan)
    dp[k:] = c[k:] - c[:-k]
    with np.errstate(invalid="ignore", divide="ignore"):
        doi[k:] = oi[k:] / oi[:-k] - 1
        stark = np.abs(dp) > p["thr"] * a * np.sqrt(k)
        mit = stark & (doi > 0.005)
        gegen = stark & (doi < -0.005)
    sig = np.zeros(len(c))
    if p["art"] in ("mit", "beide"):
        sig = np.where(mit, np.sign(dp), sig)
    if p["art"] in ("gegen", "beide"):
        sig = np.where(gegen, -np.sign(dp), sig)
    sig = np.nan_to_num(sig)
    return _halten_n(sig, p["h"])


# ------------------------------------------------------------------ BTC läuft vor
def vorlauf(D, p):
    ref = D.get("ref_c")
    c = D["c"]
    if ref is None:
        return np.zeros(len(c))
    k = p["k"]
    lr_ref = np.r_[0.0, np.diff(np.log(ref))]
    lr = np.r_[0.0, np.diff(np.log(c))]
    s_ref = pd.Series(lr_ref).rolling(k, min_periods=k).sum().to_numpy()
    s_c = pd.Series(lr).rolling(k, min_periods=k).sum().to_numpy()
    sd = pd.Series(lr_ref).rolling(30 * 24, min_periods=100).std().to_numpy() * np.sqrt(k)
    with np.errstate(invalid="ignore", divide="ignore"):
        z = s_ref / sd
        nach = s_c / sd
        sig = np.where((z > p["z"]) & (nach < 0.5 * z), 1.0, np.where((z < -p["z"]) & (nach > 0.5 * z), -1.0, 0.0))
    if p["modus"] == "long":
        sig = np.where(sig > 0, 1.0, 0.0)
    sig = np.nan_to_num(sig)
    return _halten_n(sig, p["h"])


IDEEN2 = {
    "struktur": {"name": "Marktstruktur (Break of Structure / Change of Character)", "fn": struktur,
                 "regel": "Swing-Hochs/-Tiefs (L Kerzen links, R rechts). Long, wenn der Kurs über das letzte Swing-Hoch schließt und die Struktur nicht fallend ist (Break of Structure); raus, sobald das letzte Swing-Tief bricht (Change of Character). Short spiegelbildlich.",
                 "verlierer": "Händler, die gegen eine frische Struktur handeln und am Swing-Punkt ausgestoppt werden.",
                 "grid": {"L": [3, 5, 10, 20], "R": [2, 3, 5], "modus": ["long", "ls"]}},
    "relstaerke": {"name": "Relative Stärke gegen BTC", "fn": relstaerke,
                   "regel": "Long, wenn der Coin im Verhältnis zu BTC (BTC selbst: zu ETH) über seinem n-Kerzen-Durchschnitt liegt UND selbst über seinem m-Kerzen-Durchschnitt; sonst flach (bzw. short, wenn beides darunter).",
                   "verlierer": "Anleger, die in schwache Coins umschichten, statt den stärksten zu folgen – Geld rotiert langsam.",
                   "grid": {"n": [20, 50, 100], "m": [50, 100, 200], "modus": ["long", "ls"]}},
    "voltrend": {"name": "Trendfolge mit Volatilitäts-Steuerung", "fn": voltrend,
                 "regel": "Long über dem n-Kerzen-Durchschnitt (bzw. short darunter); Positionsgröße = Zielschwankung / Schwankung der letzten 30 Tage, höchstens 100 %, in Vierteln. Ruhige Trends groß, wilde Phasen klein.",
                 "verlierer": "Händler mit fester Größe, die in Panikphasen zu groß sind und zur falschen Zeit verkaufen müssen.",
                 "grid": {"n": [50, 100, 200], "ziel": [0.3, 0.5, 0.8], "modus": ["long", "ls"]}},
    "trend_funding": {"name": "Trend nur ohne überfüllte Seite (Funding)", "fn": trend_funding,
                      "regel": "Long über dem n-Kerzen-Durchschnitt, außer das Funding der letzten 3 Tage liegt über der Schwelle (zu viele Longs mit Hebel); Short spiegelbildlich.",
                      "verlierer": "Späte Hebel-Käufer, die auf dem Höhepunkt teures Funding zahlen und bei der Korrektur liquidiert werden.",
                      "grid": {"n": [50, 100, 200], "schwelle": [0.0002, 0.0003, 0.0005], "modus": ["long", "ls"]}},
    "kaskade": {"name": "Nach Liquidations-Kaskade: Gegenbewegung", "fn": kaskade, "tf": "1h",
                "regel": "Kerze fällt um mehr als k × ATR (Körper), optional mit Volumen über vmult × Schnitt → h Stunden long (Zwangsverkäufe vorbei). Optional spiegelbildlich nach Short-Squeezes.",
                "verlierer": "Hebel-Händler, die in der Kaskade zwangsweise zum schlechtesten Kurs verkauft werden.",
                "grid": {"k": [2.5, 3.5, 5.0], "vmult": [0.0, 2.0], "h": [6, 12, 24], "seite": ["long", "beide"]}},
    "oi_div": {"name": "Open-Interest-Divergenz", "fn": oi_div, "tf": "1h", "oi": True,
               "regel": "Starke Kursbewegung über k Stunden: steigt das Open Interest dabei (neue Positionen), mitgehen; fällt es (nur Eindeckungen/Liquidationen), dagegen. h Stunden halten.",
               "verlierer": "Wer eine Short-Eindeckungs-Rally für echte Nachfrage hält – und umgekehrt.",
               "grid": {"k": [6, 12, 24], "thr": [0.5, 1.0], "art": ["mit", "gegen", "beide"], "h": [6, 12]}},
    "vorlauf": {"name": "BTC läuft vor (Nachzügler-Effekt)", "fn": vorlauf, "tf": "1h", "gegenprobe": True,
                "regel": "BTC (für BTC selbst: ETH) bewegt sich in k Stunden ungewöhnlich stark (z-Wert), der Coin hat höchstens halb so viel mitgemacht → h Stunden in BTC-Richtung.",
                "verlierer": "Langsame Teilnehmer in kleineren Coins, die Bewegungen von BTC erst verzögert nachvollziehen.",
                "grid": {"k": [1, 3, 6], "z": [1.5, 2.5], "h": [3, 6, 12], "modus": ["long", "ls"]}},
}
