# -*- coding: utf-8 -*-
"""
Chartmuster: Bull- und Bear-Flagge.

Erkennung (nur vergangene Kerzen, kein Blick in die Zukunft):
  Mast   – starke Bewegung über p_len Kerzen: mindestens k_pole × ATR(14).
  Flagge – danach f_len Kerzen Seitwärts-/Gegenbewegung: Spanne höchstens 60 % des Masts,
           Rücksetzer höchstens 50 % des Masts.
  Ausbruch – Schlusskurs über dem Flaggen-Hoch (Bull) bzw. unter dem Flaggen-Tief (Bear).
Filter gegen Fehlausbrüche (einzeln zu- und abschaltbar, damit das Labor misst, was hilft):
  brk   – Schluss mindestens brk × ATR jenseits der Flaggenkante (nicht nur angetippt)
  vmult – Ausbruchs-Volumen mindestens vmult × Durchschnitt der Flagge
  trend – nur in Richtung des großen Trends (Kurs über/unter EMA 200)
Handel: Einstieg zum Ausbruchs-Schluss, Stopp an der anderen Flaggenkante, Ziel = Mastlänge (Messziel),
spätestens nach max_hold Kerzen raus. Stopp und Ziel in derselben Kerze → Stopp zählt.
"""
import numpy as np

try:
    from numba import njit
except Exception:
    def njit(*a, **k):
        def deko(f):
            return f
        return deko(a[0]) if a and callable(a[0]) else deko


@njit(cache=True)
def _atr(h, l, c, n):
    out = np.full(len(c), np.nan)
    tr = np.empty(len(c))
    tr[0] = h[0] - l[0]
    for i in range(1, len(c)):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    s = 0.0
    for i in range(len(c)):
        s += tr[i]
        if i >= n:
            s -= tr[i - n]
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
def flaggen(o, h, l, c, v, p_len, f_len, k_pole, brk, vmult, trend, seite, max_hold, kosten, modus=1):
    """seite: 1 = nur Bull, -1 = nur Bear, 0 = beide. modus 1 = Ausbruch in Musterrichtung handeln,
    modus -1 = gescheiterte Flagge: Ausbruch auf der falschen Seite in dessen Richtung handeln. Liefert Arrays: Ausstiegs-Index, Rendite, Richtung, Ergebnis-Art (1 Ziel, -1 Stopp, 0 Zeit)."""
    n = len(c)
    atr = _atr(h, l, c, 14)
    ema = _ema(c, 200)
    aus_i = np.empty(n, np.int64)
    ren = np.empty(n)
    rich = np.empty(n)
    art = np.empty(n)
    k = 0
    t = p_len + f_len + 220
    while t < n - 1:
        a = atr[t - f_len - 1]
        if np.isnan(a) or a <= 0:
            t += 1
            continue
        mast_ende = c[t - f_len - 1]
        mast = mast_ende - c[t - f_len - 1 - p_len]
        fh = -1e18
        fl = 1e18
        vs = 0.0
        for j in range(t - f_len, t):
            if h[j] > fh:
                fh = h[j]
            if l[j] < fl:
                fl = l[j]
            vs += v[j]
        vm = vs / f_len
        d = 0
        if mast >= k_pole * a and seite >= 0:                       # Bull-Flagge
            if fh - fl <= 0.6 * mast and fl >= mast_ende - 0.5 * mast and fh <= mast_ende + 0.25 * mast:
                if modus == 1 and c[t] > fh + brk * atr[t]:
                    d = 1
                elif modus == -1 and c[t] < fl - brk * atr[t]:
                    d = -1
        elif -mast >= k_pole * a and seite <= 0:                    # Bear-Flagge
            m = -mast
            if fh - fl <= 0.6 * m and fh <= mast_ende + 0.5 * m and fl >= mast_ende - 0.25 * m:
                if modus == 1 and c[t] < fl - brk * atr[t]:
                    d = -1
                elif modus == -1 and c[t] > fh + brk * atr[t]:
                    d = 1
        if d != 0 and not ((vmult <= 0 or v[t] >= vmult * vm) and (trend == 0 or (d == 1 and c[t] > ema[t]) or (d == -1 and c[t] < ema[t]))):
            d = 0
        if d == 0:
            t += 1
            continue
        ein = c[t]
        mm = abs(mast)
        stopp = fl if d == 1 else fh
        ziel = ein + d * mm
        ende = min(n - 1, t + max_hold)
        x = ende
        px = c[ende]
        ergebnis = 0
        for j in range(t + 1, ende + 1):
            if d == 1:
                if l[j] <= stopp:
                    x, px, ergebnis = j, min(stopp, o[j]), -1
                    break
                if h[j] >= ziel:
                    x, px, ergebnis = j, max(ziel, o[j]), 1
                    break
            else:
                if h[j] >= stopp:
                    x, px, ergebnis = j, max(stopp, o[j]), -1
                    break
                if l[j] <= ziel:
                    x, px, ergebnis = j, min(ziel, o[j]), 1
                    break
        aus_i[k] = x
        ren[k] = d * (px / ein - 1.0) - 2 * kosten
        rich[k] = d
        art[k] = ergebnis
        k += 1
        t = x + 1
    return aus_i[:k], ren[:k], rich[:k], art[:k]


def basis_statistik(D, p_len=12, f_len=8, k_pole=4.0):
    """Ohne Filter, ohne auf den Ausbruch zu warten: In welche Richtung verlässt der Kurs eine erkannte Flagge zuerst?
    Mast endet bei t-1, Flagge = Kerzen t … t+f_len-1, danach zählt der erste Schluss außerhalb der Flagge."""
    h, l, c = D["h"], D["l"], D["c"]
    atr = _atr(h, l, c, 14)
    erg = {"bull": [0, 0], "bear": [0, 0]}     # [in erwarteter Richtung, dagegen]
    n = len(c)
    t = p_len + 20
    while t + f_len + 1 < n:
        a = atr[t - 1]
        if np.isnan(a) or a <= 0:
            t += 1
            continue
        mast_ende = c[t - 1]
        mast = mast_ende - c[t - 1 - p_len]
        fh, fl = h[t:t + f_len].max(), l[t:t + f_len].min()
        typ = None
        if mast >= k_pole * a and fh - fl <= 0.6 * mast and fl >= mast_ende - 0.5 * mast and fh <= mast_ende + 0.25 * mast:
            typ = "bull"
        elif -mast >= k_pole * a:
            m = -mast
            if fh - fl <= 0.6 * m and fh <= mast_ende + 0.5 * m and fl >= mast_ende - 0.25 * m:
                typ = "bear"
        if not typ:
            t += 1
            continue
        for j in range(t + f_len, min(n, t + f_len + 200)):
            if c[j] > fh:
                erg[typ][0 if typ == "bull" else 1] += 1
                break
            if c[j] < fl:
                erg[typ][1 if typ == "bull" else 0] += 1
                break
        t += f_len + 1
    return {k: {"n": a + b, "erwartet": round(a / (a + b), 3) if a + b else None} for k, (a, b) in erg.items()}
