# -*- coding: utf-8 -*-
"""
Ideen-Bibliothek: bekannte Strategie-Familien, jede mit einem Satz, WER auf der anderen Seite verliert
(kein Verlierer → kein Vorteil). Alles vektorisiert: Position je 4h-Kerze (+1 Long, −1 Short, 0 flach),
entschieden zum Kerzenschluss, gehalten bis zum nächsten Schluss.

Bar-Rendite:  r_t = pos_t · ln(c_{t+1}/c_t) − Kosten · |pos_t − pos_{t−1}| − pos_t · Funding_{t+1}
"""
import itertools
import os
import sys

import numpy as np
import pandas as pd

import einstellungen as E

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _sma(c, n):
    return pd.Series(c).rolling(n, min_periods=n).mean().to_numpy()


def _ema(c, n):
    return pd.Series(c).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()


def _modus(signal, modus):
    """signal: +1/−1/NaN. 'long' = nur Long (Short → flach)."""
    pos = np.nan_to_num(signal, nan=0.0)
    if modus == "long":
        pos = np.where(pos > 0, 1.0, 0.0)
    return pos


def _halten(an, aus):
    z = np.full(len(an), np.nan)
    z[aus] = 0.0
    z[an] = 1.0                                   # Einstieg hat Vorrang
    return pd.Series(z).ffill().fillna(0.0).to_numpy()


def _zustand(an_long, an_short, aus_long, aus_short):
    """Long- und Short-Seite getrennt als Zustand (rein bei Einstieg, raus nur beim eigenen Ausstieg)."""
    return _halten(an_long, aus_long) - _halten(an_short, aus_short)


# ---------------------------------------------------------------------------
# Familien
# ---------------------------------------------------------------------------
def sma(D, p):
    m = _sma(D["c"], p["n"])
    return _modus(np.where(np.isnan(m), np.nan, np.where(D["c"] > m, 1.0, -1.0)), p["modus"])


def ema_kreuz(D, p):
    f, s = _ema(D["c"], p["schnell"]), _ema(D["c"], p["langsam"])
    return _modus(np.where(np.isnan(s), np.nan, np.where(f > s, 1.0, -1.0)), p["modus"])


