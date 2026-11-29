import os, json, schutz, collections
D = schutz.journal_laden("speicher/kanaele_ergebnis.enc", os.environ["RADAR_PASSWORT"])
for k in D["kanaele"]:
    print("\n=====", k["kanal"], k.get("art"), "Nachr", k.get("anzahl"), "Lücken", k.get("luecken"), "gelöscht", k.get("geloescht"), k.get("fehler"))
    z = k.get("zus")
    if not z: continue
    if k["art"] == "signale":
        print({x: z[x] for x in ("signale", "fertig", "offen", "nicht_ausgeloest", "keine_kurse", "tp1_quote", "tp1_erwartet", "z", "vorher", "schon", "meld_gewinn", "meld_verlust", "meld_bezug", "widerspruch", "verlust_ohne_meldung", "abw_mittel", "symbole")})
        print("Regeln", json.dumps(z["regeln"]))
        print("Urteil", z["urteil"])
        st = collections.Counter((r["status"], r.get("grund")) for r in k["zeilen"]); print("Status", st.most_common(8))
        aus = collections.Counter(r["aus"].get("tp1") for r in k["zeilen"] if r["status"] == "fertig"); print("TP1-Ausgang", aus.most_common())
        aus = collections.Counter(r["aus"].get("staffel") for r in k["zeilen"] if r["status"] == "fertig"); print("Staffel-Ausgang", aus.most_common(8))
        print("Daten", collections.Counter(r.get("daten") for r in k["zeilen"]).most_common())
        jahr = collections.defaultdict(list)
        import datetime as dt
        for r in k["zeilen"]:
            if r["status"] == "fertig": jahr[dt.datetime.utcfromtimestamp(r["ts"]/1000).strftime("%Y-%m")[:7]].append(r["r"]["staffel"])
        print("je Monat staffel:", {m: (len(v), round(sum(v), 1)) for m, v in sorted(jahr.items())})
        for r in k["zeilen"][:4]: print("  ", {x: r[x] for x in ("ts", "sym", "s", "preis", "zone", "tps", "sl", "status", "ein", "markt", "abw", "p0", "r", "aus", "meld", "vorher", "schon", "dauer")})
    else:
        print(json.dumps(z)[:1500])
        if k["art"] == "analyse":
            print("Coins", collections.Counter(c["coin"] for c in k["aufrufe"]).most_common(15), collections.Counter(c["sim"].get("status") for c in k["aufrufe"]))
NW = D.get("netzwerk")
if NW:
    print("\n===== Netzwerk", json.dumps(NW["zus"])[:2500])
    for p in NW["pumps"][:60]:
        s = p["sim"]
        print("  P", p["ts"], p["coin"], p.get("boerse"), p.get("paar"), s.get("status"), s.get("grund"), s.get("vorlauf_1h"), s.get("vorlauf_6h"), s.get("gipfel"), s.get("gipfel_min"), s.get("umsatz_5min"),
              [(r["einstieg"], r["aus"].get("2"), r["aus"].get("5")) for r in s.get("tabelle", [])][:3], (p.get("behauptet") or {}).get("peak"))
    for a in NW["aufrufe"]: print("  A", a["ts"], a["coin"], a["sim"].get("status"), a["sim"].get("daten"), a["sim"].get("r"), a["sim"].get("vorlauf_24"), a["sim"].get("best_7t"))
print("Kurse", D.get("kurse"), "Dauer", D.get("dauer"))
print("Prot", D.get("protokoll"))
