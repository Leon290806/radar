import sys, os
sys.path.insert(0, "labor"); sys.path.insert(0, ".")
import numpy as np, pandas as pd
import prop_strategie as P, einstellungen as E, daten
roh = daten.alles(("4h",))
from main import arrays
DS = {c: arrays(v["df"], v["f"], "4h") for c, v in roh["4h"].items() if c in E.COINS}
ref = DS["BTC"]
for D in DS.values():
    D["btc_c"] = pd.Series(ref["c"], index=ref["t"]).reindex(D["t"]).ffill().to_numpy()
T = P.trades_tage(DS, P.SIGNALE["A Long + BTC-Filter (9 Coins)"][0])
w = sorted(((min(v[0] for v in t["tage"].values()), t["coin"], pd.to_datetime(t["ein"], unit="ms").date(), round(t["r"], 2)) for t in T if t["tage"]))[:6]
print("SCHLIMMSTE", w)
# Gleichzeitig offene Trades: max Summe Tagestief
tage = {}
for t in T:
    for d, (wo, sc) in t["tage"].items():
        tage[d] = tage.get(d, 0) + wo
s = sorted(tage.items(), key=lambda x: x[1])[:5]
print("TAGE", [(pd.to_datetime(d, unit="ms").date(), round(v, 1)) for d, v in s])
