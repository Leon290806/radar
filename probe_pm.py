import json, requests
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (privat, Papier-Test)"
o=S.get("https://data-api.polymarket.com/v2/openapi.json",timeout=30).json()
for path in ("/v2/leaderboard","/v2/activity","/v2/positions","/v2/trades"):
    for k,v in o["paths"].items():
        if k.endswith(path.replace("/v2","")) or k==path:
            for meth,d in v.items():
                print("\n==",k,meth)
                for p in d.get("parameters",[]):
                    if "$ref" in p:
                        ref=p["$ref"].split("/")[-1]; p=o["components"]["parameters"].get(ref,p)
                    sch=p.get("schema",{})
                    if "$ref" in sch: sch=o["components"]["schemas"].get(sch["$ref"].split("/")[-1],sch)
                    print("  ",p.get("name"),p.get("in"),json.dumps({k2:sch.get(k2) for k2 in ("type","enum","default","maximum")}),(p.get("description") or "")[:120])
