# -*- coding: utf-8 -*-
"""
Eigene Liquidations-Heatmap (Modell, ähnlich CoinGlass „Model 1“), nur aus öffentlichen Daten.

Idee: Steigt das Open Interest in einer Kerze, sind neue Positionen zum Schlusskurs entstanden. Halb Long, halb Short,
verteilt auf typische Hebel (10x/25x/50x/100x). Jede Position hat einen Liquidationspreis:
  Long  ≈ Einstieg · (1 − 1/Hebel + Wartungsmarge)   → liegt UNTER dem Kurs
  Short ≈ Einstieg · (1 + 1/Hebel − Wartungsmarge)   → liegt ÜBER dem Kurs
Diese Beträge landen in einem Preisraster (0,2 %-Stufen). Danach:
  - Fällt das Open Interest, werden alle Niveaus anteilig kleiner (Positionen geschlossen).
  - Mit der Zeit verblassen sie (Halbwertszeit), weil Trader Stopps setzen, nachschießen oder schließen.
  - Erreicht der Kurs ein Niveau (Hoch über Short-Liquidationen, Tief unter Long-Liquidationen), ist es „abgeräumt“ (Sweep).
Ergebnis je Kerze: Liquidationsvolumen über/unter dem Kurs in mehreren Abständen und das in der Kerze abgeräumte Volumen.
"""
import math

import numpy as np

import einstellungen as E

try:
    from numba import njit
except Exception:          # ohne numba läuft es auch, nur langsamer
    def njit(*a, **k):
        def deko(f):
            return f
        return deko if not (a and callable(a[0])) else a[0]

ABSTAENDE = (0.03, 0.06, 0.10)


@njit(cache=True)
def _rechnen(lo, lh, ll, lc, c, oi, b0, inv, nb, decay, hebel, gewicht, wart, k_bins):
    n = len(lc)
    HL = np.zeros(nb)       # Long-Liquidationen (unter dem Kurs)
    HS = np.zeros(nb)       # Short-Liquidationen (über dem Kurs)
    nk = len(k_bins)
    oben = np.zeros((nk, n))
    unten = np.zeros((nk, n))
    su = np.zeros(n)
    sd = np.zeros(n)
    for t in range(n):
        for i in range(nb):
            HL[i] *= decay
            HS[i] *= decay
        bh = int((lh[t] - b0) * inv)
        bl = int((ll[t] - b0) * inv)
        bh = min(max(bh, 0), nb - 1)
        bl = min(max(bl, 0), nb - 1)
        s = 0.0
        for i in range(bh + 1):
            s += HS[i]
            HS[i] = 0.0
        su[t] = s
        s = 0.0
        for i in range(bl, nb):
            s += HL[i]
            HL[i] = 0.0
        sd[t] = s
        if t > 0 and oi[t] == oi[t] and oi[t - 1] == oi[t - 1] and oi[t - 1] > 0:
            d = oi[t] - oi[t - 1]
            if d < 0:
                f = 1.0 + d / oi[t - 1]
                if f < 0:
                    f = 0.0
                for i in range(nb):
                    HL[i] *= f
                    HS[i] *= f
            else:
                for j in range(len(hebel)):
                    pl = c[t] * (1.0 - 1.0 / hebel[j] + wart)
                    ps = c[t] * (1.0 + 1.0 / hebel[j] - wart)
                    il = int((math.log(pl) - b0) * inv)
                    is_ = int((math.log(ps) - b0) * inv)
                    if 0 <= il < nb:
                        HL[il] += d * gewicht[j] / 2
                    if 0 <= is_ < nb:
                        HS[is_] += d * gewicht[j] / 2
        bc = int((lc[t] - b0) * inv)
        for m in range(nk):
            k = k_bins[m]
            a = 0.0
            for i in range(max(bc + 1, 0), min(bc + k + 1, nb)):
                a += HS[i]
            b = 0.0
            for i in range(max(bc - k, 0), min(bc, nb)):
                b += HL[i]
            oben[m, t] = a
            unten[m, t] = b
    return oben, unten, su, sd, HL, HS


