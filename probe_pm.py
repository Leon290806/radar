import os, requests, json
H = {"freelancer-oauth-v1": os.environ.get("FREELANCER_TOKEN", "").strip(), "User-Agent": "auftrags-radar (privat)"}
u = "https://www.freelancer.com/api/projects/0.1/projects/active/?limit=20&user_details=true&user_reputation=true&user_employer_reputation=true&user_status=true&job_details=true&sort_field=time_updated"
r = requests.get(u, headers=H, timeout=30)
print("STATUS", r.status_code)
j = r.json().get("result") or {}
us = j.get("users") or {}
ps = j.get("projects") or []
n_hist = 0
for p in ps:
    x = us.get(str(p.get("owner_id"))) or {}
    er = (x.get("employer_reputation") or {}).get("entire_history") or {}
    if er.get("complete") or er.get("all"): n_hist += 1
k = next(iter(us.values()), {})
print("FELDER", sorted(k.keys())[:40]); print("ER", json.dumps(k.get("employer_reputation"))[:400])
print("PROJEKTE", len(ps), "Kunden mit Historie", n_hist, "bid_counts", [ (p.get("bid_stats") or {}).get("bid_count") for p in ps][:20])
