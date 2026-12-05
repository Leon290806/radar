import os, json, schutz
J = schutz.journal_laden("speicher/labor.enc", os.environ["RADAR_PASSWORT"])
for X in J["pruefung"]["ergebnisse"]:
    if X.get("idee") != "vorlauf": continue
    s1 = X["s1"]; print("X", X["coin"], X["stufe"], "bester", json.dumps(X["bester"]), "| S1", json.dumps({k: v for k, v in s1.items() if not isinstance(v, (list, dict))}))
    if X["coin"] == "ETH":
        print("RASTER", json.dumps(sorted([(r["pf"], r["wechsel"], r["p"]) for r in s1["raster"]], key=lambda x: -x[0])[:12]))
        s3 = X["s3"]; print("S3", json.dumps({k: v for k, v in s3.items() if k not in ("kurve", "wahl")}))
        print("WAHL", json.dumps(s3["wahl"][-12:]))
        print("S4", json.dumps({k: v for k, v in X["s4"].items() if k != "zufall"}))
print("PAPIER", list(J.get("papier", {}).keys()))
