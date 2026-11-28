import json, time, requests
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (privat, Papier-Test)"
G="https://gamma-api.polymarket.com"; D="https://data-api.polymarket.com"; C="https://clob.polymarket.com"
now=int(time.time()); start=now//900*900
for back in (2, 3, 96*7, 96*30):
    st=start-900*back; slug=f"btc-updown-15m-{st}"
    r=S.get(G+"/events",params={"slug":slug},timeout=30); ev=r.json() if r.ok else []
    print("\n==",slug,r.status_code,len(ev))
    if not ev: continue
    e=ev[0]; print({k:e.get(k) for k in ("title","startDate","endDate","closed","negRisk","seriesSlug","resolutionSource")})
    print("EVENT KEYS", sorted(e.keys()))
    m=e["markets"][0]
    print("MARKET KEYS", sorted(m.keys()))
    print({k:m.get(k) for k in ("question","outcomes","outcomePrices","clobTokenIds","conditionId","eventStartTime","endDate","closedTime","umaResolutionStatus","feesEnabled","feeType","takerBaseFee","makerBaseFee","feeSchedule","volumeNum","liquidityNum","description")})
    tok=json.loads(m["clobTokenIds"])
    for url,p in ((D+"/v2/prices-history",{"token_id":tok[0],"bucket_seconds":60,"start_ts":st-60,"end_ts":st+960}),
                  (C+"/prices-history",{"market":tok[0],"startTs":st-60,"endTs":st+960,"fidelity":1})):
        x=S.get(url,params=p,timeout=30); print("PH",url,x.status_code,x.text[:700])
    x=S.get(D+"/v2/trades",params={"market":m["conditionId"],"limit":500},timeout=30)
    print("TR",x.status_code, len(x.json()) if x.ok else x.text[:200])
    if x.ok and x.json():
        t=x.json(); print(t[0]); ts=[a.get("timestamp") for a in t]; print("ts range", min(ts)-st, max(ts)-st, "n", len(t))
x=S.get(G+"/events",params={"series_slug":"btc-up-or-down-15m","limit":3,"closed":"true","order":"endDate","ascending":"false"},timeout=30)
print("\nSERIES", x.status_code, [ (e.get("slug"),e.get("endDate")) for e in (x.json() if x.ok else [])][:3])
