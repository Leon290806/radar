import requests, json, time
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (privater Papier-Test)"; S.headers["Accept"] = "application/json"
def get(u, **k):
    try:
        r = S.get(u, timeout=25, **k); print("URL", r.status_code, u[:110], len(r.content)); return r
    except Exception as e: print("URL FEHLER", u[:100], type(e).__name__); return None
r = get("https://api.geckoterminal.com/api/v2/networks/solana/new_pools?page=1")
pools = []
if r is not None and r.ok:
    d = r.json()["data"]; print("GT new_pools", len(d))
    for p in d[:20]:
        a = p["attributes"]; rel = p["relationships"]
        pools.append((a["address"], rel["base_token"]["data"]["id"].split("_", 1)[1], rel["dex"]["data"]["id"], a["pool_created_at"], a.get("reserve_in_usd"), a["name"]))
    for x in pools: print("  ", x)
    print("Attribute:", list(d[0]["attributes"].keys()))
r = get("https://api.geckoterminal.com/api/v2/networks/solana/dexes?page=1")
if r is not None and r.ok: print("DEXE", [x["id"] for x in r.json()["data"]][:40])
mints = [p[1] for p in pools][:20]
r = get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(mints))
if r is not None and r.ok:
    d = r.json(); print("DS Paare", len(d))
    for p in d[:6]: print("  ", p.get("dexId"), p["baseToken"]["symbol"], p.get("liquidity"), p.get("volume"), p.get("txns", {}).get("m5"), p.get("priceChange"), p.get("pairCreatedAt"), p.get("priceUsd"), p.get("marketCap"))
    if d: print("DS Schlüssel", list(d[0].keys()))
for u in ["https://api.dexscreener.com/token-profiles/latest/v1", "https://frontend-api-v3.pump.fun/coins?sort=created_timestamp&order=DESC&limit=10&includeNsfw=false",
          "https://frontend-api.pump.fun/coins?sort=created_timestamp&order=DESC&limit=5", "https://api.mainnet-beta.solana.com"]:
    r = get(u) if "mainnet" not in u else None
    if r is not None: print("   ", r.text[:250].replace("\n", " "))
r = S.post("https://api.mainnet-beta.solana.com", json={"jsonrpc": "2.0", "id": 1, "method": "getSlot"}, timeout=20); print("RPC", r.status_code, r.text[:100])
# Rugcheck
for m in mints[:3]:
    r = get(f"https://api.rugcheck.xyz/v1/tokens/{m}/report")
    if r is not None and r.ok:
        d = r.json()
        print("RC Schlüssel", sorted(d.keys()))
        print("  mintAuth", d.get("mintAuthority"), "freeze", d.get("freezeAuthority"), "rugged", d.get("rugged"), "score", d.get("score"), d.get("score_normalised"))
        print("  risks", [(x.get("name"), x.get("level"), x.get("value")) for x in d.get("risks") or []])
        print("  markets", [(x.get("marketType"), (x.get("lp") or {}).get("lpLockedPct"), (x.get("lp") or {}).get("lpLockedUSD")) for x in (d.get("markets") or [])[:3]])
        print("  topHolders", [(round(h.get("pct", 0), 2), h.get("insider"), h.get("owner", "")[:6]) for h in (d.get("topHolders") or [])[:12]])
        print("  creator", d.get("creator"), d.get("creatorBalance"), d.get("creatorTokens"), "insiders", d.get("graphInsidersDetected"), "totalHolders", d.get("totalHolders"), "knownAccounts", list((d.get("knownAccounts") or {}).items())[:3])
        print("  lockers", list((d.get("lockers") or {}).keys())[:3], "totalLPProviders", d.get("totalLPProviders"), "totalMarketLiquidity", d.get("totalMarketLiquidity"))
    time.sleep(1)
r = get(f"https://api.rugcheck.xyz/v1/tokens/{mints[0]}/report/summary")
if r is not None: print("RC summary", r.text[:600])
r = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pools[0][0]}/ohlcv/minute?aggregate=1&limit=5")
if r is not None: print("GT ohlcv", r.text[:300])
