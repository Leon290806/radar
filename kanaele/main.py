# -*- coding: utf-8 -*-
"""
Signal-Kanäle prüfen: Telegram lesen -> Signale/Pumps/Aufrufe erkennen -> mit echten Kursen nachspielen ->
Ergebnis verschlüsselt speichern (das Smart-Money-Radar zeigt es im Reiter "Signal-Kanäle").
Nur Papier-Simulation. Es wird nie gehandelt.
"""
import hashlib
import json
import math
import os
import re
import sys
import time
import zlib

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(1, os.path.dirname(HIER))

import einstellungen as E  # noqa: E402
import parser as PA  # noqa: E402
import kurse as KU  # noqa: E402
import auswertung as AW  # noqa: E402
import telegram_lesen as TL  # noqa: E402
import schutz  # noqa: E402

T0 = time.time()
ENDGUELTIG = ("fertig", "nicht_ausgeloest", "keine_kurse")


def laden(pfad):
    if not os.path.exists(pfad):
        return {}
    try:
        if E.PASSWORT:
            return schutz.journal_laden(pfad, E.PASSWORT)
        return json.load(open(pfad, encoding="utf-8"))
    except Exception as ex:
        print("Laden fehlgeschlagen:", os.path.basename(pfad), type(ex).__name__)
        return {}


def speichern(daten, pfad):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    if E.PASSWORT:
        schutz.journal_speichern(daten, pfad, E.PASSWORT)
    else:
        json.dump(daten, open(pfad, "w", encoding="utf-8"), ensure_ascii=False)


VERSION = 4   # erhöhen, wenn sich die Nachspiel-Logik ändert -> alles wird neu gerechnet (Kursdateien bleiben im Cache)


def push(text, titel):
    if not E.NTFY_THEMA:
        return
    try:
        import requests
        requests.post(f"https://ntfy.sh/{E.NTFY_THEMA}", data=text.encode("utf-8"), timeout=20,
                      headers={"Title": titel.encode("utf-8"), "Click": (E.DASHBOARD_URL or "") + "#kanaele", "Tags": "rocket"})
    except Exception:
        pass


def _schluessel(kanal, mid, obj):
    return f"v{VERSION}:{kanal}:{mid}:{zlib.crc32(json.dumps(obj, sort_keys=True).encode()):08x}"


def _zeit_ok():
    return time.time() - T0 < E.ZEIT_BUDGET_S


def _merke(J, key, erg):
    if erg.get("status") in ENDGUELTIG:
        J["erg"][key] = erg
    else:
        J.setdefault("vorl", {})[key] = erg


def _hole(J, key):
    return J["erg"].get(key) or (J.get("vorl") or {}).get(key)


def _stat(werte):
    w = [x for x in werte if x is not None]
    n = len(w)
    if not n:
        return {"n": 0}
    m = sum(w) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in w) / (n - 1)) if n > 1 else 0
    return {"n": n, "mittel": round(m, 3), "summe": round(sum(w), 2), "t": round(m / (sd / math.sqrt(n)), 2) if sd > 0 else None,
            "quote": round(sum(1 for x in w if x > 0) / n, 3)}


