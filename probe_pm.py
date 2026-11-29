import os, json, time, requests, schutz
D = schutz.journal_laden("speicher/kanaele_ergebnis.enc", os.environ["RADAR_PASSWORT"])
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (privater Backtest)"
def get(u, **p):
    try:
        r = S.get(u, params=p, timeout=25); return r.status_code, r.text[:2000]
    except Exception as e: return 0, type(e).__name__
def bybit(c, ts):
    s, t = get("https://api.bybit.com/v5/market/kline", category="linear", symbol=c + "USDT", interval="1", start=ts - 600000, end=ts + 3600000, limit=10)
    return s, ('"list":[[' in t), t[:80]
def okx(c, ts):
    s, t = get("https://www.okx.com/api/v5/market/history-candles", instId=c + "-USDT-SWAP", bar="1m", after=ts + 3600000, limit=10)
    return s, ('"data":[[' in t), t[:80]
def gate(c, ts):
    s, t = get("https://api.gateio.ws/api/v4/futures/usdt/candlesticks", contract=c + "_USDT", interval="1m", **{"from": ts // 1000 - 600, "to": ts // 1000 + 3600})
    return s, (t.startswith("[{")), t[:80]
def mexc(c, ts):
    s, t = get(f"https://contract.mexc.com/api/v1/contract/kline/{c}_USDT", interval="Min1", start=ts // 1000 - 600, end=ts // 1000 + 3600)
    return s, ('"time":[1' in t), t[:80]
def kucoinf(c, ts):
    s, t = get("https://api-futures.kucoin.com/api/v1/kline/query", symbol=c + "USDTM", granularity=1, **{"from": ts - 600000, "to": ts + 3600000})
    return s, ('"data":[[' in t), t[:80]
B = {"bybit": bybit, "okx": okx, "gate": gate, "mexc": mexc, "kucoin-futures": kucoinf}
# Funktionstest mit BTC heute
jetzt = int(time.time() * 1000) - 7200000
for n, f in B.items(): print("TEST", n, f("BTC", jetzt))
for p in D["netzwerk"]["pumps"]:
    treffer = []
    for n, f in B.items():
        s, ok, t = f(p["coin"], p["ts"])
        if ok: treffer.append(n)
        elif s not in (200, 404, 400): treffer.append(f"{n}?{s}")
        time.sleep(0.15)
    print(time.strftime("%Y-%m-%d", time.gmtime(p["ts"] / 1000)), p["coin"], p.get("boerse"), p["sim"].get("status"), "-> Futures:", treffer or "keine")
