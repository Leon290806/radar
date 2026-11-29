import os, requests, json
T = os.environ["FREELANCER_TOKEN"].strip()
H = {"freelancer-oauth-v1": T, "User-Agent": "auftrags-radar (privat)"}
def get(p, params=None):
    r = requests.get("https://www.freelancer.com/api" + p, params=params, headers=H, timeout=30)
    return r.status_code, (r.json().get("result") if r.headers.get("content-type","").startswith("application/json") else r.text[:200])
def suche(d, pfad=""):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            p = f"{pfad}.{k}" if pfad else k
            if any(w in k.lower() for w in ("bid", "quota", "membership", "limit", "credit", "package", "remaining", "balance")) and not isinstance(v, (dict, list)):
                out[p] = v
            out.update(suche(v, p))
    elif isinstance(d, list):
        for i, v in enumerate(d[:2]): out.update(suche(v, f"{pfad}[{i}]"))
    return out
for p, prm in [("/users/0.1/self/", {"membership_details": "true", "limited_account": "true", "status": "true"}),
               ("/memberships/0.1/packages/", None), ("/users/0.1/self/memberships/", None),
               ("/projects/0.1/bids/remaining/", None), ("/users/0.1/self/bid_quota/", None)]:
    c, res = get(p, prm)
    print("P", p, c, json.dumps(suche(res) if isinstance(res, (dict, list)) else res)[:1500])
