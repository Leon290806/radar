import json, requests, time
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (privat, Papier-Test)"
for url,p in [("https://data-api.polymarket.com/v1/leaderboard",{"category":"OVERALL","timePeriod":"MONTH","orderBy":"PNL","limit":5}),
              ("https://data-api.polymarket.com/v2/leaderboard",{"window":"month","order_by":"pnl","limit":5}),
              ("https://data-api.polymarket.com/leaderboard",{"window":"1m","limit":5}),
              ("https://lb-api.polymarket.com/profit",{"window":"1m","limit":5}),
              ("https://lb-api.polymarket.com/volume",{"window":"1m","limit":5})]:
    try:
        r=S.get(url,params=p,timeout=30); print("\n==",url,r.status_code, r.text[:900])
    except Exception as e: print(url,e)
# Aktivität eines Kandidaten: Felder
r=S.get("https://data-api.polymarket.com/v1/leaderboard",params={"category":"OVERALL","timePeriod":"MONTH","orderBy":"PNL","limit":3},timeout=30)
try:
    w=r.json()[0].get("proxyWallet")
    a=S.get("https://data-api.polymarket.com/v2/activity",params={"user":w,"limit":5},timeout=30).json()
    print("\nACT", json.dumps(a)[:1500])
    pos=S.get("https://data-api.polymarket.com/v2/positions",params={"user":w,"limit":3},timeout=30); print("\nPOS",pos.status_code,pos.text[:800])
    g=S.get("https://gamma-api.polymarket.com/markets",params={"slug":a["data"][0]["slug"]},timeout=30).json()
    print("\nGAMMA", {k:g[0].get(k) for k in ("slug","endDate","closed","outcomes","outcomePrices","clobTokenIds","umaResolutionStatus")} if g else g)
except Exception as e: print("ERR",e)
