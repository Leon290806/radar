import os, sys, json
sys.path.insert(0, "."); import schutz
B = schutz.journal_laden("speicher/v9_long.enc", os.environ["RADAR_PASSWORT"])
V = B["varianten"]["long"]
print("LETZTE", json.dumps(V.get("letzte_wahl"))); print("HAEUFIG", V.get("haeufigste"))
w = (B.get("diagnose_long") or {}).get("s3", {}).get("wahl") or []
from collections import Counter
c = Counter(json.dumps(x["p"], sort_keys=True) for x in w)
print("MONATE", len(w)); [print("WAHL", n, k) for k, n in c.most_common(5)]
print("BESTER_DEV", json.dumps((B.get("pruefung_long") or {}).get("bester")))
