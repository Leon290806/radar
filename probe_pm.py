import os, schutz, datetime as dt
J = schutz.journal_laden("speicher/stable.enc", os.environ["RADAR_PASSWORT"])
R = J["rueckblick"]
for d in R["depots"]:
    print("D", d["gruppe"], d["art"], d["stufe"], "n", d["n"], "quote", d["quote"], "summe", d["summe"], "tief", d["tief"], {L: (h["jahr"], h["liq"], h["maxdd"]) for L, h in d["hebel"].items()})
print("STRESS", R["stress"], "Jahre", R["jahre"])
