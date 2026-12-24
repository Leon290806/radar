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
Ideen-Fabrik Runde 06.12.2026 (vorab festgelegt, Raster danach nicht mehr ändern):
  verh_rueck    Verhältnis zu BTC (BTC selbst: ETH) weicht stark vom Durchschnitt ab (z-Wert) → auf Rückkehr setzen.
  eth_vorlauf   ETH läuft vor: wie „vorlauf“, aber ETH als Vorläufer der kleineren Alts (BTC und ETH selbst: kein Handel).
  vorlauf_korb  BTC-Vorlauf als Portfolio: dieselbe Einstellung auf allen Alts zugleich (Korb-Test; BTC selbst flach).
  monatswechsel Monatswechsel-Effekt: nur in den letzten `vor` und ersten `nach` Tagen des Monats long.
  wochenende    Wochenend-Bewegung (Fr-Schluss bis So-Schluss) stark → ab Montag 0 Uhr UTC h Stunden dagegen bzw. mit.
Ideen-Fabrik Runde 09.12.2026 (vorab festgelegt, Raster danach nicht mehr ändern):
  cb_praemie       Coinbase-Prämie (Coinbase BTC-USD vs. Binance BTCUSDT) ungewöhnlich hoch/tief → mit oder gegen die US-Nachfrage.
  basis_extrem     Abstand Future zu Spot extrem → Rückkehr (überhitzt → short, Abschlag → long).
  stable_filter    Long nur, wenn das Stablecoin-Angebot wächst (frisches Geld im Markt), wahlweise nur über dem 50-Tage-Schnitt.
  funding_wechsel  Funding kippt von stark positiv auf negativ → long (Euphorie vorbei, Shorts drängen rein); ls auch umgekehrt.
  poc_rueck        Volumen-Profil: Kurs weit weg vom meistgehandelten Preis (Point of Control) → Rückkehr dorthin.
Ideen-Fabrik Runde 12.12.2026 (vorab festgelegt):
  verfall_freitag  Monatlicher Options-Verfall (letzter Freitag, 08:00 UTC, Deribit): vorher gegen die 3-Tage-Bewegung (Pinning),
                   oder nachher mit dem Ausbruch; wahlweise nur Quartals-Verfall.
  quartal          Quartalsanfang (neue Zuteilungen) bzw. Quartalsende (Bilanz-Kosmetik): nur dann long.
  markt_ruhe       Ganzer Markt ruhig (Median ATR14/ATR100 der Haupt-Coins unter q) und der Coin bricht über sein n-Kerzen-Hoch → long.
  nasdaq_bruch     Krypto entkoppelt sich vom Nasdaq (Korrelation über n Tage unter c) und hinkt 5 Tage hinterher → Aufholen.
Ideen-Fabrik Runde 15.12.2026 (vorab festgelegt):
  wochenend_luecke  „CME-Lücke“: Kurs am Sonntag 23 Uhr UTC liegt k % weg vom Freitag-21-Uhr-Kurs → h Stunden Richtung Freitagskurs.
  rotation          Jeden Montag 0 Uhr UTC: long, wenn der Coin unter allen Coins bei der n-Tage-Rendite auf Rang ≤ k liegt
                    (art mom) bzw. auf den letzten k Rängen (art rev, Rückkehr der Verlierer). Korb-Test.
  (pivot_v9_vol in strategien.py: v9 mit Positionsgröße nach Schwankung)
  ath_ausbruch      Ideen-Fabrik 18.12.: Schluss über dem Hoch der letzten n Tage (n = 365 ≈ Allzeit-/Jahreshoch) → long,
                    raus beim Schluss unter dem Tief der letzten m Tage.
  halving           Ideen-Fabrik 18.12.: BTC-Halving-Zyklus als Zeitfenster – long von (Halving + versatz) für dauer Monate,
                    wahlweise nur über dem 200-Tage-Schnitt des eigenen Coins.
  rest_rueck        Ideen-Fabrik 21.12.: Bewegung des Coins, die NICHT durch BTC erklärt ist (Rest nach Beta), über k Tage
                    ungewöhnlich stark → h Kerzen dagegen.
  oi_ausbruch       Ideen-Fabrik 21.12.: Open Interest in 24 h stark gestiegen, Kurs bricht aus der 24-h-Spanne aus → mit.
  sitzung           Ideen-Fabrik 21.12.: Tageszeit-Effekt – nur in einem festen UTC-Zeitfenster long (Asien/Europa/USA).
  dominanz          Ideen-Fabrik 24.12.: BTC-Dominanz-Wechsel – Verhältnis Alt-Index/BTC über seinem n-Tage-Schnitt
                    (Alts laufen besser) → Alts long, BTC flach; darunter → BTC long, Alts flach (art trend; art gegen umgekehrt).
  martingale        Leons Idee 15.12.: Nachkauf-Leiter. Nach einem Rücksetzer k_ein % unter das 20-Tage-Hoch 1 Einheit kaufen,
                    bei jedem weiteren Minus von schritt % (vom letzten Kauf) die doppelte Menge nachkaufen, höchstens max_stufen
                    Stufen. Alles verkaufen bei +tp % über dem Durchschnittspreis. Fällt der Kurs nach der letzten Stufe nochmal
                    um schritt %: Stopp, alles raus. Rendite je Zyklus bezogen auf das GANZE dafür reservierte Geld (2^max−1 Einheiten).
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
def vorlauf(D, p, ref=None):
    ref = D.get("ref_c") if ref is None else ref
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


# ------------------------------------------------------------------ Ideen-Fabrik 06.12.2026
def verh_rueck(D, p):
    ref, c = D.get("ref_c"), D["c"]
    if ref is None:
        return np.zeros(len(c))
    with np.errstate(invalid="ignore", divide="ignore"):
        lr = pd.Series(np.log(c / ref))
    m, sd = lr.rolling(p["n"], min_periods=p["n"]).mean(), lr.rolling(p["n"], min_periods=p["n"]).std()
    z = ((lr - m) / sd).to_numpy()
    with np.errstate(invalid="ignore"):
        sig = np.where(z < -p["k"], 1.0, np.where((z > p["k"]) & (p["modus"] == "ls"), -1.0, 0.0))
    return _halten_n(np.nan_to_num(sig), p["h"])


def eth_vorlauf(D, p):
    ref = D.get("eth_c")
    if ref is None:
        return np.zeros(len(D["c"]))
    return vorlauf(D, p, ref)


def vorlauf_korb(D, p):
    if D.get("ref_name") != "BTC":
        return np.zeros(len(D["c"]))
    return vorlauf(D, p)


