import requests, json
import os
H = {"User-Agent": "auftrags-radar (privat)", "Accept": "application/json", "freelancer-oauth-v1": os.environ.get("FREELANCER_TOKEN", "").strip()}
B = "https://www.freelancer.com/api"
r = requests.get(B + "/projects/0.1/projects/active/?query=python&limit=40&compact=true&sort_field=time_updated", headers=H, timeout=30).json()["result"]
ids = sorted({p.get("owner_id") for p in r["projects"] if p.get("owner_id")})
print("IDS", len(ids), "Projekt-Felder", sorted(r["projects"][0].keys())[:60] if r["projects"] else None)
for pfad in ("/users/0.1/users/", "/users/0.1/users"):
    for par in ("employer_reputation", "user_employer_reputation"):
        pp = [("users[]", i) for i in ids[:30]] + [(par, "true"), ("status", "true")]
        t = requests.get(B + pfad, params=pp, headers=H, timeout=30)
        us = (t.json().get("result") or {}).get("users") or {} if t.status_code == 200 else {}
        hist = [((x.get("employer_reputation") or {}).get("entire_history") or {}) for x in us.values()]
        print("VAR", pfad, par, t.status_code, "users", len(us), "mit rep", sum(1 for x in us.values() if x.get("employer_reputation")), ">=1 abgeschl.", sum(1 for h in hist if (h.get("complete") or 0) >= 1),
              "zahlung_ok", sum(1 for x in us.values() if (x.get("status") or {}).get("payment_verified")), t.text[:120] if t.status_code != 200 else json.dumps(hist[:2])[:200])
