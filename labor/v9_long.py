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
import pandas as pd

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


def trades_bauen(Ds, abb, coins, ks, abschnitte):
    """abschnitte: [(von, bis, j)] im Referenz-Raster – Trades, deren Ausstieg im Abschnitt liegt, mit Einstellung ks[j]."""
    cache, T = {}, []
    for t0, t1, j in abschnitte:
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
    return T


def kurve_hebel(T, DS, start_ms, ende_ms, n_coins, L, mit_funding=True):
    """Tägliche Kapitalkurve mit Hebel L: jede Position bekommt beim Einstieg 1/n des Kapitals als isolierte Sicherheit,
    Positionsgröße L × Sicherheit. Liquidation (Sicherheit weg), wenn L × schlimmste Gegenbewegung ≥ 99,5 %.
    Offene Positionen täglich zum Schluss bewertet, Verlust je Position höchstens die Sicherheit. Funding × L abgezogen."""
    tage = pd.date_range(pd.to_datetime(start_ms, unit="ms").normalize(), pd.to_datetime(ende_ms, unit="ms").normalize(), freq="1D")
    schluss = {c: pd.Series(D["c"], index=pd.DatetimeIndex(D["t"])).resample("1D").last().ffill().reindex(tage, method="ffill") for c, D in DS.items()}
    ev = sorted(T, key=lambda t: t["ein_ms"])
    kap, offen, i, pkt, liq = 1.0, [], 0, [], 0
    def ergebnis(tr):
        if L * tr["mae"] >= 1 - VB.WARTUNG:
            return -1.0, True
        return max(-1.0, L * (tr["ren"] + (tr["funding"] if mit_funding else 0.0))), False
    for d in tage:
        d_ende = int((d + pd.Timedelta(days=1)).value // 10 ** 6)
        for o in [o for o in offen if o[0]["aus_ms"] <= d_ende]:
            e, l_ = ergebnis(o[0])
            kap += o[1] * e
            liq += l_
            offen.remove(o)
        while i < len(ev) and ev[i]["ein_ms"] <= d_ende:
            tr = ev[i]
            frei = kap - sum(a for _, a in offen)
            anteil = min(kap / n_coins, max(frei, 0.0))
            if tr["aus_ms"] <= d_ende:
                e, l_ = ergebnis(tr)
                kap += anteil * e
                liq += l_
            else:
                offen.append((tr, anteil))
            i += 1
        wert = kap
        for tr, anteil in offen:
            px = schluss[tr["coin"]].get(d)
            if px is not None and np.isfinite(px):
                wert += anteil * max(-1.0, L * tr["r"] * (px / tr["ein"] - 1))
        pkt.append([int(d_ende), round(float(max(wert, 0.0)), 6)])
    return pkt, liq


def halten_hebel(t, rel, L):
    """Kaufen und Halten mit Hebel L (isoliert, ohne Nachschießen): Wert 1 + L × (Kurs/Start − 1), liquidiert bei ≤ 0,5 %."""
    out, tot = [], False
    for x in rel:
        if x is None or tot:
            out.append(0.0 if tot else None)
            continue
        w = 1 + L * (x - 1)
        if w <= VB.WARTUNG:
            tot = True
            w = 0.0
        out.append(round(w, 4))
    return out


def quartale(t, serien):
    """Rendite je Kalenderquartal für mehrere Tagesreihen (gleiche Zeitachse t)."""
    idx = pd.to_datetime(np.asarray(t, np.int64), unit="ms")
    df = pd.DataFrame({k: pd.Series([np.nan if v is None else v for v in s], index=idx) for k, s in serien.items()}).ffill()
    q = df.groupby(df.index.to_period("Q")).agg(["first", "last"])
    out = []
    for per in q.index:
        z = {"q": str(per)}
        for k in serien:
            a, b = q.loc[per, (k, "first")], q.loc[per, (k, "last")]
            z[k] = round(float(b / a - 1), 4) if a and np.isfinite(a) and np.isfinite(b) and a > 0 else None
        out.append(z)
    return out


def jahres_pf(m, ks, j, t_ref, dev):
    """PF der besten Entwicklungs-Einstellung je Kalenderjahr im Entwicklungszeitraum – hängt der Vorteil an einem Bullenjahr?"""
    jahr = (t_ref[:dev].astype("datetime64[ms]").astype("datetime64[Y]").astype(int) + 1970)
    out = {}
    for y in np.unique(jahr):
        idx = np.where(jahr == y)[0]
        r = m["R"][j, idx[0]:idx[-1] + 1]
        out[str(int(y))] = {"pf": round(ST.pf(r), 3) if (r < 0).any() else None, "summe": round(float(r.sum()), 4)}
    return out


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
    gl = (L_["W"][:, :dev].sum(1) >= E.S1_MIN_WECHSEL / 2) & (S_["W"][:, :dev].sum(1) >= E.S1_MIN_WECHSEL / 2)   # beide Richtungen mit genug Trades
    for x in (L_, S_, M["beide"]):
        x["dev_pf"] = x["dev_pf"][gl]
        x["teil"] = {g: v[gl] for g, v in x["teil"].items()}
    vorher = {"einstellungen": int(gl.sum()),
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
    V, TT = {}, {}
    for name, m in M.items():
        ks = m["ks"]
        r_wf, wahl = PR.walk_forward(m["R"], m["W"], dev, n, bt)
        T = trades_bauen(Ds, abb, coins, ks, [(t0, min(n - 1, t0 + 30 * bt), j) for t0, j in wahl])
        T.sort(key=lambda t: t["aus_ms"])
        k = VB.kurve_mtm(T, DSc, cut, ende, nc)
        kf = VB.kurve_mtm(T, DSc, cut, ende, nc, mit_funding=True)
        TT[name] = T
        V[name] = {"wf_pf": round(ST.pf(r_wf), 3), "kurve": k, "kurve_funding": kf,
                   "kennzahlen": VB.kennzahlen_tage(*zip(*k)), "kennzahlen_funding": VB.kennzahlen_tage(*zip(*kf)),
                   "trades": VB.kennzahlen_trades(T), "hebel": VB.hebel_rechnung(T, nc),
                   "letzte_wahl": ks[wahl[-1][1]] if wahl else None,
                   "jahre_entwicklung": jahres_pf(m, ks, int(np.argmax(PR._pf_matrix(m["R"], m["W"], 0, dev, E.S1_MIN_WECHSEL))), t_ref, dev),
                   "haeufigste": max(({json.dumps(ks[j], sort_keys=True) for _, j in wahl}), key=lambda s: sum(json.dumps(ks[j], sort_keys=True) == s for _, j in wahl))}
        kz, tk, h = V[name]["kennzahlen"], V[name]["trades"], V[name]["hebel"]
        print(f"VORWAERTS {name}: WF-PF {V[name]['wf_pf']} | Rendite {kz['rendite']:+.1%} | pro Jahr {kz['jahr']:+.1%} | maxDD {kz['maxdd']:.1%} | "
              f"Sortino {kz['sortino']} | Omega {kz['omega']} | Trades {tk['n']} | Treffer {tk['trefferquote']:.0%} | "
              f"mit Funding {V[name]['kennzahlen_funding']['rendite']:+.1%}", flush=True)
        print(f"HEBEL {name}:", json.dumps({x: h.get(x) for x in ("max_gewinn", "max_ohne_liquidation", "empfehlung")}), flush=True)

    # 4. Hebel gegen Kaufen und Halten (nur Long), mit Funding und Liquidation
    VV = VB.vergleich(DS, coins, ref, cut, ende)
    tl = TT["long"]
    HB = {"stufen": {}, "kurven": {}}
    for L in (1.0, 2.0, 2.75, 4.25):
        k, liq = kurve_hebel(tl, DSc, cut, ende, nc, L)
        kz = VB.kennzahlen_tage(*zip(*k))
        r_l = np.array([-1.0 if L * t["mae"] >= 1 - VB.WARTUNG else max(-1.0, L * t["ren"]) for t in tl])
        HB["stufen"][str(L)] = kz | {"liquidationen": liq, "pf_trades": round(ST.pf(r_l), 3)}
        HB["kurven"][str(L)] = k
        print(f"HEBEL-KURVE nur Long {L}×: Rendite {kz['rendite']:+.1%} | pro Jahr {kz['jahr']:+.1%} | maxDD {kz['maxdd']:.1%} | Sortino {kz['sortino']} | "
              f"Calmar {kz['calmar']} | Liq {liq} | PF der Trades {ST.pf(r_l):.3f}", flush=True)
    halten = {}
    for nm, key in (("BTC", "btc"), ("Korb", "korb_halten"), ("ETH", "eth")):
        for L in (1.0, 2.0):
            ser = halten_hebel(VV["t"], VV.get(key) or [], L)
            if not ser or all(x is None for x in ser):
                continue
            kz = VB.kennzahlen_tage(VV["t"], [np.nan if x is None else max(x, 1e-9) for x in ser])
            halten[f"{nm} {L:g}×"] = kz | {"liquidiert": bool(ser[-1] == 0.0)}
            print(f"HALTEN {nm} {L:g}×: Rendite {kz.get('rendite', 0):+.1%} | maxDD {kz.get('maxdd', 0):.1%} | liquidiert {ser[-1] == 0.0}", flush=True)
    if VV.get("nasdaq"):
        halten["Nasdaq 1×"] = VB.kennzahlen_tage(VV["t"], [np.nan if x is None else x for x in VV["nasdaq"]])
    HB["halten"] = halten
    def tageswert(K):
        dct = {pd.to_datetime(a, unit="ms").normalize(): b for a, b in K}
        return [dct.get(pd.to_datetime(x, unit="ms").normalize()) for x in VV["t"]]
    qs = quartale(VV["t"], {"long_1": tageswert(HB["kurven"]["1.0"]), "long_275": tageswert(HB["kurven"]["2.75"]),
                            "btc": VV["btc"], "korb": VV["korb_halten"]})
    HB["quartale"] = qs
    besser = sum(1 for z in qs if z["long_1"] is not None and z["btc"] is not None and z["long_1"] > z["btc"])
    print(f"QUARTALE: nur Long 1× besser als BTC halten in {besser} von {len(qs)} Quartalen; "
          f"Long 1× im Minus in {sum(1 for z in qs if (z['long_1'] or 0) < 0)} Quartalen", flush=True)
    # Hebel-Empfehlung auf den Entwicklungsjahren nachprüfen (für den Hebel sind 2020–24 ungesehene Daten)
    j_dev = int(np.argmax(PR._pf_matrix(M["long"]["R"], M["long"]["W"], 0, dev, E.S1_MIN_WECHSEL)))
    t_dev = trades_bauen(Ds, abb, coins, M["long"]["ks"], [(0, dev, j_dev)])
    hd = VB.hebel_rechnung(t_dev, nc)
    HB["entwicklung"] = {"tabelle": [x for x in hd.get("tabelle", []) if x["hebel"] in (1, 1.5, 2, 2.5, 3, 4, 5)],
                         "max_ohne_liquidation": hd.get("max_ohne_liquidation"), "schlimmste_gegenbewegung": hd.get("schlimmste_gegenbewegung")}
    for L_ in (2.0, 2.75, 4.25):
        _, liq_d = kurve_hebel(t_dev, DSc, int(t_ref[0]), cut, nc, L_)
        HB["entwicklung"][f"liq_{L_}"] = liq_d
    print("ENTWICKLUNG 2020–24 Hebel (nur Long, beste Einstellung):", json.dumps({k: v for k, v in HB["entwicklung"].items() if k != "tabelle"}),
          json.dumps([(x["hebel"], x["rendite"], x["maxdd"], x["liquidationen"]) for x in HB["entwicklung"]["tabelle"]]), flush=True)
    vk = VB.vergleich(DS, coins, ref, int(t_ref[0]), cut)
    HB["entwicklung"]["btc_halten"] = round(float(next(x for x in reversed(vk["btc"]) if x is not None) - 1), 4)
    HB["entwicklung"]["korb_halten"] = round(float(next(x for x in reversed(vk["korb_halten"]) if x is not None) - 1), 4)
    print("ENTWICKLUNG halten: BTC", HB["entwicklung"]["btc_halten"], "Korb", HB["entwicklung"]["korb_halten"], flush=True)

    # 2. Volle 4-Stufen-Prüfung für „nur Long“ (gleiche Hürden wie im Labor)
    pr = korb.pruefe_korb(Ds, "pivot_v9_long", ref, seed=7)
    kurz = {"stufe": pr["stufe"], "grund": pr.get("grund"), "s1_pf": pr["s1"]["pf"], "plateau": pr["s1"]["plateau"],
            "s2_p": (pr.get("s2") or {}).get("p"), "s3_pf": (pr.get("s3") or {}).get("pf"), "s4_p": (pr.get("s4") or {}).get("p")}
    print("LABOR nur Long:", json.dumps(kurz), flush=True)
    for name in VARIANTEN:
        print(f"JAHRE {name}:", json.dumps(V[name]["jahre_entwicklung"]), flush=True)
    # Diagnose: Stufen 2–4 trotzdem rechnen, obwohl Stufe 1 den Deckel „PF ≤ 3“ reißt (zählt NICHT als bestanden)
    diag = None
    if pr.get("grund") == "verdächtig perfekt":
        alt = E.S1_MAX_PF
        E.S1_MAX_PF = 1e9
        try:
            dg = korb.pruefe_korb(Ds, "pivot_v9_long", ref, seed=7)
        finally:
            E.S1_MAX_PF = alt
        diag = {k: v for k, v in dg.items() if k not in ("s1",)}
        print("DIAGNOSE nur Long (Deckel ignoriert):", json.dumps({"stufe": dg["stufe"], "grund": dg.get("grund"),
              "s2_p": (dg.get("s2") or {}).get("p"), "s2_zufall_max": max((dg.get("s2") or {}).get("zufall") or [0]),
              "s3_pf": (dg.get("s3") or {}).get("pf"), "s4_p": (dg.get("s4") or {}).get("p")}), flush=True)

    B = {"stand": int(time.time() * 1000), "coins": coins, "entwicklung_bis": cut, "ende": ende, "vorher": vorher,
         "pruefung_long": {k: v for k, v in pr.items() if k not in ("s1",)} | {"s1": {k: v for k, v in pr["s1"].items() if k != "raster"}},
         "varianten": V, "diagnose_long": diag, "hebel_test": HB,
         "vergleich": VV}
    schutz.journal_speichern(B, ZIEL, pw)
    print("gespeichert")


if __name__ == "__main__":
    main()
