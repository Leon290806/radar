# -*- coding: utf-8 -*-
"""Diagnose für Ideen, die im Korb nur am Deckel „verdächtig perfekt“ (PF > 3 in der Entwicklung) scheitern:
Stufen 2–4 trotzdem rechnen. Zählt NICHT als bestanden – nur Information. Idee per Umgebungsvariable IDEE."""
import json
import os
import sys

import numpy as np

BASIS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(BASIS))
sys.path.insert(0, BASIS)
import einstellungen as E  # noqa: E402
import daten  # noqa: E402
import korb  # noqa: E402
import strategien as ST  # noqa: E402
import pandas as pd  # noqa: E402

iid = os.environ.get("IDEE", "pivot_pyramide")
tf = ST.IDEEN[iid].get("tf", "4h")
roh = daten.alles((tf,), {tf: list(E.GEGENPROBE)})
from main import arrays  # noqa: E402
DS = {c: arrays(v["df"], v["f"], tf) for c, v in roh[tf].items()}
for c, D in DS.items():
    r = "ETH" if c == "BTC" else "BTC"
    D["ref_c"] = pd.Series(DS[r]["c"], index=DS[r]["t"]).reindex(D["t"]).ffill().to_numpy()
    D["ref_name"] = r
Ds = [DS[c] for c in E.COINS if c in DS]
E.S1_MAX_PF = 1e9
pr = korb.pruefe_korb(Ds, iid, DS["BTC"], seed=7)
print("DIAGNOSE", iid, json.dumps({"stufe": pr["stufe"], "grund": pr.get("grund"), "s1_pf": pr["s1"]["pf"], "plateau": pr["s1"]["plateau"],
      "s2_p": (pr.get("s2") or {}).get("p"), "s2_zufall_max": round(float(np.max((pr.get("s2") or {}).get("zufall") or [0])), 3),
      "s3_pf": (pr.get("s3") or {}).get("pf"), "s4_p": (pr.get("s4") or {}).get("p")}))
