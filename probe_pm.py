import json, time, requests
from datetime import datetime, timezone
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (privat, Papier-Test)"
G="https://gamma-api.polymarket.com"; D="https://data-api.polymarket.com"; C="https://clob.polymarket.com"
iso=lambda t: datetime.fromtimestamp(t,timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
now=int(time.time())
for q in ({"series_slug":"btc-up-or-down-15m","closed":"true","end_date_min":iso(now-14*86400),"order":"endDate","ascending":"true","limit":100},
          {"series_slug":"btc-up-or-down-15m","closed":"true","end_date_min":iso(now-14*86400),"order":"endDate","ascending":"true","limit":100,"offset":100}):
    x=S.get(G+"/events",params=q,timeout=40); ev=x.json() if x.ok else []
    print("EV",x.status_code,len(ev),[e["endDate"] for e in ev[:2]],[e["endDate"] for e in ev[-2:]], "markets/ev", set(len(e.get("markets",[])) for e in ev))
    if ev: print("has prices", ev[0]["markets"][0].get("outcomePrices"), ev[0]["markets"][0].get("feeSchedule"))
# dichte der preise in den letzten 3 min + echte trades
ev=S.get(G+"/events",params={"series_slug":"btc-up-or-down-15m","closed":"true","order":"endDate","ascending":"false","limit":6},timeout=40).json()
t0=time.time(); 
for e in ev[1:6]:
    m=e["markets"][0]; tok=json.loads(m["clobTokenIds"]); st=int(datetime.fromisoformat(m["eventStartTime"].replace("Z","+00:00")).timestamp())
    h=S.get(C+"/prices-history",params={"market":tok[0],"startTs":st-60,"endTs":st+960,"fidelity":1},timeout=30).json()["history"]
    print("\n",e["slug"],m["outcomePrices"],"n",len(h),[(p["t"]-st,p["p"]) for p in h if p["t"]-st>=700])
    tr=S.get(D+"/v2/trades",params={"condition":m["conditionId"],"limit":500},timeout=30)
    if tr.ok:
        t=tr.json(); t=t if isinstance(t,list) else t.get("data",t.get("trades",[]))
        if t:
            print("keys",sorted(t[0].keys()))
            late=[(a["timestamp"]-st,a.get("outcome"),a.get("side"),a.get("price"),round(a.get("size",0))) for a in t if a["timestamp"]-st>=840]
            print("trades n",len(t),"min off",min(a["timestamp"] for a in t)-st,"late",late[:25])
    else: print("TR",tr.status_code,tr.text[:200])
print("dauer 5 maerkte", round(time.time()-t0,1))
