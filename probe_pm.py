import os, json, schutz
J = schutz.journal_laden("speicher/ideen.enc", os.environ["RADAR_PASSWORT"]); Z = J["orderflow"]["zusammenfassung"]
for teil in ("alle", "aelter", "neuer"):
    for r, H in sorted(Z[teil].items()):
        for h, x in H.items(): print("Z", teil, r, h, json.dumps(x))
for c, Q in Z["je_coin"].items():
    for r, H in sorted(Q.items()):
        print("C", c, r, json.dumps({h: (x["n"], x["brutto"], x["t"]) for h, x in H.items()}))
