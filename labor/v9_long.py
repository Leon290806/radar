# -*- coding: utf-8 -*-
"""
Pivot-Ausbruch v9: Long gegen Short gegen beide – ehrlich geprüft.

Anlass: Im Vorwärtstest von v9 (Korb, 9 Coins) haben die Long-Trades verdient (PF ≈ 2,9) und die Shorts verloren (PF ≈ 0,7).
Eine Regel NACH so einem Befund zu ändern ist Rückschau-Optimierung. Darum drei Prüfungen:
  1. Hätte man es VORHER wissen können? Long vs. Short nur im Entwicklungszeitraum (vor dem Vorwärtstest),
     über ALLE 96 Einstellungen und getrennt für Haupt-Coins und Gegenprobe-Coins.
  2. Volle Labor-Prüfung (4 Stufen, gleiche Hürden) für „nur Long“ im Korb.
  3. Vorwärtstest-Nachbau wie im v9-Bericht: Kapitalkurve (täglich bewertet), Kennzahlen, Hebel mit Liquidation – je Variante.
Ausgabe in den öffentlichen Logs nur als Kennzahlen; Details verschlüsselt in speicher/v9_long.enc.
"""
import json
import os
import sys
import time

import numpy as np

BASIS = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(BASIS)
sys.path.insert(0, WURZEL)
sys.path.insert(0, BASIS)
import einstellungen as E  # noqa: E402
import daten  # noqa: E402
import korb  # noqa: E402
import pruefung as PR  # noqa: E402
import strategien as ST  # noqa: E402
import schutz  # noqa: E402
import v9_bericht as VB  # noqa: E402

ZIEL = os.path.join(WURZEL, "speicher", "v9_long.enc")
ST.IDEEN["pivot_v9_short"] = dict(ST.IDEEN["pivot_v9_long"], name="Pivot-Ausbruch v9 · nur Short",
                                  grid=dict(ST.IDEEN["pivot_v9_long"]["grid"], seite=["short"]))
VARIANTEN = {"beide": "pivot_v9", "long": "pivot_v9_long", "short": "pivot_v9_short"}


def _pf_vec(R, W, a, b):
    return PR._pf_matrix(R, W, a, b, 0)


