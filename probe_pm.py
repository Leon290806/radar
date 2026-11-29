import os, re, asyncio, collections
from telethon import TelegramClient
from telethon.sessions import StringSession
KANAELE = ["Wolfx Signals", "GREEN GOLD SIGNALS", "Kucoin Pump Group", "Wallstreet Queen Official", "Rocket Signals", "Crypto VIP Signal",
           "Binance Pumps", "Crypto Pumps Strategy", "Crypto Pump Signals", "Mega Signals Group"]
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
ZAHL = re.compile(r"\d+[.,]\d+")
async def main():
    c = TelegramClient(StringSession(os.environ["TG_SESSION"]), int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    await c.connect()
    dialoge = {norm(d.name): d async for d in c.iter_dialogs()}
    for k in KANAELE:
        d = next((v for n, v in dialoge.items() if n.startswith(norm(k))), None)
        print("\n" + "=" * 70 + f"\n{k}: {'gefunden' if d else 'NICHT GEFUNDEN'}")
        if not d: continue
        msgs = [m async for m in c.iter_messages(d.entity, limit=4000)]
        txt = [m for m in msgs if m.message]
        print(f"Nachrichten {len(msgs)} (mit Text {len(txt)}) · {msgs[-1].date:%Y-%m-%d} bis {msgs[0].date:%Y-%m-%d} · bearbeitet {sum(1 for m in msgs if m.edit_date)}")
        sl = [m for m in txt if re.search(r"\b(SL|stop ?loss)\b", m.message, re.I)]
        tp = [m for m in txt if re.search(r"\b(TP\d?|take ?profit|target)\b", m.message, re.I)]
        pump = [m for m in txt if re.search(r"(coin (we are pumping|is)|pump (signal|announcement|will start)|next pump|the coin|#\w+/usdt)", m.message, re.I)]
        print(f"mit SL {len(sl)} · mit TP/Target {len(tp)} · Pump-Wörter {len(pump)}")
        gez = collections.Counter(w.upper() for m in txt for w in re.findall(r"[#$]([A-Za-z]{2,10})", m.message))
        print("häufige #/$-Wörter:", gez.most_common(12))
        beisp = [m for m in (sl + pump) if ZAHL.search(m.message)][:3] + [m for m in pump if not ZAHL.search(m.message)][:2]
        gesehen = set()
        for m in beisp:
            if m.id in gesehen: continue
            gesehen.add(m.id)
            print(f"\n--- {m.id} {m.date:%Y-%m-%d %H:%M} {'(bearbeitet)' if m.edit_date else ''}\n" + re.sub(r"\n+", " | ", m.message)[:420])
    await c.disconnect()
asyncio.run(main())
