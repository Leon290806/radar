import os, requests
TOK = os.environ["FREELANCER_TOKEN"].strip(); H = {"freelancer-oauth-v1": TOK}
res = requests.get("https://www.freelancer.com/api/projects/0.1/projects/active/?query=writing&limit=30", headers=H, timeout=30).json()["result"]
own = [p["owner_id"] for p in res["projects"]]
u = requests.get("https://www.freelancer.com/api/users/0.1/users/", params=[("users[]", o) for o in own] + [("employer_reputation", "true"), ("status", "true"), ("reputation", "true")], headers=H, timeout=30).json()
U = (u.get("result") or {}).get("users") or {}
print("U", len(U), "of", len(own), str(u)[:200] if not U else "")
for k, v in list(U.items())[:3]:
    print("   emp", str(v.get("employer_reputation"))[:500]); print("   st", str(v.get("status"))[:200]); print("   reg", v.get("registration_date"))
hired = 0
for v in U.values():
    eh = ((v.get("employer_reputation") or {}).get("entire_history") or {})
    if (eh.get("reviews") or eh.get("complete") or 0) > 0: hired += 1
print("HIRED", hired, "of", len(U))
