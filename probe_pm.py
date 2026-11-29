import os, re, asyncio, collections, requests, datetime as dt, subprocess
from telethon import TelegramClient
from telethon.sessions import StringSession
UTC = dt.timezone.utc
def zeig(m, n=200): return f"{m.id} {m.date:%Y-%m-%d %H:%M:%S} B:{int(bool(m.photo))} R:{m.reply_to_msg_id} | " + re.sub(r"\s*\n+\s*", " | ", m.message or "")[:n]
for u in ["https://data.binance.vision/data/futures/um/daily/klines/XAUUSDT/1m/XAUUSDT-1m-2026-11-18.zip",
          "https://data.azbit.com/api/tickers", "https://data.azbit.com/api/currencies/pairs"]:
    try: r = requests.get(u, timeout=40); print("URL", u[-60:], r.status_code, len(r.content), r.text[:160] if "azbit" in u else "")
    except Exception as e: print("URL", u, type(e).__name__)
async def main():
    c = TelegramClient(StringSession(os.environ["TG_SESSION"]), int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    await c.connect()
    dl = [v async for v in c.iter_dialogs()]
    K = lambda n: next(v for v in dl if v.name.startswith(n))
    mega = [m async for m in c.iter_messages(K("Mega Signals").entity, limit=1700)]
    ank = [m for m in mega if m.message and "Pump Signal Announcement" in m.message]
    print("Mega Ankündigungen", len(ank), "Pump-Zeit-Fenster:")
    for a in ank:
        mm = re.search(r"Date\s*:\s*\w+\s+(\w+ \d+, \d{4}).*?Time\s*:\s*(\d+):(\d+)", a.message, re.S)
        if not mm: continue
        t = dt.datetime.strptime(mm.group(1), "%B %d, %Y").replace(hour=int(mm.group(2)), minute=int(mm.group(3)), tzinfo=UTC)
        nah = [m for m in mega if abs((m.date - t).total_seconds()) < 1200]
        print(f"\n## Pump {t:%Y-%m-%d %H:%M}")
        for m in sorted(nah, key=lambda m: m.date): print("   ", zeig(m, 260))
    # alte Ankündigungen mit anderem Format
    alt = [m for m in mega if m.message and re.search(r"coin (we have picked|is|to pump)|next message will be the coin", m.message, re.I)]
    print("\nMega 'coin is'-Nachrichten", len(alt))
    for m in alt[:12]: print("   ", zeig(m, 160))
    # Crypto Pumps Strategy: Pump-Ablauf + OCR
    cps = [m async for m in c.iter_messages(K("Crypto Pumps Strategy").entity, limit=40)]
    print("\nCPS Ablauf")
    for m in reversed(cps): print("   ", zeig(m, 130), "edit", m.edit_date and f"{m.edit_date:%m-%d %H:%M:%S}")
    bild = next((m for m in cps if m.photo and not m.message), None) or next((m for m in cps if m.photo), None)
    if bild:
        p = await c.download_media(bild, file="/tmp/bild.jpg")
        print("Bild", bild.id, p, os.path.getsize(p))
        try: print("OCR:", subprocess.run(["tesseract", p, "-", "--psm", "6"], capture_output=True, text=True).stdout[:600].replace("\n", " | "))
        except Exception as e: print("OCR fehlt", e)
    # Green Gold Vielfalt
    gg = [m async for m in c.iter_messages(K("GREEN GOLD").entity, limit=4000)]
    typen = collections.Counter()
    for m in gg:
        t = m.message or ""
        if re.search(r"zone", t, re.I): typen["zone"] += 1
        if re.search(r"\b(buy|sell) (now|gold)\b", t, re.I): typen["buy/sell now"] += 1
        if re.search(r"tp ?\d.*(hit|done|✅)|(hit|done).*tp", t, re.I): typen["tp-meldung"] += 1
        if re.search(r"sl (hit|touched)|stopped", t, re.I): typen["sl-meldung"] += 1
    print("\nGreen Gold Typen", typen)
    for m in [m for m in gg if m.message and re.search(r"\b(buy|sell)\b", m.message, re.I) and re.search(r"\d{4}", m.message)][:10]: print("   ", zeig(m, 200))
    for m in [m for m in gg if m.message and re.search(r"(tp ?\d|pips|sl)", m.message, re.I) and len(m.message) < 200][:15]: print("   ", zeig(m, 150))
    # Wolfx Ergebnis + Forex
    wf = [m async for m in c.iter_messages(K("Wolfx Signals").entity, limit=4000)]
    erg = [m for m in wf if m.message and re.search(r"(hit|reached)", m.message, re.I) and m.reply_to_msg_id]
    print("\nWolfx Antworten mit hit:", len(erg))
    for m in erg[:10]: print("   ", zeig(m, 150))
    fx = [m for m in wf if m.message and re.search(r"(EUR|GBP|USD|JPY|CHF|AUD|CAD)[A-Z]{3}\s*\S*\s*(BUY|SELL)", m.message) and "XAU" not in m.message]
    for m in fx[:3]: print("   FX", zeig(m, 220))
    ohne = [m for m in wf if m.message and re.search(r"\b(BUY|SELL)\b", m.message) and not re.search(r"SL", m.message)]
    print("Wolfx BUY/SELL ohne SL", len(ohne)); [print("   ", zeig(m, 160)) for m in ohne[:5]]
    # Binance Pumps Ergebnis
    bp = [m async for m in c.iter_messages(K("Binance Pumps").entity, limit=600)]
    for m in [m for m in bp if m.message and "Pairs" not in m.message][:12]: print("   BP", zeig(m, 160))
    sig = [m for m in bp if m.message and "Pairs" in m.message]
    print("BP Signale in letzten 600:", len(sig), "Zeitraum", sig[-1].date, sig[0].date)
    # Crypto VIP Signal Calls
    vip = [m async for m in c.iter_messages(K("Crypto VIP Signal").entity, limit=4000)]
    calls = [m for m in vip if m.message and re.search(r"(open|opening|consider opening|enter) (a )?(long|short)", m.message, re.I)]
    print("\nVIP Calls", len(calls), "von", len(vip), "Zeitraum", vip[-1].date.date())
    for m in calls[:6]: print("   ", zeig(m, 200))
    await c.disconnect()
asyncio.run(main())
