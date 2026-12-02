import requests, urllib.robotparser, json
from concurrent.futures import ThreadPoolExecutor
UA = "Mozilla/5.0 (Preisfehler-Scanner, privat, langsam)"
S = requests.Session(); S.headers["User-Agent"] = UA
dom = [l.strip() for l in open("shop_kandidaten.txt") if l.strip() and not l.startswith("#")]
def pruef(d):
    basis = f"https://{d}"
    try:
        rp = urllib.robotparser.RobotFileParser(); r = S.get(basis + "/robots.txt", timeout=15); rp.parse(r.text.splitlines() if r.ok else [])
    except Exception:
        rp = None
    out = []
    for typ, pfad in (("shopify", "/products.json?limit=250"), ("woo", "/wp-json/wc/store/v1/products?per_page=100")):
        if rp and not rp.can_fetch(UA, basis + pfad.split("?")[0]):
            out.append(f"{typ}:robots-verbot"); continue
        try:
            r = S.get(basis + pfad, timeout=20)
            j = r.json() if "json" in r.headers.get("content-type", "") else None
            n = len(j.get("products", [])) if isinstance(j, dict) else (len(j) if isinstance(j, list) else 0)
            if r.ok and n:
                return d, typ, n, r.url
            out.append(f"{typ}:{r.status_code}")
        except Exception as e:
            out.append(f"{typ}:{type(e).__name__}")
    return d, None, 0, ",".join(out)
with ThreadPoolExecutor(8) as ex:
    for d, typ, n, info in ex.map(pruef, dom):
        print("D", d, typ, n, info[:90])
