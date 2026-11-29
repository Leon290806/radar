import sys, math, numpy as np
sys.path.insert(0, "labor"); sys.path.insert(1, ".")
import einstellungen as E, daten
from numba import njit

@njit(cache=True)
def cluster_folge(lh, ll, lc, c, oi, b0, inv, nb, decay, hebel, gewicht, wart, K, alle, mind_rel):
    n = len(lc)
    HL = np.zeros(nb); HS = np.zeros(nb)
    out = []   # (t, bin_oben, wert_oben, bin_unten, wert_unten)
    for t in range(n):
        for i in range(nb):
            HL[i] *= decay; HS[i] *= decay
        bh = min(max(int((lh[t] - b0) * inv), 0), nb - 1)
        bl = min(max(int((ll[t] - b0) * inv), 0), nb - 1)
        for i in range(bh + 1): HS[i] = 0.0
        for i in range(bl, nb): HL[i] = 0.0
        if t > 0 and oi[t] == oi[t] and oi[t - 1] == oi[t - 1] and oi[t - 1] > 0:
            d = oi[t] - oi[t - 1]
            if d < 0:
                f = max(0.0, 1.0 + d / oi[t - 1])
                for i in range(nb):
                    HL[i] *= f; HS[i] *= f
            else:
                for j in range(len(hebel)):
                    il = int((math.log(c[t] * (1.0 - 1.0 / hebel[j] + wart)) - b0) * inv)
                    is_ = int((math.log(c[t] * (1.0 + 1.0 / hebel[j] - wart)) - b0) * inv)
                    if 0 <= il < nb: HL[il] += d * gewicht[j] / 2
                    if 0 <= is_ < nb: HS[is_] += d * gewicht[j] / 2
        if t % alle != 0 or not (oi[t] == oi[t]):
            continue
        bc = int((lc[t] - b0) * inv)
        bo, vo = -1, 0.0
        for i in range(bc + 2, min(bc + K + 1, nb)):       # mind. 2 Stufen (0,4 %) Abstand
            # Cluster = Stufe + Nachbarn
            v = HS[i] + HS[i - 1] + (HS[i + 1] if i + 1 < nb else 0.0)
            if v > vo: vo, bo = v, i
        bu, vu = -1, 0.0
        for i in range(max(bc - K, 1), bc - 1):
            v = HL[i] + HL[i - 1] + HL[i + 1]
            if v > vu: vu, bu = v, i
        if bo > 0 and bu > 0 and vo + vu > mind_rel * oi[t]:
            out.append((t, bo, vo, bu, vu))
    return out

for coin in E.COINS:
    df = daten.kerzen(coin, "1h"); oi = daten.oi(coin, df.index, "1h")
    o, h, l, c = (df[k].to_numpy(float) for k in "ohlc")
    lh, ll, lc = np.log(h), np.log(l), np.log(c)
    b0 = float(np.nanmin(ll)) - math.log(3); inv = 1 / E.HM_BIN; nb = int((float(np.nanmax(lh)) + math.log(3) - b0) * inv) + 2
    hebel = np.array([x[0] for x in E.HM_HEBEL], float); gew = np.array([x[1] for x in E.HM_HEBEL], float)
    K = int(round(math.log(1.10) * inv))
    for hw in (72, 240):
        decay = 0.5 ** (1 / hw)
        F = cluster_folge(lh, ll, lc, c, oi, b0, inv, nb, decay, hebel, gew, E.HM_WARTUNG, K, 6, 0.0005)
        n = len(c); ergeb = []
        for t, bo, vo, bu, vu in F:
            po, pu = math.exp(b0 + bo / inv), math.exp(b0 + bu / inv)
            do, du = math.log(po / c[t]), math.log(c[t] / pu)
            zuerst = None
            for k in range(t + 1, min(n, t + 24 * 14)):
                oben, unten = h[k] >= po, l[k] <= pu
                if oben and unten: zuerst = None; break
                if oben: zuerst = 1; break
                if unten: zuerst = -1; break
            if zuerst is None: continue
            gross = 1 if vo > vu else -1
            p_gross = (du / (do + du)) if gross == 1 else (do / (do + du))   # Zufall: näheres Ziel wird eher erreicht
            ergeb.append((zuerst == gross, p_gross, max(vo, vu) / min(vo, vu)))
        a = np.array([x[0] for x in ergeb], float); p = np.array([x[1] for x in ergeb]); r = np.array([x[2] for x in ergeb])
        z = (a.sum() - p.sum()) / math.sqrt((p * (1 - p)).sum())
        stark = r >= 2
        z2 = (a[stark].sum() - p[stark].sum()) / math.sqrt((p[stark] * (1 - p[stark])).sum()) if stark.sum() > 10 else float("nan")
        print(f"{coin} Halbwert {hw}h: {len(a)} Fälle · größerer Cluster zuerst erreicht {a.mean():.1%} · Zufall bei gleichem Abstand {p.mean():.1%} · z {z:+.2f}"
              f" | nur wenn doppelt so groß ({stark.sum()} Fälle): {a[stark].mean():.1%} vs {p[stark].mean():.1%} · z {z2:+.2f}", flush=True)
        # wie oft wird überhaupt ein Cluster innerhalb von 24 h erreicht – und wie oft ein beliebiges Niveau im selben Abstand?
        treff, zufall = [], []
        for t, bo, vo, bu, vu in F[::2]:
            po = math.exp(b0 + bo / inv); pu = math.exp(b0 + bu / inv)
            ende = min(n, t + 25)
            treff.append(h[t + 1:ende].max() >= po if vo >= vu else l[t + 1:ende].min() <= pu)
            # Vergleich: dasselbe Abstandsniveau, aber auf der ANDEREN Seite (ohne großen Cluster)
            d = (po / c[t]) if vo >= vu else (pu / c[t])
            zufall.append(l[t + 1:ende].min() <= c[t] / d if vo >= vu else h[t + 1:ende].max() >= c[t] / d)
        print(f"   großer Cluster in 24 h erreicht: {np.mean(treff):.1%} · gleicher Abstand in Gegenrichtung erreicht: {np.mean(zufall):.1%}", flush=True)
