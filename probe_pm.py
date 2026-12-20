import os, sys, json, collections
sys.path.insert(0, ".")
import schutz
M = schutz.journal_laden("speicher/memecoin_ergebnis.enc", os.environ["RADAR_PASSWORT"])
K = (M.get("strategien") or {}).get("kontrolle") or {}
print("KEYS", sorted(K.keys()))
tr = K.get("trades") or K.get("geschlossen") or []
print("N", len(tr), "offen", len(K.get("offen") or {}))
if tr:
    print("TRADE-KEYS", sorted(tr[0].keys()))
    g = sorted(tr, key=lambda t: -(t.get("gewinn") or t.get("pnl") or t.get("ergebnis") or 0))
    f = lambda t: t.get("gewinn") or t.get("pnl") or t.get("ergebnis") or 0
    tot = sum(f(t) for t in tr)
    print("SUMME", round(tot, 1), "TOP3", [round(f(t), 1) for t in g[:3]], "ohne Top1", round(tot - f(g[0]), 1), "ohne Top3", round(tot - sum(f(t) for t in g[:3]), 1))
    print("GEWINNER", sum(f(t) > 0 for t in tr), "VERLIERER", sum(f(t) <= 0 for t in tr))
    print("MULTI TOP", [round(t.get("faktor") or t.get("x") or 0, 1) for t in g[:3]])
