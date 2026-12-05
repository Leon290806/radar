import os, json, schutz
from collections import Counter
PW = os.environ["RADAR_PASSWORT"]
J = schutz.journal_laden("speicher/auftraege.enc", PW); K = J.get("konto", {})
G = K.get("gebote", {})
print("KONTO verifiziert", K.get("verifiziert"), "status", K.get("status"), "skills", len(K.get("skills") or []), "frei", K.get("gebote_frei"))
print("ZUSTAND", Counter(g["zustand"] for g in G.values()), "PSTATUS", Counter(g.get("projekt_status") for g in G.values()))
for g in sorted(G.values(), key=lambda g: g.get("zeit") or "")[-40:]:
    print("G", g.get("zeit"), g["zustand"], g.get("projekt_status"), g.get("betrag"), g.get("waehrung"), "|", (g.get("titel") or "")[:60], "| txt", len(g.get("text") or ""))
g = sorted(G.values(), key=lambda g: g.get("zeit") or "")[-1]
print("BEISPIELTEXT", (g.get("text") or "")[:900].replace("\n", " / "))
L = schutz.journal_laden("speicher/loeser.enc", PW)
print("LOESER auto", L.get("auto_status"))
print("LOESER status", Counter(x.get("status") for x in L.get("loesungen", [])), "einreichung", Counter(str(x.get("einreichung"))[:40] for x in L.get("loesungen", [])))
for x in L.get("loesungen", [])[:12]:
    print("L", x.get("status"), "|", x.get("repo"), x.get("nr"), "|", x.get("betrag"), "|", x.get("sicherheit"), "|", str(x.get("einreichung"))[:60], "|", x.get("pr_url") or x.get("kommentar_url"))
