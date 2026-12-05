# -*- coding: utf-8 -*-
"""
Großsuche Pivot-Ausbruch (v10): tausende Varianten über viele Zeitebenen – ehrlich geprüft.

Warum das trotz tausender Varianten kein Selbstbetrug ist: In Stufe 2 und 4 wird für JEDE Zufallsreihe dieselbe komplette
Suche (alle Zeitebenen × alle Varianten) wiederholt und deren bestes Ergebnis genommen. Je mehr man sucht, desto besser
werden auch die Zufallsreihen – die Hürde wächst automatisch mit. Eine Variante besteht nur, wenn die echte Suche
deutlich mehr findet als die Suche im Zufall.

Vor dem ersten Lauf festgelegt (nicht nachträglich ändern, sonst ist der Test wertlos):
  Zeitebenen     1h 2h 3h 4h 5h 6h 8h 12h 1d (aus 1h-Kerzen gebaut); 15m und 3m nur Vorab-Check (Stufe 1) für BTC
  Varianten      je Zeitebene 1.500 zufällig gezogene Kombinationen aus dem Raum unten (fester Zufallsstartwert)
  Auswahl        höchste Güte (t-Wert der Trade-Renditen) im Entwicklungszeitraum (erste 4 Jahre) unter allen Varianten
                 mit ≥ 30 Trades und PF ≤ 3 (darüber = verdächtig, zählt nicht); bester PF bei wenigen Trades ist reiner Zufall
  Stufe 1        PF der gewählten Variante ≥ 1,10 und Plateau: ≥ 60 % der Ein-Schritt-Nachbarn der besten Variante mit PF > 1
  Stufe 2        200 Zufallsreihen (1h-Kerzen gemischt, dann auf alle Zeitebenen gebaut), p < 0,01
  Stufe 3        Walk-Forward: alle 30 Tage auf den letzten 4 Jahren die beste Variante wählen, 30 Tage handeln; PF ≥ 1,05
  Stufe 4        100 Zufallsreihen nur nach dem Entwicklungszeitraum, Walk-Forward wiederholen; p < 0,01 (≥ 2 Jahre)
Kosten: 0,065 % je Seite (Taker + Schlupf) und echtes Binance-Funding während der Haltedauer.
Hebel: aus den Walk-Forward-Trades – schlimmste Gegenbewegung je Trade, Kelly-Anteil und Rückgang je Hebelstufe.
"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

BASIS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(BASIS))
sys.path.insert(0, BASIS)                      # labor/ zuerst: dort liegen daten.py und einstellungen.py
import einstellungen as E  # noqa: E402

try:
    from numba import njit
except Exception:
    def njit(*a, **k):
        def deko(f):
            return f
        return deko(a[0]) if a and callable(a[0]) else deko

VERSION = 1
TFS = {"1h": 1, "2h": 2, "3h": 3, "4h": 4, "5h": 5, "6h": 6, "8h": 8, "12h": 12, "1d": 24}
JE_TF = int(os.environ.get("GROSS_JE_TF", 1500))
MIN_TRADES = 30
MAX_PF = 3.0
S1_MIN_PF, S1_MIN_PLATEAU = 1.10, 0.60
S2_PERM, S2_MAX_P = int(os.environ.get("GROSS_S2", 200)), 0.01
S3_MIN_PF = 1.05
S4_PERM = int(os.environ.get("GROSS_S4", 100))
KOSTEN = 0.00065
RAUM = {
    "L": [5, 10, 20, 30, 50, 80],          # Kerzen links: wie lange das Hoch/Tief unangetastet war
    "R": [2, 5, 10, 20],                   # Kerzen rechts: wie lange bis das Hoch/Tief als Level gilt
    "body": [0, 1],                        # 1 = ganzer Kerzenkörper jenseits des Levels
    "brk": [0.0, 0.25, 0.5],               # Schluss mind. brk × ATR jenseits des Levels
    "conf": [0, 1],                        # Bestätigungskerze
    "ema": [0, 50, 200],                   # Trendfilter
    "adx": [0.0, 20.0, 25.0],
    "vmult": [0.0, 1.5, 2.0],
    "squeeze": [0.0, 0.8, 0.9],            # ruhige Phase vor dem Ausbruch
    "ffilt": [0, 1],                       # überfüllte Seite meiden (Funding)
    "retest": [0, 1],                      # Einstieg erst beim Rücksetzer aufs Level (max. 6 Kerzen)
    "side": [0, 1],                        # 0 beide Richtungen, 1 nur Long
    "k_stop": [1.0, 1.5, 2.0, 3.0],        # Anfangsstopp in ATR
    "k_trail": [2.0, 3.0, 4.0, 6.0, 8.0],  # Trailing in ATR vom besten Schluss
    "tp_r": [0.0, 2.0, 3.0, 5.0],          # festes Ziel als Vielfaches des Anfangsrisikos (0 = keins)
}
KEYS = list(RAUM)


# ------------------------------------------------------------------ Simulator
@njit(cache=True)
def _atr(h, l, c, n):
    m = len(c)
    out = np.full(m, np.nan)
    s = 0.0
    tr = np.empty(m)
    tr[0] = h[0] - l[0]
    for i in range(1, m):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    for i in range(m):
        s += tr[i]
        if i >= n:
            s -= tr[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


@njit(cache=True)
def _sma(x, n):
    out = np.full(len(x), np.nan)
    s = 0.0
    for i in range(len(x)):
        s += x[i] if np.isfinite(x[i]) else 0.0
        if i >= n:
            s -= x[i - n] if np.isfinite(x[i - n]) else 0.0
        if i >= n - 1:
            out[i] = s / n
    return out


@njit(cache=True)
def _ema(c, n):
    out = np.full(len(c), np.nan)
    a = 2.0 / (n + 1)
    e = c[0]
    for i in range(len(c)):
        e = a * c[i] + (1 - a) * e
        if i >= n:
            out[i] = e
    return out


@njit(cache=True)
def _adx(h, l, c, n):
    m = len(c)
    out = np.full(m, np.nan)
    tr_s = 0.0
    p_s = 0.0
    m_s = 0.0
    adx = 0.0
    z = 0
    for i in range(1, m):
        up = h[i] - h[i - 1]
        dn = l[i - 1] - l[i]
        pdm = up if (up > dn and up > 0) else 0.0
        mdm = dn if (dn > up and dn > 0) else 0.0
        tr = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        if i <= n:
            tr_s += tr
            p_s += pdm
            m_s += mdm
        else:
            tr_s = tr_s - tr_s / n + tr
            p_s = p_s - p_s / n + pdm
            m_s = m_s - m_s / n + mdm
        if i >= n and tr_s > 0:
            pdi = 100 * p_s / tr_s
            mdi = 100 * m_s / tr_s
            dx = 100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi > 0 else 0.0
            z += 1
            if z <= n:
                adx += dx / n
                if z == n:
                    out[i] = adx
            else:
                adx = (adx * (n - 1) + dx) / n
                out[i] = adx
    return out


@njit(cache=True)
def indikatoren(o, h, l, c, v, f, bars_tag):
    atr = _atr(h, l, c, 14)
    atr_lang = _sma(atr, 100)
    ema50 = _ema(c, 50)
    ema200 = _ema(c, 200)
    adx = _adx(h, l, c, 14)
    vma = _sma(v, 20)
    f3 = _sma(f, max(1, 3 * bars_tag)) * max(1, 3 * bars_tag) / 9.0     # Ø Funding je 8 h über 3 Tage
    return atr, atr_lang, ema50, ema200, adx, vma, f3


@njit(cache=True)
def sim(o, h, l, c, v, f, atr, atr_lang, ema50, ema200, adx, vma, f3,
        L, R, body, brk, conf, ema, adx_min, vmult, squeeze, ffilt, retest, side, k_stop, k_trail, tp_r, kosten):
    """Trades: Einstiegs-Index, Ausstiegs-Index, Rendite (1-fach, nach Kosten und Funding), schlimmste Gegenbewegung."""
    n = len(c)
    ein_i = np.empty(n, np.int64)
    aus_i = np.empty(n, np.int64)
    ren = np.empty(n)
    mae = np.empty(n)
    k = 0
    lv_h = np.nan
    lv_l = np.nan
    ab_h = -1
    ab_l = -1
    akt_h = False
    akt_l = False
    wart_h = False
    wart_l = False
    verlust = -10 ** 9
    pos = 0
    e_i = 0
    ein = 0.0
    stop = 0.0
    ziel = 0.0
    bestes = 0.0
    schlecht = 0.0
    lim_d = 0
    lim_px = 0.0
    lim_bis = -1
    lim_atr = 0.0
    start = max(L + R + 1, 210)
    for i in range(start, n):
        a = atr[i]
        # ---- offene Position: Stopp/Ziel in dieser Kerze (Stand der Vorkerze, Stopp zuerst)
        if pos != 0:
            raus = False
            px = 0.0
            if pos == 1:
                if l[i] <= stop:
                    px = min(stop, o[i])
                    raus = True
                elif ziel > 0 and h[i] >= ziel:
                    px = max(ziel, o[i])
                    raus = True
                if not raus:
                    schlecht = max(schlecht, (ein - l[i]) / ein)
            else:
                if h[i] >= stop:
                    px = max(stop, o[i])
                    raus = True
                elif ziel > 0 and l[i] <= ziel:
                    px = min(ziel, o[i])
                    raus = True
                if not raus:
                    schlecht = max(schlecht, (h[i] - ein) / ein)
            if raus:
                fs = 0.0
                for q in range(e_i + 1, i + 1):
                    fs += f[q]
                r = pos * (px / ein - 1.0) - 2 * kosten - pos * fs
                schlecht = max(schlecht, -pos * (px / ein - 1.0))
                ein_i[k] = e_i
                aus_i[k] = i
                ren[k] = r
                mae[k] = schlecht
                k += 1
                if r < 0:
                    verlust = i
                pos = 0
            elif not np.isnan(a):
                if pos == 1:
                    bestes = max(bestes, c[i])
                    stop = max(stop, bestes - k_trail * a)
                else:
                    bestes = min(bestes, c[i])
                    stop = min(stop, bestes + k_trail * a)
        # ---- wartende Limit-Order (Rücksetzer aufs Level)
        if lim_d != 0 and pos == 0:
            if i > lim_bis:
                lim_d = 0
            elif (lim_d == 1 and l[i] <= lim_px) or (lim_d == -1 and h[i] >= lim_px):
                ein = min(lim_px, o[i]) if lim_d == 1 else max(lim_px, o[i])
                pos = lim_d
                e_i = i
                stop = ein - pos * k_stop * lim_atr
                ziel = ein + pos * tp_r * k_stop * lim_atr if tp_r > 0 else 0.0
                bestes = ein
                schlecht = 0.0
                lim_d = 0
                # Stopp schon in der Einstiegskerze getroffen?
                if (pos == 1 and l[i] <= stop) or (pos == -1 and h[i] >= stop):
                    r = -k_stop * lim_atr / ein - 2 * kosten
                    ein_i[k] = e_i
                    aus_i[k] = i
                    ren[k] = r
                    mae[k] = k_stop * lim_atr / ein
                    k += 1
                    verlust = i
                    pos = 0
        # ---- Schritt 1: Ausbruch prüfen
        if np.isnan(a):
            pass
        else:
            ue = (not np.isnan(lv_h)) and i > ab_h and c[i] > lv_h + brk * a and (body == 0 or o[i] > lv_h)
            un = (not np.isnan(lv_l)) and i > ab_l and c[i] < lv_l - brk * a and (body == 0 or o[i] < lv_l)
            lr = False
            sr = False
            if conf == 1:
                if ue and akt_h and not wart_h:
                    wart_h = True
                elif wart_h and ue:
                    lr = True
                    wart_h = False
                elif wart_h and c[i] < lv_h:
                    wart_h = False
                if un and akt_l and not wart_l:
                    wart_l = True
                elif wart_l and un:
                    sr = True
                    wart_l = False
                elif wart_l and c[i] > lv_l:
                    wart_l = False
            else:
                lr = ue and akt_h
                sr = un and akt_l
            ok = True
            if adx_min > 0 and not (adx[i] > adx_min):
                ok = False
            if vmult > 0 and not (v[i] > vma[i] * vmult):
                ok = False
            if squeeze > 0 and not (atr[i - 1] < squeeze * atr_lang[i - 1]):
                ok = False
            if i - verlust < 8:
                ok = False
            el = ema50[i] if ema == 50 else ema200[i]
            lang = lr and ok and (ema == 0 or c[i] > el) and (ffilt == 0 or not (f3[i] > 0.0003))
            kurz = sr and ok and side == 0 and (ema == 0 or c[i] < el) and (ffilt == 0 or not (f3[i] < -0.0001))
            for d in (1, -1):
                if not ((d == 1 and lang) or (d == -1 and kurz)):
                    continue
                if d == 1:
                    akt_h = False
                else:
                    akt_l = False
                if pos == d:
                    continue
                if pos == -d:                                  # drehen
                    fs = 0.0
                    for q in range(e_i + 1, i + 1):
                        fs += f[q]
                    r = pos * (c[i] / ein - 1.0) - 2 * kosten - pos * fs
                    ein_i[k] = e_i
                    aus_i[k] = i
                    ren[k] = r
                    mae[k] = max(schlecht, -pos * (c[i] / ein - 1.0))
                    k += 1
                    if r < 0:
                        verlust = i
                    pos = 0
                if retest == 1:
                    lim_d = d
                    lim_px = lv_h if d == 1 else lv_l
                    lim_bis = i + 6
                    lim_atr = a
                else:
                    pos = d
                    e_i = i
                    ein = c[i]
                    stop = ein - d * k_stop * a
                    ziel = ein + d * tp_r * k_stop * a if tp_r > 0 else 0.0
                    bestes = ein
                    schlecht = 0.0
        # ---- Schritt 2: neues Pivot (Kerze j = i - R ist jetzt bestätigt)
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
            lv_h = h[j]
            ab_h = i
            akt_h = c[i] < h[j]
            wart_h = False
        if tief:
            lv_l = l[j]
            ab_l = i
            akt_l = c[i] > l[j]
            wart_l = False
    return ein_i[:k], aus_i[:k], ren[:k], mae[:k]


# ------------------------------------------------------------------ Daten
def basis_1h(coin):
    import daten
    df = daten.kerzen(coin, "1h")
    f = daten.funding(coin, df.index, "1h")
    t = df.index.values.astype("datetime64[ms]").astype(np.int64)
    print(f"  Daten {coin}: {df.index[0]} bis {df.index[-1]}, t[0]={t[0]}", flush=True)
    return {"o": df["o"].to_numpy(float), "h": df["h"].to_numpy(float), "l": df["l"].to_numpy(float), "c": df["c"].to_numpy(float),
            "v": np.nan_to_num(df["v"].to_numpy(float)), "f": np.nan_to_num(np.asarray(f, float)), "t": t.astype(np.int64)}


def gruppen(t_ms, std):
    """Startindex jeder Kerze der Zeitebene (Raster ab 1970, wie resample(origin='epoch'))."""
    lab = t_ms // (std * 3_600_000)
    return np.flatnonzero(np.r_[True, lab[1:] != lab[:-1]])


def bauen(B, g):
    o = B["o"][g]
    h = np.maximum.reduceat(B["h"], g)
    l = np.minimum.reduceat(B["l"], g)
    ende = np.r_[g[1:] - 1, len(B["c"]) - 1]
    c = B["c"][ende]
    v = np.add.reduceat(B["v"], g)
    f = np.add.reduceat(B["f"], g)
    return o, h, l, c, v, f, B["t"][g], B["t"][ende]


def permutieren(B, von, rng):
    """1h-Kerzen ab Index von mischen (Lücken und Kerzen-Inneres getrennt, Volumen wandert mit der Kerze)."""
    o, h, l, c = (np.log(B[k]) for k in "ohlc")
    n = len(c)
    lueck = o[von + 1:] - c[von:-1]
    hi, lo, sc = h[von + 1:] - o[von + 1:], l[von + 1:] - o[von + 1:], c[von + 1:] - o[von + 1:]
    a, b = rng.permutation(len(lueck)), rng.permutation(len(lueck))
    lueck, hi, lo, sc = lueck[a], hi[b], lo[b], sc[b]
    nc = c.copy()
    nc[von + 1:] = c[von] + np.cumsum(lueck + sc)
    no = o.copy()
    no[von + 1:] = nc[von:n - 1] + lueck
    P = dict(B)
    nh, nl = h.copy(), l.copy()
    nh[von + 1:], nl[von + 1:] = no[von + 1:] + hi, no[von + 1:] + lo
    v = B["v"].copy()
    v[von + 1:] = v[von + 1:][b]
    P.update({"o": np.exp(no), "h": np.exp(nh), "l": np.exp(nl), "c": np.exp(nc), "v": v})
    return P


def varianten(seed=7):
    rng = np.random.default_rng(seed)
    out = {}
    for tf in TFS:
        S = set()
        while len(S) < JE_TF:
            S.add(tuple(int(rng.integers(len(RAUM[k]))) for k in KEYS))
        out[tf] = sorted(S)
    return out


def _p(tup):
    return {k: RAUM[k][i] for k, i in zip(KEYS, tup)}


def _args(p, kosten=KOSTEN):
    return (int(p["L"]), int(p["R"]), int(p["body"]), float(p["brk"]), int(p["conf"]), int(p["ema"]), float(p["adx"]), float(p["vmult"]),
            float(p["squeeze"]), int(p["ffilt"]), int(p["retest"]), int(p["side"]), float(p["k_stop"]), float(p["k_trail"]), float(p["tp_r"]), kosten)


def alle_trades(B, V, tfs=None):
    """Für jede Variante aller Zeitebenen: Trades mit Zeitstempeln. Rückgabe {tf: [(ein_ms, aus_ms, ren, mae), ...]}"""
    out = {}
    for tf in (tfs or TFS):
        std = TFS[tf]
        g = gruppen(B["t"], std)
        o, h, l, c, v, f, t0, t1 = bauen(B, g)
        ind = indikatoren(o, h, l, c, v, f, 24 // std if std <= 24 else 1)
        liste = []
        for tup in V[tf]:
            ei, ai, r, m = sim(o, h, l, c, v, f, *ind, *_args(_p(tup)))
            liste.append((t0[ei], t1[ai], r, m))
        out[tf] = liste
    return out


def _pf(r):
    g = r[r > 0].sum()
    v = -r[r < 0].sum()
    return g / v if v > 0 else (np.inf if g > 0 else 0.0)


class Index:
    """Alle Trades aller Varianten flach hintereinander (je Variante nach Ausstieg sortiert) für schnelle Fensterabfragen."""

    def __init__(self, T):
        self.namen, self.T = [], T
        aus, ein, ren, mae, off = [], [], [], [], [0]
        for tf, liste in T.items():
            for j, (e, a, r, m) in enumerate(liste):
                o = np.argsort(a, kind="stable")
                aus.append(a[o]); ein.append(e[o]); ren.append(r[o]); mae.append(m[o])
                off.append(off[-1] + len(a))
                self.namen.append((tf, j))
        self.off = np.array(off, np.int64)
        self.aus = np.concatenate(aus) if aus else np.zeros(0, np.int64)
        self.ein = np.concatenate(ein) if ein else np.zeros(0, np.int64)
        self.ren = np.concatenate(ren) if ren else np.zeros(0)
        self.mae = np.concatenate(mae) if mae else np.zeros(0)
        g = np.where(self.ren > 0, self.ren, 0.0)
        v = np.where(self.ren < 0, -self.ren, 0.0)
        self.cg = np.r_[0.0, np.cumsum(g)]
        self.cv = np.r_[0.0, np.cumsum(v)]
        self.cs = np.r_[0.0, np.cumsum(self.ren)]
        self.cq = np.r_[0.0, np.cumsum(self.ren ** 2)]

    def werte(self, von_ms, bis_ms, min_tr=MIN_TRADES):
        """(Güte, PF) je Variante. Güte = t-Wert der Trade-Renditen (Mittel / Streuung × √Anzahl): belohnt viele,
        gleichmäßige Gewinne statt zufälliger Ausreißer bei wenigen Trades. Nicht zählbar → Güte -1e9."""
        return _fenster(self.off, self.aus, self.cg, self.cv, self.cs, self.cq, von_ms, bis_ms, min_tr, MAX_PF)

    def pf(self, von_ms, bis_ms, min_tr=MIN_TRADES):
        return self.werte(von_ms, bis_ms, min_tr)[1]

    def bester(self, von_ms, bis_ms, min_tr=MIN_TRADES):
        sc, pf = self.werte(von_ms, bis_ms, min_tr)
        if not len(sc) or sc.max() <= -1e8:
            return None, -1, -1e9, sc
        k = int(sc.argmax())
        tf, j = self.namen[k]
        return tf, j, float(sc[k]), sc

    def trades(self, k):
        a, b = self.off[k], self.off[k + 1]
        return self.ein[a:b], self.aus[a:b], self.ren[a:b], self.mae[a:b]


@njit(cache=True)
def _fenster(off, aus, cg, cv, cs, cq, von, bis, min_tr, max_pf):
    m = len(off) - 1
    sc = np.full(m, -1e9)
    pf = np.full(m, -1.0)
    for k in range(m):
        a, b = off[k], off[k + 1]
        if b - a < min_tr:
            continue
        i0 = a + np.searchsorted(aus[a:b], von)
        i1 = a + np.searchsorted(aus[a:b], bis)
        n = i1 - i0
        if n < min_tr:
            continue
        g = cg[i1] - cg[i0]
        v = cv[i1] - cv[i0]
        x = g / v if v > 0 else (1e9 if g > 0 else 0.0)
        if x > max_pf:
            continue
        pf[k] = x
        mu = (cs[i1] - cs[i0]) / n
        var = (cq[i1] - cq[i0]) / n - mu * mu
        sc[k] = mu / np.sqrt(var) * np.sqrt(n) if var > 0 else 0.0
    return sc, pf


def je_tf_tabelle(I, von_ms, bis_ms):
    x = I.pf(von_ms, bis_ms)
    out = {}
    for (tf, j), val in zip(I.namen, x):
        out.setdefault(tf, []).append(val)
    return {k: np.array(v) for k, v in out.items()}


def walk_forward(I, cut_ms, ende_ms, dev_ms):
    schritt, fenster = 30 * 86_400_000, 4 * 365 * 86_400_000
    min_tr = max(10, int(MIN_TRADES * fenster / max(dev_ms, 1)))
    oos, wahl = [], []
    t = cut_ms
    while t < ende_ms:
        tf, j, x, arr = I.bester(t - fenster, t, min_tr)
        if j >= 0:
            k = int(arr.argmax())
            e, a, r, m = I.trades(k)
            for q in np.flatnonzero((e >= t) & (e < t + schritt)):
                oos.append((int(e[q]), int(a[q]), float(r[q]), float(m[q]), tf))
            wahl.append((t, tf, j, round(x, 3)))
        t += schritt
    return oos, wahl


def _wf_pf(oos):
    return _pf(np.array([x[2] for x in oos])) if oos else 0.0


# ------------------------------------------------------------------ Parallele Zufallsreihen
_G = {}


def _init(B, V, cut_i, cut_ms, ende_ms, dev_ms):
    _G.update(B=B, V=V, cut_i=cut_i, cut_ms=cut_ms, ende_ms=ende_ms, dev_ms=dev_ms)


def _perm_s2(seed):
    rng = np.random.default_rng(seed)
    B = {k: (v[:_G["cut_i"] + 1] if isinstance(v, np.ndarray) else v) for k, v in _G["B"].items()}
    P = permutieren(B, 0, rng)
    I = Index(alle_trades(P, _G["V"]))
    return I.bester(0, _G["cut_ms"])[2]


def _perm_s4(seed):
    rng = np.random.default_rng(seed)
    P = permutieren(_G["B"], _G["cut_i"], rng)
    I = Index(alle_trades(P, _G["V"]))
    oos, _ = walk_forward(I, _G["cut_ms"], _G["ende_ms"], _G["dev_ms"])
    return _wf_pf(oos)


# ------------------------------------------------------------------ Hebel
def hebel(oos):
    if not oos:
        return {}
    oos = sorted(oos)
    r = np.array([x[2] for x in oos])
    m = np.array([x[3] for x in oos])
    kelly = float(r.mean() / max((r ** 2).mean(), 1e-12))
    max_mae = float(m.max())
    sicher = 1.0 / (2.0 * (max_mae + 0.005))            # doppelter Puffer zur schlimmsten Gegenbewegung + Wartungsmarge
    stufen = {}
    for L in (1, 2, 3, 5, 10, 20):
        eq, top, dd, pleite = 1.0, 1.0, 0.0, False
        for ri, mi in zip(r, m):
            if L * (mi + 0.005) >= 1.0:                   # Liquidation vor dem Ausstieg
                pleite = True
                eq = 0.0
                break
            eq *= max(1e-9, 1 + L * ri)
            top = max(top, eq)
            dd = min(dd, eq / top - 1)
        stufen[str(L)] = {"ende": round(eq - 1, 4), "maxdd": round(dd, 4), "liquidiert": pleite}
    erlaubt = [int(L) for L, s in stufen.items() if s["maxdd"] > -0.30 and not s["liquidiert"]]
    empf = max(1, min(int(sicher), max(1, int(kelly / 2)), max(erlaubt) if erlaubt else 1))
    return {"trades": len(r), "schlimmste_gegenbewegung": round(max_mae, 4), "mae_95": round(float(np.quantile(m, 0.95)), 4),
            "kelly": round(kelly, 2), "halber_kelly": round(kelly / 2, 2), "max_hebel_ohne_liquidation": round(sicher, 1),
            "stufen": stufen, "empfehlung": empf}


# ------------------------------------------------------------------ Hauptablauf
def nachbarn(tup):
    out = []
    for i, k in enumerate(KEYS):
        for d in (-1, 1):
            x = tup[i] + d
            if 0 <= x < len(RAUM[k]):
                out.append(tup[:i] + (x,) + tup[i + 1:])
    return out


def kurz_check(coin, B_cut_ms):
    """15m und 3m nur Stufe 1 (300 Varianten): lohnt sich das überhaupt nach Kosten?"""
    import daten
    import krypto
    out = {}
    for tf, std_min in (("15m", 15), ("3m", 3)):
        try:
            sym = f"{coin}USDT"
            jetzt = pd.Timestamp.utcnow().tz_localize(None)
            teile = []
            for mth in pd.period_range(E.START, (jetzt - pd.offsets.MonthBegin(1)).strftime("%Y-%m"), freq="M"):
                df = krypto._bv_monat(f"{krypto.BV}/spot/monthly/klines/{sym}/{tf}/{sym}-{tf}-{mth}.zip", f"kl_{sym}_{tf}_{mth}.pkl")
                if df is not None and not df.empty:
                    teile.append(daten._kl(df))
            df = pd.concat(teile).sort_index()
            df = df[~df.index.duplicated()]
            t = df.index.values.astype("datetime64[ms]").astype(np.int64)
            df = df[t < B_cut_ms]
            o, h, l, c = (df[k].to_numpy(float) for k in "ohlc")
            v = np.nan_to_num(df["v"].to_numpy(float))
            f = np.zeros(len(c))
            bt = 24 * 60 // std_min
            ind = indikatoren(o, h, l, c, v, f, bt)
            rng = np.random.default_rng(11)
            pfs, n_tr = [], []
            for _ in range(300):
                tup = tuple(int(rng.integers(len(RAUM[k]))) for k in KEYS)
                _, _, r, _ = sim(o, h, l, c, v, f, *ind, *_args(_p(tup)))
                if len(r) >= MIN_TRADES:
                    pfs.append(_pf(r))
                    n_tr.append(len(r))
            pfs = np.array(pfs)
            out[tf] = {"varianten": len(pfs), "bester_pf": round(float(pfs[pfs <= MAX_PF].max()), 3) if (pfs <= MAX_PF).any() else None,
                       "anteil_pf_ueber_1": round(float((pfs > 1).mean()), 3) if len(pfs) else None,
                       "median_pf": round(float(np.median(pfs)), 3) if len(pfs) else None, "kerzen": len(c)}
            print(f"Vorab-Check {coin} {tf}: {out[tf]}", flush=True)
        except Exception as ex:
            out[tf] = {"fehler": f"{type(ex).__name__}: {str(ex)[:120]}"}
    return out


def laufen(coin):
    t0 = time.time()
    B = basis_1h(coin)
    n = len(B["c"])
    cut_ms = int(B["t"][0] + E.ENTWICKLUNG_JAHRE * 365 * 86_400_000)
    cut_i = int(np.searchsorted(B["t"], cut_ms))
    ende_ms = int(B["t"][-1])
    dev_ms = cut_ms - int(B["t"][0])
    V = varianten()
    print(f"{coin}: {n} Stunden-Kerzen, {sum(len(x) for x in V.values())} Varianten auf {len(TFS)} Zeitebenen", flush=True)
    T = alle_trades(B, V)
    I = Index(T)
    print(f"  Simulation echt: {time.time() - t0:.0f} s, {len(I.ren)} Trades insgesamt, Entwicklung bis {pd.Timestamp(cut_ms, unit='ms')}", flush=True)
    tab = je_tf_tabelle(I, 0, cut_ms)
    tf, j, x, _ = I.bester(0, cut_ms)
    pf_b = float(I.pf(0, cut_ms)[int(_.argmax())]) if j >= 0 else 0.0
    erg = {"coin": coin, "version": VERSION, "zeit": int(time.time() * 1000), "varianten": sum(len(v) for v in V.values()),
           "zeitebenen": list(TFS), "stufe": 0, "raum": RAUM, "entwicklung_bis": cut_ms,
           "je_tf": {k: {"bester": round(float(a.max()), 3) if len(a) else None, "anteil_pf_ueber_1": round(float((a[a >= 0] > 1).mean()), 3) if (a >= 0).any() else None,
                         "zaehlbar": int((a >= 0).sum())} for k, a in tab.items()}}
    if j < 0:
        erg["grund"] = "keine Variante mit genug Trades"
        return erg
    tup = V[tf][j]
    e, a_, r, m = T[tf][j]
    sel = a_ < cut_ms
    # Plateau: Ein-Schritt-Nachbarn der besten Variante
    std = TFS[tf]
    g = gruppen(B["t"], std)
    o, h, l, c, v, f, t0_, t1_ = bauen(B, g)
    ind = indikatoren(o, h, l, c, v, f, 24 // std if std <= 24 else 1)
    nb = []
    for nt in nachbarn(tup):
        ei, ai, rr, mm = sim(o, h, l, c, v, f, *ind, *_args(_p(nt)))
        s2 = t1_[ai] < cut_ms
        nb.append(_pf(rr[s2]) if s2.sum() >= MIN_TRADES else 0.0)
    plateau = float(np.mean(np.array(nb) > 1.0)) if nb else 0.0
    erg["s1"] = {"tf": tf, "param": _p(tup), "pf": round(pf_b, 3), "guete": round(x, 2), "trades": int(sel.sum()), "plateau": round(plateau, 3),
                 "rendite_summe": round(float(r[sel].sum()), 4), "ok": bool(pf_b >= S1_MIN_PF and plateau >= S1_MIN_PLATEAU)}
    print(f"  Stufe 1: {tf} PF {pf_b:.2f} Güte {x:.2f} Plateau {plateau:.0%} {_p(tup)}", flush=True)
    if coin == "BTC":
        erg["kurz"] = kurz_check(coin, cut_ms)
    if not erg["s1"]["ok"]:
        erg["grund"] = "bestes Ergebnis zu schwach" if pf_b < S1_MIN_PF else "nur eine Glücksspitze, kein Plateau"
        return erg
    erg["stufe"] = 1
    with Pool(E.PROZESSE, initializer=_init, initargs=(B, V, cut_i, cut_ms, ende_ms, dev_ms)) as pool:
        z2 = np.array(pool.map(_perm_s2, range(1000, 1000 + S2_PERM)))
    p2 = float(((z2 >= x).sum() + 1) / (len(z2) + 1))
    erg["s2"] = {"p": round(p2, 4), "echt_guete": round(x, 2), "zufall_median": round(float(np.median(z2)), 3), "zufall_95": round(float(np.quantile(z2, 0.95)), 3),
                 "zufall_max": round(float(z2.max()), 3), "ok": bool(p2 < S2_MAX_P)}
    print(f"  Stufe 2: p {p2:.3f} (Güte echt {x:.2f}, Zufall Median {np.median(z2):.2f}, 95 % {np.quantile(z2, 0.95):.2f}) {time.time() - t0:.0f} s", flush=True)
    if not erg["s2"]["ok"]:
        erg["grund"] = "die Suche findet im Zufall genauso viel"
        return erg
    erg["stufe"] = 2
    oos, wahl = walk_forward(I, cut_ms, ende_ms, dev_ms)
    pf3 = _wf_pf(oos)
    rr = np.array([q[2] for q in sorted(oos)])
    eq = np.cumprod(1 + rr) if len(rr) else np.array([1.0])
    erg["s3"] = {"pf": round(pf3, 3), "trades": len(oos), "rendite_1x": round(float(eq[-1] - 1), 4),
                 "maxdd_1x": round(float((eq / np.maximum.accumulate(eq) - 1).min()), 4), "tage": int((ende_ms - cut_ms) / 86_400_000),
                 "wahl": [{"ab": t, "tf": tf_, "param": _p(V[tf_][jj]), "pf": xx} for t, tf_, jj, xx in wahl][-24:],
                 "zeitebenen_gewaehlt": {k: sum(1 for w in wahl if w[1] == k) for k in TFS}, "ok": bool(pf3 >= S3_MIN_PF),
                 "kurve": [[int(q[1]), round(float(v_), 4)] for q, v_ in zip(sorted(oos), eq)][-400:]}
    erg["hebel"] = hebel(oos)
    print(f"  Stufe 3: PF {pf3:.2f}, {len(oos)} Trades, 1-fach {eq[-1] - 1:+.1%}", flush=True)
    if not erg["s3"]["ok"]:
        erg["grund"] = "Walk-Forward zu schwach"
        return erg
    erg["stufe"] = 3
    with Pool(E.PROZESSE, initializer=_init, initargs=(B, V, cut_i, cut_ms, ende_ms, dev_ms)) as pool:
        z4 = np.array(pool.map(_perm_s4, range(5000, 5000 + S4_PERM)))
    p4 = float(((z4 >= pf3).sum() + 1) / (len(z4) + 1))
    grenze = 0.01 if erg["s3"]["tage"] >= 730 else 0.05
    erg["s4"] = {"p": round(p4, 4), "grenze": grenze, "zufall_median": round(float(np.median(z4)), 3), "ok": bool(p4 < grenze)}
    print(f"  Stufe 4: p {p4:.3f} (Grenze {grenze}) {time.time() - t0:.0f} s", flush=True)
    if not erg["s4"]["ok"]:
        erg["grund"] = "Walk-Forward auch im Zufall so gut"
        return erg
    erg["stufe"] = 4
    erg["grund"] = "alle 4 Stufen bestanden"
    return erg


def main():
    coin = sys.argv[1]
    t0 = time.time()
    erg = laufen(coin)
    erg["dauer_s"] = int(time.time() - t0)
    os.makedirs(os.path.join(E.REPO_WURZEL, "speicher", "gross"), exist_ok=True)
    pfad = os.path.join(E.REPO_WURZEL, "speicher", "gross", f"{coin}.enc")
    import schutz
    alt = schutz.journal_laden(pfad, E.PASSWORT) if os.path.exists(pfad) else {}
    if erg.get("stufe") == 4 and (alt.get("stufe") or 0) < 4 and E.NTFY_THEMA:
        try:
            import requests
            requests.post(f"https://ntfy.sh/{E.NTFY_THEMA}", data=(f"Pivot-Ausbruch v10 auf {coin} hat alle 4 Stufen der Großsuche bestanden "
                          f"({erg['s1']['tf']}, Walk-Forward PF {erg['s3']['pf']:.2f}, empfohlener Hebel {erg['hebel'].get('empfehlung')}×). Nur Papier.").encode(),
                          headers={"Title": "Labor: Großsuche bestanden".encode("utf-8"), "Priority": "high"}, timeout=20)
        except Exception:
            pass
    schutz.journal_speichern(erg, pfad, E.PASSWORT)
    print("Ergebnis:", coin, "Stufe", erg.get("stufe"), erg.get("grund"), f"{erg['dauer_s']} s")


if __name__ == "__main__":
    main()
