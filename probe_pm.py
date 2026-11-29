import requests, zipfile, io, json, time
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (privater Backtest)"
def z(u):
    r = S.get(u, timeout=30)
    if not r.ok: return r.status_code, None
    f = zipfile.ZipFile(io.BytesIO(r.content)); return 200, f.read(f.namelist()[0]).decode().splitlines()
for d in ["2020-09-15", "2021-06-01", "2021-12-01", "2022-03-01", "2026-11-27"]:
    s, L = z(f"https://data.binance.vision/data/futures/um/daily/metrics/BTCUSDT/BTCUSDT-metrics-{d}.zip")
    print("METRICS", d, s, (len(L), L[:3]) if L else "")
s, L = z("https://data.binance.vision/data/futures/um/monthly/metrics/BTCUSDT/BTCUSDT-metrics-2024-01.zip"); print("METRICS monthly", s)
# Hyperliquid
r = S.get("https://stats-data.hyperliquid.xyz/Mainnet/leaderboard", timeout=60)
print("HL leaderboard", r.status_code, len(r.content))
if r.ok:
    rows = r.json().get("leaderboardRows", [])
    print("  Konten", len(rows), "Beispiel", json.dumps(rows[0])[:400] if rows else "")
    rows.sort(key=lambda x: -float(x.get("accountValue") or 0))
    print("  größte Kontowerte", [round(float(x["accountValue"])) for x in rows[:10]], "Nr.500:", round(float(rows[499]["accountValue"])) if len(rows) > 500 else "", "Nr.2000:", round(float(rows[1999]["accountValue"])) if len(rows) > 2000 else "")
    t0 = time.time(); n = 0; liq = []
    for x in rows[:40]:
        q = S.post("https://api.hyperliquid.xyz/info", json={"type": "clearinghouseState", "user": x["ethAddress"]}, timeout=20)
        n += 1
        for p in (q.json().get("assetPositions") or []):
            pp = p["position"]
            if pp["coin"] == "BTC": liq.append((pp["szi"], pp["entryPx"], pp.get("liquidationPx"), pp["positionValue"], pp["leverage"]))
    print(f"  40 Konten in {time.time() - t0:.1f} s, BTC-Positionen:", liq[:12])
r = S.post("https://api.hyperliquid.xyz/info", json={"type": "metaAndAssetCtxs"}, timeout=20); 
if r.ok:
    m, c = r.json(); i = [a["name"] for a in m["universe"]].index("BTC"); print("HL BTC ctx", c[i])
# Liquidationen
r = S.get("https://www.okx.com/api/v5/public/liquidation-orders", params={"instType": "SWAP", "uly": "BTC-USDT", "state": "filled", "limit": 100}, timeout=20)
print("OKX liq", r.status_code, r.text[:500])
r = S.get("https://fapi.binance.com/fapi/v1/openInterest", params={"symbol": "BTCUSDT"}, timeout=20); print("Binance fapi", r.status_code, r.text[:150])
r = S.get("https://api.bybit.com/v5/market/open-interest", params={"category": "linear", "symbol": "BTCUSDT", "intervalTime": "5min"}, timeout=20); print("Bybit", r.status_code)