# ---------- strukturierte Signale ----------
def signale_kanal(J, kanal, K, prot):
    msgs = sorted(K["msgs"].values(), key=lambda m: m["id"])
    sig = {}
    for m in msgs:
        s = PA.signal(kanal, m)
        if s:
            sig[m["id"]] = (m, s)
    meld = {}
    ohne_bezug = {"gewinn": 0, "verlust": 0}
    for m in msgs:
        if m["id"] in sig:
            continue
        x = PA.meldung(m)
        if not x:
            continue
        ziel = m.get("r") if m.get("r") in sig else None
        if ziel is None:
            ohne_bezug[x["art"]] += 1
            continue
        alt = meld.get(ziel)
        if not alt or x["art"] == "verlust" or (alt["art"] == "gewinn" and (x.get("tp") or 0) > (alt.get("tp") or 0)):
            meld[ziel] = {**x, "ts": m["ts"]}
    zeilen, neu = [], 0
    for mid, (m, s) in sig.items():
        key = _schluessel(kanal, mid, s)
        erg = J["erg"].get(key)
        if not erg:
            vorl = (J.get("vorl") or {}).get(key)
            if vorl and time.time() * 1000 - vorl.get("_zeit", 0) < 50 * 60_000:
                erg = vorl
            elif _zeit_ok():
                erg = AW.simuliere(s, m["ts"])
                erg["_zeit"] = int(time.time() * 1000)
                _merke(J, key, erg)
                neu += 1
            else:
                erg = vorl or {"status": "wartet"}
        g = meld.get(mid)
        regeln = erg.get("regeln") or {}
        st = regeln.get("staffel") or [None, None, None]
        widerspruch = bool(g and g["art"] == "gewinn" and erg.get("tp1_zuerst") is False and (regeln.get("tp1") or [0, ""])[1] == "Stop")
        zeilen.append({"id": mid, "ts": m["ts"], "sym": s["sym"], "s": s["seite"], "preis": s.get("preis"), "zone": s.get("zone"), "tps": s["tps"], "sl": s["sl"],
                       "hebel": s.get("hebel"), "status": erg.get("status"), "grund": erg.get("grund"), "ein": erg.get("ein"), "ein_ts": erg.get("ein_ts"),
                       "markt": erg.get("markt"), "abw": erg.get("abw"), "p0": erg.get("p0"), "tp1z": erg.get("tp1_zuerst"), "dauer": erg.get("dauer_min"),
                       "r": {k: v[0] for k, v in regeln.items()}, "aus": {k: v[1] for k, v in regeln.items()}, "aus_ts": st[2], "vorher": erg.get("vorher"),
                       "schon": erg.get("ziel_schon"), "daten": erg.get("daten"), "kosten_r": erg.get("kosten_r"),
                       "meld": (("SL" if g["art"] == "verlust" else ("alle Ziele" if g.get("tp") == 99 else f"Ziel {g['tp']}" if g.get("tp") else "Gewinn")) if g else None),
                       "widerspruch": widerspruch, "bearbeitet": bool(m.get("vorher")), "geloescht": str(mid) in K.get("geloescht", {})})
    prot.append(f"{K['name']}: {len(sig)} Signale, {neu} neu nachgespielt")
    fertig = [z for z in zeilen if z["status"] == "fertig"]
    mit_tp1 = [z for z in fertig if z["tp1z"] is not None]
    treffer = sum(1 for z in mit_tp1 if z["tp1z"])
    p0s = [z["p0"] for z in mit_tp1 if z["p0"] is not None]
    erw = sum(p0s)
    var = sum(p * (1 - p) for p in p0s)
    z_wert = (treffer - erw) / math.sqrt(var) if var > 0 else None
    regel_stat = {k: _stat([z["r"].get(k) for z in fertig]) for k in ("tp1", "tp2", "tpmax", "staffel")}
    kurve, a, b = [], 0.0, 0.0
    for z in sorted(fertig, key=lambda z: z["aus_ts"] or z["ts"]):
        a += z["r"].get("staffel") or 0
        b += z["r"].get("tp1") or 0
        kurve.append([z["aus_ts"] or z["ts"], round(a, 2), round(b, 2)])
    zus = {"signale": len(zeilen), "fertig": len(fertig), "offen": sum(1 for z in zeilen if z["status"] in ("offen", "wartet", "netzfehler", "laeuft")),
           "nicht_ausgeloest": sum(1 for z in zeilen if z["status"] == "nicht_ausgeloest"), "keine_kurse": sum(1 for z in zeilen if z["status"] == "keine_kurse"),
           "tp1_quote": round(treffer / len(mit_tp1), 3) if mit_tp1 else None, "tp1_erwartet": round(erw / len(p0s), 3) if p0s else None,
           "z": round(z_wert, 2) if z_wert is not None else None, "regeln": regel_stat,
           "vorher": sum(1 for z in fertig + [z for z in zeilen if z["status"] == "nicht_ausgeloest"] if z["vorher"]),
           "schon": sum(1 for z in zeilen if z["schon"]),
           "meld_gewinn": sum(1 for g in meld.values() if g["art"] == "gewinn") + ohne_bezug["gewinn"],
           "meld_verlust": sum(1 for g in meld.values() if g["art"] == "verlust") + ohne_bezug["verlust"],
           "meld_bezug": len(meld), "meld_ohne_bezug": ohne_bezug, "widerspruch": sum(1 for z in zeilen if z["widerspruch"]),
           "verlust_ohne_meldung": sum(1 for z in fertig if (z["aus"].get("tp1") == "Stop") and not z["meld"]),
           "abw_mittel": _stat([z["abw"] for z in zeilen if z["abw"] is not None]).get("mittel"),
           "erster": min((z["ts"] for z in zeilen), default=None), "letzter": max((z["ts"] for z in zeilen), default=None),
           "symbole": sorted({z["sym"] for z in zeilen})[:30]}
    zus["urteil"] = urteil_signale(zus)
    return {"zeilen": sorted(zeilen, key=lambda z: -z["ts"])[:400], "zus": zus, "kurve": kurve}


