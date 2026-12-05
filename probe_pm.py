import os, requests
TOK = os.environ["FREELANCER_TOKEN"].strip()
base = "https://www.freelancer.com/api/projects/0.1/projects/active/?query=writing&limit=10&job_details=true&user_details=true&user_reputation=true&user_status=true&user_employer_reputation=true"
for name, h in [("ohne", {}), ("mit", {"freelancer-oauth-v1": TOK})]:
    for extra in ["&compact=true", ""]:
        res = requests.get(base + extra, headers=h, timeout=30).json().get("result", {})
        u = res.get("users") or {}
        k = next(iter(u.values()), {}) if u else {}
        print("T", name, extra or "-", "users", len(u), "keys", sorted(k.keys())[:30] if k else None)
        if k:
            print("   rep", str(k.get("reputation"))[:300]); print("   emp", str(k.get("employer_reputation"))[:400]); print("   status", str(k.get("status"))[:200])