def merkmale(D, halbwert_std):
    """Heatmap-Kennzahlen je Kerze, je Datenreihe und Halbwertszeit zwischengespeichert (Schlüssel mit _ → nicht in Permutationen)."""
    cache = D.setdefault("_hm", {})
    if halbwert_std in cache:
        return cache[halbwert_std]
    o, h, l, c = (np.asarray(D[k], float) for k in "ohlc")
    oi = np.asarray(D.get("oi", np.full(len(c), np.nan)), float)
    std_je_bar = 24 / D.get("bars_tag", 24)
    decay = 0.5 ** (std_je_bar / halbwert_std)
    lo, lh, ll, lc = np.log(o), np.log(h), np.log(l), np.log(c)
    b0 = float(np.nanmin(ll)) - math.log(3.0)
    inv = 1.0 / E.HM_BIN
    nb = int((float(np.nanmax(lh)) + math.log(3.0) - b0) * inv) + 2
    k_bins = np.array([int(round(math.log(1 + x) * inv)) for x in ABSTAENDE], dtype=np.int64)
    hebel = np.array([x[0] for x in E.HM_HEBEL], float)
    gewicht = np.array([x[1] for x in E.HM_HEBEL], float)
    oben, unten, su, sd, HL, HS = _rechnen(lo, lh, ll, lc, c, oi, b0, inv, nb, decay, hebel, gewicht, E.HM_WARTUNG, k_bins)
    F = {"oben": {x: oben[i] for i, x in enumerate(ABSTAENDE)}, "unten": {x: unten[i] for i, x in enumerate(ABSTAENDE)},
         "su": su, "sd": sd, "oi": oi, "_HL": HL, "_HS": HS, "_b0": b0, "_inv": inv}
    cache[halbwert_std] = F
    return F


def karte(D, halbwert_std, spanne=0.15, schritt=0.005):
    """Aktuelle Modell-Heatmap um den letzten Kurs (für die Anzeige): Stufen [abstand, long_usd, short_usd]."""
    F = merkmale(D, halbwert_std)
    HL, HS, b0, inv = F["_HL"], F["_HS"], F["_b0"], F["_inv"]
    preise = np.exp(b0 + (np.arange(len(HL)) + 0.5) / inv)
    p = float(D["c"][-1])
    out = []
    for a in np.arange(-spanne, spanne + 1e-9, schritt):
        m = (preise >= p * (1 + a - schritt / 2)) & (preise < p * (1 + a + schritt / 2))
        out.append([round(float(a), 4), round(float(HL[m].sum())), round(float(HS[m].sum()))])
    return {"kurs": p, "zeit": str(D["t"][-1])[:16], "oi": float(F["oi"][-1]) if np.isfinite(F["oi"][-1]) else None, "stufen": out}


@njit(cache=True)
def _cluster(lh, ll, lc, c, oi, b0, inv, nb, decay, hebel, gewicht, wart, K, kmin):
    """Je Kerze: größter Cluster (Stufe ± Nachbar) über dem Kurs (Short-Liq.) und unter dem Kurs (Long-Liq.) bis K Stufen Abstand."""
    n = len(lc)
    HL = np.zeros(nb)
    HS = np.zeros(nb)
    po = np.full(n, np.nan)
    vo = np.zeros(n)
    pu = np.full(n, np.nan)
    vu = np.zeros(n)
    for t in range(n):
        for i in range(nb):
            HL[i] *= decay
            HS[i] *= decay
        bh = min(max(int((lh[t] - b0) * inv), 0), nb - 1)
        bl = min(max(int((ll[t] - b0) * inv), 0), nb - 1)
        for i in range(bh + 1):
            HS[i] = 0.0
        for i in range(bl, nb):
            HL[i] = 0.0
        if t > 0 and oi[t] == oi[t] and oi[t - 1] == oi[t - 1] and oi[t - 1] > 0:
            d = oi[t] - oi[t - 1]
            if d < 0:
                f = max(0.0, 1.0 + d / oi[t - 1])
                for i in range(nb):
                    HL[i] *= f
                    HS[i] *= f
            else:
                for j in range(len(hebel)):
                    il = int((math.log(c[t] * (1.0 - 1.0 / hebel[j] + wart)) - b0) * inv)
                    is_ = int((math.log(c[t] * (1.0 + 1.0 / hebel[j] - wart)) - b0) * inv)
                    if 0 <= il < nb:
                        HL[il] += d * gewicht[j] / 2
                    if 0 <= is_ < nb:
                        HS[is_] += d * gewicht[j] / 2
        if not (oi[t] == oi[t]):
            continue
        bc = int((lc[t] - b0) * inv)
        best, bi = 0.0, -1
        for i in range(bc + kmin, min(bc + K + 1, nb - 1)):
            v = HS[i - 1] + HS[i] + HS[i + 1]
            if v > best:
                best, bi = v, i
        if bi > 0:
            po[t] = math.exp(b0 + (bi + 0.5) / inv)
            vo[t] = best
        best, bi = 0.0, -1
        for i in range(max(bc - K, 1), bc - kmin + 1):
            v = HL[i - 1] + HL[i] + HL[i + 1]
            if v > best:
                best, bi = v, i
        if bi > 0:
            pu[t] = math.exp(b0 + (bi + 0.5) / inv)
            vu[t] = best
    return po, vo, pu, vu