def urteil_signale(z):
    st = z["regeln"]["staffel"]
    n = st.get("n", 0)
    na = z.get("nicht_ausgeloest", 0)
    if z.get("signale", 0) >= 20 and na / z["signale"] > 0.4:
        return {"klasse": "neg", "text": f"Nicht nachmachbar: {na} von {z['signale']} Signalen waren beim Post nicht mehr handelbar"
                + (f", {z['vorher']} davon waren in den Tagen davor schon gelaufen." if z.get("vorher") else ".")}
    if n < E.MIN_SIGNALE_URTEIL:
        return {"klasse": "neutral", "text": f"Zu wenig nachprüfbare Signale ({n}) – noch kein Urteil."}
    beste = max((v for v in z["regeln"].values() if v.get("n")), key=lambda v: v["mittel"])
    if st["mittel"] > 0 and (st.get("t") or 0) >= 2 and (z.get("z") or 0) >= 2:
        return {"klasse": "pos", "text": f"Vorteil nachweisbar: im Schnitt {st['mittel']:+.2f} R je Signal nach Kosten, Ziel 1 öfter als der Zufall."}
    if beste["mittel"] <= 0:
        return {"klasse": "neg", "text": f"Kein Vorteil: mit keiner Ausstiegsregel im Plus (beste {beste['mittel']:+.2f} R je Signal)."}
    if (z.get("z") or 0) < 1:
        return {"klasse": "neg", "text": "Kein echter Vorteil: Trefferquote entspricht ungefähr dem, was enge Ziele und weite Stops ohnehin ergeben."}
    return {"klasse": "warn", "text": f"Unklar: leicht positiv ({st['mittel']:+.2f} R), aber statistisch nicht abgesichert."}


# ---------- Pump-Netzwerk ----------
STOPP = {"ANALYZING", "PUMPING", "TODAY", "THE", "COIN", "SIGNAL", "NEXT", "BUY", "HOLD"}


