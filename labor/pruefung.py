# -*- coding: utf-8 -*-
"""
Die 4 Prüfstufen. Kennzahl überall: Profit-Faktor (PF) der Bar-Renditen nach Kosten und Funding.

  1  In-Sample: alle Einstellungen auf den ersten 4 Jahren. Bestes Ergebnis gut, aber nicht verdächtig perfekt,
     und ein Plateau (viele Einstellungen im Plus) statt einer Glücksspitze.
  2  Permutation: 1.000-mal die Kerzen des Entwicklungszeitraums zufällig neu zusammensetzen (Lücken zwischen den
     Kerzen und Kerzen-Inneres getrennt gemischt – gleicher Start, gleiches Ende, gleiche Statistik, aber ohne jedes
     echte Muster) und jedes Mal neu optimieren. p = Anteil der Zufallsreihen, die mindestens so gut sind.
  3  Walk-Forward: auf den letzten 4 Jahren optimieren, 30 Tage handeln, weiterschieben – wie im echten Leben.
  4  Walk-Forward-Permutation: nur die Daten nach dem ersten Trainingsfenster mischen, Walk-Forward 200-mal wiederholen.
"""
import numpy as np

import einstellungen as E
import strategien as ST


def permutieren(D, von, rng):
    """Bar-Permutation ab Index von (davor bleibt alles echt)."""
    o, h, l, c = (np.log(D[k]) for k in "ohlc")
    n = len(c)
    lueck = o[von + 1:] - c[von:-1]                  # Abstand Eröffnung zu vorigem Schluss
    hi, lo, sc = h[von + 1:] - o[von + 1:], l[von + 1:] - o[von + 1:], c[von + 1:] - o[von + 1:]
    a, b = rng.permutation(len(lueck)), rng.permutation(len(lueck))
    lueck, hi, lo, sc = lueck[a], hi[b], lo[b], sc[b]
    no, nh, nl, nc = o.copy(), h.copy(), l.copy(), c.copy()
    nc[von + 1:] = c[von] + np.cumsum(lueck + sc)                 # Schluss = voriger Schluss + Lücke + Kerzen-Körper
    no[von + 1:] = nc[von:n - 1] + lueck
    nh[von + 1:], nl[von + 1:] = no[von + 1:] + hi, no[von + 1:] + lo
    P = dict(D)
    P.update({"o": np.exp(no), "h": np.exp(nh), "l": np.exp(nl), "c": np.exp(nc)})
    return P


def _analysiert(n):
    try:
        import radar_zaehler
        radar_zaehler.analysiert(n)
    except Exception:
        pass


def _pf_matrix(R, W, a, b, min_wechsel):
    """PF je Einstellung im Bereich [a, b); Einstellungen mit zu wenig Wechseln zählen nicht."""
    T = R[:, a:b]
    _analysiert(T.size)
    g = np.where(T > 0, T, 0).sum(1)
    v = -np.where(T < 0, T, 0).sum(1)
    pfs = np.where(v > 0, g / np.maximum(v, 1e-12), 0.0)
    pfs[W[:, a:b].sum(1) < min_wechsel] = 0.0
    return pfs


def bester_pf(D, iid, a, b):
    _, R, W = ST.matrix(D, iid)
    return float(_pf_matrix(R, W, a, b, E.S1_MIN_WECHSEL).max())


def walk_forward(R, W, start, n, bars_tag=E.BARS_TAG):
    _analysiert(R[:, start:n].size)
    """Je Schritt die Einstellung mit dem besten PF auf den letzten WF_FENSTER Kerzen wählen und WF_SCHRITT Kerzen handeln.
    Rückgabe: Bar-Renditen außerhalb der Stichprobe und gewählte Einstellung je Schritt."""
    oos, wahl = [], []
    fenster, schritt = 4 * 365 * bars_tag, 30 * bars_tag
    min_w = E.S1_MIN_WECHSEL * fenster / max(start, 1)              # gleiche Wechsel-Dichte wie im Entwicklungszeitraum
    for t in range(start, n - 1, schritt):
        j = int(np.argmax(_pf_matrix(R, W, max(0, t - fenster), t, min_w)))
        oos.append(R[j, t:min(n - 1, t + schritt)])
        wahl.append((t, j))
    return (np.concatenate(oos) if oos else np.array([])), wahl


def wf_pf(D, iid, start, bars_tag=E.BARS_TAG):
    _, R, W = ST.matrix(D, iid)
    r, _ = walk_forward(R, W, start, len(D["c"]), bars_tag)
    return ST.pf(r)


