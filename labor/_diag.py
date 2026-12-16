import sys, os
sys.path.insert(0, "labor"); sys.path.insert(0, ".")
os.environ["PROP_DIAG"] = "1"
import numpy as np, pandas as pd
import prop_strategie as P, einstellungen as E, daten
roh = daten.alles(("4h",))
from main import arrays
DS = {c: arrays(v["df"], v["f"], "4h") for c, v in roh["4h"].items() if c in E.COINS}
ref = DS["BTC"]
for D in DS.values():
    D["btc_c"] = pd.Series(ref["c"], index=ref["t"]).reindex(D["t"]).ffill().to_numpy()
T = P.trades_tage(DS, P.SIGNALE["A Long + BTC-Filter (9 Coins)"][0])
t_ref = ref["t"].values.astype("datetime64[ms]").astype(np.int64)
s0 = int(t_ref[0]) + 210 * P.TAG
for k in range(3):
    print("LAUF", P.lauf(T, s0 + k * 70 * P.TAG, int(t_ref[-1]), P.REGELN["zwei_stufen"], "fest", 0.005))
