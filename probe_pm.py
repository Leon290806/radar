import os, json, schutz
PW = os.environ["RADAR_PASSWORT"]
def L(n):
    try: return schutz.journal_laden(f"speicher/{n}", PW)
    except Exception as e: print("ERR", n, e); return {}
def k(x, n=250): return json.dumps(x, default=str)[:n]
S = L("smart.enc")
P = S.get("portfolio", {}); print("KONSENS", P.get("start"), len(P.get("verlauf", [])), k(P.get("verlauf", [])[:2]), k(P.get("verlauf", [])[-1:]))
SP = S.get("spiegel", {}); print("SPIEGEL", SP.get("start"), SP.get("kapital"), len(SP.get("verlauf", [])), k(SP.get("verlauf", [])[-1:]))
for w, T in list((S.get("polymarket") or {}).items()):
    print("PM", T["name"], T.get("start"), len(T.get("verlauf", [])), k(T.get("verlauf", [])[-1:]), "real", round(T.get("real", 0)), "pkt", k((T.get("pkt") or [])[-1:], 120))
W = S.get("wetter") or {}; print("WETTER keys", list(W.keys())[:30])
for kk in ("papier", "konto", "verlauf", "wetten", "bilanz"):
    if kk in W: print("  W", kk, k(W[kk], 300))
print("S keys", list(S.keys()))
M = L("memecoin_ergebnis.enc"); print("MEME keys", list(M.keys())[:30]); 
for kk in ("kurve", "verlauf", "konto", "papier"):
    if kk in M: print("  M", kk, k(M[kk], 300))
K = L("liqkarte.enc"); 
for c, R in (K.get("papier") or {}).items():
    for n, X in R.items(): print("LIQ", c, n, X.get("start"), len(X.get("kurve") or []), k((X.get("kurve") or [])[-1:]))
St = L("stable.enc"); print("STABLE papier", k(St.get("papier"), 400)); print("STABLE limit", k({kk: v for kk, v in (St.get("papier_limit") or {}).items() if kk != "trades"}, 400))
F = L("funding.enc")
for b, p in (F.get("papier") or {}).items(): print("FUND", b, k({kk: v for kk, v in p.items() if kk != "verlauf"}, 200), len(p.get("verlauf") or []), k((p.get("verlauf") or [])[-1:]))
I = L("ideen.enc"); print("OPT", k(I.get("papier_optionen"), 300)); print("LISTINGS", k({kk: v for kk, v in (I.get("papier_listings") or {}).items() if kk != "ereignisse"}, 300))
Lb = L("labor.enc")
for key, Pp in (Lb.get("papier") or {}).items(): print("LAB", key, Pp.get("start"), Pp.get("beobachtung"), len((Pp.get("live") or {}).get("kurve") or []), k(((Pp.get("live") or {}).get("kurve") or [])[-1:]))
V = L("vorlauf_live.enc"); print("VORLAUF", k(V, 300))
Kn = L("kanaele_ergebnis.enc"); print("KANAELE keys", list(Kn.keys())[:20])
