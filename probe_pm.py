import os, sys, json, time
sys.path.insert(0, "."); sys.path.insert(0, "smart")
import schutz
PW = os.environ["RADAR_PASSWORT"]
S = schutz.journal_laden("speicher/smart.enc", PW)
import leistung
D = leistung.daten(S)
for x in D["liste"]:
    r = x.get("rendite"); b = x.get("btc_r")
    print("L", x["name"][:40], "| seit", x.get("tage"), "T | R", None if r is None else round(r, 3), "| BTC", None if b is None else round(b, 3))
W = S.get("wetter") or {}
print("WETTER haupt", {k: W.get(k) for k in ("ergebnis", "einsatz_summe", "n", "gewonnen") if k in W})
for k, V in (W.get("varianten") or {}).items():
    print("WVAR", k, "n", V.get("n"), "gew", V.get("gewonnen"), "erg", round(V.get("ergebnis", 0), 1), "einsatz", round(V.get("einsatz_summe", 0), 1), "offen", len(V.get("offen", {})))
R = S.get("pm_ruhend") or {}
KV = {}
for T in list((S.get("polymarket") or {}).values()) + list((S.get("pm_ruhend") or {}).values()):
    for v, x in (T.get("varianten") or {}).items():
        z = KV.setdefault(v, [0, 0.0, 0.0])
        z[0] += x.get("n", 0); z[1] += x.get("ein", 0); z[2] += x.get("erg", 0)
print("PMVAR", {k: (v[0], round(v[2] / v[1], 3) if v[1] else None) for k, v in KV.items()})
L2 = schutz.journal_laden("speicher/labor.enc", PW) if os.path.exists("speicher/labor.enc") else {}
for k, v in (L2.get("papier") or {}).items():
    if "vorlauf_korb" in k or "pivot_v9" in k:
        print("LPAP", k[:40], {x: (round(y, 4) if isinstance(y, float) else y) for x, y in v.items() if isinstance(y, (int, float))})
print("PM ruhend", len(R), "aktiv-trader", len(S.get("pm_trader") or S.get("pm_tracking") or {}))
print("PM keys", [k for k in S.keys() if k.startswith("pm")])
if os.path.exists("speicher/vorlauf_live.enc"):
    J = schutz.journal_laden("speicher/vorlauf_live.enc", PW)
    print("VORLAUF trades", len(J.get("trades", [])), "summe", J.get("summe"), "offen", list((J.get("offen") or {}).keys()), "start", time.strftime("%d.%m.%y", time.gmtime(J.get("start", 0) / 1000)))
for f in ("v9_live.enc", "v9_long_live.enc", "v9_btcfilter_live.enc"):
    if os.path.exists("speicher/" + f):
        J = schutz.journal_laden("speicher/" + f, PW)
        print("V9", f, "trades", len(J.get("trades", [])), "summe", {k: round(v, 3) for k, v in (J.get("summe") or {}).items()}, "offen", {k: round(v.get("ren", 0) or 0, 3) for k, v in (J.get("offen") or {}).items()})