def monatswechsel(D, p):
    t = pd.DatetimeIndex(D["t"])
    tag, laenge = t.day.to_numpy(), t.days_in_month.to_numpy()
    return np.where((tag > laenge - p["vor"]) | (tag <= p["nach"]), 1.0, 0.0)


def wochenende(D, p):
    t = pd.DatetimeIndex(D["t"])
    c = D["c"]
    bt = D["bars_tag"]
    lr = np.r_[0.0, np.diff(np.log(c))]
    tag_sd = pd.Series(lr).rolling(30 * bt, min_periods=10 * bt).std().to_numpy() * np.sqrt(bt)
    letzte = (t.dayofweek == 6) & (t.hour == 24 - 24 // bt)          # letzte Kerze am Sonntag (schließt Mo 0 Uhr)
    sig = np.zeros(len(c))
    for i in np.where(letzte)[0]:
        if i < 2 * bt or not np.isfinite(tag_sd[i]) or tag_sd[i] <= 0:
            continue
        z = np.log(c[i] / c[i - 2 * bt]) / (tag_sd[i] * np.sqrt(2))
        if abs(z) > p["k"]:
            sig[i] = -np.sign(z) if p["art"] == "gegen" else np.sign(z)
    return _halten_n(sig, p["h"])


# ------------------------------------------------------------------ Ideen-Fabrik 09.12.2026
def _z(x, n):
    s = pd.Series(x)
    m, sd = s.rolling(n, min_periods=n).mean(), s.rolling(n, min_periods=n).std()
    return ((s - m) / sd).to_numpy()


def cb_praemie(D, p):
    x = D.get("cb_praemie")
    if x is None:
        return np.zeros(len(D["c"]))
    z = _z(x, p["n"])
    with np.errstate(invalid="ignore"):
        sig = np.where(z > p["k"], 1.0, np.where(z < -p["k"], -1.0, 0.0))
    if p["art"] == "gegen":
        sig = -sig
    return _halten_n(np.nan_to_num(sig), p["h"])


def basis_extrem(D, p):
    x = D.get("basis")
    if x is None:
        return np.zeros(len(D["c"]))
    z = _z(x, p["n"])
    with np.errstate(invalid="ignore"):
        sig = np.where(z < -p["k"], 1.0, np.where((z > p["k"]) & (p["modus"] == "ls"), -1.0, 0.0))
    return _halten_n(np.nan_to_num(sig), p["h"])


def stable_filter(D, p):
    x = D.get("stable")
    if x is None:
        return np.zeros(len(D["c"]))
    bt = D["bars_tag"]
    s = pd.Series(x)
    with np.errstate(invalid="ignore", divide="ignore"):
        wachs = (s / s.shift(p["n"] * bt) - 1).to_numpy()
    pos = np.where(wachs > p["g"], 1.0, 0.0)
    if p["trend"]:
        sma = pd.Series(D["c"]).rolling(50 * bt, min_periods=50 * bt).mean().to_numpy()
        pos = np.where(D["c"] > sma, pos, 0.0)
    return np.nan_to_num(pos)


def funding_wechsel(D, p):
    f = pd.Series(np.nan_to_num(D["f"]))
    summe = f.rolling(p["n"], min_periods=p["n"]).sum()
    hoch = summe.rolling(180, min_periods=60).quantile(p["q"]).to_numpy()
    tief = summe.rolling(180, min_periods=60).quantile(1 - p["q"]).to_numpy()
    s = summe.to_numpy()
    vor = np.r_[np.nan, s[:-1]]
    vor_max = pd.Series(vor).rolling(p["n"], min_periods=1).max().to_numpy()
    vor_min = pd.Series(vor).rolling(p["n"], min_periods=1).min().to_numpy()
    with np.errstate(invalid="ignore"):
        lang = (vor_max >= hoch) & (s < 0) & (vor >= 0)
        kurz = (vor_min <= tief) & (s > 0) & (vor <= 0) & (p["modus"] == "ls")
    sig = np.where(lang, 1.0, np.where(kurz, -1.0, 0.0))
    return _halten_n(sig, p["h"])


@njit(cache=True)
def _poc_sig(h, l, c, v, atr, n, k, ls):
    m = len(c)
    sig = np.zeros(m)
    gew = np.zeros(24)
    for i in range(n, m):
        a = atr[i]
        if not (a > 0):
            continue
        lo, hi = l[i - n + 1], h[i - n + 1]
        for j in range(i - n + 1, i + 1):
            if l[j] < lo:
                lo = l[j]
            if h[j] > hi:
                hi = h[j]
        if hi <= lo:
            continue
        for b in range(24):
            gew[b] = 0.0
        for j in range(i - n + 1, i + 1):
            b = int((c[j] - lo) / (hi - lo) * 24)
            if b > 23:
                b = 23
            if b < 0:
                b = 0
            gew[b] += v[j]
        bb = 0
        for b in range(24):
            if gew[b] > gew[bb]:
                bb = b
        poc = lo + (bb + 0.5) * (hi - lo) / 24
        d = (c[i] - poc) / a
        if d < -k:
            sig[i] = 1.0
        elif d > k and ls:
            sig[i] = -1.0
    return sig


def poc_rueck(D, p):
    atr = _atr_n(D["h"], D["l"], D["c"], 14)
    sig = _poc_sig(np.asarray(D["h"], float), np.asarray(D["l"], float), np.asarray(D["c"], float), np.nan_to_num(np.asarray(D["v"], float)),
                   atr, int(p["n"]), float(p["k"]), p["modus"] == "ls")
    return _halten_n(sig, p["h"])


# ------------------------------------------------------------------ Ideen-Fabrik 12.12.2026
def _verfall_zeiten(t):
    """Letzter Freitag jedes Monats, 08:00 UTC."""
    monate = pd.period_range(t.min().to_period("M"), t.max().to_period("M"), freq="M")
    out = []
    for m in monate:
        letzter = m.end_time.normalize()
        while letzter.dayofweek != 4:
            letzter -= pd.Timedelta(days=1)
        out.append(letzter + pd.Timedelta(hours=8))
    return pd.DatetimeIndex(out)


def verfall_freitag(D, p):
    t = pd.DatetimeIndex(D["t"])
    c = D["c"]
    bt = D["bars_tag"]
    dt_h = 24 // bt
    pos = np.zeros(len(c))
    for v in _verfall_zeiten(t):
        if p["nur_quartal"] and v.month not in (3, 6, 9, 12):
            continue
        if p["art"] == "gegen_vor":
            a = np.searchsorted(t.values, (v - pd.Timedelta(hours=p["h"])).to_datetime64())      # Signal-Kerze
            e = np.searchsorted(t.values, (v - pd.Timedelta(hours=dt_h)).to_datetime64())          # letzte Kerze vor dem Verfall
            if a < 3 * bt or a >= len(c):
                continue
            rich = -np.sign(c[a] / c[a - 3 * bt] - 1)
            pos[a:min(e + 1, len(c))] = rich
        else:
            a = np.searchsorted(t.values, v.to_datetime64())
            if a < 3 * bt or a >= len(c):
                continue
            rich = np.sign(c[a] / c[a - 1 * bt] - 1)          # Richtung der Bewegung in den 24 h bis zum Verfall
            pos[a:min(a + max(1, p["h"] // dt_h), len(c))] = rich
    return pos


def quartal(D, p):
    t = pd.DatetimeIndex(D["t"])
    tag_q = (t - t.to_period("Q").start_time).days.to_numpy()
    rest_q = (t.to_period("Q").end_time - t).days.to_numpy()
    if p["art"] == "anfang":
        return np.where(tag_q < p["n"], 1.0, 0.0)
    return np.where(rest_q < p["n"], 1.0, 0.0)


def markt_ruhe(D, p):
    r = D.get("markt_ruhe")
    if r is None:
        return np.zeros(len(D["c"]))
    c, h = D["c"], D["h"]
    hoch = pd.Series(h).shift(1).rolling(p["n"], min_periods=p["n"]).max().to_numpy()
    tief = pd.Series(D["l"]).shift(1).rolling(p["n"], min_periods=p["n"]).min().to_numpy()
    ruhig = pd.Series(r).shift(1).to_numpy() < p["q"]
    with np.errstate(invalid="ignore"):
        sig = np.where(ruhig & (c > hoch), 1.0, np.where(ruhig & (c < tief) & (p["modus"] == "ls"), -1.0, 0.0))
    return _halten_n(sig, p["h"])


def nasdaq_bruch(D, p):
    q = D.get("qqq")
    if q is None:
        return np.zeros(len(D["c"]))
    bt = D["bars_tag"]
    t = pd.DatetimeIndex(D["t"])
    tag = pd.DataFrame({"c": D["c"], "q": q}, index=t).resample("1D").last().dropna()
    rc, rq = np.log(tag["c"]).diff(), np.log(tag["q"]).diff()
    korr = rc.rolling(p["n"], min_periods=p["n"]).corr(rq)
    d5 = np.log(tag["c"]).diff(5) - np.log(tag["q"]).diff(5)
    sig_t = pd.Series(np.where((korr < p["c"]) & (d5 < -0.05), 1.0, np.where((korr < p["c"]) & (d5 > 0.05) & (p["modus"] == "ls"), -1.0, 0.0)), index=tag.index)
    sig_t.index = sig_t.index + pd.Timedelta(days=1)           # Tageswert erst am Folgetag handeln
    sig = sig_t.reindex(t, method="ffill").fillna(0.0).to_numpy()
    erste = np.r_[sig[:1], np.where(np.diff(t.normalize().values.astype("datetime64[D]").astype(np.int64)) != 0, sig[1:], 0.0)]
    return _halten_n(erste, p["h"])


# ------------------------------------------------------------------ Ideen-Fabrik 15.12.2026
def wochenend_luecke(D, p):
    t = pd.DatetimeIndex(D["t"])
    c = D["c"]
    fr = np.where((t.dayofweek == 4) & (t.hour == 20))[0]          # Kerze 20–21 Uhr: Schluss = Freitag 21 Uhr (CME-Schluss)
    pos = np.zeros(len(c))
    for i in fr:
        j = i + 50                                                   # Sonntag 22–23 Uhr Kerze (Schluss 23 Uhr, CME-Öffnung)
        if j >= len(c) or not (t[j].dayofweek == 6 and t[j].hour == 22):
            continue
        abw = c[j] / c[i] - 1
        if abw <= -p["k"] / 100:
            rich = 1.0
        elif abw >= p["k"] / 100 and p["modus"] == "ls":
            rich = -1.0
        else:
            continue
        pos[j:min(j + p["h"], len(c))] = rich
    return pos


def rotation(D, p):
    rg = D.get(f"rang_{p['n']}")
    if rg is None:
        return np.zeros(len(D["c"]))
    t = pd.DatetimeIndex(D["t"])
    anz = np.nanmax(rg) if np.isfinite(rg).any() else 0
    mon = (t.dayofweek == 0) & (t.hour == 0)
    sig = np.full(len(rg), np.nan)
    with np.errstate(invalid="ignore"):
        drin = (rg <= p["k"]) if p["art"] == "mom" else (rg > anz - p["k"])
    sig[mon] = np.where(drin[mon], 1.0, 0.0)
    return pd.Series(sig).ffill().fillna(0.0).to_numpy()


@njit(cache=True)
def _martingale(c, hoch20, k_ein, schritt, tp, max_stufen, kosten):
    m = len(c)
    aus_l = [0]
    ren_l = [0.0]
    aus_l.pop()
    ren_l.pop()
    budget = 2.0 ** max_stufen - 1.0
    i = 0
    while i < m:
        if not (hoch20[i] > 0) or c[i] > hoch20[i] * (1 - k_ein):
            i += 1
            continue
        menge, wert, stufe, letzter = 1.0, c[i], 1, c[i]      # Einheiten (Geld), Summe Stück*Preis über Geld
        stueck = 1.0 / c[i]
        einsatz = 1.0
        j = i + 1
        ende = -1
        erg = 0.0
        while j < m:
            schnitt = einsatz / stueck
            if c[j] >= schnitt * (1 + tp):
                erg = stueck * c[j] - einsatz
                ende = j
                break
            if c[j] <= letzter * (1 - schritt):
                if stufe < max_stufen:
                    menge *= 2.0
                    einsatz += menge
                    stueck += menge / c[j]
                    stufe += 1
                    letzter = c[j]
                else:
                    erg = stueck * c[j] - einsatz
                    ende = j
                    break
            j += 1
        if ende < 0:
            break
        erg -= 2 * kosten * einsatz
        aus_l.append(ende)
        ren_l.append(erg / budget)
        i = ende + 1
    return aus_l, ren_l


def martingale(D, p):
    import einstellungen as E
    c = np.asarray(D["c"], float)
    bt = D["bars_tag"]
    hoch20 = pd.Series(D["h"]).rolling(20 * bt, min_periods=20 * bt).max().to_numpy()
    a, r = _martingale(c, np.nan_to_num(hoch20), p["k_ein"] / 100, p["schritt"] / 100, p["tp"] / 100, int(p["max_stufen"]), E.KOSTEN)
    return list(zip(a, r))


@njit(cache=True)
def _ath(h, l, c, n, m):
    k = len(c)
    pos = np.zeros(k)
    drin = False
    for i in range(n, k):
        hoch = h[i - n]
        for j in range(i - n, i):
            if h[j] > hoch:
                hoch = h[j]
        tief = l[i - m]
        for j in range(i - m, i):
            if l[j] < tief:
                tief = l[j]
        if not drin and c[i] > hoch:
            drin = True
        elif drin and c[i] < tief:
            drin = False
        pos[i] = 1.0 if drin else 0.0
    return pos


def ath_ausbruch(D, p):
    bt = D["bars_tag"]
    return _ath(np.asarray(D["h"], float), np.asarray(D["l"], float), np.asarray(D["c"], float), int(p["n"] * bt), int(p["m"] * bt))


HALVINGS = ["2016-07-09", "2020-05-11", "2024-04-20", "2028-04-15"]


def halving(D, p):
    t = pd.DatetimeIndex(D["t"])
    pos = np.zeros(len(t))
    for hv in HALVINGS:
        a = pd.Timestamp(hv) + pd.DateOffset(months=p["versatz"])
        b = a + pd.DateOffset(months=p["dauer"])
        pos[(t >= a) & (t < b)] = 1.0
    if p["trend"]:
        bt = D["bars_tag"]
        sma = pd.Series(D["c"]).rolling(200 * bt, min_periods=100 * bt).mean().to_numpy()
        with np.errstate(invalid="ignore"):
            pos = np.where(D["c"] > sma, pos, 0.0)
    return np.nan_to_num(pos)


# ------------------------------------------------------------------ Ideen-Fabrik 21.12.2026
def rest_rueck(D, p):
    ref = D.get("ref_c")
    if ref is None:
        return np.zeros(len(D["c"]))
    bt = D["bars_tag"]
    lc, lb = pd.Series(np.log(D["c"])).diff(), pd.Series(np.log(ref)).diff()
    beta = lc.rolling(60 * bt, min_periods=20 * bt).cov(lb) / lb.rolling(60 * bt, min_periods=20 * bt).var()
    rest = (lc - beta * lb).rolling(p["k"] * bt).sum()
    sd = rest.rolling(120 * bt, min_periods=40 * bt).std()
    z = (rest / sd).to_numpy()
    with np.errstate(invalid="ignore"):
        sig = np.where(z < -p["z"], 1.0, np.where((z > p["z"]) & (p["modus"] == "ls"), -1.0, 0.0))
    return _halten_n(np.nan_to_num(sig), p["h"])


def oi_ausbruch(D, p):
    oi = D.get("oi")
    if oi is None:
        return np.zeros(len(D["c"]))
    bt = D["bars_tag"]
    o = pd.Series(oi).ffill()
    anstieg = (o / o.shift(bt) - 1).to_numpy()
    hoch = pd.Series(D["h"]).shift(1).rolling(bt).max().to_numpy()
    tief = pd.Series(D["l"]).shift(1).rolling(bt).min().to_numpy()
    c = D["c"]
    with np.errstate(invalid="ignore"):
        voll = anstieg > p["oi"]
        sig = np.where(voll & (c > hoch), 1.0, np.where(voll & (c < tief) & (p["modus"] == "ls"), -1.0, 0.0))
    return _halten_n(np.nan_to_num(sig), p["h"])


def sitzung(D, p):
    st = pd.DatetimeIndex(D["t"]).hour.to_numpy()
    a, b = {"asien": (0, 8), "europa": (7, 15), "usa": (13, 21), "nacht_usa": (20, 24)}[p["fenster"]]
    pos = np.where((st >= a) & (st < b), 1.0, 0.0)
    if p["wochentage"]:
        pos = np.where(pd.DatetimeIndex(D["t"]).dayofweek.to_numpy() < 5, pos, 0.0)
    return pos


def dominanz(D, p):
    v = D.get("alt_btc")
    if v is None:
        return np.zeros(len(D["c"]))
    bt = D["bars_tag"]
    s = pd.Series(v)
    ueber = (s > s.rolling(p["n"] * bt, min_periods=p["n"] * bt).mean()).to_numpy()
    ist_btc = D.get("ref_name") == "ETH"            # BTC bekommt ETH als Referenz → so erkennbar
    alt_lauf = ueber if p["art"] == "trend" else ~ueber
    pos = np.where(alt_lauf, 0.0 if ist_btc else 1.0, 1.0 if ist_btc else 0.0)
    pos[~np.isfinite(v)] = 0.0
    return pos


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


IDEEN2.update({
    "verh_rueck": {"name": "Verhältnis zu BTC: Rückkehr zum Schnitt", "fn": verh_rueck, "tf": "4h", "gegenprobe": True,
                   "regel": "z-Wert des Verhältnisses Coin/BTC (BTC selbst: /ETH) über n Kerzen. Unter −k → h Kerzen long (Coin hat zu stark verloren); im Modus ls über +k short.",
                   "verlierer": "Panische Rotation: wer einen Coin relativ zu BTC zu billig abgibt, weil er gerade schlechter läuft.",
                   "grid": {"n": [30, 90], "k": [2.0, 3.0], "h": [6, 18], "modus": ["long", "ls"]}},
    "eth_vorlauf": {"name": "ETH läuft vor (Nachzügler-Effekt bei Alts)", "fn": eth_vorlauf, "tf": "1h", "gegenprobe": True,
                    "regel": "ETH bewegt sich in k Stunden ungewöhnlich stark (z-Wert), der Alt hat höchstens halb so viel mitgemacht → h Stunden in ETH-Richtung. BTC und ETH selbst: kein Handel.",
                    "verlierer": "Langsame Teilnehmer in kleineren Coins, die ETH-Bewegungen erst verzögert nachvollziehen.",
                    "grid": {"k": [1, 3], "z": [2.0, 2.5], "h": [3, 6], "modus": ["long", "ls"]}},
    "vorlauf_korb": {"name": "BTC-Vorlauf als Portfolio über alle Alts", "fn": vorlauf_korb, "tf": "1h", "gegenprobe": True, "korb": True,
                     "regel": "Wie „BTC läuft vor“, aber eine Einstellung zugleich auf allen Alts (Korb, gleich gewichtet). BTC selbst handelt nicht.",
                     "verlierer": "Wie beim BTC-Vorlauf: Nachzügler in Alts.",
                     "grid": {"k": [1, 3, 6], "z": [1.5, 2.5], "h": [3, 6, 12], "modus": ["long", "ls"]}},
    "monatswechsel": {"name": "Monatswechsel-Effekt", "fn": monatswechsel, "tf": "4h", "gegenprobe": True,
                      "regel": "Nur in den letzten `vor` Tagen eines Monats und den ersten `nach` Tagen des neuen Monats long, sonst flach.",
                      "verlierer": "Keiner direkt – Zuflüsse um den Monatswechsel (Sparpläne, Gehälter, Fonds-Umschichtungen) drücken Kurse dann nach oben.",
                      "grid": {"vor": [1, 2, 3], "nach": [1, 3, 5]}},
    "wochenende": {"name": "Montag nach starker Wochenend-Bewegung", "fn": wochenende, "tf": "1h", "gegenprobe": True,
                   "regel": "Bewegung Freitag- bis Sonntag-Schluss (UTC) größer als k Tages-Schwankungen → ab Montag 0 Uhr h Stunden dagegen (art gegen) bzw. mit (art mit).",
                   "verlierer": "Wochenend-Händler in dünnen Märkten, deren Bewegung am Montag von Profis korrigiert – oder fortgesetzt – wird.",
                   "grid": {"k": [1.0, 2.0], "art": ["gegen", "mit"], "h": [12, 24, 48]}},
})


IDEEN2.update({
    "cb_praemie": {"name": "Coinbase-Prämie (US-Nachfrage)", "fn": cb_praemie, "tf": "1h", "gegenprobe": True, "extra": "coinbase",
                   "regel": "Abstand Coinbase BTC-USD zu Binance BTCUSDT als z-Wert über n Stunden. Über +k: h Stunden long (art mit) bzw. short (art gegen); unter −k umgekehrt. Gilt als Marktsignal für alle Coins.",
                   "verlierer": "Wer gegen große US-Käufer (ETFs, Fonds über Coinbase) handelt – oder bei „gegen“: wer der US-Euphorie hinterherläuft.",
                   "grid": {"n": [72, 168], "k": [1.5, 2.5], "h": [6, 24], "art": ["mit", "gegen"]}},
    "basis_extrem": {"name": "Basis Future/Spot extrem", "fn": basis_extrem, "tf": "4h", "gegenprobe": True, "extra": "basis",
                     "regel": "log(Future/Spot) als z-Wert über n Kerzen. Unter −k (Future mit Abschlag, Panik): h Kerzen long; im Modus ls über +k (Future überhitzt): short.",
                     "verlierer": "Gehebelte Futures-Händler, die in Panik oder Gier den Future weit vom Spot wegdrücken.",
                     "grid": {"n": [42, 180], "k": [2.0, 3.0], "h": [6, 18], "modus": ["long", "ls"]}},
    "stable_filter": {"name": "Stablecoin-Angebot wächst → long", "fn": stable_filter, "tf": "4h", "gegenprobe": True, "extra": "stable",
                      "regel": "Long, solange das gesamte Stablecoin-Angebot über n Tage um mehr als g gewachsen ist (Tageswert erst am Folgetag genutzt); trend 1: zusätzlich nur über dem 50-Tage-Schnitt.",
                      "verlierer": "Keiner direkt – frisches Geld in Stablecoins sucht Anlage und hebt die Kurse.",
                      "grid": {"n": [7, 30], "g": [0.0, 0.01], "trend": [0, 1]}},
    "funding_wechsel": {"name": "Funding kippt", "fn": funding_wechsel, "tf": "4h", "gegenprobe": True,
                        "regel": "Funding-Summe über n Kerzen war in den letzten n Kerzen im oberen q-Quantil (180 Kerzen) und kippt jetzt unter null → h Kerzen long; ls: auch umgekehrt short.",
                        "verlierer": "Späte Shorts, die nach einer Euphorie einsteigen und dann ausgequetscht werden.",
                        "grid": {"n": [6, 18], "q": [0.8, 0.9], "h": [6, 18], "modus": ["long", "ls"]}},
    "poc_rueck": {"name": "Volumen-Profil: zurück zum Point of Control", "fn": poc_rueck, "tf": "4h", "gegenprobe": True,
                  "regel": "Meistgehandelter Preis der letzten n Kerzen (24 Stufen, Volumen nach Schlusskurs). Kurs mehr als k ATR darunter → h Kerzen long; ls: darüber → short.",
                  "verlierer": "Wer Ausreißer weg vom fairen Wert jagt, der dort zurückgekauft bzw. verkauft wird.",
                  "grid": {"n": [60, 180], "k": [2.0, 3.0], "h": [6, 12], "modus": ["long", "ls"]}},
})


IDEEN2.update({
    "verfall_freitag": {"name": "Options-Verfall am letzten Freitag", "fn": verfall_freitag, "tf": "1h", "gegenprobe": True,
                        "regel": "gegen_vor: h Stunden vor dem Monatsverfall (letzter Freitag 08:00 UTC) gegen die 3-Tage-Bewegung bis zum Verfall (Pinning). mit_nach: ab Verfall h Stunden in Richtung der letzten 24 h. nur_quartal: nur März/Juni/Sep/Dez.",
                        "verlierer": "Options-Händler, deren Absicherungs-Käufe/-Verkäufe den Kurs vor dem Verfall zum großen Strike ziehen und danach wegfallen.",
                        "grid": {"art": ["gegen_vor", "mit_nach"], "h": [12, 24], "nur_quartal": [0, 1]}},
    "quartal": {"name": "Quartalsanfang / Quartalsende", "fn": quartal, "tf": "4h", "gegenprobe": True,
                "regel": "art anfang: nur in den ersten n Tagen eines Quartals long; art ende: nur in den letzten n Tagen.",
                "verlierer": "Keiner direkt – Geldflüsse um Quartalswechsel (neue Zuteilungen, Bilanz-Kosmetik).",
                "grid": {"n": [3, 7, 14], "art": ["anfang", "ende"]}},
    "markt_ruhe": {"name": "Ganzer Markt ruhig, dann Ausbruch", "fn": markt_ruhe, "tf": "4h", "gegenprobe": True, "extra": "markt",
                   "regel": "Median von ATR14/ATR100 über die 9 Haupt-Coins (Vorkerze) unter q und der Coin schließt über seinem n-Kerzen-Hoch → h Kerzen long; ls: unter dem Tief → short.",
                   "verlierer": "Wer nach langer Ruhe auf weitere Seitwärtsphase setzt (Optionen verkauft, enge Stopps) und vom Ausbruch überrollt wird.",
                   "grid": {"q": [0.6, 0.8], "n": [20, 50], "h": [12, 36], "modus": ["long", "ls"]}},
    "nasdaq_bruch": {"name": "Krypto hinkt dem Nasdaq hinterher", "fn": nasdaq_bruch, "tf": "4h", "gegenprobe": True, "extra": "nasdaq",
                     "regel": "Tageskorrelation Coin/QQQ über n Tage unter c und der Coin liegt 5 Tage mehr als 5 % hinter dem Nasdaq → am Folgetag h Kerzen long; ls: liegt er 5 % vorn → short.",
                     "verlierer": "Wer Krypto nach schwachen Tagen abstößt, obwohl Aktien steigen – das Geld kommt mit Verzögerung nach.",
                     "grid": {"n": [20, 60], "c": [0.0, 0.3], "h": [6, 18], "modus": ["long", "ls"]}},
})


IDEEN2.update({
    "wochenend_luecke": {"name": "Wochenend-Lücke („CME-Gap“) schließt sich", "fn": wochenend_luecke, "tf": "1h", "gegenprobe": True,
                         "regel": "Schluss Sonntag 23 Uhr UTC liegt mindestens k % unter dem Schluss Freitag 21 Uhr → h Stunden long (Lücke schließt sich); ls: auch k % darüber → short.",
                         "verlierer": "Wochenend-Händler in dünnen Märkten; Institutionelle gleichen die Lücke zur CME-Öffnung aus.",
                         "grid": {"k": [1, 2, 3], "h": [24, 72], "modus": ["long", "ls"]}},
    "rotation": {"name": "Wochen-Rotation in die stärksten (oder schwächsten) Coins", "fn": rotation, "tf": "4h", "gegenprobe": True, "korb": True, "extra": "rang",
                 "regel": "Jeden Montag 0 Uhr UTC: Rendite der letzten n Tage aller 15 Coins vergleichen. art mom: long, wenn der Coin auf Rang 1…k liegt; art rev: long, wenn er auf den letzten k Rängen liegt. Gehalten bis zum nächsten Montag.",
                 "verlierer": "mom: wer zu früh aus Gewinnern aussteigt; rev: wer Verlierer panisch verkauft.",
                 "grid": {"n": [7, 14, 28], "k": [1, 3], "art": ["mom", "rev"]}},
})


IDEEN2.update({
    "ath_ausbruch": {"name": "Ausbruch über das Jahreshoch", "fn": ath_ausbruch, "tf": "4h", "gegenprobe": True, "korb": True,
                     "regel": "Schluss über dem Hoch der letzten n Tage → long; raus, wenn ein Schluss unter dem Tief der letzten m Tage liegt.",
                     "verlierer": "Wer am Hoch Gewinne mitnimmt oder short geht und vom neuen Trend überrollt wird.",
                     "grid": {"n": [90, 365], "m": [20, 50]}},
    "halving": {"name": "BTC-Halving-Zyklus als Zeitfenster", "fn": halving, "tf": "4h", "gegenprobe": True,
                "regel": "Long nur von (Halving + versatz Monate) für dauer Monate; trend 1: zusätzlich nur über dem eigenen 200-Tage-Schnitt.",
                "verlierer": "Keiner direkt – das Angebot an neuen BTC halbiert sich, Zyklen der Vergangenheit stiegen danach.",
                "grid": {"versatz": [0, 6], "dauer": [12, 18], "trend": [0, 1]}},
    "rest_rueck": {"name": "Eigenbewegung ohne BTC kehrt zurück", "fn": rest_rueck, "tf": "4h", "gegenprobe": True,
                   "regel": "Rendite des Coins minus Beta × BTC-Rendite über k Tage, als z-Wert (120 Tage). Unter −z → h Kerzen long; ls: über +z → short.",
                   "verlierer": "Wer einen Coin wegen einer Einzelnachricht übertrieben verkauft oder jagt.",
                   "grid": {"k": [1, 3], "z": [2.0, 3.0], "h": [6, 18], "modus": ["long", "ls"]}},
    "oi_ausbruch": {"name": "Open Interest baut sich auf, dann Ausbruch", "fn": oi_ausbruch, "tf": "1h", "oi": True,
                    "regel": "Open Interest in 24 h um mehr als oi gestiegen und der Kurs schließt über (unter) der 24-h-Spanne → h Stunden mit.",
                    "verlierer": "Die frisch aufgebauten gehebelten Positionen auf der falschen Seite, die beim Ausbruch liquidiert werden.",
                    "grid": {"oi": [0.05, 0.10], "h": [6, 24], "modus": ["long", "ls"]}},
    "sitzung": {"name": "Tageszeit-Effekt (Handelssitzungen)", "fn": sitzung, "tf": "1h", "gegenprobe": True,
                "regel": "Nur im UTC-Fenster long: asien 0–8, europa 7–15, usa 13–21, nacht_usa 20–24; wochentage 1: nur Mo–Fr.",
                "verlierer": "Keiner direkt – Kapitalflüsse einzelner Regionen zu festen Uhrzeiten.",
                "grid": {"fenster": ["asien", "europa", "usa", "nacht_usa"], "wochentage": [0, 1]}},
    "dominanz": {"name": "BTC-Dominanz-Wechsel (Alts oder BTC)", "fn": dominanz, "tf": "4h", "korb": True, "extra": "dominanz",
                 "regel": "Alt-Index (8 Alts gleich gewichtet) geteilt durch BTC; über seinem n-Tage-Schnitt: Alts long, BTC flach; darunter: BTC long, Alts flach (art gegen: umgekehrt).",
                 "verlierer": "Wer zu spät zwischen BTC und Alts umschichtet.",
                 "grid": {"n": [20, 50, 100], "art": ["trend", "gegen"]}},
    "martingale": {"name": "Martingale-Nachkauf-Leiter (Leons Idee)", "fn": martingale, "art": "trades", "tf": "4h", "gegenprobe": True, "korb": True,
                   "regel": "Rücksetzer von k_ein % unter das 20-Tage-Hoch → 1 Einheit kaufen; je weitere −schritt % doppelte Menge nachkaufen (höchstens max_stufen Stufen); Verkauf bei +tp % über dem Durchschnittspreis; nach der letzten Stufe noch −schritt % → Stopp. Rendite bezogen auf das ganze reservierte Geld.",
                   "verlierer": "Wer im Rücksetzer verkauft – solange der Markt zurückkommt. Kommt er nicht zurück, verliert die Leiter auf einen Schlag viel.",
                   "grid": {"k_ein": [5, 10], "schritt": [3, 6], "tp": [2, 4], "max_stufen": [4, 6]}},
})


# ================================================================== Bootcamp-Setups (Tag 2–6), als Trades mit Stopp/Ziel in R
@njit(cache=True)
def _rsi(c, n):
    m = len(c)
    out = np.full(m, np.nan)
    au = 0.0
    ab = 0.0
    for i in range(1, m):
        d = c[i] - c[i - 1]
        up = d if d > 0 else 0.0
        dn = -d if d < 0 else 0.0
        if i <= n:
            au += up / n
            ab += dn / n
        else:
            au = (au * (n - 1) + up) / n
            ab = (ab * (n - 1) + dn) / n
        if i >= n:
            out[i] = 100.0 if ab == 0 else 100 - 100 / (1 + au / ab)
    return out


@njit(cache=True)
def _ema_n(c, n):
    out = np.full(len(c), np.nan)
    a = 2.0 / (n + 1)
    e = c[0]
    for i in range(len(c)):
        e = a * c[i] + (1 - a) * e
        if i >= n:
            out[i] = e
    return out


@njit(cache=True)
def _atr_n(h, l, c, n):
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
def _handel(o, h, l, c, sig_i, sig_d, sig_stop, tp_r, max_bars, kosten):
    """Signale (Index, Richtung, Stopp) → Trades; ein Trade gleichzeitig. Einstieg zum Schluss der Signalkerze,
    Ziel tp_r × Risiko, Stopp zuerst, nach max_bars Kerzen zum Schluss raus."""
    n = len(c)
    aus = np.empty(len(sig_i), np.int64)
    ren = np.empty(len(sig_i))
    k = 0
    frei_ab = 0
    for s in range(len(sig_i)):
        i = sig_i[s]
        if i < frei_ab or i >= n - 1:
            continue
        d = sig_d[s]
        ein = c[i]
        st = sig_stop[s]
        risiko = (ein - st) * d
        if risiko <= 0 or risiko > 0.2 * ein:
            continue
        ziel = ein + d * tp_r * risiko
        j = i + 1
        px = c[min(n - 1, i + max_bars)]
        ende = min(n - 1, i + max_bars)
        while j <= min(n - 1, i + max_bars):
            if (d == 1 and l[j] <= st) or (d == -1 and h[j] >= st):
                px = min(st, o[j]) if d == 1 else max(st, o[j])
                ende = j
                break
            if (d == 1 and h[j] >= ziel) or (d == -1 and l[j] <= ziel):
                px = max(ziel, o[j]) if d == 1 else min(ziel, o[j])
                ende = j
                break
            j += 1
        aus[k] = ende
        ren[k] = d * (px / ein - 1.0) - 2 * kosten
        k += 1
        frei_ab = ende + 1
    return aus[:k], ren[:k]


@njit(cache=True)
def _ifvg(o, h, l, c, k_imp, max_warten, seite):
    """Inverse Fair Value Gap: Impulskerze (Körper ≥ k_imp × ATR) hinterlässt eine Lücke zwischen Docht davor und Docht
    danach. Schließt der Kurs später auf der anderen Seite der Lücke (Inversion), wird sie zur Zone: rote Impulskerze →
    Kaufzone, grüne → Verkaufszone. Einstieg, wenn der Kurs in die Zone zurückkommt, Stopp hinter der Zone."""
    n = len(c)
    atr = _atr_n(h, l, c, 14)
    si = np.empty(n, np.int64)
    sd = np.empty(n)
    ss = np.empty(n)
    k = 0
    z_lo = np.nan
    z_hi = np.nan
    z_d = 0
    z_inv = False
    z_bis = 0
    for i in range(16, n):
        # neue Lücke aus Kerze i-1 (Impuls), Docht i-2 und i
        b = c[i - 1] - o[i - 1]
        if not np.isnan(atr[i - 1]) and abs(b) >= k_imp * atr[i - 1]:
            if b < 0 and h[i] < l[i - 2]:          # rote Impulskerze: Lücke zwischen h[i] und l[i-2]
                z_lo, z_hi, z_d, z_inv, z_bis = h[i], l[i - 2], 1, False, i + max_warten
            elif b > 0 and l[i] > h[i - 2]:        # grüne Impulskerze: Lücke zwischen h[i-2] und l[i]
                z_lo, z_hi, z_d, z_inv, z_bis = h[i - 2], l[i], -1, False, i + max_warten
            continue
        if z_d == 0 or i > z_bis:
            z_d = 0
            continue
        if not z_inv:
            if (z_d == 1 and c[i] > z_hi) or (z_d == -1 and c[i] < z_lo):
                z_inv = True
            continue
        if z_d == 1 and l[i] <= z_hi and c[i] > z_lo and seite >= 0:
            si[k] = i
            sd[k] = 1
            ss[k] = z_lo - 0.1 * (z_hi - z_lo)
            k += 1
            z_d = 0
        elif z_d == -1 and h[i] >= z_lo and c[i] < z_hi and seite <= 0:
            si[k] = i
            sd[k] = -1
            ss[k] = z_hi + 0.1 * (z_hi - z_lo)
            k += 1
            z_d = 0
    return si[:k], sd[:k], ss[:k]


@njit(cache=True)
def _rsi_div(h, l, c, L, art, trend):
    """RSI-Divergenz an bestätigten Pivots (L Kerzen links/rechts). art 0 = regulär (Umkehr), 1 = versteckt (Fortsetzung).
    trend 1: versteckte nur mit EMA 200 in Trendrichtung, reguläre nur gegen eine überdehnte Bewegung (Abstand zur EMA 50 > 2 ATR)."""
    n = len(c)
    r = _rsi(c, 14)
    e200 = _ema_n(c, 200)
    e50 = _ema_n(c, 50)
    atr = _atr_n(h, l, c, 14)
    si = np.empty(n, np.int64)
    sd = np.empty(n)
    ss = np.empty(n)
    k = 0
    tl1 = -1
    tl2 = -1
    th1 = -1
    th2 = -1
    for i in range(2 * L + 210, n):
        j = i - L
        tief = True
        hoch = True
        for q in range(j - L, j + L + 1):
            if q == j:
                continue
            if l[q] < l[j] or (q < j and l[q] == l[j]):
                tief = False
            if h[q] > h[j] or (q < j and h[q] == h[j]):
                hoch = False
        if tief:
            tl2, tl1 = tl1, j
            if tl2 >= 0 and j - tl2 <= 60 and not np.isnan(r[tl2]):
                ok = False
                if art == 0 and l[j] < l[tl2] and r[j] > r[tl2]:
                    ok = trend == 0 or (e50[i] - c[i]) > 2 * atr[i]
                elif art == 1 and l[j] > l[tl2] and r[j] < r[tl2]:
                    ok = trend == 0 or c[i] > e200[i]
                if ok:
                    si[k] = i
                    sd[k] = 1
                    ss[k] = l[j] - 0.2 * atr[i]
                    k += 1
        if hoch:
            th2, th1 = th1, j
            if th2 >= 0 and j - th2 <= 60 and not np.isnan(r[th2]):
                ok = False
                if art == 0 and h[j] > h[th2] and r[j] < r[th2]:
                    ok = trend == 0 or (c[i] - e50[i]) > 2 * atr[i]
                elif art == 1 and h[j] < h[th2] and r[j] > r[th2]:
                    ok = trend == 0 or c[i] < e200[i]
                if ok:
                    si[k] = i
                    sd[k] = -1
                    ss[k] = h[j] + 0.2 * atr[i]
                    k += 1
    return si[:k], sd[:k], ss[:k]


@njit(cache=True)
def _ema21(o, h, l, c, modus, eng):
    """EMA21-Bounce (modus 0): EMAs 21 > 50 > 200 gestaffelt, Docht berührt die EMA21, Schluss bleibt darüber (kein
    „Piano Close“), Kerze nicht größer als 1,5 ATR → Long, Stopp unter dem Docht. Short gespiegelt.
    Failed Bounce (modus 1): nach so einer Berührung schließt die nächste Kerze durch die EMA21 → in Bruchrichtung.
    eng 1: nicht handeln, wenn die drei EMAs eng zusammenliegen (Konsolidierung, Abstand 21↔200 < 1 ATR)."""
    n = len(c)
    e21 = _ema_n(c, 21)
    e50 = _ema_n(c, 50)
    e200 = _ema_n(c, 200)
    atr = _atr_n(h, l, c, 14)
    si = np.empty(n, np.int64)
    sd = np.empty(n)
    ss = np.empty(n)
    k = 0
    for i in range(210, n):
        a = atr[i]
        if np.isnan(a) or np.isnan(e200[i]):
            continue
        if eng == 1 and abs(e21[i] - e200[i]) < a:
            continue
        auf = e21[i] > e50[i] > e200[i]
        ab = e21[i] < e50[i] < e200[i]
        if modus == 0:
            if h[i] - l[i] > 1.5 * a:
                continue
            if auf and l[i] <= e21[i] and c[i] > e21[i] and o[i] > e21[i]:
                si[k] = i
                sd[k] = 1
                ss[k] = l[i] - 0.1 * a
                k += 1
            elif ab and h[i] >= e21[i] and c[i] < e21[i] and o[i] < e21[i]:
                si[k] = i
                sd[k] = -1
                ss[k] = h[i] + 0.1 * a
                k += 1
        else:
            p = i - 1
            if auf and l[p] <= e21[p] and c[p] > e21[p] and c[i] < e21[i]:
                si[k] = i
                sd[k] = -1
                ss[k] = max(h[p], h[i]) + 0.1 * a
                k += 1
            elif ab and h[p] >= e21[p] and c[p] < e21[p] and c[i] > e21[i]:
                si[k] = i
                sd[k] = 1
                ss[k] = min(l[p], l[i]) - 0.1 * a
                k += 1
    return si[:k], sd[:k], ss[:k]


def _trades(D, sig, tp_r, max_bars=48):
    import einstellungen as E
    si, sd, ss = sig
    aus, ren = _handel(D["o"], D["h"], D["l"], D["c"], si, sd, ss, float(tp_r), int(max_bars), E.KOSTEN)
    return list(zip(aus.tolist(), ren.tolist()))


def ifvg(D, p):
    return _trades(D, _ifvg(D["o"], D["h"], D["l"], D["c"], float(p["k"]), int(p["warten"]), {"beide": 0, "long": 1}[p["seite"]]), p["tp"])


def rsi_div(D, p):
    return _trades(D, _rsi_div(D["h"], D["l"], D["c"], int(p["L"]), int(p["art"]), int(p["trend"])), p["tp"])


def ema21(D, p):
    return _trades(D, _ema21(D["o"], D["h"], D["l"], D["c"], int(p["modus"]), int(p["eng"])), p["tp"])


IDEEN2.update({
    "ifvg": {"name": "Inverse Fair Value Gap (Bootcamp Tag 6)", "fn": ifvg, "art": "trades", "tf": "1h", "gegenprobe": True,
             "regel": "Impulskerze (Körper ≥ k × ATR) hinterlässt eine Lücke zwischen dem Docht davor und dem Docht danach. Schließt der Kurs innerhalb von „warten“ Kerzen auf der anderen Seite der Lücke, wird sie zur Zone (rote Impulskerze → Kaufzone, grüne → Verkaufszone). Einstieg beim Rücklauf in die Zone, Stopp knapp hinter der Zone, Ziel tp × Risiko, max. 48 Kerzen.",
             "verlierer": "Händler, die die ursprüngliche Lücke handeln und beim Durchbruch der Zone ausgestoppt werden.",
             "grid": {"k": [1.5, 2.5], "warten": [24, 72], "seite": ["beide", "long"], "tp": [1.5, 2.0, 3.0]}},
    "rsi_div": {"name": "RSI-Divergenz regulär/versteckt (Bootcamp Tag 4)", "fn": rsi_div, "art": "trades", "tf": "1h", "gegenprobe": True,
                "regel": "Zwei bestätigte Tiefs (bzw. Hochs) innerhalb von 60 Kerzen. Regulär: Preis tieferes Tief, RSI(14) höheres Tief → Long (Umkehr); versteckt: Preis höheres Tief, RSI tieferes Tief → Long (Fortsetzung). Optional nur mit Trend (versteckt) bzw. nach Überdehnung (regulär). Stopp hinter dem Pivot, Ziel tp × Risiko.",
                "verlierer": "Späte Trendfolger, die nach erschöpften Bewegungen einsteigen.",
                "grid": {"L": [3, 5, 8], "art": [0, 1], "trend": [0, 1], "tp": [1.5, 2.0, 3.0]}},
    "ema21": {"name": "21-EMA-Bounce / Failed Bounce (Bootcamp Tag 5)", "fn": ema21, "art": "trades", "tf": "1h", "gegenprobe": True,
              "regel": "EMAs 21/50/200 gestaffelt. Bounce: Docht berührt die EMA21, Körper bleibt drüber, Kerze nicht zu groß → mit dem Trend, Stopp hinter dem Docht. Failed Bounce: die Kerze nach der Berührung schließt durch die EMA21 → in Bruchrichtung. Optional nicht handeln, wenn die EMAs eng beieinander liegen. Ziel tp × Risiko.",
                "verlierer": "Händler, die jeden Rücksetzer an die EMA kaufen, auch wenn der Trend schon kippt (bzw. umgekehrt).",
              "grid": {"modus": [0, 1], "eng": [0, 1], "tp": [1.5, 2.0, 3.0]}},
})
