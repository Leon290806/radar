import os, requests
TOK = os.environ["FREELANCER_TOKEN"].strip(); H = {"freelancer-oauth-v1": TOK}
res = requests.get("https://www.freelancer.com/api/projects/0.1/projects/active/?query=writing&limit=30", headers=H, timeout=30).json()["result"]
P = res["projects"]; print("P0 keys", sorted(P[0].keys())[:60])
own = [p.get("owner_id") for p in P]; print("OWN", own[:5])
own = [o for o in own if o]
if own:
    url = "https://www.freelancer.com/api/users/0.1/users/?" + "&".join(f"users%5B%5D={o}" for o in set(own)) + "&employer_reputation=true&status=true"
    u = requests.get(url, headers=H, timeout=30).json(); U = (u.get("result") or {}).get("users") or {}
    print("U", len(U), str(u)[:200] if not U else "")
    hired = 0
    for v in U.values():
        eh = ((v.get("employer_reputation") or {}).get("entire_history") or {})
        hired += (eh.get("reviews") or eh.get("complete") or 0) > 0
    print("HIRED", hired, "of", len(U)); v = next(iter(U.values()), {}); print("EMP", str(v.get("employer_reputation"))[:400])
