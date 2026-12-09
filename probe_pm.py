import os, requests, json
H = {"freelancer-oauth-v1": os.environ.get("FREELANCER_TOKEN", "").strip(), "User-Agent": "auftrags-radar (privat)"}
B = "https://www.freelancer.com/api"
r = requests.get(B + "/projects/0.1/projects/active/?limit=30&sort_field=time_updated", headers=H, timeout=30).json().get("result") or {}
ps = r.get("projects") or []
ids = list({p["owner_id"] for p in ps})
q = "&".join(f"users[]={i}" for i in ids)
u = requests.get(B + f"/users/0.1/users/?{q}&employer_reputation=true&reputation=true&status=true", headers=H, timeout=30)
print("STATUS", u.status_code)
us = (u.json().get("result") or {}).get("users") or {}
hist = []
for x in us.values():
    er = (x.get("employer_reputation") or {}).get("entire_history") or {}
    hist.append((er.get("all"), er.get("complete"), er.get("reviews")))
print("ER", json.dumps((next(iter(us.values()), {}) .get("employer_reputation") or {}))[:500])
print("HIST (all, complete, reviews)", hist[:30])
print("ANTEIL mit >=1 abgeschlossenem Projekt", round(sum(1 for a, c, rv in hist if (c or 0) >= 1) / max(len(hist), 1), 2), "von", len(hist))
