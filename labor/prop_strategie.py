# -*- coding: utf-8 -*-
"""
Prop-Strategie (Leons Auftrag 16.12.2026): eine Strategie, die auf die Regeln einer Krypto-Prop-Firm zugeschnitten ist.

Idee: Eine Challenge ist eine bezahlte Option – Verlust höchstens die Gebühr, Gewinn = Auszahlungen vom Firmenkonto.
Dafür zählt nicht „möglichst viel Rendite“, sondern: Ziel erreichen, BEVOR eine Verlustgrenze reißt, und das in
überschaubarer Zeit. Deshalb (vorab festgelegt):
  • Signale mit nachgewiesenem Vorteil, aber MEHR Trades als „nur Long“: Pivot v9 mit BTC-Regime
    (Long nur über, Short nur unter dem BTC-200-Tage-Schnitt) – handelt auch im Bärenmarkt; optional auf 15 statt 9 Coins.
  • Puffer-Steuerung: Risiko je Trade = Abstand zur Verlustgrenze / 8 (höchstens r_max), offenes Gesamtrisiko höchstens
    60 % des Tageslimits → die Grenze kann praktisch nur durch Kurslücken reißen.
  • Ziel erreicht → keine neuen Trades mehr (Stufe abschließen).
  • Funded: alle 30 Tage 80 % des Gewinns auszahlen lassen, Konto zurück auf Start.
Bewertung genauer als im ersten Test: offene Trades je Tag mit ihrem echten Tagestief (aus 4h-Kerzen) und Tagesschluss.
Start jeden 7. Tag; Entwicklungsjahre und Vorwärtszeitraum getrennt. Öffentliche Logs: nur Kennzahlen.
"""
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
import v10_suche as V10  # noqa: E402

TAG = 86_400_000
GEBUEHR = {"zwei_stufen": 0.005, "eine_stufe": 0.006}           # grob: 500–600 $ je 100k-Konto

SIGNALE = {
    "A Long + BTC-Filter (9 Coins)": (dict(V10.BASIS_P, trend="btc_200t"), "haupt"),
    "B Long/Short nach BTC-Regime (9 Coins)": (dict(V10.BASIS_P, seite="beide", trend="btc_200t"), "haupt"),
    "C Long/Short nach BTC-Regime (15 Coins)": (dict(V10.BASIS_P, seite="beide", trend="btc_200t"), "alle"),
}
REGELN = {
    "zwei_stufen": {"ziele": [0.10, 0.05], "tag": 0.05, "gesamt": 0.10, "nachlaufend": False},
    "eine_stufe": {"ziele": [0.10], "tag": 0.04, "gesamt": 0.06, "nachlaufend": True},
}
GROESSEN = [("fest", 0.005), ("fest", 0.01), ("puffer", 0.01), ("puffer", 0.02)]


def trades_tage(DS, p):
    """Je Trade: Einstieg-Tag, Ausstieg-Tag, Rendite in R (Vielfache des Anfangsrisikos) und je Tag (Tagestief, Tagesschluss) in R."""
    T = []
    for c, D in DS.items():
        aus, ren, rich, ein = V10.v10_trades(D, p)
        h, l, cc = (np.asarray(D[k], float) for k in ("h", "l", "c"))
        vor = np.r_[cc[0], cc[:-1]]
        atr = pd.Series(np.maximum(h - l, np.maximum(np.abs(h - vor), np.abs(l - vor)))).rolling(14).mean().to_numpy()
        tD = D["t"].values.astype("datetime64[ms]").astype(np.int64) + 4 * 3_600_000          # Schlusszeit der Kerze
        tag = tD // TAG * TAG
        for a, x, rr, e in zip(aus, ren, rich, ein):
            if a < 0 or not np.isfinite(atr[e]) or atr[e] <= 0:
                continue
            sd = p["k_stop"] * atr[e] / cc[e]
            verlauf = {}
            for i in range(e + 1, a + 1):
                schlimm = (l[i] / cc[e] - 1) if rr > 0 else -(h[i] / cc[e] - 1)
                if i == a:                                   # Ausstiegskerze: tiefer als der Ausstiegskurs (Stopp) geht es nicht
                    schlimm = max(schlimm, float(x) + 2 * E.KOSTEN)
                schl = rr * (cc[i] / cc[e] - 1)
                d = int(tag[i])
                w, _ = verlauf.get(d, (np.inf, 0.0))
                verlauf[d] = (min(w, schlimm / sd), schl / sd)
            T.append({"ein": int(tD[e]), "aus": int(tD[a]), "r": float(x) / sd, "tage": verlauf, "coin": c})
    return sorted(T, key=lambda t: t["ein"])


