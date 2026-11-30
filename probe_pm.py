import os, glob, schutz, requests, time, datetime as dt
f = [p for p in glob.glob("speicher/*.enc") if "meme" in p]
print("F", f)
J = schutz.journal_laden(f[0], os.environ["RADAR_PASSWORT"])
for t in J["trades"]:
    if (t.get("pct") or 0) > 5:
        print("T", t["s"], t["sym"], t["mint"], dt.datetime.utcfromtimestamp(t["ein"]/1000), dt.datetime.utcfromtimestamp(t["aus"]/1000), t["pct"], t["hoch"], t["grund"], t["teile"])
        pools = requests.get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{t['mint']}/pools", timeout=30).json().get("data") or []
        for p in pools[:2]:
            adr = p["attributes"]["address"]
            time.sleep(2)
            for tok in (t["mint"], None):
                prm = {"aggregate": 1, "limit": 1000, "currency": "usd", "before_timestamp": int(t["aus"]/1000) + 7200}
                if tok: prm["token"] = tok
                d = requests.get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{adr}/ohlcv/minute", params=prm, timeout=30).json()
                L = sorted((d.get("data") or {}).get("attributes", {}).get("ohlcv_list") or [])
                L = [c for c in L if t["ein"]/1000 - 120 <= c[0] <= t["aus"]/1000 + 3600]
                if L:
                    o = L[0][1]; hi = max(c[2] for c in L if c[0] <= t["aus"]/1000 + 60); lo = min(c[3] for c in L if c[0] <= t["aus"]/1000 + 60)
                    end = [c for c in L if c[0] <= t["aus"]/1000 + 60][-1][4]
                    print("K", adr[:10], "token" if tok else "ohne", "start", o, "hoch", hi, "tief", lo, "ende", end, "hoch/start", round(hi/o, 3), "ende/start", round(end/o, 3), "danach1h", L[-1][4])
                time.sleep(2)
