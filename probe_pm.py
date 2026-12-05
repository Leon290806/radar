import os, json, schutz, requests
from collections import Counter
PW = os.environ["RADAR_PASSWORT"]; TOK = os.environ["FREELANCER_TOKEN"].strip()
J = schutz.journal_laden("speicher/auftraege.enc", PW); G = J["konto"]["gebote"]; E_ = J.get("eintraege", {})
ids = [k[3:] for k in G]
r = requests.get("https://www.freelancer.com/api/projects/0.1/projects/", params=[("projects[]", i) for i in ids], headers={"freelancer-oauth-v1": TOK}, timeout=60).json()
st = {str(p["id"]): p.get("status") for p in r["result"]["projects"]}
c = Counter()
for k in G:
    ku = (E_.get(k) or {}).get("kunde") or {}
    c[("kunde_mit_bewertung" if (ku.get("bewertungen") or 0) > 0 else "erstkunde" if ku else "unbekannt", st.get(k[3:]))] += 1
print("KUNDE", dict(c))
alle = [e for e in E_.values() if e.get("quelle") == "freelancer.com" and e.get("kunde")]
print("RADAR_FL", len(alle), "mit_bewertung", sum(1 for e in alle if (e["kunde"].get("bewertungen") or 0) > 0),
      "davon_<=20_gebote", sum(1 for e in alle if (e["kunde"].get("bewertungen") or 0) > 0 and (e.get("gebote") or 0) <= 20))