def pumps(J, kanaele, prot):
    alle = []
    for k in kanaele:
        K = J["kanaele"].get(k) or {}
        for m in K.get("msgs", {}).values():
            alle.append((k, m))
    alle.sort(key=lambda x: x[1]["ts"])
    events, aufrufe, ergebnisse = [], [], []
    boerse_ank, boerse_ts = None, 0
    for k, m in alle:
        an = re.search(r"Exchange\s*:\s*([A-Za-z]+)", m["x"] or "")
        if an:
            boerse_ank, boerse_ts = an.group(1).lower(), m["ts"]
        p = PA.pump(k, m)
        if p and p["coin"] not in STOPP and p["boerse"] in ("kucoin", "binance", None):
            if not p["boerse"]:
                p["boerse"] = (boerse_ank if boerse_ank in ("kucoin", "binance") and m["ts"] - boerse_ts < 21 * 86_400_000
                               else "binance" if m["ts"] < 1_640_995_200_000 else "kucoin")
            gleich = [e for e in events if abs(e["ts"] - m["ts"]) < 60 * 60_000]
            if gleich:   # mehrere Coins in einer Stunde: der Pump startet zur vollen Stunde -> Kandidat nahe der vollen Stunde gewinnt
                e = gleich[0]
                if e["coin"] == p["coin"]:
                    e["kanaele"] = sorted(set(e["kanaele"]) | {k})
                elif (m["ts"] % 3_600_000) < (e["ts"] % 3_600_000):
                    e.update({**p, "ts": m["ts"], "kanal": k, "id": m["id"], "kanaele": [k]})
                continue
            events.append({**p, "ts": m["ts"], "kanal": k, "id": m["id"], "kanaele": [k]})
            continue
        r = PA.pump_ergebnis(m)
        if r:
            ergebnisse.append({**r, "ts": m["ts"]})
            continue
        a = PA.aufruf(m)
        if a:
            if not any(x["coin"] == a["coin"] and abs(x["ts"] - m["ts"]) < 3 * 3_600_000 for x in aufrufe):
                aufrufe.append({**a, "ts": m["ts"], "kanal": k, "id": m["id"], "text": m["x"][:220]})
    for e in events:
        key = _schluessel("pump", e["id"], {"c": e["coin"], "b": e["boerse"], "p": e.get("paar")})
        erg = _hole(J, key)
        if (not erg or erg.get("status") not in ENDGUELTIG) and _zeit_ok():
            erg = AW.pump_sim(e)
            _merke(J, key, erg)
        e["sim"] = erg or {"status": "wartet"}
        beh = [x for x in ergebnisse if 0 <= x["ts"] - e["ts"] < 6 * 3_600_000]
        e["behauptet"] = beh[0] if beh else None
    neu_gemeldet = J.setdefault("gemeldet", [])
    for e in events:
        sim = e.get("sim") or {}
        kennung = f"{e['coin']}:{e['ts']}"
        if kennung in neu_gemeldet or time.time() * 1000 - e["ts"] > 3 * 86_400_000 or sim.get("status") not in ENDGUELTIG:
            continue
        neu_gemeldet.append(kennung)
        if sim.get("status") == "fertig":
            k1 = next((r for r in sim["tabelle"] if r["einstieg"] == "30 s"), {}).get("aus", {}).get("2", [None])[0]
            sp = sim.get("short_perp") or []
            s2 = next((r for r in sp if r["einstieg"] == 2), {}).get("aus", {}).get("30", [None])[0] if sp else None
            txt = (f"{e['coin']} ({e.get('boerse')}): Gipfel {sim['gipfel'] * 100:+.0f} % nach {str(round(sim['gipfel_min'], 1)).replace('.', ',')} Min., vorher {(sim.get('vorlauf_1h') or 0) * 100:+.0f} % in 1 Std.\n"
                   f"Kauf nach 30 s, Verkauf nach 2 Min.: {k1 * 100:+.0f} %\n" if k1 is not None else f"{e['coin']}: Gipfel {sim['gipfel'] * 100:+.0f} %\n")
            txt += (f"Short über {sim['perp_boerse']}-Future nach 2 Min., zurück nach 30 Min.: {s2 * 100:+.0f} % (nur Papier)" if s2 is not None
                    else "Kein Future gefunden – Leerverkauf wäre nicht möglich gewesen.")
        else:
            txt = f"{e['coin']}: {sim.get('grund') or 'keine Kursdaten'}"
        push(txt, "Neuer Pump erkannt (Papier-Test)")
    J["gemeldet"] = neu_gemeldet[-300:]
    B = None
    for a in aufrufe:
        key = _schluessel("aufruf", a["id"], {"c": a["coin"]})
        erg = _hole(J, key)
        if (not erg or erg.get("status") not in ENDGUELTIG) and _zeit_ok():
            if B is None:
                B = KU.stunden("BTCUSDT", min(x["ts"] for x in aufrufe) - 9 * 86_400_000, time.time() * 1000)[0]
            erg = AW.aufruf_sim(a, B)
            _merke(J, key, erg)
        a["sim"] = erg or {"status": "wartet"}
    prot.append(f"Pump-Netzwerk: {len(events)} Pumps, {len(aufrufe)} Kaufaufrufe")
    return {"pumps": sorted(events, key=lambda e: -e["ts"]), "aufrufe": sorted(aufrufe, key=lambda e: -e["ts"]),
            "zus": zus_pumps(events, aufrufe)}


