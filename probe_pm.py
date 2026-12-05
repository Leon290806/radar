import os, json, schutz
J = schutz.journal_laden("speicher/journal.enc", os.environ["RADAR_PASSWORT"])
dep = J if "krypto" in J else next((v for v in J.values() if isinstance(v, dict) and "krypto" in v), {})
C = (dep.get("krypto") or {}).get("chart") or {}
F = C.get("forschung") or {}
print("DATUM", F.get("datum"), "COINS", F.get("coins"), "TFS", F.get("timeframes"))
for sid, tfs in (F.get("strategien") or {}).items():
    for tf, r in tfs.items():
        T, L = r["test"], r["lern"]
        print("S", sid, tf, json.dumps(r["par"]), "| Lern n", L.get("n"), "R", L.get("avgR"), "Treffer", L.get("treffer"), "| Test n", T.get("n"), "R", T.get("avgR"), "PF", T.get("pf"), "Treffer", T.get("treffer"), "t", T.get("t"), "| Zeitraum", r.get("von"), r.get("grenze"), r.get("bis"))
