import os, json, schutz, numpy as np
B = schutz.journal_laden("speicher/v9_bericht.enc", os.environ["RADAR_PASSWORT"])
T = B["trades"]; W = [t for t in T if t["phase"] == "Vorwärtstest"]
for t in sorted(W, key=lambda t: -abs(t["ren"]))[:8]: print("TOP", json.dumps({k: t[k] for k in ("coin", "r", "ein_ms", "ein", "aus", "ren", "mae", "dauer_h")}))
eq = 1.0
for t in sorted(W, key=lambda t: t["aus_ms"]): eq *= 1 + t["ren"] / 9
print("EINFACH", eq - 1, "LOG", np.exp(sum(t["ren"] for t in W) / 9) - 1)
from collections import Counter
tage = Counter(t["aus_ms"] // 86400000 for t in W); d = max(tage, key=lambda k: sum(x["ren"] for x in W if x["aus_ms"] // 86400000 == k))
print("BESTER TAG", d, [(x["coin"], x["ren"]) for x in W if x["aus_ms"] // 86400000 == d])
