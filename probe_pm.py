import requests, zipfile, io
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (privater Backtest)"
def monat(sym, m, iv="1h"):
    r = S.get(f"https://data.binance.vision/data/spot/monthly/klines/{sym}/{iv}/{sym}-{iv}-{m}.zip", timeout=30)
    if not r.ok: return None
    z = zipfile.ZipFile(io.BytesIO(r.content)); L = z.read(z.namelist()[0]).decode().splitlines()
    lo = min(float(x.split(",")[3]) for x in L); hi = max(float(x.split(",")[2]) for x in L)
    return len(L), lo, hi
for sym in ["USDCUSDT", "BUSDUSDT", "TUSDUSDT", "USDPUSDT", "PAXUSDT", "FDUSDUSDT", "USTUSDT", "DAIUSDT", "USD1USDT", "USDEUSDT", "PYUSDUSDT", "EURIUSDT", "AEURUSDT", "EURUSDT", "EURCUSDT", "USDCEUR", "XUSDUSDT", "RLUSDUSDT", "BFUSDUSDT"]:
    treffer = []
    for m in ["2020-06", "2021-06", "2022-05", "2023-03", "2023-11", "2024-06", "2025-03", "2025-10", "2026-10"]:
        x = monat(sym, m)
        if x: treffer.append((m, x[0], round(x[1], 4), round(x[2], 4)))
    print(sym, treffer)
r = S.get("https://api.coingecko.com/api/v3/simple/price", params={"ids": "tether,usd-coin,usd1-wlfi,first-digital-usd,ethena-usde,dai,paypal-usd,euro-coin,stasis-eurs,true-usd,ripple-usd,eurite", "vs_currencies": "usd,eur"}, timeout=20)
print("CG", r.status_code, r.text[:600])
r = S.get("https://api.kraken.com/0/public/OHLC", params={"pair": "USDTUSD", "interval": 1440}, timeout=20); j = r.json(); k = list(j.get("result", {}).values())[0] if j.get("result") else []
print("Kraken USDTUSD", r.status_code, len(k), k[:1], "min", min(float(x[3]) for x in k) if k else None)
for p in ["USDCUSD", "EURCUSD", "USDCEUR", "EURCEUR", "PYUSDUSD", "RLUSDUSD", "USD1USD"]:
    r = S.get("https://api.kraken.com/0/public/Ticker", params={"pair": p}, timeout=20); print("Kraken", p, r.text[:160])
r = S.get("https://www.okx.com/api/v5/market/tickers", params={"instType": "SPOT"}, timeout=20)
st = [x for x in r.json().get("data", []) if x["instId"].split("-")[0] in ("USDC", "DAI", "FDUSD", "USDE", "PYUSD", "USD1", "EURC", "TUSD", "RLUSD", "USDG")]
print("OKX", [(x["instId"], x["last"]) for x in st])
