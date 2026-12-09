import os, requests, json
H = {"freelancer-oauth-v1": os.environ.get("FREELANCER_TOKEN", "").strip(), "User-Agent": "auftrags-radar (privat)"}
B = "https://www.freelancer.com/api"
r = requests.get(B + "/projects/0.1/projects/active/?limit=30&job_details=true&user_details=true&sort_field=time_updated", headers=H, timeout=30).json().get("result") or {}
ps = r.get("projects") or []; print("PS", len(ps))
ids = list({p["owner_id"] for p in ps})
q = "&".join(f"users[]={i}" for i in ids)
for par in ("employer_reputation=true", "user_employer_reputation=true", "reputation=true&employer_reputation=true&compact=true"):
    pp = [("users[]", i) for i in ids] + [tuple(x.split("=")) for x in par.split("&")]
    t = requests.get(B + "/users/0.1/users/", params=pp, headers=H, timeout=30)
    print("VAR", par, t.status_code, t.text[:180].replace(chr(10), " "))
    if t.status_code == 200 and "employer_reputation" in t.text:
        u = t
        break
else:
    u = t
print("STATUS", u.status_code)
us = (u.json().get("result") or {}).get("users") or {}
hist = []
for x in us.values():
    er = (x.get("employer_reputation") or {}).get("entire_history") or {}
    hist.append((er.get("all"), er.get("complete"), er.get("reviews")))
print("ER", json.dumps((next(iter(us.values()), {}) .get("employer_reputation") or {}))[:500])
print("HIST (all, complete, reviews)", hist[:30])
print("ANTEIL mit >=1 abgeschlossenem Projekt", round(sum(1 for a, c, rv in hist if (c or 0) >= 1) / max(len(hist), 1), 2), "von", len(hist))