def cluster(D, halbwert_std, abstand):
    cache = D.setdefault("_hm_cl", {})
    key = (halbwert_std, abstand)
    if key in cache:
        return cache[key]
    o, h, l, c = (np.asarray(D[k], float) for k in "ohlc")
    oi = np.asarray(D.get("oi", np.full(len(c), np.nan)), float)
    decay = 0.5 ** ((24 / D.get("bars_tag", 24)) / halbwert_std)
    lh, ll, lc = np.log(h), np.log(l), np.log(c)
    b0 = float(np.nanmin(ll)) - math.log(3.0)
    inv = 1.0 / E.HM_BIN
    nb = int((float(np.nanmax(lh)) + math.log(3.0) - b0) * inv) + 2
    K = int(round(math.log(1 + abstand) * inv))
    hebel = np.array([x[0] for x in E.HM_HEBEL], float)
    gewicht = np.array([x[1] for x in E.HM_HEBEL], float)
    cache[key] = _cluster(lh, ll, lc, c, oi, b0, inv, nb, decay, hebel, gewicht, E.HM_WARTUNG, K, 2)
    return cache[key]


@njit(cache=True)
def _ziel_trades(h, l, c, po, vo, pu, vu, verh, max_bars, kosten):
    """Ein Trade zur Zeit: Einstieg zum Schluss Richtung größerer Cluster (mind. verh-mal so groß wie der Gegen-Cluster),
    Ziel = großer Cluster, Stopp = Gegen-Cluster. Trifft eine Kerze beides, zählt der Stopp."""
    n = len(c)
    aus_i = []
    ren = []
    t = 0
    while t < n - 1:
        if po[t] == po[t] and pu[t] == pu[t] and vo[t] > 0 and vu[t] > 0:
            r = vo[t] / vu[t]
            seite = 0
            if r >= verh:
                seite = 1
            elif 1.0 / r >= verh:
                seite = -1
            if seite != 0:
                ein = c[t]
                ziel = po[t] if seite == 1 else pu[t]
                stopp = pu[t] if seite == 1 else po[t]
                k = t + 1
                aus = -1.0
                while k < n and k <= t + max_bars:
                    hoch = h[k] >= (ziel if seite == 1 else stopp)
                    tief = l[k] <= (stopp if seite == 1 else ziel)
                    if seite == 1:
                        if tief:
                            aus = stopp
                            break
                        if hoch:
                            aus = ziel
                            break
                    else:
                        if hoch:
                            aus = stopp
                            break
                        if tief:
                            aus = ziel
                            break
                    k += 1
                if k >= n:
                    break
                if aus < 0:
                    aus = c[min(k, n - 1)]
                aus_i.append(min(k, n - 1))
                ren.append(seite * math.log(aus / ein) - 2 * kosten)
                t = min(k, n - 1)
                continue
        t += 1
    return aus_i, ren