def zus_pumps(events, aufrufe):
    out = {"pumps": len(events), "geprueft": 0, "einstiege": {}}
    gut = [e for e in events if (e.get("sim") or {}).get("status") == "fertig"]
    out["geprueft"] = len(gut)
    for name, _ in E.PUMP_EINSTIEGE:
        z = {}
        for m in E.PUMP_AUSSTIEGE_MIN:
            werte = []
            for e in gut:
                row = next((r for r in e["sim"]["tabelle"] if r["einstieg"] == name), None)
                if row and row["aus"].get(str(m)):
                    werte.append(row["aus"][str(m)][0])
            z[str(m)] = _stat(werte)
        out["einstiege"][name] = z
    out["gipfel"] = _stat([e["sim"].get("gipfel") for e in gut])
    out["gipfel_min"] = sorted(e["sim"].get("gipfel_min") for e in gut if e["sim"].get("gipfel_min") is not None)
    out["short"] = {}
    for d in E.PUMP_SHORT_EIN_MIN:
        z = {}
        for m in E.PUMP_SHORT_AUS_MIN:
            zeilen = [next((r for r in e["sim"].get("short", []) if r["einstieg"] == d), None) for e in gut]
            z[str(m)] = {"mitte": _stat([r["aus"][str(m)][0] for r in zeilen if r and r["aus"].get(str(m))]),
                         "schlecht": _stat([r["aus"][str(m)][1] for r in zeilen if r and r["aus"].get(str(m))]),
                         "stop": _stat([r["stop"].get(str(m)) for r in zeilen if r and r["stop"].get(str(m)) is not None])}
        out["short"][str(d)] = z
    out["perp"] = {"ja": sum(1 for e in gut if e["sim"].get("perp")), "nein": sum(1 for e in gut if e["sim"].get("perp") is False),
                   "boersen": sorted({b for e in gut for b in (e["sim"].get("perps") or [])})}
    mit = [e for e in gut if e["sim"].get("short_perp")]
    out["short_perp"] = {}
    for d in E.PUMP_SHORT_EIN_MIN:
        z = {}
        for m in E.PUMP_SHORT_AUS_MIN:
            zeilen = [next((r for r in e["sim"]["short_perp"] if r["einstieg"] == d), None) for e in mit]
            z[str(m)] = {"mitte": _stat([r["aus"][str(m)][0] for r in zeilen if r and r["aus"].get(str(m))]),
                         "stop": _stat([r["stop"].get(str(m)) for r in zeilen if r and r["stop"].get(str(m)) is not None])}
        out["short_perp"][str(d)] = z
    out["vorlauf_1h"] = _stat([e["sim"].get("vorlauf_1h") for e in gut])
    out["aufrufe"] = {h: _stat([(a.get("sim") or {}).get("r", {}).get(str(h)) for a in aufrufe]) for h in E.AUFRUF_HORIZONTE_STD}
    out["aufrufe_rel"] = {h: _stat([((a.get("sim") or {}).get("r", {}).get(str(h)) or 0) - ((a.get("sim") or {}).get("btc", {}).get(str(h)) or 0)
                                    for a in aufrufe if (a.get("sim") or {}).get("r", {}).get(str(h)) is not None]) for h in E.AUFRUF_HORIZONTE_STD}
    out["vorlauf_24"] = _stat([(a.get("sim") or {}).get("vorlauf_24") for a in aufrufe])
    return out


