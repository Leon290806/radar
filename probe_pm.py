import os, sys, time, json
sys.path.insert(0, ".")
import krypto, schutz
ende = int(time.time() * 1000)
roh = krypto._hl({"type": "candleSnapshot", "req": {"coin": "BTC", "interval": "1d", "startTime": ende - 260 * 86400000, "endTime": ende}}) or []
c = [float(k["c"]) for k in roh]
sma = sum(c[-201:-1]) / 200 if len(c) > 200 else None
print("BTC", round(c[-1]), "SMA200", round(sma) if sma else None, "Abstand", round(c[-1] / sma - 1, 3) if sma else None, "Tage", len(c))
PW = os.environ["RADAR_PASSWORT"]
for f in ("v9_live.enc", "v9_long_live.enc", "v9_btcfilter_live.enc", "vorlauf_live.enc"):
    p = "speicher/" + f
    if os.path.exists(p):
        J = schutz.journal_laden(p, PW)
        print("BUCH", f, "offen", {k: (v.get("r"), round(v.get("ren", 0) or 0, 3)) for k, v in (J.get("offen") or {}).items()}, "trades", len(J.get("trades", [])))
