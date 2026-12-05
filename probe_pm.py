import sys, os, numpy as np, pandas as pd
sys.path.insert(0, "."); sys.path.insert(0, "labor")
import daten, strategien as ST
def lade(c):
    df = daten.kerzen(c, "1h"); f = daten.funding(c, df.index, "1h")
    return df, np.asarray(f, float)
btc, _ = lade("BTC")
P = {"k": 3, "z": 2.5, "h": 12, "modus": "long"}
for coin in ["ETH", "DOGE", "AVAX", "SOL", "XRP", "ADA"]:
    df, f = lade(coin)
    D = {"o": df["o"].to_numpy(float), "h": df["h"].to_numpy(float), "l": df["l"].to_numpy(float), "c": df["c"].to_numpy(float), "v": df["v"].to_numpy(float), "f": f, "bars_tag": 24, "stunde": df.index.hour.to_numpy()}
    ref = btc["c"].reindex(df.index).ffill().to_numpy()
    def test(r):
        D["ref_c"] = r
        pos = ST.IDEEN["vorlauf"]["fn"](D, P); R, W = ST.bar_renditen(D, pos)
        jahre = len(R) / (365 * 24)
        return round(ST.pf(R), 2), int(W.sum() // 2), round(float(np.exp(R.sum()) ** (1 / jahre) - 1), 3), round(float((pos > 0).mean()), 3)
    echt = test(ref)
    versch = [test(np.roll(ref, s * 24))[0] for s in (30, 60, 90, 180, 365, 500)]
    halten = round(float((D["c"][-1] / D["c"][0]) ** (1 / (len(D["c"]) / 8760)) - 1), 3)
    print("V", coin, "echt PF/Trades/Jahr/Zeit-im-Markt", echt, "| BTC zeitversetzt PF", versch, "| halten/Jahr", halten, flush=True)