# ---------- Azbit-Pumps (Coin als Bild) ----------
def azbit(J, K, prot):
    msgs = sorted(K.get("msgs", {}).values(), key=lambda m: m["ts"])
    ev, erg = [], []
    for m in msgs:
        p = PA.pump("cps", m)
        if p:
            ev.append({"coin": p["coin"], "ts": m["ts"], "id": m["id"]})
            continue
        r = PA.pump_ergebnis(m)
        if r:
            erg.append({**r, "ts": m["ts"]})
    for e in ev:
        b = [x for x in erg if 0 <= x["ts"] - e["ts"] < 3 * 3_600_000]
        e["behauptet"] = b[0] if b else None
    ank = sum(1 for m in msgs if "minutes until the pump" in (m["x"] or "").lower() or "minutes until our pump" in (m["x"] or "").lower())
    erreichbar = False
    try:
        import requests
        r = requests.get("https://data.azbit.com/api/tickers", timeout=20)
        erreichbar = r.status_code == 200 and r.text.strip().startswith(("[", "{")) and "maintenance" not in r.text.lower()[:500]
    except Exception:
        erreichbar = False
    if erreichbar and not J.get("azbit_gemeldet"):
        push("Die Azbit-Schnittstelle antwortet wieder – die Azbit-Pumps lassen sich jetzt vielleicht nachrechnen.", "Azbit wieder erreichbar")
        J["azbit_gemeldet"] = True
    prot.append(f"{K['name']}: {len(ev)} Azbit-Pumps erkannt, Azbit {'erreichbar' if erreichbar else 'in Wartung'}")
    peaks = [e["behauptet"]["peak"] for e in ev if e.get("behauptet") and e["behauptet"].get("peak")]
    return {"pumps": sorted(ev, key=lambda e: -e["ts"]), "zus": {"pumps": len(ev), "meldungen": len(erg), "ankuendigungen": ank,
            "peak_mittel": round(sum(peaks) / len(peaks)) if peaks else None, "alle_erfolgreich": bool(peaks) and len(peaks) == len(erg),
            "azbit_erreichbar": erreichbar}}


# ---------- Analyse-Kanal ----------
def analysen(J, K, prot):
    msgs = sorted(K.get("msgs", {}).values(), key=lambda m: m["ts"])
    calls = []
    for m in msgs:
        a = PA.analyse(m)
        if a and not any(c["coin"] == a["coin"] and abs(c["ts"] - m["ts"]) < 12 * 3_600_000 for c in calls):
            calls.append({**a, "ts": m["ts"], "id": m["id"], "text": m["x"][:240]})
    B = None
    for c in calls:
        key = _schluessel("vip", c["id"], {"c": c["coin"], "s": c["seite"]})
        erg = _hole(J, key)
        if (not erg or erg.get("status") not in ENDGUELTIG) and _zeit_ok():
            if B is None:
                B = KU.stunden("BTCUSDT", min(x["ts"] for x in calls) - 9 * 86_400_000, time.time() * 1000)[0]
            erg = AW.aufruf_sim(c, B)
            _merke(J, key, erg)
        c["sim"] = erg or {"status": "wartet"}
    prot.append(f"{K['name']}: {len(calls)} Analyse-Aufrufe")
    zus = {"aufrufe": len(calls), "geprueft": sum(1 for c in calls if c["sim"].get("status") == "fertig"),
           "r": {h: _stat([c["sim"].get("r", {}).get(str(h)) for c in calls]) for h in E.AUFRUF_HORIZONTE_STD},
           "rel": {h: _stat([(c["sim"].get("r", {}).get(str(h)) or 0) - (c["sim"].get("btc", {}).get(str(h)) or 0) * c["seite"]
                             for c in calls if c["sim"].get("r", {}).get(str(h)) is not None]) for h in E.AUFRUF_HORIZONTE_STD},
           "long": sum(1 for c in calls if c["seite"] > 0), "short": sum(1 for c in calls if c["seite"] < 0)}
    return {"aufrufe": sorted(calls, key=lambda c: -c["ts"]), "zus": zus}


