import requests, json
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0"
def t(n, url, **kw):
    try:
        r = S.get(url, timeout=30, **kw); print("T", n, r.status_code, len(r.content), r.text[:300].replace("\n", " "))
    except Exception as e: print("T", n, "ERR", e)
t("exinfo", "https://data-api.binance.vision/api/v3/exchangeInfo?permissions=SPOT")
t("klines", "https://data-api.binance.vision/api/v3/klines?symbol=PEPEUSDT&interval=1d&startTime=0&limit=3")
t("llama_em", "https://api.llama.fi/emissions")
t("llama_em2", "https://defillama-datasets.llama.fi/emissions/index")
t("llama_pro", "https://pro-api.llama.fi/emissions")
t("cms", "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=48&pageNo=1&pageSize=5")
t("cb", "https://api.exchange.coinbase.com/products")
t("tokenomist", "https://api.tokenomist.ai/v1/unlock/events")
t("cryptorank", "https://api.cryptorank.io/v0/token-unlock")
t("mobula", "https://api.mobula.io/api/1/metadata?asset=arbitrum")
t("cg_list", "https://api.coingecko.com/api/v3/coins/arbitrum?localization=false&tickers=false&market_data=false&community_data=false&developer_data=false")
