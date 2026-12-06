# -*- coding: utf-8 -*-
"""
Pivot-Ausbruch nach Leons TradingView-Strategie "Breakout Body Close v8".

Level  – letztes Pivot-Hoch/-Tief: höchste/tiefste Kerze mit piv Kerzen links und rechts (erst piv Kerzen später bekannt,
         genau wie ta.pivothigh in Pine). Aktiv nur, wenn der Kurs bei Bekanntwerden noch auf der richtigen Seite lag.
Signal – die ganze Kerze (Eröffnung UND Schluss) liegt jenseits des Levels; mit bestaetigung=1 muss die nächste Kerze
         das wiederholen (sonst Fehlausbruch, Signal verworfen).
Filter – EMA 50 (Long nur darüber, Short nur darunter), ADX(14) > adx_min, Volumen > vmult × 20er-Schnitt,
         Handelszeit 7–21 Uhr UTC, 8 Kerzen Pause nach einem Verlust. Jeder Filter ist abschaltbar (0).
Ausstieg – modus 0 = Original: Stopp 1 %, Ziel 5 %, ab +1 % Stopp auf +0,1 %, ab +2 % Trailing 2 % vom Hoch.
           modus 1 = ATR: Stopp 1,5 × ATR, danach Trailing 3 × ATR vom höchsten Schluss, kein festes Ziel.
v9-Zusatz (Parameter k_stop, k_trail, squeeze): Stopp/Trailing in ATR frei wählbar; squeeze > 0 verlangt, dass die
Schwankung vor dem Ausbruch unter squeeze × ihrem 100er-Schnitt lag (Ausbruch aus einer ruhigen Phase).
Ausführung konservativ: Einstieg zum Schluss der Signalkerze; Stopp und Ziel in derselben Kerze → Stopp zählt;
nachgezogene Stopps gelten erst ab der nächsten Kerze; Kurslücken werden zum Eröffnungskurs abgerechnet.
"""
import numpy as np

try:
    from numba import njit
except Exception:
    def njit(*a, **k):
        def deko(f):
            return f
        return deko(a[0]) if a and callable(a[0]) else deko

from muster import _atr, _ema


@njit(cache=True)
def _adx(h, l, c, n):
    m = len(c)
    out = np.full(m, np.nan)
    tr_s = 0.0
    p_s = 0.0
    m_s = 0.0
    adx = 0.0
    zahl = 0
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
            zahl += 1
            if zahl <= n:
                adx += dx / n
                if zahl == n:
                    out[i] = adx
            else:
                adx = (adx * (n - 1) + dx) / n
                out[i] = adx
    return out