def lauf(T, start, ende, R, art, r_max, funded_tage=180):
    ziele = R["ziele"]
    stufe, basis = 0, 1.0
    real, hoch_eod = 1.0, 1.0
    offen = []                       # (trade, risiko)
    i = 0
    while i < len(T) and T[i]["ein"] < start:
        i += 1
    t_best, ausgezahlt, letzte_ausz = None, 0.0, None
    tag = start // TAG * TAG
    while tag < ende:
        t_e = tag + TAG
        # Stand zu Tagesbeginn (inkl. offener Positionen zum Vortagesschluss)
        def mtm(d, schl=True):
            return sum(rk * (t["tage"].get(d, (0.0, 0.0))[1 if schl else 0]) for t, rk in offen)
        eq_start = real + mtm(tag - TAG)
        grenze = (hoch_eod if R["nachlaufend"] else basis) * (1 - R["gesamt"])
        if R["nachlaufend"]:
            grenze = min(grenze, basis)
        ziel_erreicht = t_best is None and stufe < len(ziele) and real >= basis * (1 + ziele[stufe])
        # neue Einstiege dieses Tages
        while i < len(T) and T[i]["ein"] < t_e:
            t = T[i]
            i += 1
            if ziel_erreicht:
                continue
            if art == "fest":
                rk = r_max
            else:
                raum = max(0.0, eq_start - grenze)
                rk = min(r_max, raum / 8)
                if sum(x for _, x in offen) + rk > 0.6 * R["tag"] * basis:
                    continue
            if rk > 0:
                offen.append((t, rk))
        # Tagestief: alle offenen gleichzeitig am Tagestief (vorsichtig), dann Abschlüsse
        tief = real + sum(rk * t["tage"].get(tag, (0.0, 0.0))[0] for t, rk in offen)
        for t, rk in [x for x in offen if x[0]["aus"] < t_e]:
            real += rk * t["r"]
            offen.remove((t, rk))
        eq_ende = real + mtm(tag)
        if tief < eq_start - R["tag"] * basis or tief < grenze or eq_ende < grenze:
            if os.environ.get("PROP_DIAG"):
                print("BRUCH", pd.to_datetime(tag, unit="ms").date(), "tief", round(tief, 4), "start", round(eq_start, 4), "ende", round(eq_ende, 4), "grenze", round(grenze, 4),
                      "real", round(real, 4), "offen", [(t["coin"], round(rk, 4), t["tage"].get(tag)) for t, rk in offen][:4])
            return ("gebrochen" if t_best is None else "funded_gebrochen", (tag - start) / TAG, ausgezahlt)
        hoch_eod = max(hoch_eod, eq_ende)
        if t_best is None and stufe < len(ziele) and real >= basis * (1 + ziele[stufe]) and not offen:
            stufe += 1
            if stufe == len(ziele):
                t_best, letzte_ausz = tag, tag
            real, basis, hoch_eod = 1.0, 1.0, 1.0
        if t_best is not None:
            if tag - letzte_ausz >= 30 * TAG and real > 1.0 and not offen:
                ausgezahlt += (real - 1.0) * 0.8
                real, hoch_eod, letzte_ausz = 1.0, 1.0, tag
            if tag - t_best >= funded_tage * TAG:
                return ("bestanden", (t_best - start) / TAG, ausgezahlt + max(0.0, real - 1.0) * 0.8)
        tag = t_e
    return ("offen" if t_best is None else "bestanden_kurz", (tag - start) / TAG, ausgezahlt)


def main():
    roh = daten.alles(("4h",), {"4h": list(E.GEGENPROBE)})
    from main import arrays
    ALLE = {c: arrays(v["df"], v["f"], "4h") for c, v in roh["4h"].items()}
    ref = ALLE["BTC"]
    for D in ALLE.values():
        D["btc_c"] = pd.Series(ref["c"], index=ref["t"]).reindex(D["t"]).ffill().to_numpy()
    t_ref = ref["t"].values.astype("datetime64[ms]").astype(np.int64)
    cut = int(t_ref[min(len(t_ref) - 1, E.ENTWICKLUNG_JAHRE * 365 * ref["bars_tag"])])
    ende = int(t_ref[-1])
    erster = int(t_ref[0]) + 210 * TAG
    for sn, (p, menge) in SIGNALE.items():
        DS = {c: D for c, D in ALLE.items() if menge == "alle" or c in E.COINS}
        T = trades_tage(DS, p)
        jahre = (ende - int(t_ref[0])) / TAG / 365
        print(f"SIGNAL {sn}: {len(T)} Trades ({len(T) / jahre:.0f}/Jahr), Ø {np.mean([t['r'] for t in T]):.2f} R, Treffer {np.mean([t['r'] > 0 for t in T]):.0%}", flush=True)
        for rn, R in REGELN.items():
            for art, r_max in GROESSEN:
                for zr, (a, b) in (("2020–24", (erster, cut)), ("ab Sep 24", (cut, ende))):
                    starts = list(range(a, b - 30 * TAG, 7 * TAG))
                    erg = [lauf(T, s, ende, R, art, r_max) for s in starts]
                    n = len(erg)
                    best = [e for e in erg if e[0].startswith("bestanden") or e[0] == "funded_gebrochen"]
                    gebr = sum(e[0] == "gebrochen" for e in erg) / n
                    offen = sum(e[0] == "offen" for e in erg) / n
                    voll = [e for e in erg if e[0] in ("bestanden", "funded_gebrochen")]
                    ausz = np.mean([e[2] for e in voll]) if voll else 0.0
                    p_best = len(best) / n
                    ev = p_best * ausz - GEBUEHR[rn]
                    print(f"ERG {sn[:2]} | {rn:11s} | {art:6s} {r_max:.2%} | {zr:9s} | bestanden {p_best:5.1%} (Median {np.median([e[1] for e in best]) if best else float('nan'):4.0f} T) "
                          f"| gebrochen {gebr:5.1%} | offen {offen:5.1%} | Auszahlung je bestandene in 180 T {ausz:5.2%} | Erwartung je Versuch {ev:+.2%} vom Konto", flush=True)


if __name__ == "__main__":
    main()
