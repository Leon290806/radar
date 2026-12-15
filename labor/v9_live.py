# -*- coding: utf-8 -*-
"""
Live-Papier-Test „Pivot-Ausbruch v9“ mit echten Hyperliquid-4h-Kerzen – alle 4 Stunden nach Kerzenschluss.

Coins und Einstellung kommen aus dem Strategie-Labor: v9 auf BTC (letzte Walk-Forward-Wahl) und – falls der Korb-Test
(eine Einstellung auf allen Coins) mindestens Stufe 3 erreicht – zusätzlich alle Korb-Coins mit der Korb-Einstellung.
Ein- und Ausstiege werden per Push gemeldet. Nur Papier: keine Orders, kein Wallet.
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
import einstellungen as E  # noqa: E402
import pivot as PV  # noqa: E402

PASSWORT = os.environ.get("RADAR_PASSWORT", "")
NTFY = os.environ.get("NTFY_THEMA", "")
JOURNAL = os.path.join(WURZEL, "speicher", "v9_live.enc")
JOURNAL_LONG = os.path.join(WURZEL, "speicher", "v9_long_live.enc")
JOURNAL_BTCF = os.path.join(WURZEL, "speicher", "v9_btcfilter_live.enc")
_BTC = {}
LONG_TEST = os.path.join(WURZEL, "speicher", "v9_long.enc")
LABOR = os.path.join(WURZEL, "speicher", "labor.enc")
STD4 = 4 * 3_600_000


def push(text, titel):
    if not NTFY:
        print("Push:", titel, text)
        return
    try:
        requests.post(f"https://ntfy.sh/{NTFY}", data=text.encode("utf-8"), timeout=20,
                      headers={"Title": titel.encode("utf-8"), "Tags": "chart_with_upwards_trend", "Priority": "high"})
    except requests.RequestException:
        pass


def strategien():
    """{coin: param} aus dem Labor."""
    out = {}
    try:
        L = schutz.journal_laden(LABOR, PASSWORT)
    except Exception:
        L = {}
    for P in (L.get("papier") or {}).values():
        if P.get("idee") == "pivot_v9" and P.get("param") and not str(P.get("coin", "")).startswith("Korb"):
            out[P["coin"]] = P["param"]
    for X in ((L.get("pruefung") or {}).get("ergebnisse") or []):
        if X.get("idee") == "pivot_v9" and str(X.get("coin", "")).startswith("Korb") and X.get("stufe", 0) >= 3:
            p = (X.get("s3") or {}).get("letzte_wahl") or X.get("bester")
            for c in list(E.COINS) + list(E.GEGENPROBE):
                out.setdefault(c, p)
    if not out:
        out["BTC"] = {"piv": 20, "best": 0, "ema": 0, "adx": 20.0, "vmult": 0.0, "session": 0, "modus": 1, "squeeze": 0.0, "k_stop": 1.5, "k_trail": 3.0}
    return out


def strategien_long():
    """Nur-Long-Variante (seit 06.12.2026 parallel im Papier-Test): letzte Walk-Forward-Wahl aus dem Long-Test, alle Korb-Coins."""
    try:
        V = (schutz.journal_laden(LONG_TEST, PASSWORT).get("varianten") or {}).get("long") or {}
    except Exception:
        V = {}
    p = V.get("letzte_wahl")
    if not p:
        return {}
    return {c: p for c in list(E.COINS) + list(E.GEGENPROBE)}


def kerzen(coin, n=1500):
    ende = int(time.time() * 1000)
    roh = krypto._hl({"type": "candleSnapshot", "req": {"coin": coin, "interval": "4h", "startTime": ende - n * STD4, "endTime": ende}}) or []
    roh = [k for k in roh if int(k["T"]) < ende]
    t = np.array([int(k["t"]) for k in roh], np.int64)
    a = lambda f: np.array([float(k[f]) for k in roh])  # noqa: E731
    return t, a("o"), a("h"), a("l"), a("c"), a("v")


def _btc_ueber_200t(t_coin):
    """Maske: BTC-Schluss über seinem 200-Tage-Schnitt (1200 Kerzen à 4 h), auf die Kerzen des Coins gelegt."""
    if "m" not in _BTC:
        tb, _, _, _, cb, _ = kerzen("BTC", 1600)
        sma = np.convolve(cb, np.ones(1200) / 1200, mode="full")[:len(cb)]
        sma[:1199] = np.nan
        _BTC["m"] = (tb, cb > sma)
    tb, ok = _BTC["m"]
    idx = np.searchsorted(tb, t_coin, side="right") - 1
    return np.where(idx >= 0, ok[np.clip(idx, 0, len(ok) - 1)], False)


def stand(coin, p, seite=0):
    t, o, h, l, c, v = kerzen(coin, 1600 if p.get("btc_200t") else 1500)
    if len(c) < 400:
        return None
    stunde = ((t // 3_600_000) % 24).astype(np.int64)
    if p.get("btc_200t"):
        import pivot10 as P10
        L = _btc_ueber_200t(t)
        aus, ren, rich, ein = P10.pivot10(o, h, l, c, int(p["piv"]), float(p["adx"]), 1, E.KOSTEN, float(p["k_stop"]), float(p["k_trail"]),
                                         L, np.zeros(len(c), bool), 0.0, 0.0, 0, 8, 1)
    else:
        aus, ren, rich, ein = PV.pivot_ausbruch(o, h, l, c, v, stunde, int(p["piv"]), int(p["best"]), int(p["ema"]), float(p["adx"]), float(p["vmult"]),
                                            int(p["session"]), int(p["modus"]), seite, E.KOSTEN, float(p.get("k_stop", 1.5)), float(p.get("k_trail", 3.0)),
                                            float(p.get("squeeze", 0.0)), 1)
    offen = None
    if len(aus) and aus[-1] == -1:
        offen = {"r": int(rich[-1]), "ein_zeit": int(t[ein[-1]] + STD4), "ein": float(c[ein[-1]]), "jetzt": float(c[-1]), "ren": float(ren[-1])}
    fertig = [{"r": int(rr), "ein_zeit": int(t[e] + STD4), "ein": float(c[e]), "aus_zeit": int(t[a] + STD4), "aus": float(c[a]), "ren": float(x)}
              for a, x, rr, e in zip(aus, ren, rich, ein) if a >= 0]
    return {"kerze": int(t[-1]), "kurs": float(c[-1]), "offen": offen, "fertig": fertig}


def main(journal=JOURNAL, S=None, seite=0, titel="📊 Pivot-Ausbruch v9", melden=True):
    J = schutz.journal_laden(journal, PASSWORT) if os.path.exists(journal) and PASSWORT else {}
    J.setdefault("start", int(time.time() * 1000))
    S = strategien() if S is None else S
    if not S:
        return
    J["strategien"] = S
    meld = []
    for coin, p in S.items():
        try:
            st = stand(coin, p, seite)
        except Exception as ex:
            print(coin, "Fehler:", type(ex).__name__, str(ex)[:120])
            continue
        if not st:
            continue
        alt = (J.setdefault("offen", {})).get(coin)
        neu = st["offen"]
        erster = coin not in J.setdefault("gesehen", {})
        J["gesehen"][coin] = st["kerze"]
        if alt and (not neu or neu["ein_zeit"] != alt["ein_zeit"]):           # Position wurde geschlossen
            tr = next((x for x in st["fertig"] if x["ein_zeit"] == alt["ein_zeit"]), None)
            if tr:
                J.setdefault("trades", []).append({"coin": coin, **tr})
                J.setdefault("summe", {})[coin] = round(J.get("summe", {}).get(coin, 0.0) + tr["ren"], 5)
                meld.append(f"{coin} {'Long' if tr['r'] > 0 else 'Short'} geschlossen zu {tr['aus']:,.4g} $: {tr['ren'] * 100:+.2f} % nach Kosten")
            J["offen"].pop(coin, None)
        if neu and (not alt or neu["ein_zeit"] != alt["ein_zeit"]):
            J["offen"][coin] = neu
            if not erster and time.time() * 1000 - neu["ein_zeit"] < 8 * 3_600_000:   # nur frische Signale melden
                meld.append(f"{coin} {'Long' if neu['r'] > 0 else 'Short'} zu {neu['ein']:,.4g} $ (Ausbruch über/unter das letzte Pivot, Stopp per ATR)")
        elif neu:
            J["offen"][coin]["jetzt"] = neu["jetzt"]
            J["offen"][coin]["ren"] = neu["ren"]
    J["stand"] = int(time.time() * 1000)
    if meld and melden:
        push("\n".join(meld) + "\n(Papier-Test, keine Order)", titel)
    print(titel, "Strategien:", json.dumps(S)[:300])
    print("Offen:", {c: (o["r"], round(o["ren"] * 100, 2)) for c, o in J.get("offen", {}).items()}, "Trades:", len(J.get("trades", [])), "Meldungen:", meld)
    if PASSWORT:
        schutz.journal_speichern(J, journal, PASSWORT)


if __name__ == "__main__":
    main()
    # Nur-Long parallel, ohne Push (dieselben Long-Einstiege meldet schon v9) – Ergebnis im Reiter
    main(JOURNAL_LONG, strategien_long(), 1, "📊 Pivot v9 · nur Long", melden=False)
    # Seit 15.12.2026: nur Long + BTC über 200-Tage-Schnitt (bester Einzel-Baustein der v10-Suche), feste Einstellung, ohne Push
    fest = {"piv": 30, "adx": 20.0, "k_stop": 2.5, "k_trail": 5.0, "btc_200t": True}
    main(JOURNAL_BTCF, {c: fest for c in list(E.COINS) + list(E.GEGENPROBE)}, 1, "📊 Pivot v9 · Long + BTC-Filter", melden=False)
