# -*- coding: utf-8 -*-
"""
Pivot-Ausbruch v10 – Baukasten für die Verbesserungs-Suche (15.12.2026).

Kern exakt wie v9 (modus 1): Ausbruch mit ganzer Kerze über das letzte aktive Pivot-Hoch (unter das Pivot-Tief),
ADX-Filter, Anfangsstopp k_stop × ATR, Trailing k_trail × ATR vom besten Schluss, Pause nach Verlust.
Neu, jeweils abschaltbar (0 = aus):
  erlaubt_l / erlaubt_s – Einstieg nur, wo die Masken True sind (Trend-, Regime-, RSI-, Wochentag-, Funding-, Schwankungs-,
                          BTC- und Korrelationsfilter werden in Python gebaut und hier nur abgefragt)
  tp_r      – festes Gewinnziel bei tp_r × Anfangsrisiko
  be_r      – Stopp auf Einstand, sobald ein Schluss be_r × Anfangsrisiko im Plus liegt
  max_bars  – Zeitstopp: nach max_bars Kerzen zum Schluss raus
Ausführung wie v9: Einstieg zum Schluss, Stopp und Ziel in derselben Kerze → Stopp zählt, Lücken zum Eröffnungskurs.
"""
import numpy as np

try:
    from numba import njit
except Exception:
    def njit(*a, **k):
        def deko(f):
            return f
        return deko(a[0]) if a and callable(a[0]) else deko

from muster import _atr
from pivot import _adx


@njit(cache=True)
def pivot10(o, h, l, c, piv, adx_min, seite, kosten, k_stop, k_trail, erlaubt_l, erlaubt_s, tp_r, be_r, max_bars, pause, offen_lassen=0, pyr_n=0, pyr_r=1.0):
    n = len(c)
    adx = _adx(h, l, c, 14)
    atr = _atr(h, l, c, 14)
    aus_i = np.empty(4 * n, np.int64)
    ren = np.empty(4 * n)
    rich = np.empty(4 * n)
    ein_i = np.empty(4 * n, np.int64)
    zu_px = np.zeros(4)            # Nachkäufe im Gewinn (Pyramide): Einstiegskurse
    zu_i = np.zeros(4, np.int64)
    n_zu = 0
    e_i = 0
    k = 0
    last_hi = np.nan
    last_lo = np.nan
    hi_ab = -1
    lo_ab = -1
    hi_aktiv = False
    lo_aktiv = False
    verlust_bar = -10 ** 9
    pos = 0
    ein = 0.0
    stop = 0.0
    risiko = 0.0
    ziel = 0.0
    bestes = 0.0
    start = max(2 * piv + 1, 60)
    for i in range(start, n):
        if pos != 0:
            raus = False
            px = 0.0
            if pos == 1:
                if l[i] <= stop:
                    px = min(stop, o[i])
                    raus = True
                elif tp_r > 0 and h[i] >= ziel:
                    px = max(ziel, o[i])
                    raus = True
            else:
                if h[i] >= stop:
                    px = max(stop, o[i])
                    raus = True
                elif tp_r > 0 and l[i] <= ziel:
                    px = min(ziel, o[i])
                    raus = True
            if not raus and max_bars > 0 and i - e_i >= max_bars:
                px = c[i]
                raus = True
            if raus:
                r = pos * (px / ein - 1.0) - 2 * kosten
                aus_i[k] = i
                ren[k] = r
                rich[k] = pos
                ein_i[k] = e_i
                k += 1
                for z in range(n_zu):
                    aus_i[k] = i
                    ren[k] = pos * (px / zu_px[z] - 1.0) - 2 * kosten
                    rich[k] = pos
                    ein_i[k] = zu_i[z]
                    k += 1
                n_zu = 0
                if r < 0:
                    verlust_bar = i
                pos = 0
            else:
                a = atr[i]
                if not np.isnan(a):
                    if pos == 1:
                        bestes = max(bestes, c[i])
                        stop = max(stop, bestes - k_trail * a)
                        if be_r > 0 and c[i] >= ein + be_r * risiko:
                            stop = max(stop, ein)
                    else:
                        bestes = min(bestes, c[i])
                        stop = min(stop, bestes + k_trail * a)
                        if be_r > 0 and c[i] <= ein - be_r * risiko:
                            stop = min(stop, ein)
                if pyr_n > 0 and n_zu < pyr_n and pos * (c[i] - ein) >= (n_zu + 1) * pyr_r * risiko:
                    zu_px[n_zu] = c[i]
                    zu_i[n_zu] = i
                    n_zu += 1
        ueber = (not np.isnan(last_hi)) and i > hi_ab and o[i] > last_hi and c[i] > last_hi
        unter = (not np.isnan(last_lo)) and i > lo_ab and o[i] < last_lo and c[i] < last_lo
        filt = True
        if adx_min > 0 and not (adx[i] > adx_min):
            filt = False
        if i - verlust_bar < pause:
            filt = False
        lang = ueber and hi_aktiv and filt and seite >= 0 and erlaubt_l[i]
        kurz = unter and lo_aktiv and filt and seite <= 0 and erlaubt_s[i]
        for d in (1, -1):
            if (d == 1 and lang) or (d == -1 and kurz):
                if d == 1:
                    hi_aktiv = False
                else:
                    lo_aktiv = False
                if pos == d:
                    continue
                if pos == -d:
                    r = pos * (c[i] / ein - 1.0) - 2 * kosten
                    aus_i[k] = i
                    ren[k] = r
                    rich[k] = pos
                    ein_i[k] = e_i
                    k += 1
                    for z in range(n_zu):
                        aus_i[k] = i
                        ren[k] = pos * (c[i] / zu_px[z] - 1.0) - 2 * kosten
                        rich[k] = pos
                        ein_i[k] = zu_i[z]
                        k += 1
                    n_zu = 0
                    if r < 0:
                        verlust_bar = i
                pos = d
                e_i = i
                ein = c[i]
                bestes = c[i]
                a = atr[i] if not np.isnan(atr[i]) else ein * 0.01
                risiko = k_stop * a
                stop = ein - d * risiko
                ziel = ein + d * tp_r * risiko if tp_r > 0 else 0.0
        j = i - piv
        ist_hoch = True
        ist_tief = True
        for q in range(j - piv, j + piv + 1):
            if q == j:
                continue
            if (q < j and h[q] >= h[j]) or (q > j and h[q] > h[j]):
                ist_hoch = False
            if (q < j and l[q] <= l[j]) or (q > j and l[q] < l[j]):
                ist_tief = False
            if not ist_hoch and not ist_tief:
                break
        if ist_hoch:
            last_hi = h[j]
            hi_ab = i
            hi_aktiv = c[i] < h[j]
        if ist_tief:
            last_lo = l[j]
            lo_ab = i
            lo_aktiv = c[i] > l[j]
    if pos != 0:
        aus_i[k] = -1 if offen_lassen == 1 else n - 1
        ren[k] = pos * (c[n - 1] / ein - 1.0) - 2 * kosten
        rich[k] = pos
        ein_i[k] = e_i
        k += 1
        for z in range(n_zu):
            aus_i[k] = -1 if offen_lassen == 1 else n - 1
            ren[k] = pos * (c[n - 1] / zu_px[z] - 1.0) - 2 * kosten
            rich[k] = pos
            ein_i[k] = zu_i[z]
            k += 1
    return aus_i[:k], ren[:k], rich[:k], ein_i[:k]
