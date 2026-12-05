import os, json, schutz
J = schutz.journal_laden("speicher/labor.enc", os.environ["RADAR_PASSWORT"])
for X in J["pruefung"]["ergebnisse"]:
    if X["idee"] in ("ausbruch", "momentum", "ema_kreuz", "sma"):
        print("X", X["idee"], X["coin"], X["stufe"], X.get("grund"), "PF", X["s1"]["pf"], "Plateau", X["s1"]["plateau"], "p", (X.get("s2") or {}).get("p"), "WF", (X.get("s3") or {}).get("pf"), json.dumps(X.get("bester")))
