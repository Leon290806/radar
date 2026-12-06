# -*- coding: utf-8 -*-
"""
Bericht „Pivot-Ausbruch v9 (Korb)“ für den eigenen Reiter im Smart-Money-Radar.

Baut die Trades der bestandenen Korb-Strategie genau so nach, wie das Labor sie geprüft hat:
  Entwicklung (erste 4 Jahre): die im Labor gewählte beste Einstellung (Rückblick, geschönt – nur zur Einordnung)
  Vorwärtstest (danach): alle 30 Tage die Einstellung, die auf den 4 Jahren davor am besten war (wie Stufe 3)
Je Trade: Coin, Richtung, Ein-/Ausstieg, Rendite nach Gebühren, schlimmste Gegenbewegung (für Hebel/Liquidation),
geschätztes Funding (im Labor-Test nicht enthalten – hier separat ausgewiesen).
Dazu Kennzahlen (Profit-Faktor, Sharpe, Sortino, Omega, Calmar …), Vergleichskurven (BTC, ETH, Nasdaq 100,
Krypto-Korb halten), die Zufallsverteilungen aus Stufe 2/4 und eine Hebel-Rechnung mit Liquidation je Position.
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import requests

BASIS = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(BASIS)
sys.path.insert(0, WURZEL)
sys.path.insert(0, BASIS)
import einstellungen as E  # noqa: E402
import daten  # noqa: E402
import korb  # noqa: E402
import pivot as PV  # noqa: E402
import pruefung as PR  # noqa: E402
import strategien as ST  # noqa: E402
import schutz  # noqa: E402

IDEE = "pivot_v9"
ZIEL = os.path.join(WURZEL, "speicher", "v9_bericht.enc")
LABOR = os.path.join(WURZEL, "speicher", "labor.enc")
WARTUNG = 0.005           # Wartungsmarge: Liquidation, wenn der Verlust die Sicherheit bis auf diesen Rest aufzehrt
HEBEL = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25]


def _trades(D, p):
    v = np.nan_to_num(D.get("v", np.ones(len(D["c"]))))
    aus, ren, rich, ein = PV.pivot_ausbruch(D["o"], D["h"], D["l"], D["c"], v, np.asarray(D["stunde"], np.int64),
                                            int(p["piv"]), int(p["best"]), int(p["ema"]), float(p["adx"]), float(p["vmult"]),
                                            int(p["session"]), int(p["modus"]), {"beide": 0, "long": 1, "short": -1}[p.get("seite", "beide")], E.KOSTEN, float(p.get("k_stop", 1.5)),
                                            float(p.get("k_trail", 3.0)), float(p.get("squeeze", 0.0)), 1)
    return aus, ren, rich, ein


def _mae(D, e, a, r):
    """Schlimmste Gegenbewegung zwischen Einstieg (Schluss Kerze e) und Ausstieg (Kerze a)."""
    if a <= e:
        return 0.0
    ein = D["c"][e]
    if r > 0:
        return max(0.0, float((ein - D["l"][e + 1:a + 1].min()) / ein))
    return max(0.0, float((D["h"][e + 1:a + 1].max() - ein) / ein))


def kennzahlen_tage(eq_t, eq_v):
    """Kennzahlen aus einer Kapitalkurve (Zeit in ms, Wert)."""
    s = pd.Series(np.asarray(eq_v, float), index=pd.to_datetime(np.asarray(eq_t, np.int64), unit="ms")).resample("1D").last().ffill().dropna()
    r = s.pct_change().dropna()
    if len(r) < 5:
        return {}
    jahre = max((s.index[-1] - s.index[0]).days / 365.25, 1e-9)
    cagr = float(s.iloc[-1] / s.iloc[0]) ** (1 / jahre) - 1
    dd = float((s / s.cummax() - 1).min())
    neg = r[r < 0]
    sortino = float(r.mean() / np.sqrt((np.minimum(r, 0) ** 2).mean()) * np.sqrt(365)) if len(neg) else None
    omega = float(r[r > 0].sum() / -neg.sum()) if len(neg) and neg.sum() < 0 else None
    return {"rendite": round(float(s.iloc[-1] / s.iloc[0] - 1), 4), "jahr": round(cagr, 4), "maxdd": round(dd, 4),
            "sharpe": round(float(r.mean() / r.std() * np.sqrt(365)), 2) if r.std() > 0 else None,
            "sortino": round(sortino, 2) if sortino else None, "omega": round(omega, 2) if omega else None,
            "calmar": round(cagr / -dd, 2) if dd < 0 else None, "vola": round(float(r.std() * np.sqrt(365)), 4),
            "tage": int((s.index[-1] - s.index[0]).days), "beste_tag": round(float(r.max()), 4), "schlechtester_tag": round(float(r.min()), 4)}


def kennzahlen_trades(T):
    if not T:
        return {}
    r = np.array([t["ren"] for t in T])
    g, v = r[r > 0], r[r < 0]
    serie, maxs = 0, 0
    for x in r:
        serie = serie + 1 if x < 0 else 0
        maxs = max(maxs, serie)
    dauer = np.array([t["dauer_h"] for t in T])
    return {"n": len(r), "gewinner": int((r > 0).sum()), "verlierer": int((r < 0).sum()), "null": int((r == 0).sum()),
            "trefferquote": round(float((r > 0).mean()), 4), "pf": round(float(g.sum() / -v.sum()), 3) if v.sum() < 0 else None,
            "schnitt": round(float(r.mean()), 5), "schnitt_gewinn": round(float(g.mean()), 5) if len(g) else None,
            "schnitt_verlust": round(float(v.mean()), 5) if len(v) else None,
            "payoff": round(float(g.mean() / -v.mean()), 2) if len(g) and len(v) else None,
            "bester": round(float(r.max()), 4), "schlechtester": round(float(r.min()), 4), "max_verlustserie": maxs,
            "dauer_median_h": round(float(np.median(dauer)), 1), "long": int(sum(1 for t in T if t["r"] > 0)), "short": int(sum(1 for t in T if t["r"] < 0)),
            "pf_long": _pf([t["ren"] for t in T if t["r"] > 0]), "pf_short": _pf([t["ren"] for t in T if t["r"] < 0]),
            "funding_summe": round(float(sum(t["funding"] for t in T)), 4)}


def _pf(r):
    r = np.array(r)
    v = -r[r < 0].sum()
    return round(float(r[r > 0].sum() / v), 3) if v > 0 else None


def kapitalkurve(T, n_coins, start_ms, ende_ms, mit_funding=False):
    """Gleiche Anteile je Coin; Trade-Rendite / Anzahl Coins zum Ausstiegszeitpunkt (wie im Labor-Korb)."""
    pkt = [[start_ms, 1.0]]
    lg = 0.0
    for t in sorted(T, key=lambda x: x["aus_ms"]):
        lg += (t["ren"] + (t["funding"] if mit_funding else 0.0)) / n_coins
        pkt.append([t["aus_ms"], float(np.exp(lg))])
    pkt.append([ende_ms, float(np.exp(lg))])
    return pkt


def kurve_mtm(T, DS, start_ms, ende_ms, n_coins, mit_funding=False):
    """Tägliche Kapitalkurve mit offenen Positionen zum Tagesschluss bewertet. Jede Position bekommt beim Einstieg
    1/n des aktuellen Kapitals (einfache Verzinsung, keine Log-Näherung); Gebühren und ggf. Funding beim Ausstieg."""
    tage = pd.date_range(pd.to_datetime(start_ms, unit="ms").normalize(), pd.to_datetime(ende_ms, unit="ms").normalize(), freq="1D")
    schluss = {c: pd.Series(D["c"], index=pd.DatetimeIndex(D["t"])).resample("1D").last().ffill().reindex(tage, method="ffill")
               for c, D in DS.items()}
    ev = sorted(T, key=lambda t: t["ein_ms"])
    kap = 1.0
    offen = []
    i = 0
    pkt = []
    for d in tage:
        d_ende = int((d + pd.Timedelta(days=1)).value // 10 ** 6)
        # Ausstiege bis Tagesende verbuchen
        for t in [o for o in offen if o[0]["aus_ms"] <= d_ende]:
            tr, anteil = t
            kap += anteil * (tr["ren"] + (tr["funding"] if mit_funding else 0.0))
            offen.remove(t)
        while i < len(ev) and ev[i]["ein_ms"] <= d_ende:
            tr = ev[i]
            if tr["aus_ms"] <= d_ende:                       # am selben Tag rein und raus
                kap += kap / n_coins * (tr["ren"] + (tr["funding"] if mit_funding else 0.0))
            else:
                offen.append((tr, kap / n_coins))
            i += 1
        wert = kap
        for tr, anteil in offen:
            px = schluss[tr["coin"]].get(d)
            if px is not None and np.isfinite(px):
                wert += anteil * tr["r"] * (px / tr["ein"] - 1)
        pkt.append([int(d_ende), round(float(wert), 6)])
    return pkt


def hebel_rechnung(T, n_coins):
    """Hebel L je Position: beim Einstieg bekommt jede Position 1/n des dann vorhandenen Kapitals als eigene Sicherheit
    (isoliert), Positionsgröße = L × Sicherheit. Liquidation, wenn L × schlimmste Gegenbewegung die Sicherheit bis auf die
    Wartungsmarge aufzehrt – dann ist genau diese Sicherheit weg. Abgerechnet wird beim Ausstieg (wie im echten Konto)."""
    if not T:
        return {}
    ev = sorted([(t["ein_ms"], 1, k) for k, t in enumerate(T)] + [(t["aus_ms"], 0, k) for k, t in enumerate(T)])
    tage = max((max(t["aus_ms"] for t in T) - min(t["ein_ms"] for t in T)) / 86_400_000, 1)
    out = []
    for L in HEBEL + [x / 4 for x in range(4, 121) if x / 4 not in HEBEL]:
        frei, sicherheit, top, dd, liq = 1.0, {}, 1.0, 0.0, 0
        for _, art, k in ev:
            t = T[k]
            if art == 1:
                gesamt = frei + sum(sicherheit.values())
                m = gesamt / n_coins
                m = min(m, frei)
                frei -= m
                sicherheit[k] = m
            elif k in sicherheit:
                m = sicherheit.pop(k)
                if L * t["mae"] >= 1 - WARTUNG:
                    liq += 1
                    erg = 0.0
                else:
                    erg = m * (1 + max(-1.0, L * t["ren"]))
                frei += erg
                gesamt = frei + sum(sicherheit.values())
                top = max(top, gesamt)
                dd = min(dd, gesamt / top - 1)
        eq = frei + sum(sicherheit.values())
        out.append({"hebel": L, "rendite": round(eq - 1, 4), "jahr": round(eq ** (365 / tage) - 1, 4) if eq > 0 else -1.0,
                    "maxdd": round(dd, 4), "liquidationen": liq})
    out.sort(key=lambda x: x["hebel"])
    tab = [x for x in out if x["hebel"] in HEBEL]
    bester = max(out, key=lambda x: x["rendite"])
    ohne_liq = [x for x in out if x["liquidationen"] == 0]
    sicher = [x for x in ohne_liq if x["maxdd"] >= -0.35]
    return {"tabelle": tab, "kurve": [[x["hebel"], x["rendite"], x["maxdd"], x["liquidationen"]] for x in out],
            "max_gewinn": bester, "max_ohne_liquidation": max(ohne_liq, key=lambda x: x["hebel"]) if ohne_liq else None,
            "empfehlung": max(sicher, key=lambda x: x["hebel"]) if sicher else None,
            "schlimmste_gegenbewegung": round(max(t["mae"] for t in T), 4), "mae_95": round(float(np.quantile([t["mae"] for t in T], 0.95)), 4)}


def vergleich(DS, coins, ref, start_ms, ende_ms):
    """Vergleichskurven (Wert relativ zum Start) auf Tagesbasis."""
    idx = pd.to_datetime(np.arange(start_ms, ende_ms + 86_400_000, 86_400_000), unit="ms")
    out = {"t": [int(x.value // 10 ** 6) for x in idx]}
    def rel(D):
        s = pd.Series(D["c"], index=pd.DatetimeIndex(D["t"])).resample("1D").last().ffill().reindex(idx, method="ffill")
        a = s.dropna()
        return (s / a.iloc[0]).round(4).where(s.notna()).tolist() if len(a) else [None] * len(idx)
    out["btc"] = rel(DS["BTC"])
    if "ETH" in DS:
        out["eth"] = rel(DS["ETH"])
    korb_h = np.array([[x if x is not None else np.nan for x in rel(DS[c])] for c in coins if c in DS])
    out["korb_halten"] = [round(float(np.nanmean(korb_h[:, i])), 4) if np.isfinite(korb_h[:, i]).any() else None for i in range(korb_h.shape[1])]
    try:
        r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/QQQ", params={"range": "10y", "interval": "1d"},
                         headers={"User-Agent": "Mozilla/5.0 (radar, privat)"}, timeout=30).json()["chart"]["result"][0]
        q = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s").normalize()).dropna()
        q = q[~q.index.duplicated()].reindex(idx, method="ffill")
        a = q.dropna()
        out["nasdaq"] = (q / a.iloc[0]).round(4).where(q.notna()).tolist() if len(a) else None
    except Exception as ex:
        print("Nasdaq nicht geladen:", type(ex).__name__, str(ex)[:80])
        out["nasdaq"] = None
    return out


def main():
    pw = E.PASSWORT
    L = schutz.journal_laden(LABOR, pw)
    X = next((x for x in (L.get("pruefung") or {}).get("ergebnisse", []) if x.get("idee") == IDEE and str(x.get("coin", "")).startswith("Korb")), None)
    if not X:
        print("Kein Korb-Ergebnis im Labor")
        return
    coins = list(E.COINS) + list(E.GEGENPROBE)
    roh = daten.alles(("4h",), {"4h": list(E.GEGENPROBE)})
    from main import arrays
    DS = {c: arrays(v["df"], v["f"], "4h") for c, v in roh["4h"].items()}
    ref = DS["BTC"]
    n = len(ref["c"])
    bt = ref["bars_tag"]
    dev = min(n - 1, E.ENTWICKLUNG_JAHRE * 365 * bt)
    t_ref = ref["t"].values.astype("datetime64[ms]").astype(np.int64)
    Ds = [DS[c] for c in coins if c in DS]
    abb = [korb._ausrichten(D, ref["t"]) for D in Ds]
    ks, R, W = korb.matrix_korb(Ds, abb, n, IDEE)
    r_wf, wahl = PR.walk_forward(R, W, dev, n, bt)
    print(f"Walk-Forward PF {ST.pf(r_wf):.3f} (Labor: {X.get('s3', {}).get('pf')})", flush=True)
    bester_j = ks.index(X["bester"]) if X["bester"] in ks else int(np.argmax(PR._pf_matrix(R, W, 0, dev, E.S1_MIN_WECHSEL)))

    cache = {}
    def tr_von(ci, j):
        if (ci, j) not in cache:
            cache[(ci, j)] = _trades(Ds[ci], ks[j])
        return cache[(ci, j)]

    T = []
    schritt = 30 * bt
    abschnitte = [("Entwicklung", 0, dev, bester_j)] + [("Vorwärtstest", t, min(n - 1, t + schritt), j) for t, j in wahl]
    for phase, a0, a1, j in abschnitte:
        for ci, (D, ab) in enumerate(zip(Ds, abb)):
            aus, ren, rich, ein = tr_von(ci, j)
            tD = D["t"].values.astype("datetime64[ms]").astype(np.int64)
            for a, x, rr, e in zip(aus, ren, rich, ein):
                if a < 0:
                    continue
                pos_ref = ab[a]
                if pos_ref < 0 or not (a0 <= pos_ref < a1):
                    continue
                fund = -float(rr) * float(np.nansum(D["f"][e + 1:a + 1]))
                T.append({"coin": coins[ci], "phase": phase, "r": int(rr), "ein_ms": int(tD[e] + 4 * 3_600_000), "ein": round(float(D["c"][e]), 6),
                          "aus_ms": int(tD[a] + 4 * 3_600_000), "aus": round(float(D["c"][a]), 6), "ren": round(float(x), 5),
                          "mae": round(_mae(D, e, a, rr), 4), "funding": round(fund, 5), "dauer_h": int((a - e) * 4),
                          "param": {k: ks[j][k] for k in ("piv", "adx", "vmult", "k_stop", "k_trail")}})
    T.sort(key=lambda t: t["aus_ms"])
    Tw = [t for t in T if t["phase"] == "Vorwärtstest"]
    Te = [t for t in T if t["phase"] == "Entwicklung"]
    nc = len(Ds)
    start_all, cut, ende = int(t_ref[0]), int(t_ref[dev]), int(t_ref[-1])
    DSc = {c: DS[c] for c in coins if c in DS}
    k_wf = kurve_mtm(Tw, DSc, cut, ende, nc)
    k_wf_f = kurve_mtm(Tw, DSc, cut, ende, nc, mit_funding=True)
    k_all = kurve_mtm(T, DSc, start_all, ende, nc)
    k_dev = kurve_mtm(Te, DSc, start_all, cut, nc)
    log_naeherung = float(np.exp(sum(t["ren"] for t in Tw) / nc) - 1)
    print(f"Nachgebaut: {len(Tw)} Vorwärts-Trades, Kapital {k_wf[-1][1] - 1:+.1%} (Labor-Log-Näherung {log_naeherung:+.1%})", flush=True)
    B = {
        "stand": int(time.time() * 1000), "coins": [c for c in coins if c in DS], "entwicklung_bis": cut, "start": start_all, "ende": ende,
        "labor": {k: X.get(k) for k in ("stufe", "grund", "bester")} | {
            "s1": {k: v for k, v in X["s1"].items() if k != "raster"} | {"raster_pf": [r_["pf"] for r_ in X["s1"].get("raster", [])]},
            "s2": X.get("s2"), "s3": {k: v for k, v in (X.get("s3") or {}).items() if k not in ("kurve",)}, "s4": X.get("s4"),
            "zeit": (L.get("pruefung") or {}).get("zeit"), "regel": ST.IDEEN[IDEE]["regel"]},
        "kurve_vorwaerts": k_wf, "kurve_vorwaerts_funding": k_wf_f, "kurve_gesamt": k_all,
        "vergleich_vorwaerts": vergleich(DS, coins, ref, cut, ende), "vergleich_gesamt": vergleich(DS, coins, ref, start_all, ende),
        "kennzahlen": {"vorwaerts": kennzahlen_tage(*zip(*k_wf)), "vorwaerts_funding": kennzahlen_tage(*zip(*k_wf_f)),
                       "gesamt": kennzahlen_tage(*zip(*k_all)), "entwicklung": kennzahlen_tage(*zip(*k_dev))},
        "labor_log_naeherung": round(log_naeherung, 4),
        "trade_kennzahlen": {"vorwaerts": kennzahlen_trades(Tw), "entwicklung": kennzahlen_trades(Te), "gesamt": kennzahlen_trades(T)},
        "je_coin": {c: kennzahlen_trades([t for t in Tw if t["coin"] == c]) for c in coins},
        "hebel": hebel_rechnung(Tw, nc), "hebel_gesamt": hebel_rechnung(T, nc), "trades": T,
    }
    # Vergleichskennzahlen (BTC/Nasdaq/Korb halten) im Vorwärtszeitraum
    V = B["vergleich_vorwaerts"]
    B["kennzahlen_vergleich"] = {k: kennzahlen_tage(V["t"], [x if x is not None else np.nan for x in V[k]]) for k in ("btc", "eth", "nasdaq", "korb_halten")
                                 if V.get(k) and any(x is not None for x in V[k])}
    schutz.journal_speichern(B, ZIEL, pw)
    print("Bericht gespeichert:", len(T), "Trades,", json.dumps(B["kennzahlen"]["vorwaerts"]))
    print("Hebel:", json.dumps({k: B["hebel"].get(k) for k in ("max_gewinn", "max_ohne_liquidation", "empfehlung", "kelly_position")}))


if __name__ == "__main__":
    main()
