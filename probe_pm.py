import requests, json, os
H = {"User-Agent": "LN-Automation-Auftragsradar/1.0 (+https://www.ln-automation.de)", "Accept": "application/json"}
url = "https://www.freelancer.com/api/projects/0.1/projects/active/?query=python&limit=40&job_details=true&user_details=true&user_reputation=true&user_employer_reputation=true&user_status=true&sort_field=time_updated"
r = requests.get(url, headers=H, timeout=30); res = r.json().get("result", {})
ps = res.get("projects") or []; us = res.get("users") or {}
print("A", r.status_code, "projekte", len(ps), "owner_id da", sum(1 for p in ps if p.get("owner_id")), "users", len(us))
hist = [((us.get(str(p.get("owner_id"))) or {}).get("employer_reputation") or {}).get("entire_history") or {} for p in ps]
zok = [bool(((us.get(str(p.get("owner_id"))) or {}).get("status") or {}).get("payment_verified")) for p in ps]
print("B mit Historie >=1 abgeschlossen", sum(1 for h in hist if (h.get("complete") or 0) >= 1), "zahlung_ok", sum(zok), "Beispiel", json.dumps(hist[:2])[:250])
import statistics
bc = [(p.get("bid_stats") or {}).get("bid_count") or 0 for p in ps]
print("C Gebote je Projekt median", statistics.median(bc) if bc else None)
