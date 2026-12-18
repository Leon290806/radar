# -*- coding: utf-8 -*-
"""
Pivot v9 → v10: Verbesserungs-Suche (Leons Auftrag 15.12.2026: Filter, Indikatoren, Korrelationen, Saisonalität,
Stopp/Ziel/Trailing, nur Long oder beides – „zur Gelddruckmaschine machen“).

Ehrliches Vorgehen, vorab festgelegt:
  1. Ausgangspunkt = v9 nur Long (Pivot 30, ADX > 20, Stopp 2,5 ATR, Trailing 5 ATR), Korb aus 9 Coins, 4h.
  2. Je Baustein EINE Änderung gegenüber dem Ausgangspunkt (Varianten-Liste unten). Bewertet wird zuerst NUR im
     Entwicklungszeitraum (2020 – Aug 2024).
  3. Kombination: je Baustein die im Entwicklungszeitraum beste Einstellung, aber nur wenn sie den Profit-Faktor dort um
     mindestens 3 % hebt und mindestens 60 % der Trades übrig lässt. Daraus entsteht v10 – ohne Blick auf die Jahre danach.
  4. Erst dann: Vorwärtszeitraum (Sep 2024 – heute) für alle Varianten und v10, Hebel-Rechnung, und die volle
     4-Stufen-Labor-Prüfung für die GANZE Varianten-Familie (Zufallstests rechnen die Auswahl unter allen Varianten mit ein).
Öffentliche Logs: nur Kennzahlen. Details verschlüsselt in speicher/v10.enc.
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
import pivot10 as P10  # noqa: E402

ZIEL = os.path.join(WURZEL, "speicher", "v10.enc")

BASIS_P = {"seite": "long", "piv": 30, "adx": 20.0, "k_stop": 2.5, "k_trail": 5.0, "tp_r": 0.0, "be_r": 0.0, "max_bars": 0,
           "trend": "aus", "rsi_max": 0, "wochenende": 1, "funding": "aus", "schwankung": "aus", "btc": "aus", "korr": "aus",
           "sommer": 1, "pause": 8}

BAUSTEINE = {
    "seite": ("Richtung", ["beide"]),
    "piv": ("Pivot-Länge", [20, 40, 50]),
    "adx": ("ADX-Mindestwert", [0.0, 15.0, 25.0, 30.0]),
    "k_stop": ("Anfangsstopp × ATR", [1.5, 2.0, 3.0]),
    "k_trail": ("Trailing × ATR", [3.0, 4.0, 6.0, 8.0]),
    "tp_r": ("Festes Gewinnziel (× Risiko)", [2.0, 3.0, 5.0]),
    "be_r": ("Stopp auf Einstand ab (× Risiko)", [1.0, 2.0]),
    "max_bars": ("Zeitstopp (Kerzen à 4 h)", [30, 90]),
    "trend": ("Trendfilter", ["ema200", "ema_tag50", "coin_200t", "btc_200t"]),
    "rsi_max": ("RSI(14) beim Einstieg höchstens", [75, 85]),
    "wochenende": ("Einstiege am Wochenende", [0]),
    "funding": ("Funding-Filter", ["nicht_ueberhitzt"]),
    "schwankung": ("Schwankungs-Filter", ["nicht_wild", "nicht_tot"]),
    "btc": ("BTC-Bestätigung", ["btc_ueber_ema50"]),
    "korr": ("Korrelation zu BTC", ["eigenstaendig"]),
    "sommer": ("Saison: Einstiege Juni–September", [0]),
    "pause": ("Pause nach Verlust (Kerzen)", [0, 24]),
}


def _varianten():
    out = [dict(BASIS_P, _name="Ausgangspunkt (v9 nur Long)", _baustein="basis")]
    for b, (titel, werte) in BAUSTEINE.items():
        for w in werte:
            out.append(dict(BASIS_P, **{b: w}, _name=f"{titel}: {w}", _baustein=b))
    # Nachtrag 15.12. (nach Blick auf den Bärenmarkt, daher nur Zusatzinfo): Long nur über, Short nur unter dem BTC-200-Tage-Schnitt
    out.append(dict(BASIS_P, seite="beide", trend="btc_200t", _name="Nachtrag: beide Richtungen + BTC-Regime", _baustein="nachtrag"))
    return out


def _ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def masken(D, p):
    """Einstiegs-Masken (long, short) aus den Filter-Bausteinen; nur Daten bis Kerze i."""
    c = np.asarray(D["c"], float)
    m = len(c)
    bt = D["bars_tag"]
    L = np.ones(m, bool)
    S = np.ones(m, bool)
    t = pd.DatetimeIndex(D["t"])
    if p["trend"] != "aus":
        if p["trend"] == "ema200":
            ref, x = _ema(c, 200), c
        elif p["trend"] == "ema_tag50":
            ref, x = _ema(c, 50 * bt), c
        elif p["trend"] == "coin_200t":
            ref, x = pd.Series(c).rolling(200 * bt, min_periods=100 * bt).mean().to_numpy(), c
        else:
            b = np.asarray(D["btc_c"], float)
            ref, x = pd.Series(b).rolling(200 * bt, min_periods=100 * bt).mean().to_numpy(), b
        with np.errstate(invalid="ignore"):
            L &= x > ref
            S &= x < ref
    if p["rsi_max"]:
        d = np.diff(c, prepend=c[0])
        auf = pd.Series(np.maximum(d, 0)).ewm(alpha=1 / 14, adjust=False).mean()
        ab = pd.Series(np.maximum(-d, 0)).ewm(alpha=1 / 14, adjust=False).mean()
        rsi = (100 - 100 / (1 + auf / ab.replace(0, np.nan))).fillna(50).to_numpy()
        L &= rsi <= p["rsi_max"]
        S &= rsi >= 100 - p["rsi_max"]
    if not p["wochenende"]:
        we = t.dayofweek >= 5
        L &= ~we
        S &= ~we
    if p["funding"] != "aus":
        f = pd.Series(np.nan_to_num(np.asarray(D["f"], float))).rolling(3 * bt, min_periods=bt).sum()
        hoch = f.rolling(180 * bt, min_periods=30 * bt).quantile(0.8)
        tief = f.rolling(180 * bt, min_periods=30 * bt).quantile(0.2)
        with np.errstate(invalid="ignore"):
            L &= ~(f > hoch).to_numpy()
            S &= ~(f < tief).to_numpy()
    if p["schwankung"] != "aus":
        h, lo = np.asarray(D["h"], float), np.asarray(D["l"], float)
        vor = np.r_[c[0], c[:-1]]
        tr = np.maximum(h - lo, np.maximum(np.abs(h - vor), np.abs(lo - vor)))
        ap = pd.Series(tr).rolling(14).mean() / pd.Series(c)
        rang = ap.rolling(180 * bt, min_periods=60 * bt).rank(pct=True).to_numpy()
        with np.errstate(invalid="ignore"):
            ok = rang <= 0.8 if p["schwankung"] == "nicht_wild" else rang >= 0.2
        L &= ok
        S &= ok
    if p["btc"] != "aus":
        b = np.asarray(D["btc_c"], float)
        e = _ema(b, 50)
        with np.errstate(invalid="ignore"):
            L &= b > e
            S &= b < e
    if p["korr"] != "aus":
        lr = pd.Series(np.log(c)).diff()
        lb = pd.Series(np.log(np.asarray(D["btc_c"], float))).diff()
        k = lr.rolling(30 * bt, min_periods=10 * bt).corr(lb).to_numpy()
        with np.errstate(invalid="ignore"):
            L &= k < 0.7
            S &= k < 0.7
    if not p["sommer"]:
        so = (t.month >= 6) & (t.month <= 9)
        L &= ~so
        S &= ~so
    return L, S


_CACHE = {}
FILTER = ("trend", "rsi_max", "wochenende", "funding", "schwankung", "btc", "korr", "sommer")


def v10_trades(D, p, offen_lassen=0):
    schl = (id(D["c"]),) + tuple(p[k] for k in FILTER)
    if schl not in _CACHE:
        if len(_CACHE) > 64:
            _CACHE.clear()
        _CACHE[schl] = masken(D, p)
    L, S = _CACHE[schl]
    return P10.pivot10(np.asarray(D["o"], float), np.asarray(D["h"], float), np.asarray(D["l"], float), np.asarray(D["c"], float),
                       int(p["piv"]), float(p["adx"]), {"beide": 0, "long": 1, "short": -1}[p["seite"]], E.KOSTEN,
                       float(p["k_stop"]), float(p["k_trail"]), L, S, float(p["tp_r"]), float(p["be_r"]), int(p["max_bars"]),
                       int(p["pause"]), offen_lassen, int(p.get("pyr_n", 0)), float(p.get("pyr_r", 1.0)))


def pivot_v10(D, p):
    aus_i, ren, _, _ = v10_trades(D, p)
    return list(zip(aus_i.tolist(), ren.tolist()))


def kennz_bars(r):
    """Kennzahlen aus Korb-Renditen (beim Ausstieg abgerechnet)."""
    k = np.cumprod(1 + r)
    dd = float((k / np.maximum.accumulate(k) - 1).min()) if len(k) else 0.0
    return {"rendite": round(float(k[-1] - 1), 4) if len(k) else 0.0, "maxdd": round(dd, 4)}


def main():
    pw = E.PASSWORT
    coins = list(E.COINS)
    roh = daten.alles(("4h",))
    from main import arrays
    DS = {c: arrays(v["df"], v["f"], "4h") for c, v in roh["4h"].items() if c in coins}
    ref = DS["BTC"]
    for c, D in DS.items():
        D["btc_c"] = pd.Series(ref["c"], index=ref["t"]).reindex(D["t"]).ffill().to_numpy()
    n, bt = len(ref["c"]), ref["bars_tag"]
    dev = min(n - 1, E.ENTWICKLUNG_JAHRE * 365 * bt)
    t_ref = ref["t"].values.astype("datetime64[ms]").astype(np.int64)
    coins = [c for c in coins if c in DS]
    Ds = [DS[c] for c in coins]
    abb = [korb._ausrichten(D, ref["t"]) for D in Ds]

    VAR = _varianten()
    ST.IDEEN["pivot_v10_suche"] = {"name": "Pivot v10 Verbesserungs-Suche", "fn": pivot_v10, "art": "trades", "tf": "4h", "korb": True, "perm_korb": 200, "perm4_korb": 100,
                                   "regel": "Familie aller Varianten (je ein Baustein geändert) plus v10.", "verlierer": "wie v9", "liste": VAR}
    t0 = time.time()
    ks, R, W = korb.matrix_korb(Ds, abb, n, "pivot_v10_suche")
    print(f"Matrix: {len(ks)} Varianten in {time.time() - t0:.0f} s", flush=True)

    def stat(j, a, b):
        r = R[j, a:b]
        w = W[j, a:b]
        neg = -r[r < 0].sum()
        return {"pf": round(float(r[r > 0].sum() / neg), 3) if neg > 0 else None, "trades": int(w.sum()), **kennz_bars(r)}

    tab = []
    for j, p in enumerate(ks):
        tab.append({"name": p["_name"], "baustein": p["_baustein"], "entw": stat(j, 0, dev), "vorw": stat(j, dev, n)})
    b0 = tab[0]
    # 3. Kombination nur aus dem Entwicklungszeitraum
    v10 = dict(BASIS_P)
    gewaehlt = []
    for b in BAUSTEINE:
        kand = [(j, x) for j, x in enumerate(tab) if x["baustein"] == b and x["entw"]["pf"] and b0["entw"]["pf"]
                and x["entw"]["pf"] >= b0["entw"]["pf"] * 1.03 and x["entw"]["trades"] >= 0.6 * b0["entw"]["trades"]]
        if kand:
            j, x = max(kand, key=lambda z: z[1]["entw"]["pf"])
            v10[b] = ks[j][b]
            gewaehlt.append(x["name"])
    print("V10 gewählt (nur aus 2020–Aug 2024):", json.dumps(gewaehlt, ensure_ascii=False), flush=True)
    ST.IDEEN["pivot_v10_suche"]["liste"] = VAR + [dict(v10, _name="v10 (Kombination)", _baustein="v10")]
    ks, R, W = korb.matrix_korb(Ds, abb, n, "pivot_v10_suche")
    tab.append({"name": "v10 (Kombination)", "baustein": "v10", "entw": stat(len(ks) - 1, 0, dev), "vorw": stat(len(ks) - 1, dev, n)})
    for x in tab:
        print(f"VAR {x['name'][:44]:44s} | Entw. PF {x['entw']['pf']} n {x['entw']['trades']} | Vorw. PF {x['vorw']['pf']} n {x['vorw']['trades']} "
              f"R {x['vorw']['rendite']:+.1%} DD {x['vorw']['maxdd']:.1%}", flush=True)

    # Hebel für Ausgangspunkt und v10 (Vorwärtszeitraum, mit Liquidation je Position)
    cut, ende = int(t_ref[dev]), int(t_ref[-1])
    heb = {}
    for name, p in (("basis", BASIS_P), ("v10", v10)):
        T = []
        for c, D in zip(coins, Ds):
            aus, ren, rich, ein = v10_trades(D, p)
            tD = D["t"].values.astype("datetime64[ms]").astype(np.int64)
            for a, x, rr, e in zip(aus, ren, rich, ein):
                if a < 0 or tD[a] < cut:
                    continue
                T.append({"coin": c, "r": int(rr), "ein_ms": int(tD[e] + 4 * 3_600_000), "aus_ms": int(tD[a] + 4 * 3_600_000), "ein": float(D["c"][e]),
                          "ren": float(x), "mae": VB._mae(D, e, a, rr), "funding": round(-float(rr) * float(np.nansum(D["f"][e + 1:a + 1])), 5)})
        h = VB.hebel_rechnung(T, len(coins))
        heb[name] = {k: h.get(k) for k in ("max_gewinn", "max_ohne_liquidation", "empfehlung", "tabelle")}
        print(f"HEBEL {name}:", json.dumps({k: h.get(k) for k in ("max_ohne_liquidation", "empfehlung")}), flush=True)

    # 4. Volle Labor-Prüfung der ganzen Familie (Auswahl-Strafe eingerechnet)
    pr = korb.pruefe_korb(Ds, "pivot_v10_suche", ref, seed=11)
    kurz = {"stufe": pr["stufe"], "grund": pr.get("grund"), "s1_pf": pr["s1"]["pf"], "plateau": pr["s1"]["plateau"],
            "s2_p": (pr.get("s2") or {}).get("p"), "s3_pf": (pr.get("s3") or {}).get("pf"), "s4_p": (pr.get("s4") or {}).get("p")}
    print("LABOR Familie:", json.dumps(kurz), flush=True)
    B = {"stand": int(time.time() * 1000), "basis": BASIS_P, "bausteine": {k: v[0] for k, v in BAUSTEINE.items()}, "v10": v10, "gewaehlt": gewaehlt,
         "tabelle": tab, "hebel": heb, "pruefung": {k: v for k, v in pr.items() if k != "s1"} | {"s1": {k: v for k, v in pr["s1"].items() if k != "raster"}},
         "entwicklung_bis": cut, "ende": ende}
    schutz.journal_speichern(B, ZIEL, pw)
    print("gespeichert")


if __name__ == "__main__":
    main()
