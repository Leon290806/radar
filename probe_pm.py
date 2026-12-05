import os, json, schutz
PW = os.environ["RADAR_PASSWORT"]
L = lambda n: schutz.journal_laden(f"speicher/{n}.enc", PW)
S = L("smart"); sp = S["spiegel"]
pnl = sum(p["r"] * p["menge"] * (p["letzter_px"] - p["einstieg"]) for p in sp["pos"].values())
print("SPIEGEL kapital", sp["kapital"], "cash", round(sp["cash"]), "offen_pnl", round(pnl), "pos", [(p["coin"], p["r"]) for p in sp["pos"].values()])
print("SPIEGEL weitere keys", [k for k in sp.keys() if k not in ("pos",)], json.dumps({k: v for k, v in sp.items() if k not in ("pos","verlauf","trades","kurve")}, default=str)[:400])
for k in ("verlauf", "kurve"):
    if k in sp: print("SPIEGEL", k, json.dumps(sp[k][-3:], default=str)[:300])
K = L("liqkarte")["papier"]
for c, d in K.items():
    for v, x in d.items():
        if isinstance(x, dict) and x.get("kurve"):
            kv = x["kurve"]; wk = [p for p in kv if p[0] >= kv[-1][0] - 7*86400e3]
            print("LIQ", c, v, "pos", x.get("pos"), "gesamt", kv[-1][1], "7T", round(kv[-1][1] - wk[0][1], 4))
Lb = L("labor")["papier"]
for k, P in Lb.items():
    kv = P.get("live", {}).get("kurve", [])
    print("LAB", k, "beob", P.get("beobachtung"), "letzt", kv[-1] if kv else None)
B = L("bitcoin"); print("BTC zone", json.dumps(B.get("zone"), default=str)[:300], "score", json.dumps(B.get("score"), default=str)[:300])
F = L("funding")["papier"]
print("FUND", json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("summe", "drin")} for k, v in F.items()}, default=str)[:400])
M = L("memecoin"); print("MEME pos", len(M.get("pos", {})), "trades", len(M.get("trades", [])))
