import os, schutz
J = schutz.journal_laden("speicher/stable.enc", os.environ["RADAR_PASSWORT"])
for d in J["rueckblick"]["depots"]:
    print("D", d["gruppe"], d["art"], d["stufe"], "n", d["n"], "quote", d["quote"], "summe", d["summe"], "tief", d["tief"], {L: (h["jahr"], h["liq"], h["maxdd"]) for L, h in d["hebel"].items()})
