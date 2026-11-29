import os, schutz
D = schutz.journal_laden("speicher/kanaele_ergebnis.enc", os.environ["RADAR_PASSWORT"])
Z = D["netzwerk"]["zus"]; print("PERP", Z["perp"]); print("SP", {d: {m: v["mitte"].get("n") for m, v in z.items()} for d, z in Z["short_perp"].items()})
print("Prot", [p for p in D["protokoll"] if "Signale" in p or "Fehler" in p])
