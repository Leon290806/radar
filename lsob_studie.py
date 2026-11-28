# -*- coding: utf-8 -*-
"""
LSOB-Studie: Der Test aus dem Video (ETH, 3-Minuten-Chart, Juni–Sept. 2026, Ziel 2 R, Stopp auf Einstand,
Mindestziel 0,5 %, nur 9–23 Uhr, Gebühren mit Rabatt) – nachgestellt per Code und erweitert auf
BTC, ETH, die Top 5 (BTC, ETH, SOL, XRP, BNB), die Zeitraster 3m/5m/15m/1h, alle Regel-Varianten und Zeiträume.
Erkennung der Setups: chartstrategien.setups_lsob (Bootcamp Tag 7). Nur lesend, Binance-Archiv.
"""
import itertools
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import chartstrategien as CS

COINS = ["BTC", "ETH", "SOL", "XRP", "BNB"]
TFS = ["3m", "5m", "15m", "1h"]
START, ENDE = "2024-01", "2026-10"
SEINE = "seine"                              # Kosten aus dem Video: 0,042 % Taker, 0,014 % Maker, Spread 1 Cent ~ 0
KOSTEN = {"seine": (0.00042, 0.00014), "realistisch": (0.0006, 0.0002)}   # (Taker inkl. Schlupf, Maker)
DETEKTION = {"REAKTION": [1, 2], "SL": ["docht", "block"], "WAND": [False, True], "INVAL": [0.10, 0.20]}
SIM = {"TP": [1.5, 2.0, 3.0], "MGMT": ["fest", "be", "teil"], "SESSION": [False, True], "KOSTEN": ["seine", "realistisch"]}
SEIN_TEST = {"REAKTION": 1, "SL": "docht", "WAND": False, "INVAL": 0.10, "TP": 2.0, "MGMT": "be", "SESSION": True, "KOSTEN": "seine"}
ZEITRAEUME = [("2024 H1", "2024-01-01", "2024-07-01"), ("2024 H2", "2024-07-01", "2025-01-01"), ("2025 H1", "2025-01-01", "2025-07-01"),
              ("2025 H2", "2025-07-01", "2026-01-01"), ("2026 Jan–Mai", "2026-01-01", "2026-06-01"), ("2026 Jun–Sep (Video)", "2026-06-01", "2026-10-01"),
              ("2026 Okt", "2026-10-01", "2026-11-01")]
LERN_BIS = "2026-01-01"                      # Varianten wählen auf 2024–2025, prüfen auf 2026
MIN_ZIEL = 0.005
MAX_KERZEN = 300


def lade(coin, tf):
    teile = [x for x in (CS._klines_monat(f"{coin}USDT", tf, m) for m in pd.period_range(START, ENDE, freq="M")) if x is not None]
    df = pd.concat(teile).sort_index()
    return df[~df.index.duplicated()]


