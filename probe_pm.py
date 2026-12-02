import requests, re
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (Praemien-Radar, privat)"
r = S.get("https://www.mydealz.de/robots.txt", timeout=30); print("R", r.status_code, [l for l in r.text.splitlines() if "rss" in l.lower() or l.startswith("Disallow: /")][:15])
for u in ["https://www.mydealz.de/rss/alle", "https://www.mydealz.de/rss/gruppe/bank-finanzen", "https://www.mydealz.de/rss/gruppe/konto", "https://www.mydealz.de/rss/gruppe/girokonto", "https://www.mydealz.de/rss/hot"]:
    try:
        r = S.get(u, timeout=30)
        titel = re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", r.text)[1:6]
        print("U", u, r.status_code, len(r.text), titel)
    except Exception as e:
        print("U", u, "ERR", type(e).__name__)
