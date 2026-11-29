import os, schutz
J = schutz.journal_laden("speicher/stable.enc", os.environ["RADAR_PASSWORT"])
for r in J["rueckblick"]["raster"]:
    g = r["gedeckt"]
    print("G", r["x"], r["y"], r["max_tage"], g.get("n"), g.get("summe"), g.get("quote"), g.get("schlechtester"), g.get("tiefster_zwischenstand"), g.get("x3"), g.get("x10"))
print("Jahre", J["rueckblick"]["jahre"], "Kurve Ende", J["rueckblick"]["kurve"][-1:])
