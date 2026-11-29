import os, json, schutz
D = schutz.journal_laden("speicher/kanaele_ergebnis.enc", os.environ["RADAR_PASSWORT"])
NW = D["netzwerk"]; Z = NW["zus"]
print("geprüft", Z["geprueft"], "von", Z["pumps"], "perp", Z["perp"], "gipfel_min", Z["gipfel_min"])
print("Gipfel", Z["gipfel"], "Vorlauf1h", Z["vorlauf_1h"])
for e, z in Z["einstiege"].items(): print("LONG", e, {m: (v.get("mittel"), v.get("quote")) for m, v in z.items()})
for d, z in Z["short"].items(): print("SHORT", d, {m: (v["mitte"].get("mittel"), v["mitte"].get("quote"), v["mitte"].get("t"), v["schlecht"].get("mittel"), v["stop"].get("mittel")) for m, v in z.items()})
for p in NW["pumps"]:
    s = p["sim"]
    if s.get("status") != "fertig": continue
    sh = {r["einstieg"]: r["aus"] for r in s.get("short", [])}
    print(p["coin"], p["boerse"], "gipfel", s["gipfel"], "@", s["gipfel_min"], "perp", s.get("perp"), "short2->30", (sh.get(2) or {}).get("30"), "short2->1440", (sh.get(2) or {}).get("1440"), "nach24", s["nach"].get("24"))
