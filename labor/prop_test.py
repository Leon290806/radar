# -*- coding: utf-8 -*-
"""
Prop-Firm-Test (Leons Idee 15.12.2026): Wie oft hätte Pivot v9 eine Krypto-Prop-Challenge bestanden?

Regelwerke (öffentlich beschrieben, Stand 2026):
  zwei_stufen: Ziel +10 %, dann +5 %; Tagesverlust max 5 %; Gesamtverlust max 10 % (fest ab Start); Zeit unbegrenzt
  eine_stufe : Ziel +10 %; Tagesverlust max 4 %; Gesamtverlust max 6 % (nachlaufend vom Höchststand, bis Start+6 %)
Positionsgröße: festes Risiko je Trade (r % des Startkapitals bis zum Anfangsstopp k_stop × ATR).
Konservativ: Für Tages- und Gesamtgrenze zählt jeder offene Trade mit seiner schlimmsten Gegenbewegung (MAE),
als wären alle gleichzeitig am Tiefpunkt. Start jeden 7. Tag; je Start läuft die Challenge bis Ziel, Regelbruch oder Datenende.
Danach Funded-Phase: 180 Tage weiter mit denselben Regeln (ohne Ziel), Auszahlung 80 % des Gewinns am Ende, wenn nicht gebrochen.
Öffentliche Logs: nur Kennzahlen.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

BASIS = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(BASIS)
sys.path.insert(0, WURZEL)
sys.path.insert(0, BASIS)
import einstellungen as E  # noqa: E402
import daten  # noqa: E402
import v9_bericht as VB  # noqa: E402
import v10_suche as V10  # noqa: E402

TAG = 86_400_000

STRATEGIEN = {
    "Long + BTC-Filter": dict(V10.BASIS_P, trend="btc_200t"),
    "nur Long": dict(V10.BASIS_P),
    "beide Richtungen (v9)": dict(V10.BASIS_P, seite="beide"),
}
REGELN = {
    "zwei_stufen": {"ziele": [0.10, 0.05], "tag": 0.05, "gesamt": 0.10, "nachlaufend": False},
    "eine_stufe": {"ziele": [0.10], "tag": 0.04, "gesamt": 0.06, "nachlaufend": True},
}
RISIKO = [0.005, 0.0075, 0.01, 0.015, 0.02]


def trades_sammeln(DS, p):
    T = []
    for c, D in DS.items():
        aus, ren, rich, ein = V10.v10_trades(D, p)
        h, l, cc = (np.asarray(D[k], float) for k in ("h", "l", "c"))
        vor = np.r_[cc[0], cc[:-1]]
        atr = pd.Series(np.maximum(h - l, np.maximum(np.abs(h - vor), np.abs(l - vor)))).rolling(14).mean().to_numpy()
        tD = D["t"].values.astype("datetime64[ms]").astype(np.int64)
        for a, x, rr, e in zip(aus, ren, rich, ein):
            if a < 0 or not np.isfinite(atr[e]) or atr[e] <= 0:
                continue
            sd = p["k_stop"] * atr[e] / cc[e]                       # Abstand zum Anfangsstopp in %
            T.append({"ein": int(tD[e]) + 4 * 3_600_000, "aus": int(tD[a]) + 4 * 3_600_000, "r_stop": float(x) / sd,
                      "mae_stop": VB._mae(D, e, a, rr) / sd})
    return sorted(T, key=lambda t: t["ein"])


def challenge(T, start, ende, risiko, R, ziele, funded_tage=180):
    """Ergebnis: ('bestanden', tage, auszahlung) oder ('gebrochen', tage, 0) oder ('offen', tage, 0)."""
    kap = 1.0
    stufe = 0
    basis = 1.0
    hoch = 1.0
    t_bestanden = None
    offen = []
    ev = [t for t in T if t["ein"] >= start]
    i = 0
    tag = start
    while tag < ende:
        tag_ende = tag + TAG
        while i < len(ev) and ev[i]["ein"] < tag_ende:
            offen.append(ev[i])
            i += 1
        tag_start_kap = kap
        schlimm = sum(min(0.0, -t["mae_stop"]) * risiko for t in offen)        # alle offenen gleichzeitig am Tiefpunkt
        fertig = [t for t in offen if t["aus"] < tag_ende]
        for t in fertig:
            kap += t["r_stop"] * risiko
            offen.remove(t)
        tief = min(kap, tag_start_kap) + schlimm
        grenze_ges = (hoch if R["nachlaufend"] else basis) * (1 - R["gesamt"])
        if R["nachlaufend"]:
            grenze_ges = min(grenze_ges, basis)                                  # nachlaufend höchstens bis zum Start
        if tief < tag_start_kap - R["tag"] * basis or tief < grenze_ges:
            return ("gebrochen" if t_bestanden is None else "funded_gebrochen", (tag - start) / TAG, 0.0)
        hoch = max(hoch, kap)
        if t_bestanden is None and stufe < len(ziele) and kap >= basis * (1 + ziele[stufe]) and not offen:
            stufe += 1
            if stufe == len(ziele):
                t_bestanden = tag
            kap, basis, hoch = 1.0, 1.0, 1.0                                     # neue Stufe startet frisch
        if t_bestanden is not None and tag - t_bestanden >= funded_tage * TAG:
            return ("bestanden", (t_bestanden - start) / TAG, max(0.0, kap - 1.0) * 0.8)
        tag = tag_ende
    return ("offen" if t_bestanden is None else "bestanden_kurz", (tag - start) / TAG, 0.0)


def main():
    roh = daten.alles(("4h",))
    from main import arrays
    DS = {c: arrays(v["df"], v["f"], "4h") for c, v in roh["4h"].items() if c in E.COINS}
    ref = DS["BTC"]
    for D in DS.values():
        D["btc_c"] = pd.Series(ref["c"], index=ref["t"]).reindex(D["t"]).ffill().to_numpy()
    t_ref = ref["t"].values.astype("datetime64[ms]").astype(np.int64)
    bt = ref["bars_tag"]
    cut = int(t_ref[min(len(t_ref) - 1, E.ENTWICKLUNG_JAHRE * 365 * bt)])
    ende = int(t_ref[-1])
    erster = int(t_ref[0]) + 210 * TAG
    for sn, p in STRATEGIEN.items():
        T = trades_sammeln(DS, p)
        print(f"STRAT {sn}: {len(T)} Trades, im Schnitt {np.mean([t['r_stop'] for t in T]):.2f} R je Trade, "
              f"Treffer {np.mean([t['r_stop'] > 0 for t in T]):.0%}", flush=True)
        for rn, R in REGELN.items():
            for risiko in RISIKO:
                for zeitraum, (a, b) in (("2020–24", (erster, cut)), ("ab Sep 24", (cut, ende))):
                    starts = list(range(a, b - 30 * TAG, 7 * TAG))
                    erg = [challenge(T, s, ende, risiko, R, R["ziele"]) for s in starts]
                    n = len(erg)
                    best = [e for e in erg if e[0].startswith("bestanden")]
                    gebr = [e for e in erg if e[0] == "gebrochen"]
                    offen = [e for e in erg if e[0] == "offen"]
                    aus = [e[2] for e in erg if e[0] == "bestanden"]
                    fb = sum(1 for e in erg if e[0] == "funded_gebrochen")
                    print(f"ERG {sn[:22]:22s} | {rn:11s} | Risiko {risiko:.2%} | {zeitraum:9s} | Starts {n:3d} | bestanden {len(best) / n:5.1%} "
                          f"(Median {np.median([e[1] for e in best]) if best else float('nan'):5.0f} T) | gebrochen {len(gebr) / n:5.1%} | noch offen {len(offen) / n:5.1%} "
                          f"| funded gebrochen {fb} | Auszahlung Ø {np.mean(aus) if aus else 0:.1%} vom Konto", flush=True)


if __name__ == "__main__":
    main()
