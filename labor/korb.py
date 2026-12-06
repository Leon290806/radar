# -*- coding: utf-8 -*-
"""
Korb-Prüfung: eine Idee mit EINER gemeinsamen Einstellung auf vielen Coins gleichzeitig, Kapital zu gleichen Teilen.

Warum: Ein echter Effekt (z. B. Trendfolge in Krypto) zeigt sich auf vielen Coins; einzeln sind es oft zu wenige Trades,
um ihn vom Zufall zu trennen. Im Korb gibt es viel mehr Trades – aber die Hürde bleibt dieselbe: Für jede Zufallsreihe
werden ALLE Coins unabhängig gemischt und die komplette Suche wiederholt. Gleiche 4 Stufen, gleiche Schwellen wie im Labor.
Festgelegt vor dem ersten Lauf: Coins = Haupt-Coins + Gegenprobe-Coins, gleiche Gewichte, Raster der Idee unverändert.
"""
import numpy as np

import einstellungen as E
import pruefung as PR
import strategien as ST


def _ausrichten(D, idx_ref):
    """Index-Abbildung Coin-Kerze → Position im Referenz-Raster (−1 = nicht vorhanden)."""
    t_ref = np.asarray(D_ref_t(idx_ref))
    t = np.asarray(D["t"].values if hasattr(D["t"], "values") else D["t"])
    pos = np.searchsorted(t_ref, t)
    pos[(pos >= len(t_ref))] = -1
    ok = pos >= 0
    ok[ok] = t_ref[pos[ok]] == t[ok]
    return np.where(ok, pos, -1)


def D_ref_t(idx_ref):
    return idx_ref.values if hasattr(idx_ref, "values") else idx_ref


def matrix_korb(Ds, abb, n_ref, iid, bis=None):
    """Summe der Bar-Renditen aller Coins / Anzahl Coins, auf dem Referenz-Raster. bis = nur die ersten n Referenz-Kerzen."""
    R = W = None
    for D, ab in zip(Ds, abb):
        ks, r, w = ST.matrix(D, iid)
        if R is None:
            R = np.zeros((len(ks), n_ref))
            W = np.zeros((len(ks), n_ref))
        g = ab >= 0
        R[:, ab[g]] += r[:, g] / len(Ds)
        W[:, ab[g]] += w[:, g]
    return ks, R, W


def _schneiden(D, n):
    return {k: (v[:n] if hasattr(v, "__len__") and not isinstance(v, (dict, str)) and len(v) == len(D["c"]) else v) for k, v in D.items() if not k.startswith("_")}


