import os, json, schutz, time
PW = os.environ["RADAR_PASSWORT"]
def lade(n):
    try: return schutz.journal_laden(f"speicher/{n}.enc", PW)
    except Exception as e: print("ERR", n, e); return {}
def kurz(x, n=400): return json.dumps(x, default=str)[:n]
I = lade("ideen"); P = I.get("papier_optionen", {})
print("OPT offen", kurz(P.get("offen"), 800)); print("OPT summe", P.get("summe")); print("OPT letzte", kurz(P.get("trades", [])[-4:], 800))
S = lade("stable"); L = S.get("papier_limit", {})
print("STAB offen", kurz(L.get("offen"), 600)); print("STAB summe", L.get("summe")); print("STAB trades", len(L.get("trades", [])), kurz(L.get("trades", [])[-3:], 500))
for n in ["smart", "bitcoin", "labor", "funding", "memecoin", "liqkarte"]:
    J = lade(n)
    print("==", n, "KEYS", list(J.keys())[:40])
    for k, v in J.items():
        if "papier" in k.lower() or k in ("depot", "konto", "signal", "signale", "position", "positionen", "spiegel", "stand"):
            print("  ", k, kurz(v, 700))
