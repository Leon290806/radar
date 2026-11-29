import os, schutz
J = schutz.journal_laden("speicher/ideen.enc", os.environ["RADAR_PASSWORT"])
R = J["rueckblick"]
for k, v in R["listing_stat"].items():
    print("S", k, "| alle", v["alle"], "| bis23", v["bis2023"], "| ab24", v["ab2024"])
Z = R["listings"]
perp = [z for z in Z if z.get("perp")]
print("PERP n", len(perp), "von", len(Z))
import statistics as st
for jahr in range(2019, 2027):
    zz = [z for z in Z if z.get("short_d1_30_stop50") is not None and str(jahr) == __import__("datetime").datetime.utcfromtimestamp(z["ank"]/1000).strftime("%Y")]
    pp = [z["short_d1_30_stop50_perp"] for z in zz if "short_d1_30_stop50_perp" in z]
    print("Y", jahr, len(zz), round(st.mean([z["short_d1_30_stop50"] for z in zz]), 3) if zz else None, "perp", len(pp), round(st.mean(pp), 3) if pp else None, round(st.median(pp),3) if pp else None)
for sym, m in R["muster"].items():
    for nm in ("stunde", "tag"):
        x = m[nm]; print("M", sym, nm, "korr", x["korr"], "beste", x["beste"], "train_pa", x["regel_train_pa"], "test_pa", x["regel_test_pa"], "brutto", x["regel_test_brutto_pa"], "halten", x["halten_test_pa"], "anteil", x["anteil"])
    print("W", sym, m["wochenende"], m["monatswechsel"])
