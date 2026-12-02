import requests, csv, math
q = """[out:json][timeout:120];
(nwr["office"="tax_advisor"](around:35000,48.4167,9.0333);
 nwr["office"="accountant"](around:35000,48.4167,9.0333););
out center tags;"""
el = None
for url in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter"):
    r = requests.post(url, data={"data": q}, timeout=180, headers={"User-Agent": "LN-Automation-Leadliste/1.0 (privat)", "Accept": "application/json"})
    print("U", url, r.status_code, r.text[:120].replace("\n", " "))
    try:
        el = r.json().get("elements", []); break
    except Exception:
        continue
def dist(a, b):
    return 6371 * math.acos(min(1, math.sin(math.radians(a[0])) * math.sin(math.radians(b[0])) + math.cos(math.radians(a[0])) * math.cos(math.radians(b[0])) * math.cos(math.radians(a[1] - b[1]))))
rows = []
for e in el:
    t = e.get("tags", {})
    lat = e.get("lat") or (e.get("center") or {}).get("lat"); lon = e.get("lon") or (e.get("center") or {}).get("lon")
    if not t.get("name"): continue
    rows.append({"name": t.get("name"), "art": t.get("office"), "strasse": (t.get("addr:street", "") + " " + t.get("addr:housenumber", "")).strip(),
                 "plz": t.get("addr:postcode", ""), "ort": t.get("addr:city", ""), "telefon": t.get("phone") or t.get("contact:phone", ""),
                 "web": t.get("website") or t.get("contact:website", ""), "km": round(dist((48.4167, 9.0333), (lat, lon)), 1) if lat else ""})
rows.sort(key=lambda x: x["km"] if x["km"] != "" else 99)
with open("leads.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter=";"); w.writeheader(); w.writerows(rows)
print("N", len(rows), "mit Adresse", sum(1 for r in rows if r["strasse"]), "mit Web", sum(1 for r in rows if r["web"]))