def ausbruch(D, p):
    n = p["n"]
    hoch = pd.Series(D["h"]).rolling(n, min_periods=n).max().shift(1).to_numpy()
    tief = pd.Series(D["l"]).rolling(n, min_periods=n).min().shift(1).to_numpy()
    k = max(2, n // 2)
    hoch_k = pd.Series(D["h"]).rolling(k, min_periods=k).max().shift(1).to_numpy()
    tief_k = pd.Series(D["l"]).rolling(k, min_periods=k).min().shift(1).to_numpy()
    c = D["c"]
    with np.errstate(invalid="ignore"):
        z = _zustand(c > hoch, (c < tief) & (p["modus"] == "ls"), c < tief_k, c > hoch_k)
    return _modus(z, p["modus"])


def momentum(D, p):
    c = D["c"]
    r = np.full(len(c), np.nan)
    r[p["n"]:] = c[p["n"]:] / c[:-p["n"]] - 1
    return _modus(np.where(np.isnan(r), np.nan, np.sign(r)), p["modus"])


def rsi_rueck(D, p):
    d = np.diff(D["c"], prepend=D["c"][0])
    auf = pd.Series(np.maximum(d, 0)).ewm(alpha=1 / p["n"], adjust=False).mean()
    ab = pd.Series(np.maximum(-d, 0)).ewm(alpha=1 / p["n"], adjust=False).mean()
    rsi = (100 - 100 / (1 + auf / ab.replace(0, np.nan))).to_numpy()
    with np.errstate(invalid="ignore"):
        return _zustand(rsi < p["unten"], rsi > 100 - p["unten"], rsi > 50, rsi < 50)


def bollinger_rueck(D, p):
    c = pd.Series(D["c"])
    m, s = c.rolling(p["n"]).mean(), c.rolling(p["n"]).std()
    z = ((c - m) / s).to_numpy()
    with np.errstate(invalid="ignore"):
        return _zustand(z < -p["k"], z > p["k"], z > 0, z < 0)


def funding_extrem(D, p):
    f = pd.Series(D["f"]).rolling(p["n"] * 2, min_periods=p["n"] * 2).sum()        # Funding der letzten n Termine
    rang = f.rolling(365 * E.BARS_TAG, min_periods=90 * E.BARS_TAG).rank(pct=True).to_numpy()
    with np.errstate(invalid="ignore"):
        sig = np.where(rang > p["q"], -1.0, np.where(rang < 1 - p["q"], 1.0, 0.0))
    return np.where(np.isnan(rang), 0.0, sig)


def tageszeit(D, p):
    slot = D["stunde"] // 4
    pos = np.where(slot == p["long"], 1.0, 0.0)
    if p["short"] is not None:
        pos = np.where(slot == p["short"], -1.0, pos)
    return pos


def _cs(D):
    """Daten im Format von chartstrategien (ATR, EMAs) – je Datenreihe einmal berechnet."""
    if "_cs" not in D:
        import chartstrategien as CS
        df = pd.DataFrame({k: D[k] for k in "ohlc"}, index=D["t"])
        D["_cs"] = CS._ind(df)
    return D["_cs"]


def lsob(D, p):
    """LSOB (Bootcamp-Regeln, siehe chartstrategien.setups_lsob) – liefert Trades statt Positionen:
    Liste (Ausstiegs-Index, Rendite bei 1 % Risiko je Trade). Erkennung je Datenreihe zwischengespeichert."""
    import chartstrategien as CS
    import lsob_studie as LS
    C = _cs(D)
    cache = D.setdefault("_lsob", {})
    key = (p["REAKTION"], p["SL"])
    if key not in cache:
        cache[key] = CS.setups_lsob(C, {"REAKTION": p["REAKTION"], "SL": p["SL"], "WAND": False}, inval=0.10)
    sim = {"TP": p["TP"], "MGMT": p["MGMT"], "SESSION": False, "KOSTEN": "realistisch"}
    tr = LS.simuliere(C, cache[key], sim)
    ts = C["t"].values.astype("datetime64[ms]").astype(np.int64)
    return [(int(np.searchsorted(ts, x[8])), 0.01 * x[3]) for x in tr]


def _halten_n(sig, n):
    """Signal (+1/−1/0) n Kerzen lang halten, ein Gegensignal dreht sofort."""
    z = pd.Series(np.where(sig != 0, sig, np.nan)).ffill(limit=max(0, n - 1)).fillna(0.0).to_numpy()
    return z


def liq_magnet(D, p):
    """Mehr Short-Liquidationen über dem Kurs als Long-Liquidationen darunter → Kurs wird nach oben „gezogen“ → Long (und umgekehrt)."""
    import heatmap as HM
    F = HM.merkmale(D, p["hw"])
    a, b = F["oben"][p["abstand"]], F["unten"][p["abstand"]]
    summe = a + b
    with np.errstate(invalid="ignore", divide="ignore"):
        imb = np.where(summe > 0, (a - b) / summe, 0.0)
    sig = np.where(imb > p["schwelle"], 1.0, np.where(imb < -p["schwelle"], -1.0, 0.0))
    sig[~np.isfinite(F["oi"])] = 0.0
    return _halten_n(sig, p["halten"])


def liq_sweep(D, p):
    """Großer Sweep (in einer Kerze abgeräumte Liquidationen, gemessen am Open Interest): danach Umkehr bzw. Fortsetzung handeln."""
    import heatmap as HM
    F = HM.merkmale(D, p["hw"])
    oi = F["oi"]
    with np.errstate(invalid="ignore", divide="ignore"):
        auf = np.where(oi > 0, F["su"] / oi, 0.0)
        ab = np.where(oi > 0, F["sd"] / oi, 0.0)
    auf, ab = np.nan_to_num(auf), np.nan_to_num(ab)
    r = -1.0 if p["richtung"] == "umkehr" else 1.0
    sig = np.where(auf > p["schwelle"], r, 0.0) + np.where(ab > p["schwelle"], -r, 0.0)
    return _halten_n(np.sign(sig), p["halten"])


def liq_ziel(D, p):
    """Trades: nur wenn ein Liquidations-Cluster mindestens verh-mal so groß ist wie der auf der Gegenseite.
    Ziel genau am großen Cluster, Stopp am Gegen-Cluster, spätestens nach 14 Tagen raus. Ergebnis je Trade (volle Position)."""
    import heatmap as HM
    po, vo, pu, vu = HM.cluster(D, p["hw"], p["abstand"])
    bt = D.get("bars_tag", 24)
    i, r = HM._ziel_trades(np.asarray(D["h"], float), np.asarray(D["l"], float), np.asarray(D["c"], float), po, vo, pu, vu,
                           float(p["verh"]), 14 * bt, E.KOSTEN)
    return list(zip(i, r))


def flagge(D, p):
    """Bull-/Bear-Flagge mit Ausbruchs-Filtern; Trades (Ausstiegs-Kerze, Rendite)."""
    import muster as MU
    seite = {"beide": 0, "bull": 1, "bear": -1}[p["seite"]]
    v = D.get("v")
    if v is None:
        v = np.ones(len(D["c"]))
    aus_i, ren, _, _ = MU.flaggen(D["o"], D["h"], D["l"], D["c"], np.nan_to_num(v), int(p["p_len"]), int(p["f_len"]), float(p["k_pole"]),
                                  float(p["brk"]), float(p["vmult"]), int(p["trend"]), seite, 2 * D["bars_tag"], E.KOSTEN,
                                  int(p.get("modus", 1)))
    return list(zip(aus_i.tolist(), ren.tolist()))


def pivot_bruch(D, p):
    """Leons TradingView-Strategie "Breakout Body Close v8" (Pivot-Ausbruch mit Kerzenkörper); Trades."""
    import pivot as PV
    v = D.get("v")
    if v is None:
        v = np.ones(len(D["c"]))
    seite = {"beide": 0, "long": 1, "short": -1}[p.get("seite", "beide")]
    aus_i, ren, _, _ = PV.pivot_ausbruch(D["o"], D["h"], D["l"], D["c"], np.nan_to_num(v), np.asarray(D["stunde"], np.int64),
                                      int(p["piv"]), int(p["best"]), int(p["ema"]), float(p["adx"]), float(p["vmult"]),
                                      int(p["session"]), int(p["modus"]), seite, E.KOSTEN,
                                      float(p.get("k_stop", 1.5)), float(p.get("k_trail", 3.0)), float(p.get("squeeze", 0.0)))
    return list(zip(aus_i.tolist(), ren.tolist()))


def pivot_bruch_vol(D, p):
    """Pivot v9, aber Positionsgröße nach Schwankung: Gewicht = typische ATR% (Median der letzten 500 Kerzen) / ATR% beim Einstieg,
    begrenzt auf 0,5–2. Ruhige Phasen → größere Position, wilde Phasen → kleinere. (Ideen-Fabrik 15.12.2026, vorab festgelegt)"""
    import pivot as PV
    v = D.get("v")
    if v is None:
        v = np.ones(len(D["c"]))
    aus_i, ren, _, ein_i = PV.pivot_ausbruch(D["o"], D["h"], D["l"], D["c"], np.nan_to_num(v), np.asarray(D["stunde"], np.int64),
                                          int(p["piv"]), int(p["best"]), int(p["ema"]), float(p["adx"]), float(p["vmult"]),
                                          int(p["session"]), int(p["modus"]), 0, E.KOSTEN,
                                          float(p.get("k_stop", 1.5)), float(p.get("k_trail", 3.0)), float(p.get("squeeze", 0.0)))
    c = np.asarray(D["c"], float)
    vor = np.r_[c[0], c[:-1]]
    tr = np.maximum(D["h"] - D["l"], np.maximum(np.abs(D["h"] - vor), np.abs(D["l"] - vor)))
    atr_p = pd.Series(tr).rolling(14).mean().to_numpy() / c
    typ = pd.Series(atr_p).rolling(500, min_periods=100).median().to_numpy()
    out = []
    for a, r, e in zip(aus_i.tolist(), ren.tolist(), ein_i.tolist()):
        w = typ[e] / atr_p[e] if np.isfinite(typ[e]) and atr_p[e] > 0 else 1.0
        out.append((a, r * float(min(2.0, max(0.5, w)))))
    return out


def pivot_pyramide(D, p):
    """v9 nur Long (fest: Pivot 30, ADX 20, Stopp 2,5, Trailing 5) mit Nachkäufen im Gewinn: bis zu pyr_n Mal eine weitere Einheit,
    jeweils wenn der Kurs (Anzahl+1) × pyr_r × Anfangsrisiko im Plus liegt; alle Einheiten gehen mit dem gemeinsamen Trailing-Stopp raus.
    filter btc_200t: nur Einstiege, wenn BTC über seinem 200-Tage-Schnitt liegt. (Ideen-Fabrik 18.12.2026, vorab festgelegt)"""
    import v10_suche as V10
    if p["filter"] == "btc_200t" and D.get("btc_c") is None:
        D["btc_c"] = D["ref_c"] if D.get("ref_name") == "BTC" and D.get("ref_c") is not None else D["c"]
    q = dict(V10.BASIS_P, trend=p["filter"], pyr_n=p["pyr_n"], pyr_r=p["pyr_r"])
    aus_i, ren, _, _ = V10.v10_trades(D, q)
    return list(zip(aus_i.tolist(), ren.tolist()))


IDEEN = {
    "sma": {"name": "Kurs über Durchschnitt (SMA)", "fn": sma,
            "regel": "Long, solange der Schlusskurs über dem gleitenden Durchschnitt liegt – sonst flach bzw. short.",
            "verlierer": "Wer Trends zu spät folgt: Anleger, die erst nach großen Bewegungen einsteigen und in Abwärtstrends zu lange halten.",
            "grid": {"n": [30, 60, 120, 180, 300, 450, 600], "modus": ["long", "ls"]}},
    "ema_kreuz": {"name": "EMA-Kreuzung", "fn": ema_kreuz,
                  "regel": "Long, wenn der schnelle EMA über dem langsamen liegt, sonst flach bzw. short.",
                  "verlierer": "Händler, die gegen laufende Trends wetten oder Gewinne zu früh mitnehmen.",
                  "grid": {"schnell": [10, 20, 30, 50], "langsam": [50, 100, 150, 200, 300], "modus": ["long", "ls"]}},
    "ausbruch": {"name": "Ausbruch aus der Spanne (Donchian)", "fn": ausbruch,
                 "regel": "Long beim Schluss über dem Hoch der letzten n Kerzen, raus beim Bruch des Tiefs der letzten n/2 (Short gespiegelt).",
                 "verlierer": "Verkäufer mit Stopps über alten Hochs und Leerverkäufer, die in Ausbrüchen eingedeckt werden müssen.",
                 "grid": {"n": [20, 40, 60, 90, 120, 180], "modus": ["long", "ls"]}},
    "momentum": {"name": "Zeitreihen-Momentum", "fn": momentum,
                 "regel": "Long, wenn der Kurs höher steht als vor n Kerzen, sonst flach bzw. short.",
                 "verlierer": "Anleger, die auf Nachrichten langsam reagieren – Informationen wandern schrittweise in den Kurs.",
                 "grid": {"n": [30, 60, 90, 180, 360, 540], "modus": ["long", "ls"]}},
    "rsi_rueck": {"name": "RSI-Rückkehr", "fn": rsi_rueck,
                  "regel": "Long bei RSI unter der unteren Schwelle bis RSI 50, Short bei RSI über der oberen bis RSI 50.",
                  "verlierer": "Panikverkäufer und Liquidierte in kurzen Übertreibungen, die zu jedem Preis raus müssen.",
                  "grid": {"n": [6, 14, 24], "unten": [20, 25, 30]}},
    "bollinger_rueck": {"name": "Bollinger-Rückkehr", "fn": bollinger_rueck,
                        "regel": "Long, wenn der Kurs k Standardabweichungen unter dem Mittel liegt, bis er zurück am Mittel ist (Short gespiegelt).",
                        "verlierer": "Wer in Übertreibungen kauft oder verkauft (FOMO, Zwangsverkäufe).",
                        "grid": {"n": [20, 50, 100], "k": [1.5, 2.0, 2.5]}},
    "funding_extrem": {"name": "Funding-Extreme (gegen die Masse)", "fn": funding_extrem,
                       "regel": "Short, wenn das Funding der letzten n Termine im obersten Bereich des Jahres liegt (alle sind long), Long im untersten.",
                       "verlierer": "Überhebelte Long- bzw. Short-Positionen der Masse, die hohe Gebühren zahlen und bei Gegenbewegungen liquidiert werden.",
                       "grid": {"n": [3, 9, 21], "q": [0.8, 0.9, 0.95]}},
    "tageszeit": {"name": "Tageszeit-Effekt", "fn": tageszeit,
                  "regel": "Long in einem bestimmten 4-Stunden-Fenster (UTC), optional Short in einem anderen.",
                  "verlierer": "Liquiditätsmuster: wer zu bestimmten Börsenzeiten regelmäßig kaufen oder verkaufen muss (z. B. Fonds-Zuflüsse zur US-Eröffnung).",
                  "grid": {"long": [0, 1, 2, 3, 4, 5], "short": [None, 0, 1, 2, 3, 4, 5]}},
    "liq_magnet": {"name": "Liquidations-Magnet (Heatmap)", "fn": liq_magnet, "tf": "1h", "oi": True, "perm": 300, "perm4": 100,
                   "regel": "Eigene Liquidations-Heatmap aus dem Binance-Open-Interest: Liegen deutlich mehr Short-Liquidationen über dem Kurs als Long-Liquidationen darunter (innerhalb eines Abstands), Long für n Stunden – umgekehrt Short.",
                   "verlierer": "Überhebelte Trader, deren Liquidationen sich an einem Preis ballen: Market Maker und große Händler laufen diese Zonen gezielt an, weil dort garantierte Gegenaufträge warten.",
                   "grid": {"hw": [72, 240], "abstand": [0.03, 0.06, 0.10], "schwelle": [0.3, 0.6], "halten": [6, 24]}},
    "liq_sweep": {"name": "Liquidations-Sweep (Heatmap)", "fn": liq_sweep, "tf": "1h", "oi": True, "perm": 300, "perm4": 100,
                  "regel": "Wird in einer Stunde viel geschätzte Liquidation abgeräumt (Anteil am Open Interest über der Schwelle), danach n Stunden gegen die Bewegung (Umkehr) bzw. mit ihr (Fortsetzung).",
                  "verlierer": "Zwangsverkäufe und -käufe liquidierter Trader: Sie drücken den Kurs kurz über das faire Maß hinaus (Umkehr) oder lösen Kettenreaktionen aus (Fortsetzung).",
                  "grid": {"hw": [72, 240], "schwelle": [0.001, 0.003, 0.01], "halten": [4, 12, 24], "richtung": ["umkehr", "folgen"]}},
    "liq_ziel": {"name": "Liquidations-Cluster als Kursziel", "fn": liq_ziel, "art": "trades", "tf": "1h", "oi": True, "perm": 300, "perm4": 100,
                 "regel": "Ist der größte Liquidations-Cluster auf einer Seite mindestens 2- bis 5-mal so groß wie der auf der anderen (bis 6 bzw. 10 % Abstand): Einstieg in seine Richtung, Ziel genau am Cluster, Stopp am kleineren Gegen-Cluster.",
                 "verlierer": "Die überhebelten Positionen im großen Cluster: Ihre Zwangsorders sind ein sicherer Abnehmer, den große Händler gezielt ansteuern.",
                 "grid": {"hw": [72, 240], "abstand": [0.06, 0.10], "verh": [2, 3, 5]}},
    "flagge": {"name": "Bull-/Bear-Flagge mit Fehlausbruch-Filtern", "fn": flagge, "art": "trades", "tf": "1h", "perm": 300, "perm4": 100,
               "regel": "Mast (≥ k × ATR in p Kerzen), danach enge Flagge (Spanne ≤ 60 % des Masts, Rücksetzer ≤ 50 %). Einstieg beim Schluss jenseits der Flaggenkante; Filter: Ausbruch um brk × ATR, Volumen ≥ vmult × Flaggen-Schnitt, nur mit dem Trend (EMA 200). Stopp an der anderen Kante, Ziel = Mastlänge, spätestens nach 2 Tagen raus.",
               "verlierer": "Händler, die nach dem Mast gegen den Trend wetten oder zu früh aussteigen – und beim Ausbruch nachkaufen müssen.",
               "grid": {"seite": ["beide", "bull", "bear"], "p_len": [12], "f_len": [6, 12], "k_pole": [4.0, 6.0], "brk": [0.0, 0.3], "vmult": [0.0, 1.5], "trend": [0, 1]}},
    "flagge_fehl": {"name": "Gescheiterte Flagge (gegen das Muster)", "fn": flagge, "art": "trades", "tf": "1h", "perm": 300, "perm4": 100,
               "regel": "Gleiche Flaggen-Erkennung, aber gehandelt wird der Ausbruch auf der falschen Seite: Bull-Flagge fällt unter ihre Unterkante → Short, Bear-Flagge steigt über die Oberkante → Long. Stopp an der anderen Kante, Ziel = Mastlänge, spätestens nach 2 Tagen raus. Anlass: Im Labor verlassen nur ~45 % der Flaggen ihre Spanne in Lehrbuch-Richtung.",
               "verlierer": "Händler, die die Flagge nach Lehrbuch kaufen bzw. shorten und beim Bruch der falschen Kante ausgestoppt werden.",
               "grid": {"modus": [-1], "seite": ["beide", "bull", "bear"], "p_len": [12], "f_len": [6, 12], "k_pole": [4.0, 6.0], "brk": [0.0, 0.3], "vmult": [0.0, 1.5], "trend": [0, 1]}},
    "pivot_bruch": {"name": "Pivot-Ausbruch mit Kerzenkörper (Leons TradingView-Strategie v8)", "fn": pivot_bruch, "art": "trades", "tf": "1h", "perm": 200, "perm4": 100,
               "regel": "Letztes Pivot-Hoch/-Tief (piv Kerzen links und rechts). Signal, wenn Eröffnung und Schluss jenseits des Levels liegen, optional von der nächsten Kerze bestätigt. Filter: EMA 50, ADX > 20, Volumen > 1,8 × Schnitt, 7–21 Uhr, 8 Kerzen Pause nach Verlust. Ausstieg Original (Stopp 1 %, Ziel 5 %, Break-even ab +1 %, Trailing 2 % ab +2 %) oder ATR (Stopp 1,5 ATR, Trailing 3 ATR).",
               "verlierer": "Händler, die am alten Hoch/Tief auf Umkehr setzen und beim Ausbruch eingedeckt werden müssen.",
               "grid": {"piv": [20, 50], "best": [0, 1], "ema": [0, 1], "adx": [0.0, 20.0], "vmult": [0.0, 1.8], "session": [0, 1], "modus": [0, 1]}},
    "pivot_bruch_4h": {"name": "Pivot-Ausbruch v8 auf 4-Std.-Kerzen", "fn": pivot_bruch, "art": "trades", "tf": "4h", "perm": 200, "perm4": 100,
               "regel": "Wie Pivot-Ausbruch v8, aber auf 4-Stunden-Kerzen (größere Bewegungen, Gebühren fallen weniger ins Gewicht).",
               "verlierer": "Händler, die am alten Hoch/Tief auf Umkehr setzen und beim Ausbruch eingedeckt werden müssen.",
               "grid": {"piv": [10, 20, 50], "best": [0, 1], "ema": [0, 1], "adx": [0.0, 20.0], "vmult": [0.0, 1.8], "session": [0], "modus": [0, 1]}},
    "pivot_v9": {"name": "Pivot-Ausbruch v9 (verbessert, mit Gegenprobe)", "fn": pivot_bruch, "art": "trades", "tf": "4h", "gegenprobe": True, "korb": True,
               "regel": "Vor dem Test festgelegt, danach nicht mehr verändert: 4-Std.-Kerzen, Ausbruch mit ganzem Kerzenkörper über das letzte Pivot-Hoch (unter das Pivot-Tief), keine Bestätigungskerze, keine Uhrzeit. Optional ADX > 20, Volumen > 1,5 × Schnitt, ruhige Phase vor dem Ausbruch (ATR < 0,9 × 100er-Schnitt). Ausstieg nur über ATR: Anfangsstopp k_stop × ATR, danach Trailing k_trail × ATR vom besten Schlusskurs, kein festes Ziel. Gegenprobe: dieselben Regeln auf 6 Coins, die bei der Entwicklung nie angeschaut wurden.",
               "verlierer": "Händler, die am alten Hoch/Tief auf Umkehr setzen und beim Ausbruch eingedeckt werden müssen; Gewinne entstehen in wenigen langen Trends.",
               "grid": {"piv": [10, 20, 30], "best": [0], "ema": [0], "adx": [0.0, 20.0], "vmult": [0.0, 1.5], "session": [0], "modus": [1],
                        "squeeze": [0.0, 0.9], "k_stop": [1.5, 2.5], "k_trail": [3.0, 5.0]}},
    "pivot_pyramide": {"name": "Pivot v9 nur Long · Nachkauf im Gewinn (Pyramide)", "fn": pivot_pyramide, "art": "trades", "tf": "4h", "gegenprobe": True, "korb": True,
                       "regel": "v9 nur Long mit fester Einstellung; bis zu pyr_n weitere Einheiten, sobald der Kurs je pyr_r × Anfangsrisiko weiter im Plus liegt; gemeinsamer Ausstieg. Wahlweise nur bei BTC über 200-Tage-Schnitt.",
                       "verlierer": "Wie v9 – die Pyramide setzt mehr auf die seltenen großen Trends, aus denen der Gewinn kommt.",
                       "grid": {"pyr_n": [1, 2], "pyr_r": [1.0, 2.0], "filter": ["aus", "btc_200t"]}},
    "pivot_v9_vol": {"name": "Pivot-Ausbruch v9 · Größe nach Schwankung", "fn": pivot_bruch_vol, "art": "trades", "tf": "4h", "gegenprobe": True, "korb": True,
                     "regel": "Regeln exakt wie Pivot-Ausbruch v9 (gleiches Raster), aber jeder Trade wird mit typischer ATR% / ATR% beim Einstieg gewichtet (0,5–2). Vorab festgelegt am 15.12.2026.",
                     "verlierer": "Wie v9; zusätzlich soll die Gewichtung die vielen kleinen Verluste in wilden Phasen dämpfen.",
                     "grid": {"piv": [10, 20, 30], "best": [0], "ema": [0], "adx": [0.0, 20.0], "vmult": [0.0, 1.5], "session": [0], "modus": [1],
                              "squeeze": [0.0, 0.9], "k_stop": [1.5, 2.5], "k_trail": [3.0, 5.0]}},
    "pivot_v9_long": {"name": "Pivot-Ausbruch v9 · nur Long", "fn": pivot_bruch, "art": "trades", "tf": "4h", "gegenprobe": True, "korb": True,
                      "regel": "Wie Pivot-Ausbruch v9, aber nur Ausbrüche nach oben (keine Shorts). Idee entstand NACH dem Vorwärtstest von v9 (Shorts dort Profit-Faktor 0,68) – deshalb zählt sie erst ab ihrem eigenen Live-Papier-Test als unabhängig bestätigt.",
                      "verlierer": "Wie v9: Händler, die am alten Hoch auf Umkehr setzen; dazu der Aufwärtsdrall von Krypto, gegen den Shorts dauernd ankämpfen.",
                      "grid": {"piv": [10, 20, 30], "best": [0], "ema": [0], "adx": [0.0, 20.0], "vmult": [0.0, 1.5], "session": [0], "modus": [1],
                               "squeeze": [0.0, 0.9], "k_stop": [1.5, 2.5], "k_trail": [3.0, 5.0], "seite": ["long"]}},
    "lsob": {"name": "LSOB · Liquidity Sweep Orderblock", "fn": lsob, "art": "trades", "tf": "1h", "perm": 300, "perm4": 100,
             "regel": "Sweep eines Swing-Hochs/-Tiefs, Reaktionskerze(n), Orderblock-Box, Retest mit Ablehnungskerze → Einstieg, Stopp hinter dem Docht, festes Ziel (Bootcamp Tag 7). 1 % Risiko je Trade.",
             "verlierer": "Händler, deren Stopps hinter offensichtlichen Hochs/Tiefs liegen und beim Sweep ausgelöst werden.",
             "grid": {"REAKTION": [1, 2], "SL": ["docht", "block"], "TP": [1.5, 2.0, 3.0], "MGMT": ["fest", "be"]}},
}

from ideen2 import IDEEN2  # noqa: E402
IDEEN.update(IDEEN2)


def kombinationen(iid):
    if IDEEN[iid].get("liste"):
        return list(IDEEN[iid]["liste"])
    g = IDEEN[iid]["grid"]
    out = []
    for werte in itertools.product(*g.values()):
        p = dict(zip(g.keys(), werte))
        if iid == "ema_kreuz" and p["schnell"] >= p["langsam"]:
            continue
        if iid == "tageszeit" and p["short"] == p["long"]:
            continue
        out.append(p)
    return out


def bar_renditen(D, pos):
    """Rendite je Kerze nach Kosten und Funding. Länge n, letzte = 0."""
    c = D["c"]
    lr = np.zeros(len(c))
    lr[:-1] = np.log(c[1:] / c[:-1])
    wechsel = np.abs(np.diff(pos, prepend=0.0))
    fund = np.zeros(len(c))
    fund[:-1] = D["f"][1:]
    return pos * lr - E.KOSTEN * wechsel - pos * fund, wechsel


def matrix(D, iid):
    """Alle Einstellungen einer Idee: Bar-Renditen (k × n) und Wechsel (k × n).
    Trade-basierte Ideen: Ergebnis jedes Trades auf seiner Ausstiegs-Kerze, 2 Wechsel je Trade."""
    ks = kombinationen(iid)
    n = len(D["c"])
    R = np.zeros((len(ks), n))
    W = np.zeros((len(ks), n))
    for j, p in enumerate(ks):
        if IDEEN[iid].get("art") == "trades":
            for i, r in IDEEN[iid]["fn"](D, p):
                if 0 <= i < n:
                    R[j, i] += r
                    W[j, i] += 2
        else:
            R[j], W[j] = bar_renditen(D, IDEEN[iid]["fn"](D, p))
    return ks, R, W


def pf(r):
    g, v = r[r > 0].sum(), -r[r < 0].sum()
    return float(g / v) if v > 0 else (float("inf") if g > 0 else 0.0)
