# -*- coding: utf-8 -*-
"""
Einmaliger Telegram-Login für den Radar (läuft auf DEINEM Rechner, nicht auf GitHub).

  1. Terminal öffnen:   pip3 install telethon
  2. Starten:           python3 telegram_login.py
  3. API-ID und API-Hash von my.telegram.org eingeben, dann Telefonnummer, den Code aus Telegram
     und ggf. dein Zwei-Faktor-Passwort.
  4. Am Ende stehen
       - der Session-String  -> als GitHub-Secret TG_SESSION speichern
       - eine Liste deiner Gruppen/Kanäle -> schick mir nur die NAMEN der Gruppen, die der Radar lesen soll.

Der Session-String ist wie ein Login zu deinem Telegram-Konto: niemandem zeigen, nicht in den Chat kopieren,
nur als GitHub-Secret ablegen. Widerrufen kannst du ihn jederzeit in Telegram unter
Einstellungen → Geräte → die Sitzung „Radar“ beenden.
"""
from telethon.sync import TelegramClient
from telethon.sessions import StringSession

api_id = int(input("API-ID (Zahl von my.telegram.org): ").strip())
api_hash = input("API-Hash: ").strip()

with TelegramClient(StringSession(), api_id, api_hash, device_model="Radar", app_version="1.0") as client:
    print("\n=== Deine Gruppen und Kanäle (Name · Art · Mitglieder) ===")
    for d in client.iter_dialogs():
        if d.is_group or d.is_channel:
            art = "Kanal" if d.is_channel and not d.is_group else "Gruppe"
            anzahl = getattr(d.entity, "participants_count", None)
            print(f"  {d.name} · {art}" + (f" · {anzahl}" if anzahl else ""))
    print("\n=== Session-String: als GitHub-Secret TG_SESSION speichern (NICHT in den Chat kopieren) ===\n")
    print(client.session.save())
    print("\nFertig. Lege außerdem TG_API_ID und TG_API_HASH als Secrets an.")
