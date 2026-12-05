import os, json, schutz
J = schutz.journal_laden("speicher/labor.enc", os.environ["RADAR_PASSWORT"])
for X in J["pruefung"]["ergebnisse"]:
    if not X.get("idee", "").startswith("pivot"): continue
    s1 = X.get("s1", {})
    print("X", X["coin"], X["idee"], X["stufe"], "| bester", json.dumps(X.get("bester")))
    print("  S1", json.dumps({k: v for k, v in s1.items() if not isinstance(v, (list, dict))})[:600])
    if "s2" in X: print("  S2", json.dumps({k: v for k, v in X["s2"].items() if not isinstance(v, (list, dict))})[:400])
