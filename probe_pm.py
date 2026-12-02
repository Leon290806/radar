import sys, time
sys.path.insert(0, "smart")
import wetter as WX
W = {"start": int(time.time()), "offen": {}, "trades": [], "ergebnis": 0.0, "einsatz_summe": 0.0, "n": 0, "gewonnen": 0, "schaetzungen": {},
     "brier": {"n": 0, "modell": 0.0, "markt": 0.0}, "verlauf": [], "stationen": {}, "version": 2}
WX.abrechnen = lambda W: None
n = WX.scannen(W, [])
print("N", n, sum(1 for s in W["signale"] if s.get("nowcast")))
for x in W["signale"]:
    if x["stadt"] in ("Shanghai", "Munich", "London", "Nyc", "Atlanta") or (x.get("nowcast") and x["signal"]):
        g = x["signal"] or {}
        print("S", x["stadt"], x["datum"], "now" if x.get("nowcast") else "-", "rest", x["stunden_rest"], "gem", x["beobachtet"], "med", x["ens_median"], "sig", x["sigma"], "->", g.get("seite"), g.get("titel"), g.get("vorteil"),
              "|", " ".join(f"{z['titel']}:{z['p']:.2f}/{z['preis']}" for z in x["zeilen"] if (z["preis"] or 0) > 0.03 or z["p"] > 0.05))
