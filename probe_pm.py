import json, requests, time, statistics, collections
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (privat, Papier-Test)"
D="https://data-api.polymarket.com/v2"
for p in ({"window":"all","order_by":"pnl","limit":3},{"window":"week","order_by":"pnl","limit":3},{"window":"month","order_by":"pnl","limit":3,"offset":50},{"window":"month","order_by":"pnl","limit":3,"category":"sports"}):
    r=S.get(D+"/leaderboard",params=p,timeout=30); print("LB",p,r.status_code,[(x["user_name"][:20],round(x["pnl"])) for x in (r.json().get("data",[]) if r.ok else [])], r.text[:150] if not r.ok else "")
mon=S.get(D+"/leaderboard",params={"window":"month","order_by":"pnl","limit":50},timeout=30).json()["data"]
mon+=S.get(D+"/leaderboard",params={"window":"month","order_by":"pnl","limit":50,"offset":50},timeout=30).json()["data"]
alle={x["user_id"]:x for x in S.get(D+"/leaderboard",params={"window":"all","order_by":"pnl","limit":50},timeout=30).json()["data"]}
print("n month", len(mon))
jetzt=int(time.time()); first=True
for x in mon[:60]:
    w=x["user_id"]
    a=S.get(D+"/activity",params={"user":w,"limit":500,"start":jetzt-7*86400},timeout=30)
    if not a.ok: print("ACT ERR",a.status_code,a.text[:100]); continue
    j=a.json(); d=[y for y in j.get("data",[]) if y.get("type")=="TRADE"]
    if first and d: print("ACT KEYS", sorted(d[0].keys())); print(d[0]); first=False
    more=bool((j.get("pagination") or {}).get("next_cursor"))
    kat=collections.Counter()
    for y in d:
        s=(y.get("slug") or "")
        k="krypto-kurz" if "updown" in s or "up-or-down" in s else ("sport" if any(t in s for t in ("nba","nfl","nhl","mlb","epl","ucl","atp","wta","soccer","ufc","cfb","cbb","lol","cs2","dota","valorant","fifa","laliga","seriea","bundesliga")) else ("politik" if any(t in s for t in ("election","trump","president","senate","mayor","vote","prime-minister")) else "andere"))
        kat[k]+=1
    buys=[float(y.get("usdc_size") or 0) for y in d if y.get("side")=="BUY"]
    print(f"{x['rank']:3d} {x['user_name'][:24]:24s} pnl_m {x['pnl']:>10.0f} vol_m {x['volume']:>11.0f} all {'ja' if w in alle else '  '} | 7T trades {len(d)}{'+' if more else ''} buys {len(buys)} med {statistics.median(buys) if buys else 0:.0f}$ kat {dict(kat.most_common(3))} sample {d[0].get('slug','')[:40] if d else ''}")
    time.sleep(0.2)
