import os, json, schutz
PW = os.environ["RADAR_PASSWORT"]
M = schutz.journal_laden("speicher/memecoin_ergebnis.enc", PW)
for n, X in (M.get("strategien") or {}).items():
    print("MS", n, json.dumps({k: (v if not isinstance(v, (list, dict)) else (f"[{len(v)}] " + json.dumps(v[-1:] if isinstance(v, list) else list(v.keys())[:8], default=str)[:150])) for k, v in X.items()}, default=str)[:700])
print("MSTART", M.get("start"))
K = schutz.journal_laden("speicher/kanaele_ergebnis.enc", PW)
for x in (K.get("kanaele") or [])[:3]: print("KN", json.dumps({k: (v if not isinstance(v, (list, dict)) else f"[{len(v)}]") for k, v in x.items()}, default=str)[:600])
