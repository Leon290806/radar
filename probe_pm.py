import requests, time, json
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (privat, Papier-Test)"
D="https://data-api.polymarket.com/v2"; G="https://gamma-api.polymarket.com"
a=S.get(D+"/activity",params={"user":"0x3c58ef422754ff22c7e806336feba0064d8b776b","limit":50,"type":"TRADE","start":int(time.time())-86400},timeout=30).json()["data"]
cs=list({x["condition_id"] for x in a})[:5]
for extra in ([], [("closed","true")], [("closed","false")]):
    r=S.get(G+"/markets",params=[("condition_ids",c) for c in cs]+[("limit",50)]+extra,timeout=30)
    print("EXTRA",extra,r.status_code,len(r.json()) if r.ok else r.text[:200], [ (m.get("closed"), m.get("outcomePrices"), m.get("umaResolutionStatus")) for m in (r.json() if r.ok else [])][:5])
r=S.get(G+"/markets",params={"condition_ids":",".join(cs),"closed":"true"},timeout=30); print("KOMMA", r.status_code, len(r.json()) if r.ok else r.text[:200])
b=S.get(D+"/activity",params={"user":"0xd1c76931","limit":5,"type":"TRADE"},timeout=30); print(b.status_code)
