import os, re, asyncio, lzma, struct, requests, datetime as dt
from telethon import TelegramClient
from telethon.sessions import StringSession
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (privat)"
_get = S.get
def sicher(u, **k):
    for v in range(3):
        try: return _get(u, timeout=60, **{x: y for x, y in k.items() if x != "timeout"})
        except Exception as e: print("FEHLER", u[:80], type(e).__name__)
    class R: ok = False; status_code = 0; content = b""; text = ""
    return R()
S.get = sicher
# 1) Dukascopy Gold Minutenkerzen
for art in ("BID", "ASK"):
    u = "https://datafeed.dukascopy.com/datafeed/XAUUSD/2026/10/19/%s_candles_min_1.bi5" % art   # Monat 0-basiert -> 19.11.2026
    r = S.get(u, timeout=30); print("DUKA", art, r.status_code, len(r.content))
    if r.ok and r.content:
        roh = lzma.decompress(r.content); n = len(roh) // 24
        rec = [struct.unpack(">5if", roh[i*24:(i+1)*24]) for i in (0, 990, 991, n-1)]
        print("  Kerzen", n, rec)
r = S.get("https://datafeed.dukascopy.com/datafeed/USDJPY/2026/09/15/BID_candles_min_1.bi5", timeout=30); print("DUKA JPY", r.status_code, len(r.content), struct.unpack(">5if", lzma.decompress(r.content)[:24]) if r.ok and r.content else "")
# 2) KuCoin API
r = S.get("https://api.kucoin.com/api/v1/market/candles", params={"type": "1min", "symbol": "FUN-USDT", "startAt": 1718557200 - 600, "endAt": 1718557200 + 1800}, timeout=30)
print("KUCOIN", r.status_code, r.text[:300])
# 3) Binance Futures Tagesdatei
r = S.get("https://data.binance.vision/data/futures/um/daily/klines/CRVUSDT/1m/CRVUSDT-1m-2026-09-01.zip", timeout=30); print("BINANCE UM", r.status_code, len(r.content))
r = S.get("https://data.binance.vision/data/futures/um/daily/klines/VVVUSDT/1m/VVVUSDT-1m-2026-11-20.zip", timeout=30); print("BINANCE UM VVV", r.status_code, len(r.content))
# 4) Pump-Enthüllungen im Netzwerk
async def main():
    c = TelegramClient(StringSession(os.environ["TG_SESSION"]), int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    await c.connect()
    d = next(v async for v in c.iter_dialogs() if v.name.startswith("Mega Signals"))
    msgs = [m async for m in c.iter_messages(d.entity, limit=1700)]
    ank = [m for m in msgs if m.message and "Pump Signal Announcement" in m.message]
    print("\nAnkündigungen:", len(ank))
    for a in ank[:6]:
        mm = re.search(r"Date\s*:\s*([^\n|]+).*?Time\s*:\s*([^\n|]+).*?Exchange\s*:\s*([^\n|]+)", a.message, re.S)
        print(f"\n### Ankündigung {a.date:%Y-%m-%d}: {mm.groups() if mm else a.message[:120]!r}")
    # Nachrichten mit kurzem Text + Ticker (mögliche Enthüllung)
    kand = [m for m in msgs if m.message and len(m.message) < 400 and re.search(r"[#$][A-Z]{2,10}\b", m.message) and re.search(r"coin|buy|pump|signal", m.message, re.I)]
    print("\nmögliche Enthüllungen:", len(kand))
    for m in kand[:14]:
        print(f"--- {m.id} {m.date:%Y-%m-%d %H:%M:%S} Bild:{bool(m.photo)} | " + re.sub(r"\n+", " | ", m.message)[:220])
    # Wolfx Ergebnis-Meldungen
    w = next(v async for v in c.iter_dialogs() if v.name.startswith("Wolfx Signals"))
    wm = [m async for m in c.iter_messages(w.entity, limit=1500)]
    erg = [m for m in wm if m.message and re.search(r"(take profit|stop ?loss|SL) ?\d? ?(hit|reached)|hit (take profit|tp|sl|stop)", m.message, re.I)]
    print("\nWolfx Ergebnis-Meldungen:", len(erg), "davon als Antwort:", sum(1 for m in erg if m.reply_to_msg_id))
    for m in erg[:8]:
        print(f"+++ {m.date:%Y-%m-%d} auf {m.reply_to_msg_id}: " + re.sub(r"\n+", " | ", m.message)[:160])
    await c.disconnect()
asyncio.run(main())