def simuliere(D, setups, p):
    h, l, n, t = D["h"], D["l"], D["n"], D["t"]
    taker, maker = KOSTEN[p["KOSTEN"]]
    stunde = pd.DatetimeIndex(t).tz_localize("UTC").tz_convert("Europe/Berlin").hour
    out, frei_ab = [], -1
    for s in setups:
        i = s["i"]
        if i <= frei_ab or i >= n - 1:
            continue
        if p["SESSION"] and not (9 <= stunde[i] < 23):
            continue
        seite, entry, stopp = s["seite"], float(s["entry"]), float(s["stopp"])
        risiko = (entry - stopp) * seite
        if risiko <= 0 or risiko / entry < 0.001:
            continue
        ziel = entry + seite * p["TP"] * risiko
        if abs(ziel - entry) / entry < MIN_ZIEL:
            continue
        sl, halb, aus, px, grund = stopp, False, None, None, None
        be_px = entry + seite * entry * (taker + maker)          # Stopp „ein paar Cent im Gewinn“ – deckt die Gebühren
        for j in range(i + 1, min(n, i + 1 + MAX_KERZEN)):
            if (seite > 0 and l[j] <= sl) or (seite < 0 and h[j] >= sl):
                aus, px, grund = j, sl, ("Einstand" if sl != stopp else "Stopp")
                break
            erreicht_1r = (seite > 0 and h[j] >= entry + risiko) or (seite < 0 and l[j] <= entry - risiko)
            if erreicht_1r and sl == stopp:
                if p["MGMT"] == "be":
                    sl = be_px
                elif p["MGMT"] == "teil":
                    halb, sl = True, entry
            if (seite > 0 and h[j] >= ziel) or (seite < 0 and l[j] <= ziel):
                aus, px, grund = j, ziel, "Ziel"
                break
        if aus is None:
            if i + MAX_KERZEN >= n:
                break                                            # am Datenende offen – nicht werten
            aus = i + MAX_KERZEN
            px, grund = D["c"][aus], "Zeit"
        bew = (px - entry) / entry * seite
        kosten = taker + (maker if grund == "Ziel" else taker)
        if halb:
            bew = 0.5 * (risiko / entry) + 0.5 * bew
            kosten = taker + 0.5 * maker + 0.5 * (maker if grund == "Ziel" else taker)
        out.append((i, t[i].value // 10**6, seite, float((bew - kosten) * entry / risiko), grund))
        frei_ab = aus
    return out


def stat(R):
    R = np.asarray(R, dtype=float)
    if len(R) == 0:
        return {"n": 0}
    gew, ver = R[R > 0], R[R <= 0]
    se = R.std(ddof=1) / math.sqrt(len(R)) if len(R) > 2 else None
    return {"n": int(len(R)), "treffer": round(float((R > 0).mean()), 3), "avgR": round(float(R.mean()), 3),
            "pf": round(float(gew.sum() / -ver.sum()), 2) if ver.sum() < 0 else None, "t": round(float(R.mean() / se), 2) if se else None,
            "summeR": round(float(R.sum()), 1)}


def arbeite(job):
    coin, tf = job
    t0 = time.time()
    D = CS._ind(lade(coin, tf))
    erg = {}
    for dw in itertools.product(*DETEKTION.values()):
        dp = dict(zip(DETEKTION.keys(), dw))
        setups = CS.setups_lsob(D, dp, inval=dp["INVAL"])
        for sw in itertools.product(*SIM.values()):
            p = dp | dict(zip(SIM.keys(), sw))
            tr = simuliere(D, setups, p)
            erg[json.dumps(p, sort_keys=True)] = (np.array([x[1] for x in tr], dtype=np.int64), np.array([x[3] for x in tr], dtype=np.float32))
    print(f"  {coin} {tf}: {D['n']} Kerzen, {time.time() - t0:.0f} s", flush=True)
    return coin, tf, erg


def auswerten(roh):
    ms = lambda s: pd.Timestamp(s).value // 10**6
    lern_ms = ms(LERN_BIS)
    gruppen = {"ETH": ["ETH"], "BTC": ["BTC"], "Top 5": COINS}
    bericht = {"sein_test": {}, "varianten": {}, "zeitraeume": {}, "beste": {}, "je_coin": {}}
    sk = json.dumps(SEIN_TEST, sort_keys=True)
    for c in COINS:
        for tf in TFS:
            ts, R = roh[(c, tf)][sk]
            bericht["je_coin"][f"{c} {tf}"] = stat(R)
    for g, cs in gruppen.items():
        for tf in TFS:
            alle = {}
            for k in roh[(cs[0], tf)]:
                ts = np.concatenate([roh[(c, tf)][k][0] for c in cs])
                R = np.concatenate([roh[(c, tf)][k][1] for c in cs])
                alle[k] = (ts, R)
            ts, R = alle[sk]
            bericht["sein_test"][f"{g} {tf}"] = {"gesamt": stat(R), **{z: stat(R[(ts >= ms(a)) & (ts < ms(b))]) for z, a, b in ZEITRAEUME}}
            V = []
            for k, (ts, R) in alle.items():
                V.append({"p": json.loads(k), "lern": stat(R[ts < lern_ms]), "test": stat(R[ts >= lern_ms]), "gesamt": stat(R)})
            gv = [v for v in V if v["gesamt"]["n"] >= 30]
            bericht["varianten"][f"{g} {tf}"] = {
                "anzahl": len(gv), "positiv_gesamt": sum(1 for v in gv if v["gesamt"]["avgR"] > 0),
                "belegt_gesamt": sum(1 for v in gv if (v["gesamt"]["t"] or 0) >= 2),
                "median_avgR": round(float(np.median([v["gesamt"]["avgR"] for v in gv])), 3) if gv else None,
                "bestes_gesamt": max((v["gesamt"]["avgR"] for v in gv), default=None)}
            lv = [v for v in V if v["lern"]["n"] >= 30]
            if lv:
                bericht["beste"][f"{g} {tf}"] = max(lv, key=lambda v: v["lern"]["avgR"])
            for z, a, b in ZEITRAEUME:
                zv = [stat(R[(ts >= ms(a)) & (ts < ms(b))]) for ts, R in alle.values()]
                zv = [s for s in zv if s["n"] >= 15]
                bericht["zeitraeume"].setdefault(f"{g} {tf}", {})[z] = {"varianten": len(zv), "positiv": sum(1 for s in zv if s["avgR"] > 0),
                                                                         "median": round(float(np.median([s["avgR"] for s in zv])), 3) if zv else None}
    return bericht


if __name__ == "__main__":
    t0 = time.time()
    jobs = [(c, tf) for tf in TFS for c in COINS]
    with ProcessPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as pool:
        roh = {(c, tf): e for c, tf, e in pool.map(arbeite, jobs)}
    B = auswerten(roh)
    B["dauer_s"] = round(time.time() - t0)
    B["sein_test_regeln"] = SEIN_TEST
    json.dump(B, open("lsob_ergebnis.json", "w"), indent=1, ensure_ascii=False)
    for k, v in B["sein_test"].items():
        g, z = v["gesamt"], v["2026 Jun–Sep (Video)"]
        print(f"SEIN {k:10s} gesamt n{g.get('n')} Ø{g.get('avgR')}R PF{g.get('pf')} t{g.get('t')} | Jun–Sep n{z.get('n')} Ø{z.get('avgR')}R PF{z.get('pf')} Treffer{z.get('treffer')}")
    for k, v in B["varianten"].items():
        print("VAR", k, v)
    print("Dauer", B["dauer_s"], "s")
