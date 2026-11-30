import os, schutz
J = schutz.journal_laden("speicher/funding.enc", os.environ["RADAR_PASSWORT"])
S = J["rueckblick"].get("spread")
if not S: print("X keine Spread-Daten"); raise SystemExit
print("C", S["coins"], S["papier_regel"], S["best_train"])
print("A", S["spread_abs_schnitt"]); print("3", S["spread_30t"])
for e in S["ergebnisse"]:
    print("E", e["name"], "pa", e["pa"], "train", e["train_pa"], "test", e["test_pa"], "dd", e["maxdd"], "neg", e["negative_monate"], "/", e["monate"], "inv", e["investiert"], "w", e["wechsel"], e["jahre"])