@njit(cache=True)
def _sma(x, n):
    out = np.full(len(x), np.nan)
    s = 0.0
    for i in range(len(x)):
        s += x[i]
        if i >= n:
            s -= x[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


@njit(cache=True)
def pivot_ausbruch(o, h, l, c, v, stunde, piv, bestaetigung, ema_an, adx_min, vmult, session, modus, seite, kosten,
                   k_stop=1.5, k_trail=3.0, squeeze=0.0, offen_lassen=0):
    """Liefert Arrays: Ausstiegs-Index, Rendite je Trade (nach Kosten), Richtung, Einstiegs-Index.
    offen_lassen=1: eine am Ende offene Position wird nicht geschlossen, sondern mit Ausstiegs-Index −1 gemeldet."""
    n = len(c)
    ema = _ema(c, 50)
    adx = _adx(h, l, c, 14)
    vma = _sma(v, 20)
    atr = _atr(h, l, c, 14)
    atr_lang = _sma(atr, 100)
    aus_i = np.empty(n, np.int64)
    ren = np.empty(n)
    rich = np.empty(n)
    ein_i = np.empty(n, np.int64)
    e_i = 0
    k = 0
    last_hi = np.nan
    last_lo = np.nan
    hi_ab = -1
    lo_ab = -1
    hi_aktiv = False
    lo_aktiv = False
    hi_wartet = False
    lo_wartet = False
    verlust_bar = -10 ** 9
    pos = 0
    ein = 0.0
    stop = 0.0
    ziel = 0.0
    bestes = 0.0
    start = max(2 * piv + 1, 60)
    for i in range(start, n):
        # ---- offene Position: Ausstieg in dieser Kerze prüfen (Stopp-Stand von der Vorkerze)
        if pos != 0:
            raus = False
            px = 0.0
            if pos == 1:
                if l[i] <= stop:
                    px = min(stop, o[i])
                    raus = True
                elif modus == 0 and h[i] >= ziel:
                    px = max(ziel, o[i])
                    raus = True
            else:
                if h[i] >= stop:
                    px = max(stop, o[i])
                    raus = True
                elif modus == 0 and l[i] <= ziel:
                    px = min(ziel, o[i])
                    raus = True
            if raus:
                r = pos * (px / ein - 1.0) - 2 * kosten
                aus_i[k] = i
                ren[k] = r
                rich[k] = pos
                ein_i[k] = e_i
                k += 1
                if r < 0:
                    verlust_bar = i
                pos = 0
            else:
                # Stopp für die nächste Kerze nachziehen
                if modus == 0:
                    if pos == 1:
                        bestes = max(bestes, h[i])
                        if bestes >= ein * 1.01:
                            stop = max(stop, ein * 1.001)
                        if bestes >= ein * 1.02:
                            stop = max(stop, bestes * 0.98)
                    else:
                        bestes = min(bestes, l[i])
                        if bestes <= ein * 0.99:
                            stop = min(stop, ein * 0.999)
                        if bestes <= ein * 0.98:
                            stop = min(stop, bestes * 1.02)
                else:
                    a = atr[i]
                    if not np.isnan(a):
                        if pos == 1:
                            bestes = max(bestes, c[i])
                            stop = max(stop, bestes - k_trail * a)
                        else:
                            bestes = min(bestes, c[i])
                            stop = min(stop, bestes + k_trail * a)
        # ---- Schritt 1: Ausbruch prüfen
        ueber = (not np.isnan(last_hi)) and i > hi_ab and o[i] > last_hi and c[i] > last_hi
        unter = (not np.isnan(last_lo)) and i > lo_ab and o[i] < last_lo and c[i] < last_lo
        long_roh = False
        short_roh = False
        if bestaetigung == 1:
            if ueber and hi_aktiv and not hi_wartet:
                hi_wartet = True
            elif hi_wartet and c[i] > last_hi and o[i] > last_hi:
                long_roh = True
                hi_wartet = False
            elif hi_wartet and c[i] < last_hi:
                hi_wartet = False
            if unter and lo_aktiv and not lo_wartet:
                lo_wartet = True
            elif lo_wartet and c[i] < last_lo and o[i] < last_lo:
                short_roh = True
                lo_wartet = False
            elif lo_wartet and c[i] > last_lo:
                lo_wartet = False
        else:
            long_roh = ueber and hi_aktiv
            short_roh = unter and lo_aktiv
        filt = True
        if adx_min > 0 and not (adx[i] > adx_min):
            filt = False
        if vmult > 0 and not (v[i] > vma[i] * vmult):
            filt = False
        if session == 1 and not (7 <= stunde[i] < 21):
            filt = False
        if i - verlust_bar < 8:
            filt = False
        if squeeze > 0 and not (atr[i - 1] < squeeze * atr_lang[i - 1]):
            filt = False
        lang = long_roh and filt and seite >= 0 and (ema_an == 0 or c[i] > ema[i])
        kurz = short_roh and filt and seite <= 0 and (ema_an == 0 or c[i] < ema[i])
        for d in (1, -1):
            if (d == 1 and lang) or (d == -1 and kurz):
                if d == 1:
                    hi_aktiv = False
                else:
                    lo_aktiv = False
                if pos == d:
                    continue
                if pos == -d:      # drehen: alte Position zum Schluss schließen
                    r = pos * (c[i] / ein - 1.0) - 2 * kosten
                    aus_i[k] = i
                    ren[k] = r
                    rich[k] = pos
                    ein_i[k] = e_i
                    k += 1
                    if r < 0:
                        verlust_bar = i
                pos = d
                e_i = i
                ein = c[i]
                bestes = c[i]
                if modus == 0:
                    stop = ein * (1 - 0.01 * d)
                    ziel = ein * (1 + 0.05 * d)
                else:
                    a = atr[i] if not np.isnan(atr[i]) else ein * 0.01
                    stop = ein - d * k_stop * a
                    ziel = 0.0
        # ---- Schritt 2: neue Pivots (Kerze i - piv ist jetzt bestätigt)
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
            hi_wartet = False
        if ist_tief:
            last_lo = l[j]
            lo_ab = i
            lo_aktiv = c[i] > l[j]
            lo_wartet = False
    if pos != 0:
        aus_i[k] = -1 if offen_lassen == 1 else n - 1
        ren[k] = pos * (c[n - 1] / ein - 1.0) - 2 * kosten
        rich[k] = pos
        ein_i[k] = e_i
        k += 1
    return aus_i[:k], ren[:k], rich[:k], ein_i[:k]