def pruefe_korb(Ds, iid, ref, seed=0):
    """Ds: Liste Coin-Daten (gleiche Zeitebene), ref: Referenz-Coin-Daten (Raster)."""
    idx = ref["t"]
    n = len(ref["c"])
    bt = ref.get("bars_tag", E.BARS_TAG)
    dev = min(n - 1, E.ENTWICKLUNG_JAHRE * 365 * bt)
    t_dev = D_ref_t(idx)[dev]
    abb = [_ausrichten(D, idx) for D in Ds]
    ks, R, W = matrix_korb(Ds, abb, n, iid)
    pfs = PR._pf_matrix(R, W, 0, dev, E.S1_MIN_WECHSEL)
    j = int(np.argmax(pfs))
    roh = PR._pf_matrix(R, W, 0, dev, 0)
    gueltig = W[:, :dev].sum(1) >= E.S1_MIN_WECHSEL
    plateau = float((roh[gueltig] > 1.0).mean()) if gueltig.any() else 0.0
    out = {"idee": iid, "coin": f"Korb ({len(Ds)} Coins)", "bester": ks[j], "stufe": 0,
           "s1": {"pf": round(float(pfs[j]), 3), "plateau": round(plateau, 3), "wechsel": int(W[j, :dev].sum()),
                  "raster": [{"p": k, "pf": round(float(x), 3), "wechsel": int(W[i, :dev].sum())} for i, (k, x) in enumerate(zip(ks, roh))],
                  **{"is_" + k: v for k, v in PR.kennzahlen(R[j, :dev], bt).items()}}}
    ok1 = E.S1_MIN_PF <= pfs[j] <= E.S1_MAX_PF and plateau >= E.S1_MIN_PLATEAU
    out["s1"]["ok"] = bool(ok1)
    if not ok1:
        out["grund"] = ("bestes Ergebnis zu schwach" if pfs[j] < E.S1_MIN_PF else "verdächtig perfekt" if pfs[j] > E.S1_MAX_PF
                        else "nur eine Glücksspitze, kein Plateau")
        return out
    out["stufe"] = 1
    I = ST.IDEEN[iid]
    n2, n4 = I.get("perm_korb", 500), I.get("perm4_korb", 200)
    rng = np.random.default_rng(seed)
    zufall = []
    for _ in range(n2):
        Ps, abb_p = [], []
        for D, ab in zip(Ds, abb):
            m = int(np.searchsorted(D_ref_t(D["t"]), t_dev))          # Coin-Kerzen bis Ende Entwicklungszeitraum
            if m < 50:
                continue
            P = PR.permutieren(_schneiden(D, m + 1), 0, rng)
            Ps.append(P)
            abb_p.append(ab[:m + 1])
        _, Rp, Wp = matrix_korb(Ps, abb_p, n, iid)
        zufall.append(float(PR._pf_matrix(Rp * len(Ps) / len(Ds), Wp, 0, dev, E.S1_MIN_WECHSEL).max()))
    zufall = np.array(zufall)
    p2 = float(((zufall >= pfs[j]).sum() + 1) / (len(zufall) + 1))
    out["s2"] = {"p": round(p2, 4), "zufall": np.round(zufall, 3).tolist(), "echt": round(float(pfs[j]), 3), "ok": bool(p2 < E.S2_MAX_P)}
    if p2 >= E.S2_MAX_P:
        out["grund"] = "funktioniert im Zufall genauso"
        return out
    out["stufe"] = 2
    r, wahl = PR.walk_forward(R, W, dev, n, bt)
    k3 = PR.kennzahlen(r, bt)
    out["s3"] = {**k3, "ok": bool(k3.get("pf", 0) >= E.S3_MIN_PF), "tage": int(len(r) / bt),
                 "wahl": [{"ab": int(t), "p": ks[jj]} for t, jj in wahl], "letzte_wahl": ks[wahl[-1][1]] if wahl else None,
                 "kurve": PR._kurve(ref, dev, r), "halten": round(float(ref["c"][-1] / ref["c"][dev] - 1), 4)}
    if not out["s3"]["ok"]:
        out["grund"] = "Walk-Forward zu schwach"
        return out
    out["stufe"] = 3
    zufall4 = []
    for _ in range(n4):
        Ps = []
        for D in Ds:
            m = int(np.searchsorted(D_ref_t(D["t"]), t_dev))
            Ps.append(PR.permutieren({k: v for k, v in D.items() if not k.startswith("_")}, max(1, min(m, len(D["c"]) - 2)), rng))
        _, Rp, Wp = matrix_korb(Ps, abb, n, iid)
        rp, _ = PR.walk_forward(Rp, Wp, dev, n, bt)
        zufall4.append(ST.pf(rp))
    zufall4 = np.array(zufall4)
    p4 = float(((zufall4 >= k3["pf"]).sum() + 1) / (len(zufall4) + 1))
    grenze = E.S4_MAX_P_LANG if out["s3"]["tage"] >= 730 else E.S4_MAX_P_KURZ
    out["s4"] = {"p": round(p4, 4), "zufall": np.round(zufall4, 3).tolist(), "echt": k3["pf"], "grenze": grenze, "ok": bool(p4 < grenze)}
    if p4 >= grenze:
        out["grund"] = "Walk-Forward auch im Zufall so gut"
        return out
    out["stufe"] = 4
    out["grund"] = "alle 4 Stufen bestanden"
    return out
