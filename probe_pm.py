import os, sys, json, collections, statistics as st
sys.path.insert(0, ".")
import schutz
J = schutz.journal_laden("speicher/auftraege.enc", os.environ["RADAR_PASSWORT"])
K = J.get("konto", {})
G = K.get("gebote", {})
print("KEYS gebot", sorted({k for g in G.values() for k in g}))
print("ZUSTAND", collections.Counter(g.get("zustand") for g in G.values()))
print("PSTATUS", collections.Counter(g.get("projekt_status") for g in G.values()))
E_ = J.get("eintraege", {})
alt_min, nb, rel = [], [], []
for i, g in G.items():
    e = E_.get(i) or {}
    if e.get("erstellt") and g.get("zeit"):
        try:
            import datetime as dt
            a = dt.datetime.fromisoformat(str(e["erstellt"]).replace("Z", "+00:00")); b = dt.datetime.fromisoformat(str(g["zeit"]).replace("Z", "+00:00"))
            alt_min.append((b - a).total_seconds() / 60)
        except Exception: pass
    for k in ("gebote", "bid_count", "anzahl_gebote"):
        if isinstance(e.get(k), (int, float)): nb.append(e[k]); break
print("MINUTEN nach Einstellung: n", len(alt_min), "median", round(st.median(alt_min)) if alt_min else None, "anteil<30min", round(sum(x < 30 for x in alt_min) / max(len(alt_min), 1), 2))
print("KONKURRENZ beim Gebot: n", len(nb), "median", st.median(nb) if nb else None)
print("KEYS eintrag", sorted({k for i in list(G)[:5] for k in (E_.get(i) or {})})[:60])
print("FEEDBACK", collections.Counter(f.get("aktion") for f in J.get("feedback", [])))
print("STATUS", K.get("status"), "reputation", json.dumps(K.get("reputation"))[:300] if K.get("reputation") else None)
