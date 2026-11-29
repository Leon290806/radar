import os, schutz
J = schutz.journal_laden("speicher/funding.enc", os.environ["RADAR_PASSWORT"])
R = J["rueckblick"]
print("B", R["best_train"], R["papier_regel"], R["archiv_aktuell"])
for e in R["ergebnisse"]:
    print("E", e["name"], "pa", e["pa"], "train", e["train_pa"], "test", e["test_pa"], "dd", e["maxdd"], "wm", e["schlechtester_monat"], "neg", e["negative_monate"], "/", e["monate"], "inv", e["investiert"], "w", e["wechsel"], e["jahre"])
print("L", J["live"])
for b, p in J["papier"].items(): print("P", b, p.get("schnitt"))
