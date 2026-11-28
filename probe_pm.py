import json, requests, time, statistics, collections
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (privat, Papier-Test)"
D="https://data-api.polymarket.com/v2"
def lb(tp, n=200):
    out, cur = [], None
    while len(out) < n:
        p={"time_period":tp,"sort_by":"PNL","limit":100}
        if cur: p={"cursor":cur}
        j=S.get(D+"/leaderboard",params=p,timeout=30).json(); out+=j.get("data",[]); cur=(j.get("pagination") or {}).get("next_cursor") or j.get("next_cursor")
        if not cur: break
    return out
mon=lb("month",200); alle={x["user_id"]:x for x in lb("all",300)}; woche={x["user_id"]:x for x in lb("week",200)}
print("n", len(mon), len(alle), len(woche)); print("keys", list(mon[0].keys()))
me=S.get(D+"/leaderboard",params={"user":"0x3c58ef422754ff22c7e806336feba0064d8b776b","time_period":"month"},timeout=30); print("ANTS", me.text[:400])
jetzt=int(time.time()); first=True
for x in mon[:80]:
    w=x["user_id"]
    a=S.get(D+"/activity",params={"user":w,"limit":1000,"start":jetzt-7*86400,"type":"TRADE"},timeout=30)
    if not a.ok: print("ACT ERR",a.status_code,a.text[:100]); continue
    j=a.json(); d=j.get("data",[])
    if first and d: print("ACT KEYS", sorted(d[0].keys())); print(json.dumps(d[0])[:700]); first=False
    more=bool((j.get("pagination") or {}).get("next_cursor"))
    kat=collections.Counter()
    for y in d:
        s=(y.get("slug") or "")+" "+(y.get("event_slug") or "")
        k="krypto-kurz" if ("updown" in s or "up-or-down" in s) else ("sport" if any(t in s for t in ("nba","nfl","nhl","mlb","epl","ucl","atp","wta","ufc","cfb","cbb","lol-","cs2","dota","val-","laliga","serie","bundesliga","ligue","mls","-vs-","fc-")) else ("politik" if any(t in s for t in ("election","trump","president","senate","mayor","vote","minister","governor")) else "andere"))
        kat[k]+=1
    buys=[float(y.get("usdc_size") or 0) for y in d if y.get("side")=="BUY"]; sells=sum(1 for y in d if y.get("side")=="SELL")
    tage=len(set(time.strftime("%j",time.gmtime(int(y["timestamp"]))) for y in d))
    print(f"{x['rank']:3d} {x['user_name'][:22]:22s} {w[:10]} pnl_m {x['pnl']:>9.0f} vol_m {x['volume']:>10.0f} all {round(alle[w]['pnl']) if w in alle else '-':>8} wk {round(woche[w]['pnl']) if w in woche else '-':>8} | 7T {len(d)}{'+' if more else ' '} B{len(buys)} S{sells} tage{tage} med {statistics.median(buys) if buys else 0:.0f}$ {dict(kat.most_common(3))} | {(d[0].get('slug') or '')[:38] if d else ''}")
    time.sleep(0.15)
