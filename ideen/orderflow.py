"""Orderflow-Test: die Ideen eines Orderbuch-Skalpers (Tempo, Absorption, Ausbruch) mechanisch geprüft.

Datenquelle: öffentliches Binance-Archiv (data.binance.vision), Futures-aggTrades – jeder Trade mit Preis, Menge,
Zeit (ms) und Seite (wer hat aggressiv gekauft/verkauft). Daraus werden 1-Sekunden-Balken gebaut:
Anzahl Trades (= "Tempo"), aggressiver Kauf- und Verkaufsumsatz, Hoch/Tief/Schluss.

Geprüfte Regeln (alle ohne Ermessen, damit ein Bot sie handeln könnte):
  A  Ausbruch mit Tempo: Kurs über dem 30-Min-Hoch, Trades der letzten 10 s ≥ 3× normal, Käufer klar aggressiver → mit.
  B  Langsamer Ausbruch = Fehlausbruch: Kurs über dem 30-Min-Hoch, aber Tempo ≤ normal → dagegen.
  C  Absorption: am 30-Min-Tief wird in 15 s mindestens 3× so viel aggressiv verkauft wie normal, der Kurs fällt
     aber nicht weiter → long (spiegelbildlich am Hoch).
  D  wie A, aber raus, sobald das Tempo wieder unter normal fällt ("Stau"), spätestens nach 10 Min.
Ergebnis je Regel in Basispunkten (1 bp = 0,01 %) nach 30 s, 2 Min., 10 Min. – brutto und nach Gebühren.
Der Test ist fortsetzbar: pro Lauf werden so viele Tage verarbeitet, wie in das Zeitbudget passen.
"""
import io
import time
import zipfile
from datetime import datetime, timedelta, timezone

import numpy as np
import requests

VERSION = 1
ARCHIV = "https://data.binance.vision/data/futures/um/daily/aggTrades/{s}/{s}-aggTrades-{d}.zip"
COINS = ["BTCUSDT", "ETHUSDT"]
TAGE = 16            # Stichprobe je Coin
ABSTAND = 15         # Tage zwischen zwei Stichproben-Tagen (≈ 8 Monate abgedeckt)
HOR = [30, 120, 600]
FENSTER = 1800       # 30 Minuten Rückblick für Spanne und "normales" Tempo
SPEED = 10           # Tempo-Fenster in Sekunden
ABS_FENSTER = 15
PAUSE = 300          # nach einem Signal 5 Min. kein neues derselben Regel/Richtung
TAKER_BPS = 10.0     # Binance-Futures: 2 × 0,05 % (Market rein und raus)
MAKER_BPS = 4.0      # 2 × 0,02 % (Limit rein und raus – optimistisch, ignoriert nicht gefüllte Orders)
REGELN = {
    "A": "Ausbruch mit hohem Tempo – mitgehen",
    "B": "Ausbruch mit niedrigem Tempo – dagegen (Fehlausbruch)",
    "C": "Absorption an der Spannen-Kante – Umkehr",
    "D": "Ausbruch mit Tempo, Ausstieg bei Stau",
}


def stichprobe(heute=None):
    heute = heute or datetime.now(timezone.utc).date()
    start = heute - timedelta(days=2)          # Archiv hängt etwa einen Tag hinterher
    return [(start - timedelta(days=ABSTAND * i)).isoformat() for i in range(TAGE)]


def laden(sym, tag):
    r = requests.get(ARCHIV.format(s=sym, d=tag), timeout=180)
    if r.status_code != 200:
        return None
    z = zipfile.ZipFile(io.BytesIO(r.content))
    roh = z.read(z.namelist()[0])
    import pandas as pd
    kopf = roh[:40].split(b",")[0].strip().isdigit()
    df = pd.read_csv(io.BytesIO(roh), header=None if kopf else 0, usecols=[1, 2, 5, 6])
    df.columns = ["p", "q", "t", "m"]
    m = df["m"]
    if m.dtype != bool:
        m = m.astype(str).str.lower().isin(["true", "1"])
    return df["p"].to_numpy(float), df["q"].to_numpy(float), df["t"].to_numpy(np.int64), m.to_numpy(bool)


