import os, sys, math, json
sys.path.insert(0, "kanaele"); sys.path.insert(1, ".")
import numpy as np, schutz
import einstellungen as E, parser as PA, auswertung as AW, kurse as KU
E.MAX_TAGE = {'gold': 1.5, 'forex': 1.5, 'krypto': 1.5}   # nur bereits geladene Tage nutzen (Haltedauer max. 36 Std.)
J = schutz.journal_laden("speicher/kanaele.enc", os.environ["RADAR_PASSWORT"])
MIN, STD, TAG = 60000, 3600000, 86400000
def st(w):
    w = [x for x in w if x is not None and math.isfinite(x)]
    if len(w) < 2: return f"n={len(w)}"
    m = sum(w) / len(w); sd = (sum((x - m) ** 2 for x in w) / (len(w) - 1)) ** .5
    return f"n={len(w)} Ø={m:+.3f} t={m / (sd / len(w) ** .5) if sd else 0:+.2f}"
GRID_SL = [0.5, 1.0, 1.5, 2.0]
GRID_TP = [0.5, 1.0, 1.5, 2.0, 3.0]
for kanal in ("wolfx", "greengold", "wsq", "binancepumps"):
    K = J["kanaele"][kanal]
    sig = []
    for m in sorted(K["msgs"].values(), key=lambda m: m["ts"]):
        s = PA.signal(kanal, m)
        if s: sig.append((m["ts"], s))
    drift = {h: [] for h in (15, 60, 240, 1440)}; drift_pct = {h: [] for h in drift}
    grid = {}   # (inv, msl, ktp) -> list of (ts, R)
    for ts, s in sig:
        art = AW._art(s)
        R, _ = AW._daten(s, ts, ts + 2 * TAG - 2 * STD)
        if R is None or not len(R["t"]): continue
        t = R["t"]; i0 = AW._erstes(t >= (ts // MIN + 1) * MIN)
        if i0 is None: continue
        ref = s.get("preis") or sum(s["zone"]) / 2
        d = abs(ref - s["sl"]); seite = s["seite"]
        mid0 = (R["o"][i0] + R["ao"][i0]) / 2
        for h in drift:
            j = AW._erstes(t >= t[i0] + h * MIN)
            if j is None: continue
            mid = (R["c"][j] + R["ac"][j]) / 2
            drift[h].append(seite * (mid - mid0) / d); drift_pct[h].append(seite * (mid / mid0 - 1) * 100)
        for inv in (1, -1):
            for msl in GRID_SL:
                for ktp in GRID_TP:
                    sd = seite * inv
                    s2 = {**s, "seite": sd, "sl": ref - sd * msl * d, "tps": [ref + sd * ktp * msl * d]}
                    if s.get("zone"): s2["zone"] = s["zone"]
                    try: e = AW._spielen(s2, ts, R, art)
                    except Exception: continue
                    r = (e.get("regeln") or {}).get("tp1")
                    if r and r[0] is not None: grid.setdefault((inv, msl, ktp), []).append((ts, r[0]))
    print(f"\n===== {kanal}: {len(sig)} Signale")
    print("Richtung (Bewegung in Signalrichtung, in Stop-Abständen | in %):")
    for h in drift: print(f"   nach {h:>4} Min: {st(drift[h])}   |  {st(drift_pct[h])}")
    if not grid: continue
    n = max(len(v) for v in grid.values()); 
    alle_ts = sorted({ts for v in grid.values() for ts, _ in v}); grenze = alle_ts[len(alle_ts) // 2]
    zeilen = []
    for k, v in grid.items():
        a = [r for ts, r in v if ts < grenze]; b = [r for ts, r in v if ts >= grenze]
        zeilen.append((sum(a) / len(a) if a else -9, k, a, b, [r for _, r in v]))
    zeilen.sort(key=lambda z: -z[0])
    orig = next(z for z in zeilen if z[1] == (1, 1.0, 1.0))
    print(f"Regel Stop wie Kanal, Ziel = 1x Stop-Abstand: gesamt {st(orig[4])}")
    print("Beste 5 Varianten in 1. Hälfte -> wie in 2. Hälfte:")
    for z in zeilen[:5]:
        inv, msl, ktp = z[1]
        print(f"   {'GEGEN' if inv < 0 else 'mit  '} Stop {msl}x Ziel {ktp}R:  1. Hälfte {st(z[2])}  ->  2. Hälfte {st(z[3])}")
    besten2 = sorted(zeilen, key=lambda z: -(sum(z[3]) / len(z[3]) if z[3] else -9))[0]
    print(f"   (beste Variante der 2. Hälfte wäre {besten2[1]} mit {st(besten2[3])} – im Nachhinein ausgesucht)")
    pos = sum(1 for z in zeilen if z[3] and sum(z[3]) / len(z[3]) > 0)
    print(f"   Varianten mit Plus in 2. Hälfte: {pos} von {len(zeilen)}")
print("Kurse", KU.ZAEHLER)
