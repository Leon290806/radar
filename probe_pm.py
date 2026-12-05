import os, json, schutz, requests, statistics as st
PW = os.environ["RADAR_PASSWORT"]; TOK = os.environ["FREELANCER_TOKEN"].strip()
J = schutz.journal_laden("speicher/auftraege.enc", PW); G = J["konto"]["gebote"]
ids = [k[3:] for k in G]
H = {"freelancer-oauth-v1": TOK}
r = requests.get("https://www.freelancer.com/api/projects/0.1/projects/", params=[("projects[]", i) for i in ids] + [("full_description","false")], headers=H, timeout=60).json()
P = r.get("result", {}).get("projects", [])
rows = []
for p in P:
    g = G.get(f"fl-{p['id']}", {}); bs = p.get("bid_stats") or {}
    rows.append((bs.get("bid_count"), bs.get("bid_avg"), g.get("betrag"), p.get("currency", {}).get("code"), p.get("frontend_project_status"), p.get("status"), (p.get("budget") or {}).get("minimum"), (p.get("budget") or {}).get("maximum")))
print("N", len(rows))
for x in sorted(rows, key=lambda x: -(x[0] or 0)): print("R", x)
bc = [x[0] for x in rows if x[0]]; print("BIDS median", st.median(bc), "mean", round(st.mean(bc)))
rel = [x[2] / x[1] for x in rows if x[1] and x[2]]; print("MEIN/AVG median", round(st.median(rel), 2))
from collections import Counter
print("STATUS", Counter((x[4], x[5]) for x in rows))
