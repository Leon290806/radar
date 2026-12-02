import os, schutz
J = schutz.journal_laden("speicher/praemien.enc", os.environ["RADAR_PASSWORT"])
A = [a for a in J["angebote"].values() if a.get("ki")]
print("N", len(J["angebote"]), "mit KI", len(A), "lohnt", sum(1 for a in A if a["ki"].get("lohnt")))
for a in sorted(A, key=lambda a: -((a["ki"].get("praemie_eur") or 0) - (a["ki"].get("kosten_eur") or 0))):
    k = a["ki"]
    print("A", k.get("lohnt"), k.get("anbieter"), k.get("art"), k.get("praemie_eur"), k.get("kosten_eur"), k.get("aufwand_min"), k.get("u30_oder_student"), "|", (k.get("warnung") or "")[:90])
