import os, re, asyncio, collections, lzma, struct, requests, datetime as dt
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
import time, zipfile, io
H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept": "*/*", "Referer": "https://www.dukascopy.com/"}
for u in ["https://datafeed.dukascopy.com/datafeed/XAUUSD/2026/10/19/BID_candles_min_1.bi5",
          "https://datafeed.dukascopy.com/datafeed/XAUUSD/2026/10/19/16h_ticks.bi5",
          "https://datafeed.dukascopy.com/datafeed/EURUSD/2025/05/10/BID_candles_min_1.bi5"]:
    for v in range(3):
        try:
            r = requests.get(u, headers=H, timeout=60); print("DUKA", u[-40:], r.status_code, len(r.content), r.text[:80] if r.status_code != 200 else ""); 
            if r.ok: 
                roh = lzma.decompress(r.content); print("   ", len(roh), struct.unpack(">5if", roh[:24]) if "min" in u else struct.unpack(">3i2f", roh[:20]))
                break
        except Exception as e: print("DUKA FEHLER", type(e).__name__)
        time.sleep(5)
r = S.get("https://data.binance.vision/data/spot/daily/klines/PAXGUSDT/1m/PAXGUSDT-1m-2026-11-19.zip")
if r.ok:
    z = zipfile.ZipFile(io.BytesIO(r.content)); zeilen = z.read(z.namelist()[0]).decode().splitlines()
    print("PAXG", len(zeilen), [zeilen[i] for i in (990, 995, 1000)])
r = S.get("https://api.hyperliquid.xyz/info") 
r = requests.post("https://api.hyperliquid.xyz/info", json={"type": "candleSnapshot", "req": {"coin": "PAXG", "interval": "1m", "startTime": 1763569800000, "endTime": 1763570400000}}, timeout=30)
print("HL PAXG", r.status_code, r.text[:200])
r = requests.post("https://api.hyperliquid.xyz/info", json={"type": "perpDexs"}, timeout=30); print("HL dexs", r.text[:300])
# 4) Pump-Enthüllungen im Netzwerk
async def main():
    c = TelegramClient(StringSession(os.environ["TG_SESSION"]), int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    await c.connect()
    dl = [v async for v in c.iter_dialogs()]
    d = next(v for v in dl if v.name.startswith("Mega Signals"))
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
    w = next(v for v in dl if v.name.startswith("Wolfx Signals"))
    wm = [m async for m in c.iter_messages(w.entity, limit=4000)]
    paare = collections.Counter(mm.group(1) for m in wm if m.message for mm in [re.search(r"([A-Z]{6})\s*\S*\s*(BUY|SELL)", m.message)] if mm)
    print("Wolfx Paare:", paare.most_common(15))
    for name in ("GREEN GOLD", "Wallstreet Queen", "Binance Pumps", "Crypto Pumps Strategy"):
        k = next(v for v in dl if v.name.startswith(name))
        km = [m async for m in c.iter_messages(k.entity, limit=300)]
        print(f"\n##### {name}: Bilder {sum(1 for m in km if m.photo)} / 300")
        for m in km[:300]:
            t = (m.message or "")
            if re.search(r"(hit|reached|booked|profit|closed|stop ?loss|SL hit|target ?\d? ?(done|✅))", t, re.I) and len(t) < 500:
                print(f"  {m.date:%m-%d %H:%M} antw:{m.reply_to_msg_id} " + re.sub(r"\n+", " | ", t)[:170])
                if sum(1 for _ in [0]) and False: pass
    cps = next(v for v in dl if v.name.startswith("Crypto Pumps Strategy"))
    cm = [m async for m in c.iter_messages(cps.entity, limit=60)]
    print("\n##### CPS letzte 60")
    for m in reversed(cm):
        print(f"  {m.id} {m.date:%m-%d %H:%M:%S} Bild:{bool(m.photo)} bearb:{m.edit_date:%m-%d %H:%M} " if m.edit_date else f"  {m.id} {m.date:%m-%d %H:%M:%S} Bild:{bool(m.photo)} ", re.sub(r"\n+", " | ", m.message or "")[:150])
    erg = [m for m in wm if m.message and re.search(r"(take profit|stop ?loss|SL) ?\d? ?(hit|reached)|hit (take profit|tp|sl|stop)", m.message, re.I)]
    print("\nWolfx Ergebnis-Meldungen:", len(erg), "davon als Antwort:", sum(1 for m in erg if m.reply_to_msg_id))
    for m in erg[:8]:
        print(f"+++ {m.date:%Y-%m-%d} auf {m.reply_to_msg_id}: " + re.sub(r"\n+", " | ", m.message)[:160])
    await c.disconnect()
asyncio.run(main())
