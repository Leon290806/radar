import os, re, asyncio
from telethon import TelegramClient
from telethon.sessions import StringSession
ZIEL = "Wolfx Signals"
async def main():
    c = TelegramClient(StringSession(os.environ["TG_SESSION"]), int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    await c.connect()
    print("angemeldet:", await c.is_user_authorized())
    ent = None
    n_dialoge = 0
    async for d in c.iter_dialogs():
        n_dialoge += 1
        if d.name.strip().lower() == ZIEL.lower():
            ent = d.entity
    print("Dialoge:", n_dialoge, "| gefunden:", bool(ent))
    if not ent: return
    msgs = [m async for m in c.iter_messages(ent, limit=3000)]
    print("Nachrichten:", len(msgs), "von", msgs[-1].date, "bis", msgs[0].date)
    sig = [m for m in msgs if m.message and re.search(r"\b(SL|STOP ?LOSS)\b", m.message, re.I) and re.search(r"\bTP\d?\b|TAKE ?PROFIT", m.message, re.I)]
    print("mit SL+TP:", len(sig))
    for m in sig[:6]:
        print("\n---", m.id, m.date, "bearbeitet:", m.edit_date)
        print(m.message[:400])
    erg = [m for m in msgs if m.message and re.search(r"(TP\s?\d?\s*(hit|reached|✅)|SL hit|stopped)", m.message, re.I)]
    print("\nErgebnis-Meldungen:", len(erg))
    for m in erg[:4]:
        print("\n+++", m.id, m.date, "Antwort auf", m.reply_to_msg_id); print(m.message[:200])
    await c.disconnect()
asyncio.run(main())
