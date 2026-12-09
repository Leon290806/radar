import requests, json
H = {"User-Agent": "LN-Automation-Auftragsradar/1.0 (+https://www.ln-automation.de)", "Accept": "application/json"}
for extra in ("", "&user_employer_reputation=true"):
    url = ("https://www.freelancer.com/api/projects/0.1/projects/active/?query=python&limit=40&job_details=true&full_description=true&upgrade_details=true&user_details=true&user_reputation=true&compact=true&sort_field=time_updated" + extra)
    r = requests.get(url, headers=H, timeout=30); res = r.json().get("result", {}) if r.status_code == 200 else {}
    us = res.get("users") or {}
    hist = [((x.get("employer_reputation") or {}).get("entire_history") or {}) for x in us.values()]
    print("VAR", extra or "ohne", r.status_code, "projekte", len(res.get("projects") or []), "users", len(us), "mit employer_rep", sum(1 for x in us.values() if x.get("employer_reputation")),
          "Kunden mit >=1 abgeschlossen", sum(1 for h in hist if (h.get("complete") or 0) >= 1), "Beispiel", json.dumps(hist[:3])[:300])