def main():
    pw = E.PASSWORT
    coins = list(E.COINS) + list(E.GEGENPROBE)
    roh = daten.alles(("4h",), {"4h": list(E.GEGENPROBE)})
    from main import arrays
    DS = {c: arrays(v["df"], v["f"], "4h") for c, v in roh["4h"].items()}
    ref = DS["BTC"]
    n, bt = len(ref["c"]), ref["bars_tag"]
    dev = min(n - 1, E.ENTWICKLUNG_JAHRE * 365 * bt)
    t_ref = ref["t"].values.astype("datetime64[ms]").astype(np.int64)
    coins = [c for c in coins if c in DS]
    Ds = [DS[c] for c in coins]
    abb = [korb._ausrichten(D, ref["t"]) for D in Ds]
    haupt = [i for i, c in enumerate(coins) if c in E.COINS]
    gegen = [i for i, c in enumerate(coins) if c in E.GEGENPROBE]

    M = {}
    for name, iid in VARIANTEN.items():
        ks, R, W = korb.matrix_korb(Ds, abb, n, iid)
        teil = {}
        for g, idx in (("haupt", haupt), ("gegenprobe", gegen)):
            _, Rg, Wg = korb.matrix_korb([Ds[i] for i in idx], [abb[i] for i in idx], n, iid)
            teil[g] = _pf_vec(Rg, Wg, 0, dev)
        M[name] = {"ks": ks, "R": R, "W": W, "dev_pf": _pf_vec(R, W, 0, dev), "teil": teil}
        print(f"{name}: Matrix fertig", flush=True)

    # 1. Vorher erkennbar? Gleiche Einstellung, nur Richtung verschieden – Entwicklungszeitraum
    L_, S_ = M["long"], M["short"]
    vorher = {
        "anteil_long_besser": round(float((L_["dev_pf"] > S_["dev_pf"]).mean()), 3),
        "median_pf_long": round(float(np.median(L_["dev_pf"])), 3), "median_pf_short": round(float(np.median(S_["dev_pf"])), 3),
        "median_pf_beide": round(float(np.median(M["beide"]["dev_pf"])), 3),
        "anteil_short_ueber_1": round(float((S_["dev_pf"] > 1).mean()), 3), "anteil_long_ueber_1": round(float((L_["dev_pf"] > 1).mean()), 3),
        "gruppen": {g: {"median_long": round(float(np.median(L_["teil"][g])), 3), "median_short": round(float(np.median(S_["teil"][g])), 3),
                        "anteil_long_besser": round(float((L_["teil"][g] > S_["teil"][g]).mean()), 3)} for g in ("haupt", "gegenprobe")},
    }
    print("VORHER (nur Entwicklungszeitraum):", json.dumps(vorher), flush=True)

    # 3. Vorwärtstest-Nachbau je Variante
    cut, ende = int(t_ref[dev]), int(t_ref[-1])
    DSc = {c: DS[c] for c in coins}
    nc = len(Ds)
    V = {}
    for name, m in M.items():
        ks = m["ks"]
        r_wf, wahl = PR.walk_forward(m["R"], m["W"], dev, n, bt)
        cache, T = {}, []
        for t0, j in wahl:
            t1 = min(n - 1, t0 + 30 * bt)
            for ci, (D, ab) in enumerate(zip(Ds, abb)):
                if (ci, j) not in cache:
                    cache[(ci, j)] = VB._trades(D, ks[j])
                aus, ren, rich, ein = cache[(ci, j)]
                tD = D["t"].values.astype("datetime64[ms]").astype(np.int64)
                for a, x, rr, e in zip(aus, ren, rich, ein):
                    if a < 0 or ab[a] < 0 or not (t0 <= ab[a] < t1):
                        continue
                    T.append({"coin": coins[ci], "r": int(rr), "ein_ms": int(tD[e] + 4 * 3_600_000), "aus_ms": int(tD[a] + 4 * 3_600_000),
                              "ein": round(float(D["c"][e]), 6), "aus": round(float(D["c"][a]), 6), "ren": round(float(x), 5),
                              "mae": round(VB._mae(D, e, a, rr), 4), "funding": round(-float(rr) * float(np.nansum(D["f"][e + 1:a + 1])), 5),
                              "dauer_h": int((a - e) * 4)})
        T.sort(key=lambda t: t["aus_ms"])
        k = VB.kurve_mtm(T, DSc, cut, ende, nc)
        kf = VB.kurve_mtm(T, DSc, cut, ende, nc, mit_funding=True)
        V[name] = {"wf_pf": round(ST.pf(r_wf), 3), "kurve": k, "kurve_funding": kf,
                   "kennzahlen": VB.kennzahlen_tage(*zip(*k)), "kennzahlen_funding": VB.kennzahlen_tage(*zip(*kf)),
                   "trades": VB.kennzahlen_trades(T), "hebel": VB.hebel_rechnung(T, nc),
                   "haeufigste": max(({json.dumps(ks[j], sort_keys=True) for _, j in wahl}), key=lambda s: sum(json.dumps(ks[j], sort_keys=True) == s for _, j in wahl))}
        kz, tk, h = V[name]["kennzahlen"], V[name]["trades"], V[name]["hebel"]
        print(f"VORWAERTS {name}: WF-PF {V[name]['wf_pf']} | Rendite {kz['rendite']:+.1%} | pro Jahr {kz['jahr']:+.1%} | maxDD {kz['maxdd']:.1%} | "
              f"Sortino {kz['sortino']} | Omega {kz['omega']} | Trades {tk['n']} | Treffer {tk['trefferquote']:.0%} | "
              f"mit Funding {V[name]['kennzahlen_funding']['rendite']:+.1%}", flush=True)
        print(f"HEBEL {name}:", json.dumps({x: h.get(x) for x in ("max_gewinn", "max_ohne_liquidation", "empfehlung")}), flush=True)

    # 2. Volle 4-Stufen-Prüfung für „nur Long“ (gleiche Hürden wie im Labor)
    pr = korb.pruefe_korb(Ds, "pivot_v9_long", ref, seed=7)
    kurz = {"stufe": pr["stufe"], "grund": pr.get("grund"), "s1_pf": pr["s1"]["pf"], "plateau": pr["s1"]["plateau"],
            "s2_p": (pr.get("s2") or {}).get("p"), "s3_pf": (pr.get("s3") or {}).get("pf"), "s4_p": (pr.get("s4") or {}).get("p")}
    print("LABOR nur Long:", json.dumps(kurz), flush=True)

    B = {"stand": int(time.time() * 1000), "coins": coins, "entwicklung_bis": cut, "ende": ende, "vorher": vorher,
         "pruefung_long": {k: v for k, v in pr.items() if k not in ("s1",)} | {"s1": {k: v for k, v in pr["s1"].items() if k != "raster"}},
         "varianten": V,
         "vergleich": VB.vergleich(DS, coins, ref, cut, ende)}
    schutz.journal_speichern(B, ZIEL, pw)
    print("gespeichert")


if __name__ == "__main__":
    main()
