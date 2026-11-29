import os, schutz
L = schutz.journal_laden("speicher/labor.enc", os.environ["RADAR_PASSWORT"])
for x in L["pruefung"]["ergebnisse"]:
    if x["idee"] in ("liq_magnet", "liq_sweep"):
        r = sorted(x["s1"]["raster"], key=lambda z: -z["pf"])
        print(x["coin"], x["idee"], "beste:", [(z["p"], z["pf"], z["wechsel"]) for z in r[:3]], "schlechteste:", [(z["pf"], z["wechsel"]) for z in r[-2:]])
print({c: (v["kurs"], v["oi"], max(s[1] for s in v["stufen"]), max(s[2] for s in v["stufen"])) for c, v in (L.get("heatmap") or {}).items()})
K = schutz.journal_laden("speicher/liqkarte.enc", os.environ["RADAR_PASSWORT"])
for c, k in K["karte"].items(): print(c, k["preis"], k["nah"], k["long_gesamt"], k["short_gesamt"])