def kennzahlen(r, bars_tag=E.BARS_TAG):
    if len(r) == 0:
        return {}
    eq = np.exp(np.cumsum(r))
    jahre = len(r) / (365 * bars_tag)
    return {"pf": round(ST.pf(r), 3), "rendite": round(float(eq[-1] - 1), 4), "jahr": round(float(eq[-1] ** (1 / jahre) - 1), 4) if jahre > 0 else None,
            "maxdd": round(float((eq / np.maximum.accumulate(eq) - 1).min()), 4),
            "sharpe": round(float(r.mean() / r.std() * np.sqrt(365 * bars_tag)), 2) if r.std() > 0 else None}


def pruefe(D, iid, seed=0):
    """Eine Idee auf einem Coin durch alle Stufen. Stoppt an der ersten nicht bestandenen Stufe."""
    n = len(D["c"])
    bt = D.get("bars_tag", E.BARS_TAG)
    dev = min(n - 1, E.ENTWICKLUNG_JAHRE * 365 * bt)
    I = ST.IDEEN[iid]
    n2, n4 = I.get("perm", E.S2_PERMUTATIONEN), I.get("perm4", E.S4_PERMUTATIONEN)
    ks, R, W = ST.matrix(D, iid)
    pfs = _pf_matrix(R, W, 0, dev, E.S1_MIN_WECHSEL)
    j = int(np.argmax(pfs))
    roh = _pf_matrix(R, W, 0, dev, 0)
    gueltig = W[:, :dev].sum(1) >= E.S1_MIN_WECHSEL
    plateau = float((roh[gueltig] > 1.0).mean()) if gueltig.any() else 0.0
    out = {"idee": iid, "bester": ks[j], "stufe": 0,
           "s1": {"pf": round(float(pfs[j]), 3), "plateau": round(plateau, 3), "wechsel": int(W[j, :dev].sum()),
                  "raster": [{"p": k, "pf": round(float(x), 3), "wechsel": int(W[i, :dev].sum())} for i, (k, x) in enumerate(zip(ks, roh))],
                  **{"is_" + k: v for k, v in kennzahlen(R[j, :dev], bt).items()}}}
    s1 = pfs[j] >= E.S1_MIN_PF and pfs[j] <= E.S1_MAX_PF and plateau >= E.S1_MIN_PLATEAU
    out["s1"]["ok"] = bool(s1)
    if not s1:
        out["grund"] = ("bestes Ergebnis zu schwach" if pfs[j] < E.S1_MIN_PF else "verdächtig perfekt" if pfs[j] > E.S1_MAX_PF
                        else "nur eine Glücksspitze, kein Plateau")
        return out
    out["stufe"] = 1
    rng = np.random.default_rng(seed)
    zufall = []
    for _ in range(n2):
        P = permutieren({k: v[:dev + 1] if hasattr(v, "__len__") and not isinstance(v, (dict, str)) and len(v) == n else v
                         for k, v in D.items() if not k.startswith("_")}, 0, rng)
        zufall.append(bester_pf(P, iid, 0, dev))
    zufall = np.array(zufall)
    p2 = float(((zufall >= pfs[j]).sum() + 1) / (len(zufall) + 1))
    out["s2"] = {"p": round(p2, 4), "zufall": np.round(zufall, 3).tolist(), "echt": round(float(pfs[j]), 3), "ok": bool(p2 < E.S2_MAX_P)}
    if p2 >= E.S2_MAX_P:
        out["grund"] = "funktioniert im Zufall genauso"
        return out
    out["stufe"] = 2
    r, wahl = walk_forward(R, W, dev, n, bt)
    k3 = kennzahlen(r, bt)
    out["s3"] = {**k3, "ok": bool(k3.get("pf", 0) >= E.S3_MIN_PF), "tage": int(len(r) / bt),
                 "wahl": [{"ab": int(t), "p": ks[jj]} for t, jj in wahl], "letzte_wahl": ks[wahl[-1][1]] if wahl else None,
                 "kurve": _kurve(D, dev, r), "halten": round(float(D["c"][-1] / D["c"][dev] - 1), 4)}
    if not out["s3"]["ok"]:
        out["grund"] = "Walk-Forward zu schwach"
        return out
    out["stufe"] = 3
    zufall4 = []
    for _ in range(n4):
        P = permutieren({k: v for k, v in D.items() if not k.startswith("_")}, dev, rng)
        zufall4.append(wf_pf(P, iid, dev, bt))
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


def _kurve(D, start, r, punkte=300):
    t = D["t"][start:start + len(r)]
    eq = np.exp(np.cumsum(r)) - 1
    bh = D["c"][start:start + len(r)] / D["c"][start] - 1
    schritt = max(1, len(r) // punkte)
    return [[str(t[i])[:10], round(float(eq[i]), 4), round(float(bh[i]), 4)] for i in range(0, len(r), schritt)]
