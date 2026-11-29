import os, sys, numpy as np, pandas as pd
sys.path.insert(0, "labor"); sys.path.insert(1, ".")
import einstellungen as E, daten, strategien as ST, pruefung as PR, schutz
L = schutz.journal_laden("speicher/labor.enc", os.environ["RADAR_PASSWORT"])
for x in L["pruefung"]["ergebnisse"]:
    if x["idee"] == "liq_ziel":
        print(x["coin"], "Raster:", [(z["p"], z["pf"], z["wechsel"] // 2) for z in x["s1"]["raster"]])
for coin in ("ETH", "SOL", "BTC"):
    df = daten.kerzen(coin, "1h"); oi = daten.oi(coin, df.index, "1h")
    D = {"o": df["o"].to_numpy(float), "h": df["h"].to_numpy(float), "l": df["l"].to_numpy(float), "c": df["c"].to_numpy(float), "f": np.zeros(len(df)), "oi": oi,
         "stunde": df.index.hour.to_numpy(), "t": df.index, "bars_tag": 24}
    n = len(D["c"]); dev = 4 * 365 * 24
    ks, R, W = ST.matrix(D, "liq_ziel")
    r, wahl = PR.walk_forward(R, W, dev, n, 24)
    tr = r[r != 0]
    print(f"{coin} Walk-Forward ab {str(D['t'][dev])[:10]}: PF {ST.pf(r):.2f}, Trades {len(tr)}, Summe {r.sum():+.3f}, Trefferquote {np.mean(tr > 0) if len(tr) else 0:.0%}, gewählt {[ks[j] for _, j in wahl[-3:]]}", flush=True)
    for j, k in enumerate(ks):
        t1 = R[j, dev:]; t1 = t1[t1 != 0]
        print(f"   {k}: nach Entwicklungszeit PF {ST.pf(R[j, dev:]):.2f}, {len(t1)} Trades, Summe {R[j, dev:].sum():+.3f}", flush=True)
