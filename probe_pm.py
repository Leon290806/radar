import sys, time; sys.path.insert(0, "smart")
import krypto15 as K
KK={"maerkte":[],"cursor":None}; K.laden(KK, 400); K.auswerten(KK); A=KK["auswertung"]
print("maerkte", A["n_maerkte"], "mit preis 60s", A["mit_preis"], "haupt", A["haupt"])
for k in A["kalibrierung"]: print("KAL", k)
for z in A["raster"]:
    print("R", z["sek"], z["lo"], z["hi"], "taker" if z["taker"] else "maker", z["n"], z["kurs"] and round(z["kurs"],4), z["quote"] and round(z["quote"],4), z["roi"] and round(z["roi"],4), z["roi_a"] and round(z["roi_a"],4), z["roi_b"] and round(z["roi_b"],4))
alt=[m for m in KK["maerkte"] if m["f"]<0.03]; neu=[m for m in KK["maerkte"] if m["f"]>=0.03]
print("fee 0.01:", len(alt), "fee 0.05:", len(neu), "wechsel", neu[0]["s"] if neu else None)
