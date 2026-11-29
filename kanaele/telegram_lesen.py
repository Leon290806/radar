# -*- coding: utf-8 -*-
"""
Liest die Kanäle über die Telegram-API (Telethon, eigenes Nutzerkonto, nur lesend).
Speichert je Kanal nur die Nachrichten, die für die Auswertung zählen (Signale, Meldungen, Pumps, Aufrufe, Analysen
und die Minuten rund um Pump-Enthüllungen) – keine privaten Chats, keine Inhalte in den öffentlichen Logs.
Löschungen: Telegram nummeriert Kanal-Nachrichten fortlaufend. Fehlende Nummern = gelöschte Nachrichten.
Verschwindet eine bereits gespeicherte Nachricht, wird sie als 'gelöscht' markiert (mit Zeitpunkt der Entdeckung).
"""
import asyncio
import re
import time
from datetime import datetime, timezone

import einstellungen as E
import parser as PA

UTC = timezone.utc


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _msg(m):
    e = getattr(m, "edit_date", None)
    return {"id": m.id, "ts": int(m.date.timestamp() * 1000), "e": int(e.timestamp() * 1000) if e else None,
            "r": getattr(m, "reply_to_msg_id", None), "b": bool(getattr(m, "photo", None)), "x": (getattr(m, "message", None) or "")[:1500]}


def relevant(kanal, art, m):
    if not m["x"]:
        return False
    if art == "signale":
        return bool(PA.signal(kanal, m) or PA.meldung(m))
    if art in ("pumps", "azbit"):
        x = m["x"].lower()
        return bool(PA.pump(kanal, m) or PA.pump_ergebnis(m) or PA.aufruf(m)
                    or re.search(r"pump signal announcement|minutes? (left|until)|next message will be|hours? left", x))
    if art == "analyse":
        return bool(PA.analyse(m))
    return False


def _bereiche(ids):
    """Sortierte ids -> Liste [von, bis] (kompakt speichern)."""
    out = []
    for i in sorted(set(ids)):
        if out and i == out[-1][1] + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return out


def _aus_bereichen(b):
    s = set()
    for a, z in b:
        s.update(range(a, z + 1))
    return s


async def _lesen(J, protokoll):
    from telethon import TelegramClient
    from telethon.errors import FloodWaitError
    from telethon.sessions import StringSession
    c = TelegramClient(StringSession(E.env("TG_SESSION")), int(E.env("TG_API_ID")), E.env("TG_API_HASH"))
    await c.connect()
    if not await c.is_user_authorized():
        protokoll.append("Telegram: Sitzung ungültig – TG_SESSION neu erzeugen")
        await c.disconnect()
        return
    dialoge = [d async for d in c.iter_dialogs()]
    for name, kanal, art in E.KANAELE:
        d = next((x for x in dialoge if _norm(x.name).startswith(_norm(name))), None)
        K = J["kanaele"].setdefault(kanal, {"name": name, "art": art, "msgs": {}, "ids": [], "geloescht": {}, "erste_id": None, "letzte_id": 0})
        K["name"], K["art"] = name, art
        if not d:
            K["fehler"] = "Kanal nicht gefunden (beigetreten?)"
            protokoll.append(f"{name}: nicht gefunden")
            continue
        K["titel"] = d.name
        ab = datetime.fromisoformat(E.LESEN_AB[art]).replace(tzinfo=UTC)
        K.pop("fehler", None)
        try:
            gesehen = _aus_bereichen(K["ids"])
            neu = []
            if not K["letzte_id"]:   # erstes Einlesen: ganze Geschichte ab LESEN_AB
                async for m in c.iter_messages(d.entity, limit=E.MAX_NACHRICHTEN):
                    if m.date < ab:
                        break
                    neu.append(m)
            else:
                async for m in c.iter_messages(d.entity, min_id=K["letzte_id"], limit=5000):
                    neu.append(m)
                # letzte NACHLESE Nachrichten erneut: Bearbeitungen + Löschungen
                nach = [m async for m in c.iter_messages(d.entity, max_id=K["letzte_id"] + 1, limit=E.NACHLESE)]
                if nach:
                    lo = min(m.id for m in nach)
                    da = {m.id for m in nach}
                    for sid, alt in list(K["msgs"].items()):
                        i = int(sid)
                        if i >= lo and i not in da and sid not in K["geloescht"]:
                            K["geloescht"][sid] = {"entdeckt": int(time.time() * 1000), **{k: alt.get(k) for k in ("ts", "x")}}
                    for i in gesehen:
                        if i >= lo and i not in da and str(i) not in K["geloescht"] and str(i) not in K["msgs"]:
                            K["geloescht"][str(i)] = {"entdeckt": int(time.time() * 1000), "ts": None, "x": None}
                    neu += nach
            try:
                import radar_zaehler
                radar_zaehler.zaehle("telegram.org", 1, 0, len(neu))
            except Exception:
                pass
            for m in neu:
                gesehen.add(m.id)
                x = _msg(m)
                if relevant(kanal, art, x):
                    alt = K["msgs"].get(str(m.id))
                    if alt and alt.get("x") != x["x"]:
                        x["vorher"] = (alt.get("vorher") or alt["x"])[:600]   # Bearbeitung festhalten
                    K["msgs"][str(m.id)] = x
            # Kontext rund um Pump-Enthüllungen (Minuten davor/danach) mitnehmen
            if art in ("pumps", "azbit"):
                zeiten = [x["ts"] for x in K["msgs"].values() if PA.pump(kanal, x)]
                for m in neu:
                    if getattr(m, "message", None) and any(abs(m.date.timestamp() * 1000 - z) < 20 * 60_000 for z in zeiten):
                        K["msgs"].setdefault(str(m.id), _msg(m))
            if gesehen:
                K["ids"] = _bereiche(gesehen)
                K["letzte_id"] = max(gesehen)
                K["erste_id"] = min(gesehen)
            K["gelesen"] = int(time.time() * 1000)
            K["anzahl"] = len(gesehen)
            protokoll.append(f"{name}: {len(neu)} Nachrichten gelesen, {len(K['msgs'])} relevant gespeichert")
        except FloodWaitError as ex:
            protokoll.append(f"{name}: Telegram bremst ({ex.seconds} s) – nächster Lauf")
        except Exception as ex:
            protokoll.append(f"{name}: Lesefehler {type(ex).__name__}")
    await c.disconnect()


def lesen(J, protokoll):
    if not (E.env("TG_SESSION") and E.env("TG_API_ID") and E.env("TG_API_HASH")):
        protokoll.append("Telegram-Zugang fehlt (TG_SESSION/TG_API_ID/TG_API_HASH)")
        return
    J.setdefault("kanaele", {})
    asyncio.run(_lesen(J, protokoll))


def luecken(K):
    """Gelöschte Nachrichten anhand fehlender Nummern: Anzahl, Anteil, nach Monat (ab erster gelesener Nachricht)."""
    if not K.get("ids"):
        return {"n": 0, "anteil": 0}
    erste, letzte = K["ids"][0][0], K["ids"][-1][1]
    gesehen = sum(z - a + 1 for a, z in K["ids"])
    fehl = (letzte - erste + 1) - gesehen
    return {"n": fehl, "anteil": fehl / max(1, letzte - erste + 1), "spanne": letzte - erste + 1}
