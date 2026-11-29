# -*- coding: utf-8 -*-
"""
Aktien-Radar im Strategie-Labor: Zufalls-Depot-Test (Permutation für Aktienauswahl).

Frage: Wählt der Radar bessere Aktien als der Zufall? Für jeden abgeschlossenen Trade wird an genau denselben Tagen
eine zufällige Aktie aus demselben Universum gekauft und verkauft – 1.000-mal. p = Anteil der Zufalls-Depots, die im
Schnitt mindestens so gut waren. Der Test kontrolliert nebenbei den Rückblick-Fehler „heutige Indexmitglieder“, weil
die Zufallsaktien aus derselben (geschönten) Liste stammen.

Stufen wie im Labor:
  1 Rückblick:   Trades vor dem Live-Start im Schnitt im Plus und besser als der S&P 500 im selben Zeitraum
  2 Zufall:      Zufalls-Depot auf den Rückblick-Trades, p < 1 %
  3 Live:        Trades seit dem Live-Start (echt außerhalb der Stichprobe) besser als der S&P 500 – ab 20 Trades
  4 Zufall live: Zufalls-Depot auf den Live-Trades, p < 5 %
Zusätzlich: ganze Strategie (Einzelaktien + Kern-ETF) gegen den S&P 500 aus der Depotkurve.
Schreibt speicher/labor_aktien.json (nur Statistik, keine Positionen). Sendet nichts, fasst keinen Broker an.
"""
import json
import os

import numpy as np
import pandas as pd

DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "speicher", "labor_aktien.json")
N_SIM = 1000
MIN_LIVE = 20


def _teil(trades, C, kosten, sp, rng):
    """Mittlere Trade-Rendite (Schluss zu Schluss, nach Kosten) gegen Zufall und S&P 500."""
    idx = C.index
    werte = C.to_numpy(float)
    echt, spx, zufall_je = [], [], []
    for t in trades:
        try:
            a = idx.get_indexer([pd.Timestamp(t["einstieg_datum"])], method="pad")[0]
            b = idx.get_indexer([pd.Timestamp(t["ausstieg_datum"])], method="pad")[0]
            j = C.columns.get_loc(t["ticker"])
        except (KeyError, ValueError, TypeError):
            continue
        if a < 0 or b <= a:
            continue
        r_alle = werte[b] * (1 - kosten) / (werte[a] * (1 + kosten)) - 1
        ok = np.isfinite(r_alle)
        if not ok[j]:
            continue
        echt.append(r_alle[j])
        zufall_je.append(r_alle[ok])
        da, db = idx[a].date().isoformat(), idx[b].date().isoformat()
        spx.append(sp[db] / sp[da] - 1 if da in sp and db in sp else np.nan)
    if not echt:
        return {"n": 0}
    echt = np.array(echt)
    sim = np.mean([z[rng.integers(len(z), size=N_SIM)] for z in zufall_je], axis=0)    # je Trade 1.000 Zufallsaktien
    spx = np.array(spx)
    ueber = echt - spx
    gut = np.isfinite(ueber)
    se = ueber[gut].std(ddof=1) / np.sqrt(gut.sum()) if gut.sum() > 2 else None
    return {"n": int(len(echt)), "mittel": round(float(echt.mean()), 4), "treffer": round(float((echt > 0).mean()), 3),
            "spx": round(float(np.nanmean(spx)), 4), "ueber_spx": round(float(np.nanmean(ueber)), 4),
            "t_spx": round(float(np.nanmean(ueber) / se), 2) if se else None,
            "zufall_mittel": round(float(sim.mean()), 4), "p": round(float(((sim >= echt.mean()).sum() + 1) / (N_SIM + 1)), 4),
            "zufall": np.round(sim, 4).tolist()}


def _kurve(k, ab, bis=None):
    teil = [x for x in k if x[0] >= ab and (bis is None or x[0] < bis)]
    if len(teil) < 20:
        return None
    jahre = len(teil) / 252
    s0, s1, b0, b1 = teil[0][1], teil[-1][1], teil[0][2], teil[-1][2]
    eq = np.array([x[1] for x in teil])
    return {"von": teil[0][0], "bis": teil[-1][0], "strategie": round(s1 / s0 - 1, 4), "spx": round(b1 / b0 - 1, 4) if b0 else None,
            "strategie_jahr": round((s1 / s0) ** (1 / jahre) - 1, 4), "spx_jahr": round((b1 / b0) ** (1 / jahre) - 1, 4) if b0 else None,
            "maxdd": round(float((eq / np.maximum.accumulate(eq) - 1).min()), 4),
            "punkte": [[x[0], round(x[1] / s0 - 1, 4), round(x[2] / b0 - 1, 4) if b0 else None] for x in teil[::max(1, len(teil) // 300)]]}


def pruefen(dep, C, kosten, seed=11):
    k = dep.get("kurve") or []
    sp = {x[0]: x[2] for x in k if x[2]}
    live = dep.get("live_seit") or (k[-1][0] if k else "9999")
    zu = [t for t in dep.get("trades", []) if t.get("status") == "geschlossen" and t.get("ausstieg_datum") and t.get("einstieg_datum")]
    rng = np.random.default_rng(seed)
    rueck = _teil([t for t in zu if t["einstieg_datum"] < live], C, kosten, sp, rng)
    jetzt = _teil([t for t in zu if t["einstieg_datum"] >= live], C, kosten, sp, rng)
    s1 = bool(rueck.get("n", 0) >= 30 and rueck["mittel"] > 0 and rueck["ueber_spx"] > 0)
    s2 = bool(s1 and rueck["p"] < 0.01)
    s3 = bool(s2 and jetzt.get("n", 0) >= MIN_LIVE and jetzt["ueber_spx"] > 0)
    s4 = bool(s3 and jetzt["p"] < 0.05)
    stufe = 4 if s4 else 3 if s3 else 2 if s2 else 1 if s1 else 0
    grund = ["Rückblick nicht besser als der S&P 500", "Zufällige Aktien an denselben Tagen genauso gut",
             f"Live noch zu wenig Trades (mind. {MIN_LIVE})" if jetzt.get("n", 0) < MIN_LIVE else "Live nicht besser als der S&P 500",
             "Live auch mit zufälligen Aktien so gut", "alle 4 Stufen bestanden"][stufe]
    out = {"datum": dep.get("letzter_tag"), "live_seit": live, "stufe": stufe, "grund": grund, "rueckblick": rueck, "live": jetzt,
           "ok": [s1, s2, s3, s4], "depot_rueckblick": _kurve(k, k[0][0] if k else "", live), "depot_live": _kurve(k, live),
           "depot_gesamt": _kurve(k, k[0][0] if k else ""), "n_sim": N_SIM}
    os.makedirs(os.path.dirname(DATEI), exist_ok=True)
    json.dump(out, open(DATEI, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return (f"Labor Aktien: Stufe {stufe} · {grund} · Rückblick {rueck.get('n', 0)} Trades p {rueck.get('p')} · "
            f"Live {jetzt.get('n', 0)} Trades p {jetzt.get('p')}")
