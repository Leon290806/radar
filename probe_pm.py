import os, json, schutz
J = schutz.journal_laden("speicher/labor.enc", os.environ["RADAR_PASSWORT"])
print("FS", json.dumps(J.get("flaggen_stat")))
P = J.get("pruefung") or {}
print("ZR", P.get("zeitraum"))
for X in P.get("ergebnisse", []):
    if X.get("idee") != "flagge": continue
    s1 = X.get("s1", {})
    print("X", X["coin"], X["stufe"], X.get("grund"), "| bester", json.dumps(X.get("bester")))
    print("  S1", json.dumps({k: v for k, v in s1.items() if not isinstance(v, (list, dict))}))
    if "s2" in X: print("  S2", json.dumps({k: v for k, v in X["s2"].items() if not isinstance(v, (list, dict))}))
    top = s1.get("top") or s1.get("tabelle") or s1.get("alle")
    if isinstance(top, list):
        for t in top[:12]: print("  T", json.dumps(t)[:300])
    print("  KEYS", list(X.keys()), list(s1.keys()))
