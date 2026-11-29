import os, schutz, json, datetime as dt
J = schutz.journal_laden("speicher/stable.enc", os.environ["RADAR_PASSWORT"])
R = J["rueckblick"]
f = lambda s: {k: s.get(k) for k in ("n", "summe", "mittel", "quote", "schlechtester", "tiefster_zwischenstand")} | {"x3": s.get("x3"), "x10": s.get("x10")}
for r in R["raster"]:
    print("RASTER", r["x"], r["y"], r["max_tage"], "| alle", f(r["alle"]), "| ohne UST", {k: r["ohne_ust"].get(k) for k in ("n", "summe", "schlechtester")}, "| bis23", r["bis_2023"].get("summe"), r["bis_2023"].get("n"), "| ab23", r["ab_2023"].get("summe"), r["ab_2023"].get("n"))
print("JECOIN", json.dumps({k: {kk: v.get(kk) for kk in ("n", "summe", "schlechtester")} for k, v in R["je_coin"].items()}))
for t in R["groesste"]: print("TRADE", t["coin"], dt.datetime.utcfromtimestamp(t["ein_ts"] / 1000).strftime("%Y-%m-%d %H"), t["ein"], t["aus"], t["r"], t["tief"], t["std"])
print("SHORT", [(s["x"], s.get("n"), s.get("summe"), s.get("schlechtester")) for s in R["short"]])
print("TIEFST", json.dumps({k: (v["min"], dt.datetime.utcfromtimestamp(v["wann"] / 1000).strftime("%Y-%m-%d"), v["unter_0995"]) for k, v in R["tiefst"].items()}))
print("PAPIER", J["papier"])
