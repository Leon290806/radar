import os, requests, json
TOK = os.environ["FREELANCER_TOKEN"].strip(); H = {"freelancer-oauth-v1": TOK}
res = requests.get("https://www.freelancer.com/api/projects/0.1/projects/active/?query=writing&limit=30&user_details=true&user_employer_reputation=true", headers=H, timeout=30).json()["result"]
P = res["projects"]; print("P0 keys2", sorted(P[0].keys())[60:])
for p in P[:4]: print("CE", json.dumps(p.get("client_engagement"))[:300], "| owner", p.get("owner_id"), "| owners", str(p.get("owner_info") or p.get("owner"))[:150])
print("RESKEYS", list(res.keys()))