def kopf(K):
    lu = TL.luecken(K)
    return {"name": K.get("name"), "titel": K.get("titel"), "art": K.get("art"), "gelesen": K.get("gelesen"), "anzahl": K.get("anzahl"),
            "fehler": K.get("fehler"), "luecken": lu, "geloescht": len(K.get("geloescht", {})), "relevant": len(K.get("msgs", {})),
            "bearbeitet": sum(1 for m in K.get("msgs", {}).values() if m.get("vorher"))}


def main():
    J = laden(E.JOURNAL)
    J.setdefault("kanaele", {})
    J.setdefault("erg", {})
    J["erg"] = {k: v for k, v in J["erg"].items() if k.startswith(f"v{VERSION}:")}
    J["vorl"] = {k: v for k, v in (J.get("vorl") or {}).items() if k.startswith(f"v{VERSION}:")}
    prot = []
    if os.environ.get("KANAELE_NEU_LESEN") == "1":
        for K in J["kanaele"].values():
            K["letzte_id"] = 0
    TL.lesen(J, prot)
    seite = {"stand": int(time.time() * 1000), "kanaele": [], "regeln": {
        "max_tage": E.MAX_TAGE, "warte_std": E.WARTE_STD, "kosten_krypto": E.KOSTEN_KRYPTO, "pump_slippage": E.PUMP_SLIPPAGE,
        "pump_gebuehr": E.PUMP_GEBUEHR, "perp_kosten": E.PERP_SLIPPAGE + E.PERP_GEBUEHR, "min_urteil": E.MIN_SIGNALE_URTEIL, "vorher_tage": E.VORHER_TAGE}}
    for name, kanal, art in E.KANAELE:
        K = J["kanaele"].get(kanal)
        if not K:
            seite["kanaele"].append({"kanal": kanal, "name": name, "art": art, "fehler": "noch nicht gelesen"})
            continue
        eintrag = {"kanal": kanal, **kopf(K)}
        try:
            if art == "signale":
                eintrag.update(signale_kanal(J, kanal, K, prot))
            elif art == "azbit":
                eintrag.update(azbit(J, K, prot))
            elif art == "analyse":
                eintrag.update(analysen(J, K, prot))
        except Exception as ex:
            eintrag["fehler"] = f"Auswertung: {type(ex).__name__}"
            prot.append(f"{name}: Auswertungsfehler {type(ex).__name__}: {str(ex)[:120]}")
        seite["kanaele"].append(eintrag)
    try:
        seite["netzwerk"] = pumps(J, E.NETZWERK, prot) | {"kanaele": list(E.NETZWERK)}
    except Exception as ex:
        prot.append(f"Pump-Netzwerk: Auswertungsfehler {type(ex).__name__}: {str(ex)[:120]}")
    seite["kurse"] = dict(KU.ZAEHLER)
    seite["protokoll"] = prot
    seite["dauer"] = round(time.time() - T0)
    J["stand"] = seite["stand"]
    J["protokoll"] = ([{"zeit": seite["stand"], "text": p} for p in prot] + J.get("protokoll", []))[:200]
    seite["verlauf_protokoll"] = J["protokoll"][:60]
    for z in prot:
        print(" ", z)
    print("Kurse:", KU.ZAEHLER, f"Dauer {seite['dauer']} s")
    # nur schreiben, wenn sich inhaltlich etwas geändert hat (verschlüsselt sieht jede Datei anders aus)
    vergl = json.dumps({k: v for k, v in seite.items() if k not in ("stand", "kurse", "dauer", "protokoll", "verlauf_protokoll")}, sort_keys=True, default=str)
    h = hashlib.sha256(vergl.encode() + json.dumps({k: J["kanaele"][k].get("letzte_id") for k in J["kanaele"]}, sort_keys=True).encode()).hexdigest()
    alt = open(E.HASH).read().strip() if os.path.exists(E.HASH) else ""
    if h != alt or not os.path.exists(E.ERGEBNIS):
        speichern(J, E.JOURNAL)
        speichern(seite, E.ERGEBNIS)
        open(E.HASH, "w").write(h)
        print("Ergebnis gespeichert.")
    else:
        print("Keine inhaltliche Änderung.")


if __name__ == "__main__":
    main()
