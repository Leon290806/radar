import os, schutz
L = schutz.journal_laden("speicher/loeser.enc", os.environ["RADAR_PASSWORT"])
print("S", L.get("auto_status"))
for x in L["loesungen"][:10]:
    print("L", x.get("status"), "|", x.get("repo"), x.get("nr"), "|", x.get("sicherheit"), "|", x.get("einreichung"), "|", x.get("pr_url") or x.get("kommentar_url"), "|", (x.get("titel") or "")[:60])
