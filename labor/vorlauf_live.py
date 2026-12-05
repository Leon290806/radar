# -*- coding: utf-8 -*-
"""
Live-Papier-Test der ersten Strategie, die alle 4 Labor-Stufen bestanden hat: „BTC läuft vor“.

Jede volle Stunde (Hyperliquid-Kerzen, wo man handeln würde): Ist BTC in den letzten k Stunden ungewöhnlich stark gestiegen
(z-Wert über der Schwelle) und der Coin hat höchstens halb so viel mitgemacht → Papier-Long für h Stunden.
Coins und Einstellungen kommen aus dem Labor (bestandene Strategien „vorlauf“, letzte Walk-Forward-Wahl).
Läuft in 6-Stunden-Schichten und prüft jede Minute, ob eine neue Stunde abgeschlossen ist – damit der Einstieg nicht
durch verspätete GitHub-Zeitpläne verpasst wird. Nur Papier: keine Orders, kein Wallet.
"""
import json
import os
import sys
import time

import numpy as np
import requests

BASIS = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(BASIS)
sys.path.insert(0, WURZEL)
sys.path.insert(0, BASIS)
import krypto  # noqa: E402
import schutz  # noqa: E402
from ideen2 import vorlauf  # noqa: E402

PASSWORT = os.environ.get("RADAR_PASSWORT", "")
NTFY = os.environ.get("NTFY_THEMA", "")
JOURNAL = os.path.join(WURZEL, "speicher", "vorlauf_live.enc")
LABOR = os.path.join(WURZEL, "speicher", "labor.enc")
LAUFZEIT_S = int(os.environ.get("VL_LAUFZEIT_S") or 5 * 3600 + 50 * 60)
KOSTEN = 0.00065
STD = 3_600_000
STANDARD = {"ETH": {"k": 3, "z": 2.5, "h": 12, "modus": "long"}}


def push(text, titel):
    if not NTFY:
        print("Push:", titel)
        return
    try:
        requests.post(f"https://ntfy.sh/{NTFY}", data=text.encode("utf-8"), timeout=20,
                      headers={"Title": titel.encode("utf-8"), "Tags": "test_tube", "Priority": "high"})
    except requests.RequestException:
        pass


def strategien():
    """Bestandene Vorlauf-Strategien aus dem Labor: {coin: param}."""
    try:
        L = schutz.journal_laden(LABOR, PASSWORT)
    except Exception:
        return dict(STANDARD)
    out = {}
    for P in (L.get("papier") or {}).values():
        if P.get("idee") == "vorlauf" and not P.get("beobachtung") and P.get("param"):
            out[P["coin"]] = P["param"]
    return out or dict(STANDARD)


def kerzen(coin, n=900):
    ende = int(time.time() * 1000)
    roh = krypto._hl({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1h", "startTime": ende - n * STD, "endTime": ende}}) or []
    roh = [k for k in roh if int(k["T"]) < ende]                     # nur abgeschlossene Kerzen
    return {int(k["t"]): (float(k["o"]), float(k["h"]), float(k["l"]), float(k["c"])) for k in roh}


def pruefen(J, S):
    btc = kerzen("BTC")
    if len(btc) < 800:
        print("zu wenige BTC-Kerzen:", len(btc))
        return
    letzte = max(btc)
    if J.get("zuletzt") == letzte:
        return
    meldungen = []
    for coin, p in S.items():
        k = kerzen(coin)
        zeiten = sorted(set(btc) & set(k))
        if len(zeiten) < 800 or zeiten[-1] != letzte:
            continue
        arr = np.array([k[t] for t in zeiten])
        D = {"o": arr[:, 0], "h": arr[:, 1], "l": arr[:, 2], "c": arr[:, 3], "ref_c": np.array([btc[t][3] for t in zeiten]),
             "bars_tag": 24, "f": np.zeros(len(zeiten)), "v": np.ones(len(zeiten))}
        roh = vorlauf(D, {**p, "h": 1})[-1]                            # Signal genau in dieser Kerze
        kurs = float(D["c"][-1])
        O = J.setdefault("offen", {})
        ende_kerze = letzte + STD
        if coin in O and ende_kerze >= O[coin]["bis"]:                  # Haltedauer vorbei
            pos = O.pop(coin)
            r = pos["r"] * (kurs / pos["ein"] - 1) - 2 * KOSTEN
            J.setdefault("trades", []).append({**pos, "aus": kurs, "aus_zeit": ende_kerze, "ren": round(r, 5)})
            J.setdefault("summe", {})[coin] = round(J.get("summe", {}).get(coin, 0.0) + r, 5)
            meldungen.append(f"{coin} geschlossen zu {kurs:,.4g} $: {r * 100:+.2f} % nach Kosten (Summe {coin}: {J['summe'][coin] * 100:+.1f} %)")
        if roh != 0:
            if coin in O and O[coin]["r"] == roh:
                O[coin]["bis"] = ende_kerze + int(p["h"]) * STD             # neues Signal verlängert
            elif coin not in O:
                O[coin] = {"coin": coin, "r": int(roh), "ein": kurs, "ein_zeit": ende_kerze, "bis": ende_kerze + int(p["h"]) * STD, "param": p}
                b3 = btc[letzte][3] / btc[letzte - int(p["k"]) * STD][3] - 1 if (letzte - int(p["k"]) * STD) in btc else None
                c3 = kurs / k[letzte - int(p["k"]) * STD][3] - 1 if (letzte - int(p["k"]) * STD) in k else None
                meldungen.append(f"{coin} {'Long' if roh > 0 else 'Short'} zu {kurs:,.4g} $ – BTC {b3 * 100:+.1f} % in {p['k']} Std., {coin} erst "
                                 f"{c3 * 100:+.1f} %. Ausstieg in {p['h']} Std." if b3 is not None and c3 is not None else
                                 f"{coin} {'Long' if roh > 0 else 'Short'} zu {kurs:,.4g} $, Ausstieg in {p['h']} Std.")
    J["zuletzt"] = letzte
    J["stand"] = int(time.time() * 1000)
    J["strategien"] = S
    if meldungen:
        push("\n".join(meldungen) + "\n(Papier-Test, keine Order)", "📈 BTC-Vorlauf")
        print("\n".join(meldungen))


def main():
    J = schutz.journal_laden(JOURNAL, PASSWORT) if os.path.exists(JOURNAL) and PASSWORT else {}
    J.setdefault("start", int(time.time() * 1000))
    S = strategien()
    print("Strategien:", json.dumps(S))
    t0 = time.time()
    while True:
        try:
            pruefen(J, S)
        except Exception as ex:
            print("Fehler:", type(ex).__name__, str(ex)[:150])
        if PASSWORT:
            schutz.journal_speichern(J, JOURNAL, PASSWORT)
        if time.time() - t0 > LAUFZEIT_S:
            break
        # bis kurz nach der nächsten vollen Stunde schlafen (Kerze muss abgeschlossen sein)
        jetzt = time.time()
        naechste = (int(jetzt // 3600) + 1) * 3600 + 20
        time.sleep(max(30, min(naechste - jetzt, LAUFZEIT_S - (jetzt - t0) + 1)))
    print("Schicht beendet. Offen:", list((J.get("offen") or {}).keys()), "Trades:", len(J.get("trades") or []))


if __name__ == "__main__":
    main()
