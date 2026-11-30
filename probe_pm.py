import os, schutz, json
J = schutz.journal_laden("speicher/ideen.enc", os.environ["RADAR_PASSWORT"])
O = J["rueckblick"].get("optionen")
for w, x in (O or {}).items():
    print("O", w, {k: v for k, v in x.items() if k != "varianten"})
    for n, v in (x.get("varianten") or {}).items(): print("V", w, n, json.dumps(v))
