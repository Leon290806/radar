import requests, re
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (Praemien-Radar, privat)"
for u in ["https://www.mydealz.de/rss/gruppe/preisfehler", "https://www.mydealz.de/rss/new", "https://www.mydealz.de/rss/neu", "https://www.mydealz.de/rss/deals", "https://www.mydealz.de/rss/gruppe/preisfehler-deals"]:
    r = S.get(u, timeout=30)
    t = re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", r.text)[1:6]
    d = re.findall(r"<pubDate>(.*?)</pubDate>", r.text)[:3]
    print("U", u, r.status_code, len(r.text), t, d)
