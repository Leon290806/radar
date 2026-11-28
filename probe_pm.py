import sys, time, json
sys.path.insert(0, "smart")
import einstellungen as E, polymarket as PMK, seite
S, prot = {}, []
t0=time.time()
PMK.lauf(S, prot)                                   # Auswahl + erster Durchgang
for w, T in S["polymarket"].items():                # für den Test 2 Tage zurück
    T["start"] = T["letzte_ts"] = int(time.time()) - 2*86400
PMK.lauf(S, prot)
print("Protokoll", prot, "Dauer", round(time.time()-t0))
for w, T in S["polymarket"].items():
    print(f"{T['name'][:22]:22s} {T['quelle']:11s} kaeufe {T['kaeufe']:4d} verpasst {T['verpasst']:4d} n {T['n']:3d} offen {len(T['pos']):3d} real {T['real']:+8.2f}/{T['real_einsatz']:8.0f} ideal {T['ideal']:+8.2f}/{T['ideal_einsatz']:8.0f} er {T['er']:+10.0f}/{T['er_einsatz']:9.0f} kat {T['kat']}")
json.dump({"polymarket": seite.pm_daten(S), "pm_meta": seite.pm_meta(S)}, open("pm_test.json","w"))
print("cache", len(S["pm_meta"]["maerkte"]))
