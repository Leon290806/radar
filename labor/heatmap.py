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
