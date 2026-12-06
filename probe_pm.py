import os, json, schutz
J = schutz.journal_laden("speicher/labor.enc", os.environ["RADAR_PASSWORT"])
for X in J["pruefung"]["ergebnisse"]:
    if X.get("idee") == "pivot_v9" and str(X.get("coin")).startswith("Korb"):
        print("BESTER", json.dumps(X["bester"])); print("S1", json.dumps({k: v for k, v in X["s1"].items() if not isinstance(v, (list, dict))}))
        print("S3", json.dumps({k: v for k, v in X["s3"].items() if k not in ("kurve", "wahl")}))
        from collections import Counter
        print("WAHL", Counter(json.dumps(w["p"], sort_keys=True) for w in X["s3"]["wahl"]).most_common(4))
        print("S4", json.dumps({k: v for k, v in X["s4"].items() if k != "zufall"}), "Zufall-Median", sorted(X["s4"]["zufall"])[len(X["s4"]["zufall"]) // 2])
        print("S2 Zufall-Median", sorted(X["s2"]["zufall"])[len(X["s2"]["zufall"]) // 2], "max", max(X["s2"]["zufall"]))
        k = X["s3"]["kurve"]; print("KURVE", k[:1], k[len(k)//2:len(k)//2+1], k[-1:])