def sekunden(p, q, t, m, tag):
    n = 86400
    t0 = int(datetime.fromisoformat(tag).replace(tzinfo=timezone.utc).timestamp())
    o = np.argsort(t, kind="stable")
    p, q, t, m = p[o], q[o], t[o], m[o]
    idx = np.clip(t // 1000 - t0, 0, n - 1)
    no = p * q
    cnt = np.bincount(idx, minlength=n).astype(float)
    sell = np.bincount(idx, weights=no * m, minlength=n)        # Käufer war Maker → Verkäufer aggressiv
    buy = np.bincount(idx, weights=no * ~m, minlength=n)
    letzte = np.searchsorted(idx, np.arange(n), side="right") - 1
    c = np.where(letzte >= 0, p[np.maximum(letzte, 0)], np.nan)
    if np.isnan(c[0]):
        c[0] = p[0]
    for i in range(1, n):          # vorwärts füllen (selten nötig, Schleife ist schnell genug)
        if np.isnan(c[i]):
            c[i] = c[i - 1]
    hi, lo = c.copy(), c.copy()
    voll = np.flatnonzero(cnt > 0)
    grenzen = np.searchsorted(idx, voll, side="left")
    hi[voll] = np.maximum.reduceat(p, grenzen)
    lo[voll] = np.minimum.reduceat(p, grenzen)
    return c, hi, lo, cnt, buy, sell


def _roll(x, w, fn):
    import pandas as pd
    s = pd.Series(x)
    return getattr(s.rolling(w, min_periods=w), fn)().to_numpy()


def _ausduennen(s):
    out, letzt = [], -10 ** 9
    for i in s:
        if i - letzt >= PAUSE:
            out.append(i)
            letzt = i
    return np.array(out, dtype=np.int64)


def signale(c, hi, lo, cnt, buy, sell):
    n = len(c)
    hi30 = np.r_[np.nan, _roll(hi, FENSTER, "max")[:-1]]
    lo30 = np.r_[np.nan, _roll(lo, FENSTER, "min")[:-1]]
    sp = _roll(cnt, SPEED, "sum")
    basis = np.r_[np.full(SPEED, np.nan), _roll(cnt, FENSTER, "sum")[:-SPEED]] / (FENSTER / SPEED)
    v = buy + sell
    v10, d10 = _roll(v, SPEED, "sum"), _roll(buy - sell, SPEED, "sum")
    vb15 = np.r_[np.full(ABS_FENSTER, np.nan), _roll(v, FENSTER, "sum")[:-ABS_FENSTER]] / (FENSTER / ABS_FENSTER)
    s15, b15, v15 = _roll(sell, ABS_FENSTER, "sum"), _roll(buy, ABS_FENSTER, "sum"), _roll(v, ABS_FENSTER, "sum")
    lo15, hi15 = _roll(lo, ABS_FENSTER, "min"), _roll(hi, ABS_FENSTER, "max")
    c_vor = np.r_[np.full(ABS_FENSTER, np.nan), c[:-ABS_FENSTER]]
    lo30_vor = np.r_[np.full(ABS_FENSTER, np.nan), lo30[:-ABS_FENSTER]]
    hi30_vor = np.r_[np.full(ABS_FENSTER, np.nan), hi30[:-ABS_FENSTER]]
    gueltig = np.zeros(n, bool)
    gueltig[FENSTER + 2 * ABS_FENSTER: n - max(HOR) - 1] = True
    with np.errstate(invalid="ignore", divide="ignore"):
        schnell = sp >= 3 * basis
        langsam = sp <= basis
        S = {
            ("A", 1): gueltig & (c > hi30) & schnell & (d10 >= 0.3 * v10),
            ("A", -1): gueltig & (c < lo30) & schnell & (-d10 >= 0.3 * v10),
            ("B", -1): gueltig & (c > hi30) & langsam,
            ("B", 1): gueltig & (c < lo30) & langsam,
            ("C", 1): gueltig & (lo15 <= lo30_vor) & (s15 >= 3 * vb15) & (s15 >= 0.65 * v15) & (c >= c_vor),
            ("C", -1): gueltig & (hi15 >= hi30_vor) & (b15 >= 3 * vb15) & (b15 >= 0.65 * v15) & (c <= c_vor),
        }
    S[("D", 1)], S[("D", -1)] = S[("A", 1)], S[("A", -1)]
    return {k: _ausduennen(np.flatnonzero(m)) for k, m in S.items()}, sp, basis


def tag_auswerten(c, hi, lo, cnt, buy, sell):
    sig, sp, basis = signale(c, hi, lo, cnt, buy, sell)
    st = {}
    for (regel, r), idx in sig.items():
        for i in idx:
            if regel == "D":
                j = i + 5
                while j < i + max(HOR) and not (sp[j] < basis[j]):
                    j += 1
                werte = {"stau": r * (c[j] / c[i] - 1) * 1e4}
            else:
                werte = {str(h): r * (c[i + h] / c[i] - 1) * 1e4 for h in HOR}
            for h, x in werte.items():
                if not np.isfinite(x):
                    continue
                a = st.setdefault(regel, {}).setdefault(h, [0, 0.0, 0.0, 0])
                a[0] += 1
                a[1] += float(x)
                a[2] += float(x) ** 2
                a[3] += int(x > 0)
    return st


def _summe(tage):
    G = {}
    for st in tage:
        for regel, H in st.items():
            for h, a in H.items():
                g = G.setdefault(regel, {}).setdefault(h, [0, 0.0, 0.0, 0])
                for k in range(4):
                    g[k] += a[k]
    out = {}
    for regel, H in G.items():
        for h, (n, s, s2, w) in H.items():
            if not n:
                continue
            m = s / n
            sd = max((s2 / n - m * m), 0) ** 0.5
            out.setdefault(regel, {})[h] = {"n": n, "brutto": round(m, 2), "netto_taker": round(m - TAKER_BPS, 2),
                                           "netto_maker": round(m - MAKER_BPS, 2), "treffer": round(w / n, 3),
                                           "t": round(m / sd * n ** 0.5, 2) if sd > 0 else None}
    return out


def zusammenfassen(O):
    alle, frueh, spaet = [], [], []
    for coin, T in O["tage"].items():
        tage = sorted(T)
        for i, d in enumerate(tage):
            if T[d] is None:
                continue
            alle.append(T[d])
            (frueh if i < len(tage) / 2 else spaet).append(T[d])
    O["zusammenfassung"] = {"alle": _summe(alle), "aelter": _summe(frueh), "neuer": _summe(spaet),
                            "je_coin": {coin: _summe([x for x in T.values() if x]) for coin, T in O["tage"].items()}}
    return O


def schritt(J, budget_s=20 * 60):
    """Verarbeitet so viele fehlende Stichproben-Tage wie ins Zeitbudget passen. Gibt True zurück, wenn fertig."""
    O = J.get("orderflow")
    if not O or O.get("version") != VERSION:
        O = J["orderflow"] = {"version": VERSION, "plan": stichprobe(), "tage": {c: {} for c in COINS},
                              "regeln": REGELN, "kosten": {"taker": TAKER_BPS, "maker": MAKER_BPS}, "fertig": False}
    t0 = time.time()
    for coin in COINS:
        for tag in O["plan"]:
            if tag in O["tage"][coin]:
                continue
            if time.time() - t0 > budget_s:
                zusammenfassen(O)
                return False
            t1 = time.time()
            try:
                d = laden(coin, tag)
                O["tage"][coin][tag] = tag_auswerten(*sekunden(*d, tag)) if d else None
                print(f"Orderflow {coin} {tag}: {'ok' if d else 'fehlt'} ({time.time() - t1:.0f} s, {len(d[0]) if d else 0} Trades)")
            except Exception as ex:
                print(f"Orderflow {coin} {tag}: {type(ex).__name__} {ex}"[:200])
                O["tage"][coin][tag] = None
    O["fertig"] = True
    O["stand"] = int(time.time() * 1000)
    zusammenfassen(O)
    return True
