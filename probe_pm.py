import sys, io, zipfile, datetime as dt, requests, numpy as np
sys.path.insert(0, "stable")
import main as SM
R = SM.reihen()
S = requests.Session()
def minuten(sym, tag):
    r = S.get(f"https://data.binance.vision/data/spot/daily/klines/{sym}/1m/{sym}-1m-{tag}.zip", timeout=60)
    if not r.ok: return []
    z = zipfile.ZipFile(io.BytesIO(r.content)); out = []
    for zeile in z.read(z.namelist()[0]).decode().splitlines():
        f = zeile.split(",")
        t = int(f[0]); t = t // 1000 if t > 1e14 else t
        out.append((t, float(f[1]), float(f[2]), float(f[3]), float(f[4]), float(f[7])))
    return out
for gebot in (0.99, 0.98):
    print(f"\n===== Kauf-Order bei {gebot}")
    alle = []
    for name, (ts, px) in R.items():
        if name not in SM.GEDECKT: continue
        for t in SM.handeln_limit(ts, px, SM.TIEFS[name], gebot, 0.001, 180):
            alle.append((name, t))
    alle.sort(key=lambda x: -x[1]["r"])
    gesamt_r = sum(t["r"] for _, t in alle)
    for name, t in alle:
        sym = SM.COINS[name][0][-1] if name != "USDP" else ("PAXUSDT" if t["ein_ts"] < 1630000000000 else "USDPUSDT")
        tag = dt.datetime.utcfromtimestamp(t["ein_ts"] / 1000).strftime("%Y-%m-%d")
        M = [m for m in minuten(sym, tag) if t["ein_ts"] <= m[0] < t["ein_ts"] + 3_600_000]
        unter = [m for m in M if m[3] <= gebot]
        vol = sum(m[5] for m in unter)
        min_unter = len(unter)
        print(f"{name:6s} {tag} {dt.datetime.utcfromtimestamp(t['ein_ts']/1000):%H}h Ergebnis {t['r']*100:+.2f} % · Minuten mit Kurs ≤ Gebot: {min_unter:3d} · Umsatz in diesen Minuten {vol:12,.0f} $ · tiefste Minute {min((m[3] for m in M), default=float('nan')):.4f}", flush=True)
    print(f"Summe aller {len(alle)} Trades: {gesamt_r*100:+.1f} %")
