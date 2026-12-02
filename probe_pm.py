import os, requests, json
H = {"freelancer-oauth-v1": os.environ["FREELANCER_TOKEN"].strip(), "User-Agent": "auftrags-radar (privat)"}
r = requests.get("https://www.freelancer.com/api/users/0.1/self/", params={"membership_details": "true"}, headers=H, timeout=30)
m = (r.json().get("result") or {}).get("membership_package") or {}
print("M", json.dumps({k: v for k, v in m.items() if not isinstance(v, (dict, list))})[:1500])
for p in ("/memberships/0.1/subscriptions/", "/memberships/0.1/self/", "/users/0.1/self/memberships/"):
    r = requests.get("https://www.freelancer.com/api" + p, headers=H, timeout=30)
    t = r.text
    print("P", p, r.status_code, t[:600])
